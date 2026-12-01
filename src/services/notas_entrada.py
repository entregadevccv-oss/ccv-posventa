"""
src/services/notas_entrada.py

WHY: Nota de Entrada por Compra (RN-ENT-001 a 020, Fase 10.3 CTI v2) —
     valida proveedor/bodega/repuestos y aplica cada línea vía
     StockBodegaService.aplicar_entrada, que ya deja el rastro en el
     Kardex y sincroniza Producto. Este servicio agrega encima: la
     cabecera del documento, la actualización del último precio de
     compra (RN-ENT-015) y la numeración consecutiva.

Responsabilidad única: registrar la compra y sus efectos. NO hace:
cálculo de stock/costo (ver services/inventario_bodegas.py).
"""

from __future__ import annotations

import uuid
from collections.abc import Sequence

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload, selectinload

from src.models.bodegas import Bodega
from src.models.notas_entrada import NotaEntrada, NotaEntradaItem
from src.models.ordenes_trabajo import OrdenTrabajo
from src.models.productos import Producto
from src.models.proveedores import Proveedor
from src.schemas.common import PaginationParams
from src.schemas.notas_entrada import NotaEntradaCreate
from src.services.inventario_bodegas import StockBodegaService

# WHY: subtipo de Kardex según el tipo de compra — ver RN-ENT-001 (Nacional | Importación).
_SUBTIPO_POR_TIPO_COMPRA = {"nacional": "compra_nacional", "importacion": "compra_importacion"}


class NotaEntradaService:
    """WHY: encapsula la creación de la compra — mismo patrón de "cabecera + líneas"
    que CotizacionService/ControlCalidadService."""

    @staticmethod
    async def _generar_numero_nota(db: AsyncSession) -> str:
        """WHY: mismo patrón COUNT+1 que ServicioService._generar_codigo_servicio."""
        count_result = await db.execute(select(func.count(NotaEntrada.id)))
        total = count_result.scalar_one()
        return f"ENT-{total + 1:05d}"

    @staticmethod
    async def get_by_id(db: AsyncSession, nota_id: uuid.UUID) -> NotaEntrada | None:
        query = (
            select(NotaEntrada)
            .options(
                joinedload(NotaEntrada.proveedor),
                joinedload(NotaEntrada.bodega),
                selectinload(NotaEntrada.items).joinedload(NotaEntradaItem.producto),
            )
            .where(NotaEntrada.id == nota_id)
        )
        result = await db.execute(query)
        return result.unique().scalar_one_or_none()

    @staticmethod
    async def list_notas_entrada(
        db: AsyncSession, pagination: PaginationParams,
    ) -> tuple[Sequence[NotaEntrada], int]:
        count_result = await db.execute(select(func.count(NotaEntrada.id)))
        total = count_result.scalar_one()

        offset = (pagination.page - 1) * pagination.per_page
        query = (
            select(NotaEntrada)
            .options(
                joinedload(NotaEntrada.proveedor),
                joinedload(NotaEntrada.bodega),
                selectinload(NotaEntrada.items),
            )
            .order_by(NotaEntrada.created_at.desc())
            .offset(offset)
            .limit(pagination.per_page)
        )
        result = await db.execute(query)
        return result.unique().scalars().all(), total

    @staticmethod
    async def crear_nota_entrada(
        db: AsyncSession, data: NotaEntradaCreate, usuario_id: uuid.UUID | None,
    ) -> NotaEntrada:
        proveedor_result = await db.execute(
            select(Proveedor).where(Proveedor.id == data.proveedor_id, Proveedor.deleted_at.is_(None))
        )
        proveedor = proveedor_result.scalar_one_or_none()
        if not proveedor:
            raise ValueError(f"Proveedor '{data.proveedor_id}' no encontrado o inactivo")

        bodega_result = await db.execute(
            select(Bodega).where(Bodega.id == data.bodega_id, Bodega.deleted_at.is_(None))
        )
        bodega = bodega_result.scalar_one_or_none()
        if not bodega:
            raise ValueError(f"Bodega '{data.bodega_id}' no encontrada o inactiva")

        if data.orden_id is not None:
            orden_result = await db.execute(
                select(OrdenTrabajo).where(
                    OrdenTrabajo.id == data.orden_id, OrdenTrabajo.deleted_at.is_(None)
                )
            )
            if not orden_result.scalar_one_or_none():
                raise ValueError(f"Orden '{data.orden_id}' no encontrada")

        productos_por_id: dict[uuid.UUID, Producto] = {}
        for item in data.items:
            if item.producto_id in productos_por_id:
                continue
            producto_result = await db.execute(
                select(Producto).where(Producto.id == item.producto_id, Producto.deleted_at.is_(None))
            )
            producto = producto_result.scalar_one_or_none()
            if not producto:
                raise ValueError(f"Producto '{item.producto_id}' no encontrado o inactivo")
            productos_por_id[item.producto_id] = producto

        nota = NotaEntrada(
            numero_nota=await NotaEntradaService._generar_numero_nota(db),
            tipo_compra=data.tipo_compra,
            proveedor_id=data.proveedor_id,
            bodega_id=data.bodega_id,
            orden_id=data.orden_id,
            numero_factura=data.numero_factura,
            usuario_id=usuario_id,
            observaciones=data.observaciones,
        )
        db.add(nota)
        await db.flush()

        subtipo = _SUBTIPO_POR_TIPO_COMPRA[data.tipo_compra]
        for item in data.items:
            movimiento = await StockBodegaService.aplicar_entrada(
                db, item.producto_id, data.bodega_id, item.cantidad, item.costo_unitario,
                subtipo=subtipo, referencia_tipo="nota_entrada", referencia_id=nota.id,
                usuario_id=usuario_id,
            )
            db.add(
                NotaEntradaItem(
                    nota_entrada_id=nota.id, producto_id=item.producto_id,
                    cantidad=item.cantidad, costo_unitario=item.costo_unitario,
                    movimiento_id=movimiento.id,
                )
            )
            # RN-ENT-015: el último precio de compra del catálogo se actualiza
            # con cada compra — distinto del costo promedio ponderado (ver
            # StockBodegaService), que valora el inventario existente.
            productos_por_id[item.producto_id].precio_compra = item.costo_unitario

        await db.flush()
        return await NotaEntradaService.get_by_id(db, nota.id)
