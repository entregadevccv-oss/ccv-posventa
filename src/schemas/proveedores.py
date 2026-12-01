"""
src/schemas/proveedores.py

WHY: Schemas de Pydantic para operaciones CRUD de proveedores.
     Validación de entrada y formato de salida para APIs de proveedores.

Responsabilidad única: validación y serialización de datos de proveedores.
NO hace: lógica de negocio, operaciones de base de datos.
"""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from src.core.dian import validar_direccion_dian


def _validar_direccion_dian_opcional(v: str | None) -> str | None:
    """WHY: direccion es opcional en Proveedor/Bodega (a diferencia de
    Cliente, donde es obligatoria) — solo se valida el formato si viene un
    valor, reutilizando el mismo validador DIAN de src/core/dian.py."""
    if v is None or v == "":
        return v
    if not validar_direccion_dian(v):
        raise ValueError(
            "La dirección debe seguir la nomenclatura urbana nacional, ej: CL 26 # 68-35"
        )
    return v


class ProveedorBase(BaseModel):
    """Campos base del proveedor."""

    codigo_proveedor: str = Field(..., min_length=1, max_length=20, description="Código único del proveedor")
    identificacion_tributaria: str | None = Field(None, max_length=50, description="RUT, RUC o NIT según país")
    documento_identidad: str | None = Field(None, max_length=50, description="Cédula, DNI o documento de identidad")
    razon_social: str = Field(..., min_length=2, max_length=255, description="Razón social del proveedor")
    direccion: str | None = Field(None, description="Dirección completa del proveedor")
    ubicacion: str | None = Field(None, max_length=100, description="Distrito, comuna o ciudad")
    telefono: str | None = Field(None, max_length=20, description="Teléfono principal")
    fax: str | None = Field(None, max_length=20, description="Número de fax")
    contacto: str | None = Field(None, max_length=255, description="Persona de contacto")
    tipo_proveedor: str = Field(..., min_length=1, max_length=50, description="Tipo de proveedor (repuestos, servicios, ambos)")
    email: EmailStr | None = Field(None, description="Email del proveedor")
    sitio_web: str | None = Field(None, max_length=255, description="Sitio web del proveedor")
    condiciones_pago: str | None = Field(None, max_length=255, description="Condiciones de pago acordadas")
    calificacion: int | None = Field(None, ge=1, le=5, description="Calificación del proveedor (1-5)")
    notas: str | None = Field(None, description="Notas adicionales sobre el proveedor")

    @field_validator("codigo_proveedor", mode="before")
    @classmethod
    def validate_codigo_proveedor(cls, v: str) -> str:
        """Normalizar código de proveedor."""
        if isinstance(v, str):
            return v.strip().upper()
        return v

    @field_validator("tipo_proveedor", mode="before")
    @classmethod
    def validate_tipo_proveedor(cls, v: str) -> str:
        """Normalizar tipo de proveedor."""
        if isinstance(v, str):
            return v.strip().lower()
        return v

    @field_validator("direccion")
    @classmethod
    def validate_direccion(cls, v: str | None) -> str | None:
        return _validar_direccion_dian_opcional(v)


class ProveedorCreate(ProveedorBase):
    """Schema para crear proveedor."""
    pass


class ProveedorUpdate(BaseModel):
    """Schema para actualizar proveedor (todos los campos opcionales)."""

    identificacion_tributaria: str | None = None
    documento_identidad: str | None = None
    razon_social: str | None = None
    direccion: str | None = None
    ubicacion: str | None = None
    telefono: str | None = None
    fax: str | None = None
    contacto: str | None = None
    tipo_proveedor: str | None = None
    email: EmailStr | None = None
    sitio_web: str | None = None
    condiciones_pago: str | None = None
    calificacion: int | None = Field(None, ge=1, le=5)
    notas: str | None = None

    @field_validator("direccion")
    @classmethod
    def validate_direccion(cls, v: str | None) -> str | None:
        return _validar_direccion_dian_opcional(v)


class ProveedorResponse(ProveedorBase):
    """Schema de respuesta con datos completos del proveedor."""

    id: str
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ProveedorListItem(BaseModel):
    """Schema para listado de proveedores (campos resumidos)."""

    id: str
    codigo_proveedor: str
    razon_social: str
    tipo_proveedor: str
    telefono: str | None
    email: str | None
    calificacion: int | None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
