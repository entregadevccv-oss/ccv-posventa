"""
src/schemas/cotizacion.py

WHY: Schemas del módulo de cotización — vista pública (sin datos internos
     como costo_unitario o cotizado_por) y confirmación de aprobación por
     línea individual.

Responsabilidad única: forma de los datos de cotización. NO hace: lógica
de negocio (ver services/cotizacion.py).
"""

from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class CotizacionLineaManoObra(BaseModel):
    """WHY: solo campos seguros para el cliente — sin cotizado_por ni valor_sugerido interno."""

    id: uuid.UUID
    descripcion: str
    valor_final_aplicado: Decimal
    aprobado_cliente: bool | None
    version: int = 1
    ejecutor_id: uuid.UUID | None = None

    model_config = ConfigDict(from_attributes=True)


class CotizacionLineaProducto(BaseModel):
    """WHY: solo campos seguros para el cliente — sin costo_unitario (margen interno)."""

    id: uuid.UUID
    descripcion: str
    cantidad: Decimal
    precio_unitario: Decimal
    subtotal: Decimal
    aprobado_cliente: bool | None
    version: int = 1

    model_config = ConfigDict(from_attributes=True)


class CotizacionLineaServicio(BaseModel):
    """
    WHY: servicios del catálogo M1 (OrdenServicio) agregados vía la sección
    "Servicios" (no un paquete ni diagnóstico) — sin esto, el cliente nunca
    veía ni podía aprobar/rechazar estas líneas en el portal público.
    """

    id: uuid.UUID
    descripcion: str
    cantidad: Decimal
    precio_unitario: Decimal
    subtotal: Decimal
    aprobado_cliente: bool | None
    version: int = 1
    ejecutor_id: uuid.UUID | None = None

    model_config = ConfigDict(from_attributes=True)


class CotizacionPublica(BaseModel):
    """WHY: todo lo que ve el cliente en el portal público — nada de datos internos."""

    numero_orden: str
    cliente_nombre: str
    vehiculo_descripcion: str
    motivo_ingreso: str
    mano_obra: list[CotizacionLineaManoObra]
    servicios: list[CotizacionLineaServicio]
    productos: list[CotizacionLineaProducto]
    total_mano_obra: Decimal
    total_repuestos: Decimal
    ya_confirmada: bool = Field(..., description="True si el cliente ya envió sus aprobaciones")
    fecha_expiracion: datetime


class LineaAprobacion(BaseModel):
    tipo: Literal["mano_obra", "servicio", "producto"]
    id: uuid.UUID
    aprobado: bool


class ConfirmarCotizacionRequest(BaseModel):
    aprobaciones: list[LineaAprobacion] = Field(
        ..., min_length=1, description="Una entrada por cada línea de mano de obra/producto de la cotización"
    )


class ConfirmarCotizacionResponse(BaseModel):
    numero_orden: str
    estado_orden: str
    lineas_aprobadas: int
    lineas_rechazadas: int


class CompartirCotizacionResponse(BaseModel):
    token: str
    url: str
    fecha_expiracion: datetime


class CotizacionResumenOrden(BaseModel):
    """WHY: vista del asesor (autenticado) — mismas líneas que el portal
    público más el token vigente (si existe) para reusar el link sin
    generar uno nuevo cada vez que se abre la orden."""

    numero_orden: str
    estado_orden: str
    version_cotizacion: int
    mano_obra: list[CotizacionLineaManoObra]
    servicios: list[CotizacionLineaServicio]
    productos: list[CotizacionLineaProducto]
    total_mano_obra: Decimal
    total_repuestos: Decimal
    token_activo: str | None = None
    url_activa: str | None = None
    fecha_expiracion_activa: datetime | None = None
