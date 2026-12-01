"""
src/schemas/empleados.py

WHY: Schemas de Pydantic para operaciones CRUD de empleados del taller.
     Validación de entrada y formato de salida para APIs de empleados.

Responsabilidad única: validación y serialización de datos de empleados.
NO hace: lógica de negocio, autenticación, cálculos de nómina.
"""

from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

TIPOS_TECNICO_VALIDOS = {"interno", "externo"}


class EmpleadoBase(BaseModel):
    """Campos base del empleado."""

    usuario_id: uuid.UUID | None = Field(None, description="Usuario del sistema asociado (opcional)")
    codigo_empleado: str = Field(..., min_length=1, max_length=20, description="Código único del empleado")
    cedula: str = Field(..., min_length=5, max_length=50, description="Documento de identidad")
    nombre_completo: str = Field(..., min_length=2, max_length=255, description="Nombre completo del empleado")
    telefono: str | None = Field(None, max_length=20, description="Teléfono del empleado")
    email: EmailStr | None = Field(None, description="Email del empleado")
    direccion: str | None = Field(None, description="Dirección del empleado")
    cargo: str = Field(..., min_length=2, max_length=100, description="Cargo del empleado")
    especialidades: str | None = Field(None, description="Especialidades del empleado")
    tipo_tecnico: str = Field(
        default="interno",
        description="interno | externo — RN-AST-003/004: externo requiere especialidades (RN-AST-005/006)"
    )
    nivel_experiencia: str | None = Field(None, max_length=20, description="Nivel de experiencia (junior, senior, master)")
    fecha_ingreso: date = Field(..., description="Fecha de ingreso al taller")
    salario_base: Decimal | None = Field(None, ge=0, description="Salario base mensual")
    activo: bool = Field(default=True, description="Empleado activo en el taller")
    puede_recibir_ordenes: bool = Field(default=True, description="Puede recibir órdenes de trabajo asignadas")
    certificaciones: str | None = Field(None, description="Certificaciones técnicas del empleado")
    licencia_conducir: str | None = Field(None, max_length=50, description="Número de licencia de conducir")
    seniority_id: uuid.UUID | None = Field(None, description="Nivel de seniority parametrizado")

    @field_validator("codigo_empleado", mode="before")
    @classmethod
    def validate_codigo_empleado(cls, v: str) -> str:
        """Normalizar código de empleado."""
        if isinstance(v, str):
            return v.strip().upper()
        return v

    @field_validator("cedula", mode="before")
    @classmethod
    def validate_cedula(cls, v: str) -> str:
        """Normalizar cédula."""
        if isinstance(v, str):
            return v.strip().replace("-", "").replace(".", "")
        return v

    @field_validator("nivel_experiencia", mode="before")
    @classmethod
    def validate_nivel_experiencia(cls, v: str | None) -> str | None:
        """Validar nivel de experiencia."""
        if v is None:
            return v
        if isinstance(v, str):
            v = v.strip().lower()
            niveles_permitidos = {"junior", "senior", "master"}
            if v not in niveles_permitidos:
                raise ValueError(f"nivel_experiencia debe ser uno de: {', '.join(niveles_permitidos)}")
        return v

    @field_validator("tipo_tecnico", mode="before")
    @classmethod
    def validate_tipo_tecnico(cls, v: str) -> str:
        """RN-AST-003/004: solo interno | externo."""
        if isinstance(v, str):
            v = v.strip().lower()
        if v not in TIPOS_TECNICO_VALIDOS:
            raise ValueError(f"tipo_tecnico debe ser uno de: {', '.join(sorted(TIPOS_TECNICO_VALIDOS))}")
        return v


class EmpleadoCreate(EmpleadoBase):
    """Schema para crear empleado."""
    pass


class EmpleadoUpdate(BaseModel):
    """Schema para actualizar empleado (todos los campos opcionales)."""

    usuario_id: uuid.UUID | None = None
    nombre_completo: str | None = None
    telefono: str | None = None
    email: EmailStr | None = None
    direccion: str | None = None
    cargo: str | None = None
    especialidades: str | None = None
    nivel_experiencia: str | None = None
    tipo_tecnico: str | None = None
    fecha_ingreso: date | None = None
    salario_base: Decimal | None = Field(None, ge=0)
    activo: bool | None = None
    puede_recibir_ordenes: bool | None = None
    certificaciones: str | None = None
    licencia_conducir: str | None = None
    seniority_id: uuid.UUID | None = None

    @field_validator("tipo_tecnico", mode="before")
    @classmethod
    def validate_tipo_tecnico(cls, v: str | None) -> str | None:
        if v is None:
            return v
        if isinstance(v, str):
            v = v.strip().lower()
        if v not in TIPOS_TECNICO_VALIDOS:
            raise ValueError(f"tipo_tecnico debe ser uno de: {', '.join(sorted(TIPOS_TECNICO_VALIDOS))}")
        return v


class EmpleadoResponse(EmpleadoBase):
    """Schema de respuesta con datos completos del empleado."""

    id: str
    anos_experiencia: int
    seniority_nombre: str | None = None
    seniority_porcentaje_comision: Decimal | None = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class EmpleadoListItem(BaseModel):
    """Schema para listado de empleados (campos resumidos)."""

    id: str
    codigo_empleado: str
    nombre_completo: str
    cargo: str
    especialidades: str | None
    nivel_experiencia: str | None
    tipo_tecnico: str
    seniority_nombre: str | None = None
    activo: bool
    puede_recibir_ordenes: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


# ── Seniority ────────────────────────────────────────────────────────────

class SeniorityCreate(BaseModel):
    """Schema para crear un nivel de seniority."""

    nombre: str = Field(..., min_length=1, max_length=50, description="Nombre del nivel")
    porcentaje_comision: Decimal = Field(default=Decimal("0"), ge=0, le=100, description="% de comisión")


class SeniorityUpdate(BaseModel):
    """Schema para actualizar un nivel de seniority (campos opcionales)."""

    nombre: str | None = Field(None, min_length=1, max_length=50)
    porcentaje_comision: Decimal | None = Field(None, ge=0, le=100)
    activo: bool | None = None


class SeniorityResponse(BaseModel):
    """Schema de respuesta para un nivel de seniority."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    nombre: str
    porcentaje_comision: Decimal
    activo: bool
