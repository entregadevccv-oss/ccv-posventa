"""
src/schemas/movimientos_inventario.py

WHY: Schemas de Otros Movimientos de Entrada/Salida (Fase 10.4/10.6 CTI
     v2, RN-MEN/RN-OMS) — a diferencia de Nota de Entrada/Salida
     (documentos con líneas), estos son movimientos sueltos de una sola
     línea, por eso un único endpoint plano por dirección
     (POST /inventario/movimientos-entrada|salida), sin cabecera.

Responsabilidad única: validación de entrada. NO hace: lógica de negocio
(ver services/movimientos_inventario.py).
"""

from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

# WHY: subtipos MEN (RN-MEN-001 a 025).
SubtipoEntrada = Literal[
    "inventario_inicial", "ajuste_positivo", "traslado_recibido", "devolucion",
    "obsequio_entrada", "prestamo_recibido", "aprovechamiento_entrada",
]
# WHY: subtipos OMS (RN-OMS-001 a 017).
SubtipoSalida = Literal[
    "ajuste_negativo", "traslado_enviado", "obsequio_salida",
    "prestamo_devolucion", "aprovechamiento_salida", "obsolescencia",
]


class MovimientoEntradaCreate(BaseModel):
    subtipo: SubtipoEntrada
    producto_id: uuid.UUID
    bodega_id: uuid.UUID
    cantidad: int = Field(..., gt=0)
    costo_unitario: Decimal | None = Field(
        None, description="Ignorado (forzado a 0) en aprovechamiento_entrada"
    )
    motivo: str | None = Field(None, description="Obligatorio en ajuste_positivo")
    referencia_movimiento_id: uuid.UUID | None = Field(
        None, description="Solo traslado_recibido: movimiento 'traslado_enviado' que se está recibiendo"
    )
    nota_salida_item_id: uuid.UUID | None = Field(
        None, description="Solo devolucion: línea de la nota de salida que se está devolviendo"
    )


class MovimientoSalidaCreate(BaseModel):
    subtipo: SubtipoSalida
    producto_id: uuid.UUID
    bodega_id: uuid.UUID
    cantidad: int = Field(..., gt=0)
    motivo: str | None = Field(None, description="Obligatorio en ajuste_negativo y obsolescencia")
    bodega_destino_id: uuid.UUID | None = Field(
        None, description="Solo traslado_enviado: bodega que recibirá el traslado"
    )
    referencia_movimiento_id: uuid.UUID | None = Field(
        None, description="Solo prestamo_devolucion: movimiento 'prestamo_recibido' que se está devolviendo"
    )


class MovimientoInventarioResponse(BaseModel):
    id: uuid.UUID
    tipo: str
    subtipo: str
    producto_id: uuid.UUID
    bodega_id: uuid.UUID
    bodega_destino_id: uuid.UUID | None
    cantidad: int
    costo_unitario: Decimal | None
    saldo_posterior: int
    referencia_tipo: str | None
    referencia_id: uuid.UUID | None
    observaciones: str | None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
