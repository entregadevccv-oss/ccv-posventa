"""
src/schemas/vehiculos.py

WHY: Schemas de Pydantic para operaciones CRUD de vehículos — Fase 2
     (Vehículo) de docs/CTI_Implementacion_Escenarios.md.

Responsabilidad única: validación de forma de datos de vehículo. NO hace:
reglas de negocio que requieren consultar catálogos en BD (RN-VEH-001/002/003
duplicados, RN-VEH-005 línea pertenece a marca) — esas viven en services/vehiculos.py.
"""

from __future__ import annotations

import re
import uuid
from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

ESTADOS_VEHICULO_VALIDOS = {"activo", "inactivo", "vendido", "siniestrado"}

# WHY (QA Yasmin #23, ago 2026): estructura de placa colombiana estándar —
# 3 letras + 3 números (ej. ABC123).
PATENTE_REGEX = re.compile(r"^[A-Z]{3}[0-9]{3}$")


def _validar_año_no_futuro(v: int | None) -> int | None:
    """WHY (QA Yasmin #37): el año modelo no puede ser superior al año en curso."""
    if v is None:
        return v
    año_actual = date.today().year
    if v < 1900 or v > año_actual:
        raise ValueError(f"Año debe estar entre 1900 y {año_actual}")
    return v


class VehiculoBase(BaseModel):
    """Campos base del vehículo (Fase 2 — CTI)."""

    patente: str = Field(..., min_length=6, max_length=6, description="Placa del vehículo (RN-VEH-001, QA Yasmin #23)")
    vin: str = Field(..., min_length=17, max_length=17, description="VIN — único (RN-VEH-002)")
    motor: str = Field(..., min_length=1, max_length=100, description="Número de motor — único (RN-VEH-003)")
    marca_id: uuid.UUID = Field(..., description="Marca del vehículo")
    linea_id: uuid.UUID = Field(..., description="Línea — debe pertenecer a marca_id (RN-VEH-005)")
    color_id: uuid.UUID = Field(..., description="Color del vehículo")
    # WHY (QA Yasmin #33/#37): sin default — el campo debe abrir vacío en el
    # formulario para obligar selección, y no puede ser mayor al año actual.
    año: int = Field(..., description="Año modelo (AAAA) — no puede ser mayor al año en curso (QA Yasmin #37)")
    clase_vehiculo_id: uuid.UUID = Field(..., description="Clase del vehículo (catálogo Parametrización)")
    tipo_carroceria_id: uuid.UUID = Field(..., description="Tipo de carrocería (catálogo Parametrización)")
    combustible_id: uuid.UUID = Field(..., description="Tipo de combustible (catálogo Parametrización)")
    cilindrada: str | None = Field(None, max_length=20, description="Cilindrada del motor")
    # WHY (QA Yasmin #27): "Kilometraje" pasa a llamarse "Último Kilometraje
    # Registrado" y solo se pide en edición — el campo en sí no cambia de
    # nombre en BD, solo su etiqueta y visibilidad en el formulario.
    kilometraje: int | None = Field(None, ge=0, description="Último kilometraje registrado")
    fecha_ultimo_servicio: date | None = Field(None, description="Fecha del último servicio")
    proximo_servicio_km: int | None = Field(None, ge=0, description="Kilometraje para próximo servicio")
    observaciones: str | None = Field(None, description="Observaciones especiales")
    estado: str = Field(default="activo", description="Estado del vehículo")

    @field_validator("patente", mode="before")
    @classmethod
    def validate_patente(cls, v: str) -> str:
        if isinstance(v, str):
            v = v.strip().upper().replace("-", "").replace(" ", "")
        return v

    @field_validator("patente")
    @classmethod
    def validate_patente_formato(cls, v: str) -> str:
        if not PATENTE_REGEX.match(v):
            raise ValueError("La placa debe tener el formato AAA123 (3 letras + 3 números)")
        return v

    @field_validator("vin", mode="before")
    @classmethod
    def validate_vin(cls, v: str) -> str:
        if isinstance(v, str):
            v = v.strip().upper()
        if len(v) != 17:
            raise ValueError("VIN debe tener exactamente 17 caracteres")
        return v

    @field_validator("motor", mode="before")
    @classmethod
    def validate_motor(cls, v: str) -> str:
        if isinstance(v, str):
            return v.strip().upper()
        return v

    @field_validator("año")
    @classmethod
    def validate_año(cls, v: int) -> int:
        return _validar_año_no_futuro(v)

    @field_validator("estado")
    @classmethod
    def validate_estado(cls, v: str) -> str:
        if v not in ESTADOS_VEHICULO_VALIDOS:
            raise ValueError(f"estado debe ser uno de: {', '.join(sorted(ESTADOS_VEHICULO_VALIDOS))}")
        return v


class VehiculoCreate(VehiculoBase):
    """
    Schema para crear vehículo.

    WHY (QA Yasmin #38): el Propietario ya no es una relación obligatoria a
    Cliente — es un nombre/razón social (tomado de la tarjeta de propiedad)
    con un enlace OPCIONAL a un Cliente ya registrado, cuando coincide.
    """

    propietario_nombre: str = Field(
        ..., min_length=2, max_length=255,
        description="Nombre o razón social del propietario (tarjeta de propiedad)"
    )
    propietario_cliente_id: uuid.UUID | None = Field(
        None, description="Cliente registrado que coincide con el propietario, si existe"
    )

    @field_validator("propietario_nombre", mode="before")
    @classmethod
    def uppercase_propietario_nombre(cls, v: str) -> str:
        if isinstance(v, str):
            return v.upper()
        return v


class VehiculoRegistroRapido(BaseModel):
    """
    WHY: Fase 2 — registro mínimo de un vehículo nuevo al agendar cita por
    WhatsApp. Solo la placa; el resto queda pendiente (datos_completos=False)
    hasta que el asesor lo complete en recepción. cliente_id ya viene
    resuelto (el lead de WhatsApp siempre tiene Cliente creado antes) — se
    usa para crear/enlazar el Propietario automáticamente.
    """

    cliente_id: uuid.UUID = Field(..., description="ID del cliente propietario (ya resuelto)")
    patente: str = Field(..., min_length=3, max_length=20, description="Placa del vehículo")

    @field_validator("patente", mode="before")
    @classmethod
    def validate_patente(cls, v: str) -> str:
        if isinstance(v, str):
            return v.strip().upper().replace("-", "").replace(" ", "")
        return v


class VehiculoUpdate(BaseModel):
    """
    Schema para actualizar vehículo (todos los campos opcionales, VEH005).
    WHY: vin/motor son editables libremente (decisión confirmada) — se
    revalida su unicidad en el servicio si cambian. patente SÍ tiene una
    restricción nueva (QA Yasmin #32): solo editable si el vehículo no
    tiene órdenes de trabajo asociadas — se valida en el servicio, no acá.
    """

    patente: str | None = None
    vin: str | None = None
    motor: str | None = None
    marca_id: uuid.UUID | None = None
    linea_id: uuid.UUID | None = None
    color_id: uuid.UUID | None = None
    año: int | None = None
    clase_vehiculo_id: uuid.UUID | None = None
    tipo_carroceria_id: uuid.UUID | None = None
    combustible_id: uuid.UUID | None = None
    cilindrada: str | None = None
    kilometraje: int | None = None
    fecha_ultimo_servicio: date | None = None
    proximo_servicio_km: int | None = None
    observaciones: str | None = None
    estado: str | None = None
    propietario_nombre: str | None = None
    propietario_cliente_id: uuid.UUID | None = None

    @field_validator("propietario_nombre", mode="before")
    @classmethod
    def uppercase_propietario_nombre(cls, v: str | None) -> str | None:
        if isinstance(v, str):
            return v.upper()
        return v

    @field_validator("patente", mode="before")
    @classmethod
    def validate_patente(cls, v: str | None) -> str | None:
        if v is None:
            return v
        return v.strip().upper().replace("-", "").replace(" ", "")

    @field_validator("patente")
    @classmethod
    def validate_patente_formato(cls, v: str | None) -> str | None:
        if v is None:
            return v
        if not PATENTE_REGEX.match(v):
            raise ValueError("La placa debe tener el formato AAA123 (3 letras + 3 números)")
        return v

    @field_validator("vin", mode="before")
    @classmethod
    def validate_vin(cls, v: str | None) -> str | None:
        if v is None:
            return v
        v = v.strip().upper()
        if len(v) != 17:
            raise ValueError("VIN debe tener exactamente 17 caracteres")
        return v

    @field_validator("año")
    @classmethod
    def validate_año(cls, v: int | None) -> int | None:
        return _validar_año_no_futuro(v)

    @field_validator("estado")
    @classmethod
    def validate_estado(cls, v: str | None) -> str | None:
        if v is not None and v not in ESTADOS_VEHICULO_VALIDOS:
            raise ValueError(f"estado debe ser uno de: {', '.join(sorted(ESTADOS_VEHICULO_VALIDOS))}")
        return v


class VehiculoResponse(BaseModel):
    """
    Schema de respuesta con datos del vehículo.

    WHY: NO hereda de VehiculoBase — varios campos son nullable en BD desde
    Fase 2 (registro rápido vía WhatsApp, ver Vehiculo.datos_completos en el
    modelo), pero VehiculoBase los exige (`Field(...)`) para forzar que el
    flujo normal de creación desde la UI siga pidiéndolos todos. Heredar
    aquí habría hecho que VehiculoCreate también los aceptara vacíos.
    """

    id: uuid.UUID
    propietario_id: uuid.UUID
    patente: str
    vin: str | None
    motor: str | None
    marca_id: uuid.UUID | None
    linea_id: uuid.UUID | None
    color_id: uuid.UUID | None
    año: int | None
    clase_vehiculo_id: uuid.UUID | None
    tipo_carroceria_id: uuid.UUID | None
    combustible_id: uuid.UUID | None
    cilindrada: str | None
    kilometraje: int | None
    fecha_ultimo_servicio: date | None
    proximo_servicio_km: int | None
    observaciones: str | None
    estado: str
    datos_completos: bool
    created_at: datetime
    updated_at: datetime

    descripcion_completa: str = Field(..., description="Descripción completa del vehículo")
    necesita_servicio: bool = Field(..., description="Si necesita servicio basado en km")

    model_config = ConfigDict(from_attributes=True)


class VehiculoListItem(BaseModel):
    """Schema para listado de vehículos (campos resumidos)."""

    id: uuid.UUID
    propietario_id: uuid.UUID
    patente: str
    color_nombre: str | None
    kilometraje: int | None
    estado: str
    descripcion_completa: str
    necesita_servicio: bool
    datos_completos: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class VehiculoWithCliente(VehiculoResponse):
    """
    Schema de vehículo con información del propietario (QA Yasmin #38 —
    ya no es necesariamente un Cliente registrado).
    """

    propietario_nombre: str
    propietario_identificacion: str | None
    propietario_telefono: str | None
    propietario_cliente_id: uuid.UUID | None

    model_config = ConfigDict(from_attributes=True)


class VehiculoBusqueda(BaseModel):
    """Schema para búsqueda de vehículos."""

    q: str = Field(..., min_length=2, description="Término de búsqueda")
    campo: str = Field(
        default="patente",
        description="Campo a buscar: patente, vin, motor, cliente"
    )
    cliente_id: uuid.UUID | None = Field(None, description="Filtrar por cliente propietario específico")

    @field_validator("campo")
    @classmethod
    def validate_campo(cls, v: str) -> str:
        campos_permitidos = {"patente", "vin", "motor", "cliente", "all"}
        if v not in campos_permitidos:
            raise ValueError(f"Campo debe ser uno de: {', '.join(campos_permitidos)}")
        return v


class VehiculoMantenimiento(BaseModel):
    """Schema para actualizar información de mantenimiento."""

    kilometraje: int = Field(..., ge=0, description="Kilometraje actual")
    fecha_ultimo_servicio: date = Field(..., description="Fecha del último servicio")
    proximo_servicio_km: int | None = Field(None, ge=0, description="Kilometraje para próximo servicio")
    observaciones_servicio: str | None = Field(None, description="Observaciones del servicio")
