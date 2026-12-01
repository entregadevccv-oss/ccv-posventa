"""
src/services/movimientos_inventario.py

WHY: Otros Movimientos de Entrada/Salida (Fase 10.4/10.6 CTI v2,
     RN-MEN-001 a 025 / RN-OMS-001 a 017) — casos de cola larga que no
     son una compra (Nota de Entrada) ni una entrega a la OS (Nota de
     Salida): ajustes, traslados entre bodegas, devoluciones, obsequios,
     préstamos, aprovechamiento, obsolescencia. Todos delegan en
     StockBodegaService.aplicar_entrada/aplicar_salida — que ya deja el
     rastro en el Kardex — y solo agregan la validación específica de
     cada subtipo.

     WHY (traslados, sin tabla nueva): un traslado enviado queda
     "pendiente" hasta que exista un movimiento 'traslado_recibido' que
     lo referencie (referencia_tipo='traslado_enviado', referencia_id=
     <id del envío>) — se resuelve con una consulta, no con un estado
     persistido aparte.

     WHY (devolución, sin tocar NotaSalida): devolver repuestos ya
     entregados solo afecta el stock — no se retrocede
     NotaSalidaItem.cantidad_entregada ni OrdenProducto.despachado. Lo
     que se despachó a la orden es un hecho histórico; la devolución es
     un movimiento de inventario aparte, vinculado por referencia para
     poder auditarlo, no una reversión del despacho.

Responsabilidad única: validar y registrar movimientos sueltos de
entrada/salida. NO hace: cálculo de stock/costo (ver
services/inventario_bodegas.py), documentos con múltiples líneas (ver
notas_entrada.py/notas_salida.py).
"""

from __future__ import annotations

import uuid
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.bodegas import Bodega
from src.models.inventario import MovimientoInventario
from src.models.notas_salida import NotaSalidaItem
from src.models.productos import Producto
from src.schemas.movimientos_inventario import MovimientoEntradaCreate, MovimientoSalidaCreate
from src.services.inventario_bodegas import StockBodegaService


class MovimientosInventarioService:
    """WHY: agrupa MEN+OMS en un solo servicio — comparten la misma validación
    base (producto/bodega activos) y el mismo mecanismo de referencia cruzada."""

    @staticmethod
    async def _validar_producto_bodega(
        db: AsyncSession, producto_id: uuid.UUID, bodega_id: uuid.UUID,
    ) -> None:
        producto_result = await db.execute(
            select(Producto).where(Producto.id == producto_id, Producto.deleted_at.is_(None))
        )
        if not producto_result.scalar_one_or_none():
            raise ValueError(f"Producto '{producto_id}' no encontrado o inactivo")

        bodega_result = await db.execute(
            select(Bodega).where(Bodega.id == bodega_id, Bodega.deleted_at.is_(None))
        )
        if not bodega_result.scalar_one_or_none():
            raise ValueError(f"Bodega '{bodega_id}' no encontrada o inactiva")

    # ── Otros Movimientos de Entrada (MEN) ──────────────────────────────────

    @staticmethod
    async def registrar_entrada(
        db: AsyncSession, data: MovimientoEntradaCreate, usuario_id: uuid.UUID | None,
    ) -> MovimientoInventario:
        await MovimientosInventarioService._validar_producto_bodega(db, data.producto_id, data.bodega_id)

        costo_unitario = data.costo_unitario
        referencia_tipo: str | None = None
        referencia_id: uuid.UUID | None = None

        if data.subtipo == "inventario_inicial":
            # RN-MEN-009: una sola vez por (producto, bodega) — si ya existe
            # cualquier movimiento previo, ya no es "inicial".
            existe = await db.execute(
                select(func.count(MovimientoInventario.id)).where(
                    MovimientoInventario.producto_id == data.producto_id,
                    MovimientoInventario.bodega_id == data.bodega_id,
                )
            )
            if existe.scalar_one() > 0:
                raise ValueError(
                    "RN-MEN-009: ya existe stock/movimientos para este producto en esta "
                    "bodega — el inventario inicial solo se registra una vez"
                )

        elif data.subtipo == "ajuste_positivo":
            if not (data.motivo or "").strip():
                raise ValueError("El ajuste positivo requiere indicar un motivo")

        elif data.subtipo == "traslado_recibido":
            if not data.referencia_movimiento_id:
                raise ValueError(
                    "Debe indicar el movimiento de traslado enviado que se está recibiendo"
                )
            origen_result = await db.execute(
                select(MovimientoInventario).where(MovimientoInventario.id == data.referencia_movimiento_id)
            )
            origen = origen_result.scalar_one_or_none()
            if not origen or origen.subtipo != "traslado_enviado":
                raise ValueError("Movimiento de traslado enviado no encontrado")
            if origen.bodega_destino_id != data.bodega_id:
                raise ValueError("Este traslado no fue enviado a la bodega indicada")
            ya_recibido = await db.execute(
                select(func.count(MovimientoInventario.id)).where(
                    MovimientoInventario.referencia_tipo == "traslado_enviado",
                    MovimientoInventario.referencia_id == origen.id,
                )
            )
            if ya_recibido.scalar_one() > 0:
                raise ValueError("Este traslado ya fue recibido")
            if origen.cantidad != data.cantidad:
                raise ValueError(
                    f"La cantidad recibida ({data.cantidad}) debe coincidir con la "
                    f"cantidad enviada ({origen.cantidad})"
                )
            costo_unitario = origen.costo_unitario
            referencia_tipo, referencia_id = "traslado_enviado", origen.id

        elif data.subtipo == "devolucion":
            if not data.nota_salida_item_id:
                raise ValueError("Debe indicar la línea de entrega que se está devolviendo")
            item_result = await db.execute(
                select(NotaSalidaItem).where(NotaSalidaItem.id == data.nota_salida_item_id)
            )
            item = item_result.scalar_one_or_none()
            if not item:
                raise ValueError(f"Línea de entrega '{data.nota_salida_item_id}' no encontrada")
            ya_devuelto_result = await db.execute(
                select(func.coalesce(func.sum(MovimientoInventario.cantidad), 0)).where(
                    MovimientoInventario.referencia_tipo == "nota_salida_item",
                    MovimientoInventario.referencia_id == item.id,
                    MovimientoInventario.subtipo == "devolucion",
                )
            )
            ya_devuelto = ya_devuelto_result.scalar_one()
            pendiente = item.cantidad_entregada - ya_devuelto
            if data.cantidad > pendiente:
                raise ValueError(
                    f"La cantidad a devolver ({data.cantidad}) excede lo entregado pendiente "
                    f"de devolución ({pendiente})"
                )
            referencia_tipo, referencia_id = "nota_salida_item", item.id

        elif data.subtipo == "aprovechamiento_entrada":
            # RN-MEN: costo inicial = 0 — se ignora cualquier costo_unitario recibido.
            costo_unitario = Decimal("0")

        # obsequio_entrada, prestamo_recibido: sin validación adicional.

        return await StockBodegaService.aplicar_entrada(
            db, data.producto_id, data.bodega_id, data.cantidad, costo_unitario,
            subtipo=data.subtipo, referencia_tipo=referencia_tipo, referencia_id=referencia_id,
            usuario_id=usuario_id, observaciones=data.motivo,
        )

    # ── Otros Movimientos de Salida (OMS) ───────────────────────────────────

    @staticmethod
    async def registrar_salida(
        db: AsyncSession, data: MovimientoSalidaCreate, usuario_id: uuid.UUID | None,
    ) -> MovimientoInventario:
        await MovimientosInventarioService._validar_producto_bodega(db, data.producto_id, data.bodega_id)

        bodega_destino_id: uuid.UUID | None = None
        referencia_tipo: str | None = None
        referencia_id: uuid.UUID | None = None

        if data.subtipo in ("ajuste_negativo", "obsolescencia") and not (data.motivo or "").strip():
            etiqueta = "El ajuste negativo" if data.subtipo == "ajuste_negativo" else "La obsolescencia"
            raise ValueError(f"{etiqueta} requiere indicar un motivo")

        if data.subtipo == "traslado_enviado":
            if not data.bodega_destino_id:
                raise ValueError("Debe indicar la bodega destino del traslado")
            if data.bodega_destino_id == data.bodega_id:
                raise ValueError("La bodega destino debe ser distinta de la bodega origen")
            destino_result = await db.execute(
                select(Bodega).where(Bodega.id == data.bodega_destino_id, Bodega.deleted_at.is_(None))
            )
            if not destino_result.scalar_one_or_none():
                raise ValueError(f"Bodega destino '{data.bodega_destino_id}' no encontrada o inactiva")
            bodega_destino_id = data.bodega_destino_id

        elif data.subtipo == "prestamo_devolucion":
            if not data.referencia_movimiento_id:
                raise ValueError("Debe indicar el préstamo recibido que se está devolviendo")
            origen_result = await db.execute(
                select(MovimientoInventario).where(MovimientoInventario.id == data.referencia_movimiento_id)
            )
            origen = origen_result.scalar_one_or_none()
            if not origen or origen.subtipo != "prestamo_recibido":
                raise ValueError("Movimiento de préstamo recibido no encontrado")
            ya_devuelto_result = await db.execute(
                select(func.coalesce(func.sum(MovimientoInventario.cantidad), 0)).where(
                    MovimientoInventario.referencia_tipo == "prestamo_recibido",
                    MovimientoInventario.referencia_id == origen.id,
                    MovimientoInventario.subtipo == "prestamo_devolucion",
                )
            )
            ya_devuelto = ya_devuelto_result.scalar_one()
            pendiente = origen.cantidad - ya_devuelto
            if data.cantidad > pendiente:
                raise ValueError(
                    f"La cantidad a devolver ({data.cantidad}) excede lo pendiente de este "
                    f"préstamo ({pendiente})"
                )
            referencia_tipo, referencia_id = "prestamo_recibido", origen.id

        # obsequio_salida, aprovechamiento_salida: sin validación adicional.

        movimiento = await StockBodegaService.aplicar_salida(
            db, data.producto_id, data.bodega_id, data.cantidad,
            subtipo=data.subtipo, referencia_tipo=referencia_tipo, referencia_id=referencia_id,
            usuario_id=usuario_id, observaciones=data.motivo,
        )
        if bodega_destino_id:
            movimiento.bodega_destino_id = bodega_destino_id
            await db.flush()
            await db.refresh(movimiento)
        return movimiento
