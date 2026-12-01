"""
src/schemas/concesionarios.py

WHY: Schemas de Pydantic para el catálogo de concesionarios
     (multi-tenancy, Fase A del plan de multi-concesionario).

Responsabilidad única: validación y serialización de datos de
concesionarios. NO hace: lógica de negocio.
"""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator


class ConcesionarioBase(BaseModel):
    """Campos base del concesionario."""

    codigo_concesionario: str = Field(..., min_length=1, max_length=20, description="Código único del concesionario")
    nombre: str = Field(..., min_length=2, max_length=150, description="Nombre único del concesionario")
    direccion: str | None = Field(None, description="Dirección física del concesionario")

    @field_validator("codigo_concesionario", mode="before")
    @classmethod
    def validar_codigo(cls, v: str) -> str:
        """WHY: mismo criterio que Bodega/Proveedor — normalizar para evitar duplicados por mayúsculas/espacios."""
        if isinstance(v, str):
            return v.strip().upper()
        return v


class ConcesionarioCreate(ConcesionarioBase):
    """Schema para crear concesionario."""
    pass


class ConcesionarioUpdate(BaseModel):
    """Schema para actualizar concesionario (todos los campos opcionales)."""

    nombre: str | None = Field(None, min_length=2, max_length=150)
    direccion: str | None = None


class ConcesionarioResponse(ConcesionarioBase):
    """Schema de respuesta con datos completos del concesionario."""

    id: uuid.UUID
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ConcesionarioListItem(BaseModel):
    """Schema para listado de concesionarios (campos resumidos)."""

    id: uuid.UUID
    codigo_concesionario: str
    nombre: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
