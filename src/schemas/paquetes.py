"""
src/schemas/paquetes.py

WHY: Schemas Pydantic del módulo Paquetes de Servicio
     (docs/INSTRUCCION_MODULO_PAQUETES_SERVICIO.md).

Responsabilidad única: validación y serialización de datos de catálogo,
paquetes y configuración de precios.
NO hace: lógica de negocio, cálculo de precios (ver services/motor_precios.py).
"""

from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, field_validator

TIPOS_VALIDOS = ("repuesto", "mano_de_obra", "consumible")
ESTADOS_VALIDOS = ("borrador", "activo", "archivado")
CATEGORIAS_MO_VALIDAS = ("mecanica", "latoneria_y_pintura", "electrica")


# ── Configuración global ────────────────────────────────────────────────────

class ConfiguracionPreciosUpdate(BaseModel):
    """
    §5.9: parámetros globales editables, con recálculo en cascada.
    3 tarifas de mano de obra independientes por especialidad (pedido
    explícito del usuario) — reemplaza la tarifa/hora única.
    """

    tarifa_hora_mecanica: Decimal | None = Field(None, gt=0, description="COP/hora — mecánica")
    tarifa_hora_latoneria_y_pintura: Decimal | None = Field(None, gt=0, description="COP/hora — latonería y pintura")
    tarifa_hora_electrica: Decimal | None = Field(None, gt=0, description="COP/hora — eléctrica")
    iva_pct: Decimal | None = Field(None, ge=0, le=1, description="Ej. 0.19 para 19%")


class ConfiguracionPreciosResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    tarifa_hora_mecanica: Decimal
    tarifa_hora_latoneria_y_pintura: Decimal
    tarifa_hora_electrica: Decimal
    iva_pct: Decimal
    updated_at: datetime


# ── Catálogo unificado ───────────────────────────────────────────────────────

class CatalogoItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    tipo: str
    codigo_proveedor: str | None
    descripcion: str
    unidad: str
    horas: Decimal | None
    categoria_mo: str | None
    precio_unitario: Decimal
    afecta_iva: bool
    precio_invalido: bool
    producto_id: uuid.UUID | None


class CatalogoItemVincularProducto(BaseModel):
    """WHY: None desvincula — repuesto/consumible queda 'sin control de inventario'."""

    producto_id: uuid.UUID | None = None


# ── Modelo de vehículo (aplicabilidad) ──────────────────────────────────────

class VehiculoModeloCreate(BaseModel):
    nombre: str = Field(..., min_length=2, max_length=150)
    motor: str | None = None
    combustible: str | None = Field(None, description="GSL | DSL")
    litros_aceite_default: Decimal | None = Field(None, gt=0)

    @field_validator("combustible")
    @classmethod
    def validar_combustible(cls, v: str | None) -> str | None:
        if v is None:
            return v
        v = v.strip().upper()
        if v not in ("GSL", "DSL"):
            raise ValueError("combustible debe ser GSL o DSL")
        return v


class VehiculoModeloResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    nombre: str
    motor: str | None
    combustible: str | None
    litros_aceite_default: Decimal | None


# ── Paquete de servicio ──────────────────────────────────────────────────────

class PaqueteServicioCreate(BaseModel):
    nombre: str = Field(..., min_length=2, max_length=150)
    descripcion: str | None = None
    margen_pct: Decimal = Field(default=Decimal("0"), ge=0, le=1)
    descuento_pct: Decimal = Field(default=Decimal("0"), ge=0, le=1)


class PaqueteServicioUpdate(BaseModel):
    nombre: str | None = None
    descripcion: str | None = None
    margen_pct: Decimal | None = Field(None, ge=0, le=1)
    descuento_pct: Decimal | None = Field(None, ge=0, le=1)


class PaqueteServicioListItem(BaseModel):
    """Vista liviana para listados — sin componentes ni modelos_aplicables."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    nombre: str
    codigo: str
    estado: str
    version: int
    created_at: datetime


class PaqueteServicioClonar(BaseModel):
    nuevo_nombre: str | None = Field(None, min_length=2, max_length=150)


class ModelosAplicablesSet(BaseModel):
    modelo_ids: list[uuid.UUID] = Field(default_factory=list)


class PaqueteComponenteAdd(BaseModel):
    catalogo_item_id: uuid.UUID
    cantidad: Decimal = Field(..., gt=0, description="Litros, unidades o multiplicador de MO")
    precio_override: Decimal | None = Field(None, gt=0)
    afecta_iva_override: bool | None = None
    obligatorio: bool = True


class PaqueteComponenteUpdate(BaseModel):
    cantidad: Decimal | None = Field(None, gt=0)
    precio_override: Decimal | None = Field(None, gt=0)
    afecta_iva_override: bool | None = None
    obligatorio: bool | None = None


class LineaCalculadaResponse(BaseModel):
    """Espejo de motor_precios.LineaCalculada para exponerlo vía API."""

    componente_id: uuid.UUID
    catalogo_item_id: uuid.UUID
    tipo: str
    descripcion: str
    codigo_proveedor: str | None
    cantidad: Decimal
    unidad: str
    precio_unit: Decimal
    aplica_iva: bool
    iva_linea: Decimal
    total_linea: Decimal
    obligatorio: bool
    producto_id: uuid.UUID | None


class PaqueteCalculadoResponse(BaseModel):
    """Espejo de motor_precios.PaqueteCalculado — panel de totales en vivo (§6)."""

    subtotal: Decimal
    descuento: Decimal
    iva_total: Decimal
    total: Decimal
    lineas: list[LineaCalculadaResponse]


class PaqueteComponenteResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    catalogo_item_id: uuid.UUID
    cantidad: Decimal
    precio_override: Decimal | None
    afecta_iva_override: bool | None
    obligatorio: bool


class PaqueteServicioResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    nombre: str
    codigo: str
    descripcion: str | None
    version: int
    estado: str
    margen_pct: Decimal
    descuento_pct: Decimal
    componentes: list[PaqueteComponenteResponse] = Field(default_factory=list)
    modelos_aplicables: list[VehiculoModeloResponse] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


# ── Aplicar paquete a una orden de trabajo ──────────────────────────────────

class AplicarPaqueteResponse(BaseModel):
    """
    WHY: aplicar un paquete no es todo o nada — cada mano de obra se agrega
    siempre (no depende de inventario); cada repuesto/consumible se agrega
    solo si su CatalogoItem está vinculado a un Producto real y hay stock
    suficiente. `alertas` junta ambos motivos de línea no agregada para que
    el asesor decida qué hacer manualmente con lo que falló.
    """

    paquete_aplicado_id: uuid.UUID
    mano_obra_agregada: int
    productos_agregados: int
    alertas: list[str] = Field(default_factory=list)


# ── Paquete de Reparación (Documento 7 — checklist de ejecución) ───────────

class PaqueteAplicadoItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    codigo: str | None
    descripcion: str
    tipo_formato: str
    completado: bool


class PaqueteAplicadoResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    orden_id: uuid.UUID
    paquete_id: uuid.UUID | None
    paquete_nombre: str
    paquete_codigo: str
    items: list[PaqueteAplicadoItemResponse] = Field(default_factory=list)
    created_at: datetime


class PaqueteAplicadoItemUpdate(BaseModel):
    completado: bool
