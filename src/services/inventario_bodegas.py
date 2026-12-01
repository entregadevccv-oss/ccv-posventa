"""
src/services/inventario_bodegas.py

WHY: Primitivas de saldo de stock por bodega y Kardex (Fase 10 CTI v2) —
     leídas y escritas por los módulos transaccionales que vienen después
     (Nota de Entrada por Compra, Notas de Salida, Otros Movimientos),
     para no duplicar la fórmula de costo promedio ponderado, la
     sincronización con el agregado global (Producto.stock_actual/
     costo_promedio), ni el registro en el Kardex en cada uno de ellos.

     WHY: aplicar_entrada/aplicar_salida escriben el movimiento de Kardex
     en la MISMA operación que mutan el stock (RN-ENT-012 a 015: "los
     cuatro efectos ocurren atómicamente") — así ningún movimiento de
     stock puede quedar sin su rastro en el Kardex por un descuido del
     caller.

Responsabilidad única: aplicar entradas/salidas de stock a
ProductoBodegaStock, mantener sincronizado el agregado en Producto, y
registrar el movimiento correspondiente en el Kardex. NO hace:
validaciones de documento (Nota de Entrada/Salida, ver sus propios
services).
"""

from __future__ import annotations

import uuid
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from src.models.inventario import MovimientoInventario, ProductoBodegaStock
from src.models.productos import Producto


class StockBodegaService:
    """WHY: única fuente de verdad para mutar stock por bodega — evita que cada
    tipo de movimiento (compra, ajuste, traslado, ...) reimplemente la
    fórmula de costo promedio ponderado, la sincronización con Producto, o
    se olvide de dejar rastro en el Kardex."""

    @staticmethod
    async def get_or_create(
        db: AsyncSession, producto_id: uuid.UUID, bodega_id: uuid.UUID
    ) -> ProductoBodegaStock:
        query = select(ProductoBodegaStock).where(
            ProductoBodegaStock.producto_id == producto_id,
            ProductoBodegaStock.bodega_id == bodega_id,
        )
        result = await db.execute(query)
        fila = result.scalar_one_or_none()
        if fila:
            return fila

        fila = ProductoBodegaStock(producto_id=producto_id, bodega_id=bodega_id, stock_actual=0)
        db.add(fila)
        await db.flush()
        return fila

    @staticmethod
    async def listar_por_bodega(db: AsyncSession, bodega_id: uuid.UUID) -> list[ProductoBodegaStock]:
        query = (
            select(ProductoBodegaStock)
            .options(joinedload(ProductoBodegaStock.producto))
            .where(ProductoBodegaStock.bodega_id == bodega_id, ProductoBodegaStock.stock_actual > 0)
            .join(Producto)
            .order_by(Producto.descripcion)
        )
        result = await db.execute(query)
        return list(result.unique().scalars().all())

    @staticmethod
    async def aplicar_entrada(
        db: AsyncSession,
        producto_id: uuid.UUID,
        bodega_id: uuid.UUID,
        cantidad: int,
        costo_unitario: Decimal | None,
        subtipo: str,
        referencia_tipo: str | None = None,
        referencia_id: uuid.UUID | None = None,
        usuario_id: uuid.UUID | None = None,
        observaciones: str | None = None,
    ) -> MovimientoInventario:
        """
        WHY: fórmula RN-ENT-012/013 — nuevo_promedio = (stock_actual * costo_actual
        + cantidad_entrante * costo_entrante) / (stock_actual + cantidad_entrante).
        Si la bodega no tenía costo previo (primera entrada), el promedio
        nuevo es directamente el costo entrante.
        """
        if cantidad <= 0:
            raise ValueError("La cantidad de entrada debe ser mayor a cero")

        fila = await StockBodegaService.get_or_create(db, producto_id, bodega_id)

        if costo_unitario is not None:
            costo_actual = fila.costo_promedio or Decimal("0")
            nuevo_total = fila.stock_actual + cantidad
            fila.costo_promedio = (
                (fila.stock_actual * costo_actual + cantidad * costo_unitario) / nuevo_total
            ).quantize(Decimal("0.01"))

        fila.stock_actual += cantidad
        await db.flush()
        await StockBodegaService._sincronizar_producto(db, producto_id)

        movimiento = MovimientoInventario(
            producto_id=producto_id, bodega_id=bodega_id, tipo="entrada", subtipo=subtipo,
            cantidad=cantidad, costo_unitario=costo_unitario, saldo_posterior=fila.stock_actual,
            referencia_tipo=referencia_tipo, referencia_id=referencia_id,
            usuario_id=usuario_id, observaciones=observaciones,
        )
        db.add(movimiento)
        await db.flush()
        await db.refresh(movimiento)
        return movimiento

    @staticmethod
    async def aplicar_salida(
        db: AsyncSession,
        producto_id: uuid.UUID,
        bodega_id: uuid.UUID,
        cantidad: int,
        subtipo: str,
        referencia_tipo: str | None = None,
        referencia_id: uuid.UUID | None = None,
        usuario_id: uuid.UUID | None = None,
        observaciones: str | None = None,
    ) -> MovimientoInventario:
        """WHY: el costo promedio de la bodega no cambia al salir stock — solo se ajusta al entrar.
        El movimiento de salida guarda ese costo promedio vigente (no un precio de venta) para
        que el Kardex pueda valorizar la salida."""
        if cantidad <= 0:
            raise ValueError("La cantidad de salida debe ser mayor a cero")

        fila = await StockBodegaService.get_or_create(db, producto_id, bodega_id)
        if fila.stock_actual < cantidad:
            raise ValueError(
                f"Stock insuficiente en esta bodega: disponible {fila.stock_actual}, solicitado {cantidad}"
            )

        costo_al_momento = fila.costo_promedio
        fila.stock_actual -= cantidad
        await db.flush()
        await StockBodegaService._sincronizar_producto(db, producto_id)

        movimiento = MovimientoInventario(
            producto_id=producto_id, bodega_id=bodega_id, tipo="salida", subtipo=subtipo,
            cantidad=cantidad, costo_unitario=costo_al_momento, saldo_posterior=fila.stock_actual,
            referencia_tipo=referencia_tipo, referencia_id=referencia_id,
            usuario_id=usuario_id, observaciones=observaciones,
        )
        db.add(movimiento)
        await db.flush()
        await db.refresh(movimiento)
        return movimiento

    @staticmethod
    async def _sincronizar_producto(db: AsyncSession, producto_id: uuid.UUID) -> None:
        """
        WHY: mantiene Producto.stock_actual/costo_promedio como el agregado
        (suma / promedio ponderado) de todas las bodegas — así el resto del
        código que ya lee esas columnas (alertas de reabastecimiento,
        reserva de presupuesto) sigue funcionando sin cambios, aunque el
        stock real ahora viva particionado por bodega.
        """
        result = await db.execute(
            select(ProductoBodegaStock).where(ProductoBodegaStock.producto_id == producto_id)
        )
        filas = result.scalars().all()

        stock_total = sum(f.stock_actual for f in filas)
        # WHY: filas sin costo conocido (p.ej. backfill histórico o ajustes
        # sin costo) aportan 0 al numerador pero sí cuentan en el stock —
        # es una aproximación consciente, documentada, no un bug.
        valor_total = sum(f.stock_actual * (f.costo_promedio or Decimal("0")) for f in filas)

        producto_result = await db.execute(select(Producto).where(Producto.id == producto_id))
        producto = producto_result.scalar_one_or_none()
        if not producto:
            return

        producto.stock_actual = stock_total
        producto.costo_promedio = (
            (valor_total / stock_total).quantize(Decimal("0.01")) if stock_total > 0 else None
        )
        await db.flush()
