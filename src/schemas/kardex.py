"""
src/schemas/kardex.py

WHY: Reporte de Kardex (Fase 10.7 CTI v2, RN-KDX-001 a 016) — consulta de
     solo lectura sobre movimientos_inventario, agrupada por producto con
     subtotales mensuales y resumen final.

Responsabilidad única: forma de los datos del reporte. NO hace: consulta
ni agregación (ver services/kardex.py).
"""

from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel


class KardexMovimientoItem(BaseModel):
    id: uuid.UUID
    fecha: datetime
    tipo: str
    subtipo: str
    cantidad: int
    costo_unitario: Decimal | None
    saldo_posterior: int
    referencia_tipo: str | None
    observaciones: str | None


class KardexSubtotalMensual(BaseModel):
    anio: int
    mes: int
    total_entradas: int
    total_salidas: int
    saldo_final_mes: int


class KardexProductoGrupo(BaseModel):
    producto_id: uuid.UUID
    producto_descripcion: str
    movimientos: list[KardexMovimientoItem]
    subtotales_mensuales: list[KardexSubtotalMensual]
    total_entradas: int
    total_salidas: int
    saldo_final: int
    costo_promedio_actual: Decimal | None
    valor_total: Decimal


class KardexReporte(BaseModel):
    bodega_id: uuid.UUID
    bodega_nombre: str
    desde: datetime | None
    hasta: datetime | None
    productos: list[KardexProductoGrupo]
