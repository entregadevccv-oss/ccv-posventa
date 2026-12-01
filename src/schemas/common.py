"""
src/schemas/common.py

WHY: Schemas genéricos reutilizables — envelope de respuesta, paginación, errores.
      Cada API concreta hereda o compone estos schemas.
      Un solo estilo de respuesta evita inconsistencias entre endpoints.

Responsabilidad única: definir la forma estándar de request/response.
NO hace: lógica de negocio, validación de dominio específico.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Generic, TypeVar

from pydantic import BaseModel, Field, field_validator

T = TypeVar("T")


# ── Envelope estándar de respuesta ─────────────────────────────────────────

class Meta(BaseModel):
    """
    NOTE: Metadatos de respuesta — version y timestamp siempre presentes.
    """
    version: str = Field(default="1.0")
    timestamp: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )


class ApiResponse(BaseModel, Generic[T]):
    """
    WHY: Envelope consistente para todas las respuestas API.
         { data, meta, errors } — los clientes siempre saben qué esperar.
    """
    data: T | None = None
    meta: Meta = Field(default_factory=Meta)
    errors: list[ErrorDetail] = Field(default_factory=list)


# Alias para facilitar lectura
ResponseEnvelope = ApiResponse


class ErrorDetail(BaseModel):
    code: str
    message: str
    field: str | None = None


# ── Paginación ─────────────────────────────────────────────────────────────

class PaginationParams(BaseModel):
    """
    NOTE: Query params estándar para endpoints paginados.
    """
    page: int = Field(default=1, ge=1)
    per_page: int = Field(default=50, ge=1, le=200)

    @field_validator("page", mode="before")
    @classmethod
    def default_page(cls, v: Any) -> int:
        return int(v) if v else 1


class PaginationMeta(BaseModel):
    page: int
    per_page: int
    total: int
    total_pages: int
    next_cursor: str | None = None


class PaginatedResponse(BaseModel, Generic[T]):
    """
    WHY: Estructura estándar de respuesta paginada.
    """
    data: list[T]
    meta: PaginationMeta
    errors: list[ErrorDetail] = Field(default_factory=list)
