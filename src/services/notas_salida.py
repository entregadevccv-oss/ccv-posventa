"""
src/services/notas_salida.py

WHY: Nota de Salida — entrega de repuestos a la OS (RN-SAL-001 a 016,
     Fase 10.5 CTI v2). generar_nota_salida es idempotente (una única
     nota por OS, RN-SAL-002) y carga automáticamente los repuestos
     aprobados del presupuesto (RN-SAL-004, sin agregar/quitar líneas
     libremente). entregar_item aplica cada entrega parcial vía
     StockBodegaService.aplicar_salida — que ya deja el rastro en el
     Kardex — y marca OrdenProducto.despachado cuando una línea queda
     completamente entregada.

Responsabilidad única: ciclo de vida de la entrega a la OS. NO hace:
cálculo de stock/costo (ver services/inventario_bodegas.py), digitación
del presupuesto (ver services/ordenes_trabajo.py).
"""

from __future__ import annotations

import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from src.models.notas_salida import NotaSalida, NotaSalidaItem
from src.models.ordenes_trabajo import OrdenProducto
from src.services.inventario_bodegas import StockBodegaService
from src.services.ordenes_trabajo import OrdenTrabajoService


class NotaSalidaService:
    """WHY: separado de OrdenTrabajoService — concern nuevo (despacho físico), no digitación de presupuesto."""

    @staticmethod
    async def _generar_numero_nota(db: AsyncSession) -> str:
        count_result = await db.execute(select(func.count(NotaSalida.id)))
        total = count_result.scalar_one()
        return f"SAL-{total + 1:05d}"

    @staticmethod
    async def get_by_orden(db: AsyncSession, orden_id: uuid.UUID) -> NotaSalida | None:
        query = (
            select(NotaSalida)
            .options(selectinload(NotaSalida.items).joinedload(NotaSalidaItem.producto))
            .where(NotaSalida.orden_id == orden_id)
        )
        result = await db.execute(query)
        return result.unique().scalar_one_or_none()

    @staticmethod
    async def generar_nota_salida(
        db: AsyncSession, orden_id: uuid.UUID, usuario_id: uuid.UUID | None,
    ) -> NotaSalida:
        """RN-SAL-002/004: idempotente — si ya existe, la retorna sin recrearla."""
        existente = await NotaSalidaService.get_by_orden(db, orden_id)
        if existente:
            return existente

        orden = await OrdenTrabajoService.get_by_id(db, orden_id)
        if not orden:
            raise ValueError(f"Orden '{orden_id}' no encontrada")
        if orden.estado != "en_reparacion":
            raise ValueError(
                f"RN-SAL-002: solo se puede generar la nota de salida con la orden "
                f"'en_reparacion' (estado actual: '{orden.estado}')"
            )

        lineas_aprobadas = [p for p in orden.productos if p.aprobado_cliente]
        if not lineas_aprobadas:
            raise ValueError("Esta orden no tiene repuestos aprobados para entregar")

        nota = NotaSalida(
            orden_id=orden_id, numero_nota=await NotaSalidaService._generar_numero_nota(db),
            estado="pendiente", usuario_id=usuario_id,
        )
        db.add(nota)
        await db.flush()

        for linea in lineas_aprobadas:
            db.add(
                NotaSalidaItem(
                    nota_salida_id=nota.id, orden_producto_id=linea.id, producto_id=linea.producto_id,
                    # WHY: mismo criterio que CotizacionService.confirmar_cotizacion al
                    # liberar stock_reservado — el stock (Integer) trunca la cantidad
                    # decimal de OrdenProducto.
                    cantidad_solicitada=int(linea.cantidad), cantidad_entregada=0,
                )
            )
        await db.flush()
        return await NotaSalidaService.get_by_orden(db, orden_id)

    @staticmethod
    async def entregar_item(
        db: AsyncSession,
        orden_id: uuid.UUID,
        item_id: uuid.UUID,
        bodega_id: uuid.UUID,
        cantidad: int,
        usuario_id: uuid.UUID | None,
    ) -> NotaSalidaItem:
        """RN-SAL-005/007: entregas parciales repetidas hasta completar cantidad_solicitada."""
        nota = await NotaSalidaService.get_by_orden(db, orden_id)
        if not nota:
            raise ValueError("Esta orden todavía no tiene una nota de salida generada")

        item = next((i for i in nota.items if i.id == item_id), None)
        if not item:
            raise ValueError(f"Línea '{item_id}' no encontrada en la nota de salida de esta orden")

        pendiente = item.cantidad_solicitada - item.cantidad_entregada
        if cantidad > pendiente:
            raise ValueError(
                f"La cantidad a entregar ({cantidad}) supera lo pendiente de esta línea ({pendiente})"
            )

        await StockBodegaService.aplicar_salida(
            db, item.producto_id, bodega_id, cantidad,
            subtipo="entrega_os", referencia_tipo="nota_salida", referencia_id=nota.id,
            usuario_id=usuario_id,
        )

        item.cantidad_entregada += cantidad
        if item.cantidad_entregada >= item.cantidad_solicitada:
            orden_producto_result = await db.execute(
                select(OrdenProducto).where(OrdenProducto.id == item.orden_producto_id)
            )
            orden_producto = orden_producto_result.scalar_one_or_none()
            if orden_producto:
                orden_producto.despachado = True
        # RN-SAL-013/017: la nota queda "completa" cuando TODAS sus líneas
        # están completamente entregadas. `item` es el mismo objeto (identity
        # map) que la entrada correspondiente en nota.items, así que la
        # mutación de arriba ya se refleja acá sin necesidad de recargar.
        if all(i.cantidad_entregada >= i.cantidad_solicitada for i in nota.items):
            nota.estado = "completa"

        await db.flush()
        return item
