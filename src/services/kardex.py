"""
src/services/kardex.py

WHY: Reporte de Kardex (Fase 10.7 CTI v2, RN-KDX-001 a 016) — arma el
     reporte directamente como schema de respuesta (mismo criterio que
     CotizacionService.obtener_cotizacion_publica), porque nada más en el
     sistema necesita esta forma agregada.

     WHY (alcance incremental, decisión consciente): esta primera versión
     entrega el reporte en JSON — no genera export a Excel/PDF (RN-KDX-013).
     Replicar el pipeline de generación de documentos (ver
     services/documentos.py) para un reporte tabular es un esfuerzo
     paralelo considerable que no se justifica hasta que haya demanda real
     de exportarlo, y queda documentado como pendiente.

Responsabilidad única: consulta y agregación de movimientos_inventario.
NO hace: escritura de movimientos (ver services/inventario_bodegas.py).
"""

from __future__ import annotations

import uuid
from collections import defaultdict
from datetime import datetime
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from src.models.bodegas import Bodega
from src.models.inventario import MovimientoInventario, ProductoBodegaStock
from src.schemas.kardex import (
    KardexMovimientoItem,
    KardexProductoGrupo,
    KardexReporte,
    KardexSubtotalMensual,
)


class KardexService:
    """WHY: RN-KDX-016 — solo lectura, nunca crea/edita/elimina movimientos."""

    @staticmethod
    async def generar_reporte(
        db: AsyncSession,
        bodega_id: uuid.UUID,
        producto_id: uuid.UUID | None = None,
        desde: datetime | None = None,
        hasta: datetime | None = None,
    ) -> KardexReporte:
        bodega_result = await db.execute(
            select(Bodega).where(Bodega.id == bodega_id, Bodega.deleted_at.is_(None))
        )
        bodega = bodega_result.scalar_one_or_none()
        if not bodega:
            raise ValueError(f"Bodega '{bodega_id}' no encontrada o inactiva")

        query = (
            select(MovimientoInventario)
            .options(joinedload(MovimientoInventario.producto))
            .where(MovimientoInventario.bodega_id == bodega_id)
        )
        if producto_id is not None:
            query = query.where(MovimientoInventario.producto_id == producto_id)
        if desde is not None:
            query = query.where(MovimientoInventario.created_at >= desde)
        if hasta is not None:
            query = query.where(MovimientoInventario.created_at <= hasta)
        query = query.order_by(MovimientoInventario.producto_id, MovimientoInventario.created_at)

        result = await db.execute(query)
        movimientos = list(result.unique().scalars().all())

        por_producto: dict[uuid.UUID, list[MovimientoInventario]] = defaultdict(list)
        for m in movimientos:
            por_producto[m.producto_id].append(m)

        costos_actuales: dict[uuid.UUID, Decimal | None] = {}
        if por_producto:
            stock_result = await db.execute(
                select(ProductoBodegaStock).where(
                    ProductoBodegaStock.bodega_id == bodega_id,
                    ProductoBodegaStock.producto_id.in_(por_producto.keys()),
                )
            )
            for fila in stock_result.scalars().all():
                costos_actuales[fila.producto_id] = fila.costo_promedio

        productos: list[KardexProductoGrupo] = []
        for pid, lista in por_producto.items():
            subtotales_por_mes: dict[tuple[int, int], dict[str, int]] = defaultdict(
                lambda: {"entradas": 0, "salidas": 0, "saldo": 0}
            )
            total_entradas = total_salidas = 0
            for m in lista:
                clave = (m.created_at.year, m.created_at.month)
                if m.tipo == "entrada":
                    subtotales_por_mes[clave]["entradas"] += m.cantidad
                    total_entradas += m.cantidad
                else:
                    subtotales_por_mes[clave]["salidas"] += m.cantidad
                    total_salidas += m.cantidad
                subtotales_por_mes[clave]["saldo"] = m.saldo_posterior

            subtotales = [
                KardexSubtotalMensual(
                    anio=anio, mes=mes, total_entradas=v["entradas"],
                    total_salidas=v["salidas"], saldo_final_mes=v["saldo"],
                )
                for (anio, mes), v in sorted(subtotales_por_mes.items())
            ]

            saldo_final = lista[-1].saldo_posterior
            costo_promedio_actual = costos_actuales.get(pid)
            productos.append(
                KardexProductoGrupo(
                    producto_id=pid,
                    producto_descripcion=lista[0].producto.descripcion,
                    movimientos=[
                        KardexMovimientoItem(
                            id=m.id, fecha=m.created_at, tipo=m.tipo, subtipo=m.subtipo,
                            cantidad=m.cantidad, costo_unitario=m.costo_unitario,
                            saldo_posterior=m.saldo_posterior, referencia_tipo=m.referencia_tipo,
                            observaciones=m.observaciones,
                        )
                        for m in lista
                    ],
                    subtotales_mensuales=subtotales,
                    total_entradas=total_entradas,
                    total_salidas=total_salidas,
                    saldo_final=saldo_final,
                    costo_promedio_actual=costo_promedio_actual,
                    valor_total=(saldo_final * costo_promedio_actual) if costo_promedio_actual else Decimal("0"),
                )
            )

        productos.sort(key=lambda g: g.producto_descripcion)
        return KardexReporte(
            bodega_id=bodega_id, bodega_nombre=bodega.nombre, desde=desde, hasta=hasta, productos=productos,
        )
