"""
src/schemas/citas.py

WHY: Schemas de Pydantic para operaciones CRUD de citas del taller.
     Validacion de entrada y formato de salida para APIs de citas.

Responsabilidad unica: validacion y serializacion de datos de citas.
NO hace: logica de negocio, operaciones de base de datos.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_serializer, field_validator


def _fecha_hora_naive(fecha: datetime) -> datetime:
    """
    WHY: GET /citas/disponibilidad siempre devuelve horas naive (sin
         offset — ver CitaService.get_disponibilidad), pero en Postgres
         Cita.fecha_hora es DateTime(timezone=True) y asyncpg la
         devuelve aware (UTC), así que sin esto CitaResponse/CitaListItem
         la serializan CON offset. El frontend interpreta ambos formatos
         con reglas distintas (aware = instante UTC real, naive = hora
         local del navegador) y el calendario no logra emparejar una
         cita con su slot ocupado — se ve como una fila vacía en vez de
         los datos de la cita (bug real en producción, ago 2026; en
         SQLite dev no se notaba porque SQLite no preserva timezone y
         ambos endpoints devolvían naive). Mismo criterio "naive = hora
         local, ignorar cualquier tzinfo" que ya usan _slot_ocupado y
         get_disponibilidad — se replica aquí en el borde de la API.
    """
    return fecha.replace(tzinfo=None) if fecha.tzinfo else fecha


class CitaCreate(BaseModel):
    """Schema para crear una cita."""

    cliente_id: uuid.UUID = Field(..., description="ID del cliente que solicita la cita")
    vehiculo_id: uuid.UUID = Field(..., description="ID del vehiculo para el servicio")
    servicio_id: uuid.UUID = Field(..., description="ID del servicio solicitado")
    fecha_hora: datetime = Field(..., description="Fecha y hora programada de la cita")
    duracion_estimada_horas: float = Field(
        ..., gt=0, le=24, description="Duracion estimada en horas"
    )
    tecnico_id: uuid.UUID | None = Field(None, description="ID del tecnico asignado (opcional)")
    motivo_consulta: str | None = Field(None, description="Motivo o sintomas reportados")
    notas_especiales: str | None = Field(None, description="Notas especiales para la cita")

    @field_validator("duracion_estimada_horas", mode="before")
    @classmethod
    def validate_duracion(cls, v: Any) -> float:
        """WHY: Asegurar que la duracion sea un valor positivo razonable."""
        val = float(v)
        if val <= 0:
            raise ValueError("La duracion debe ser mayor a 0 horas")
        if val > 24:
            raise ValueError("La duracion no puede exceder 24 horas")
        return val


class CitaUpdate(BaseModel):
    """Schema para actualizar cita (todos los campos opcionales)."""

    vehiculo_id: uuid.UUID | None = None
    servicio_id: uuid.UUID | None = None
    tecnico_id: uuid.UUID | None = None
    fecha_hora: datetime | None = None
    duracion_estimada_horas: float | None = None
    motivo_consulta: str | None = None
    notas_especiales: str | None = None


class CitaResponse(BaseModel):
    """Schema de respuesta con datos completos de la cita."""

    id: uuid.UUID
    cliente_id: uuid.UUID
    vehiculo_id: uuid.UUID
    servicio_id: uuid.UUID
    tecnico_id: uuid.UUID | None
    fecha_hora: datetime
    duracion_estimada_horas: float
    estado: str
    motivo_consulta: str | None
    notas_especiales: str | None
    confirmada_cliente: bool
    fecha_confirmacion: datetime | None
    recordatorio_enviado: bool
    fecha_recordatorio: datetime | None
    motivo_cancelacion: str | None
    cancelada_por: str | None
    created_at: datetime
    updated_at: datetime

    # Campos calculados derivados de propiedades del modelo
    fecha_fin_estimada: datetime
    puede_cancelar: bool
    esta_vencida: bool

    # WHY: denormalizado para el calendario — sin esto la UI solo tendria
    # UUIDs para mostrar (mismo patron que VehiculoWithCliente).
    cliente_nombre: str
    vehiculo_descripcion: str
    servicio_nombre: str
    tecnico_nombre: str | None = None

    model_config = ConfigDict(from_attributes=True)

    @field_serializer("fecha_hora")
    def _serializar_fecha_hora(self, v: datetime) -> datetime:
        return _fecha_hora_naive(v)


class CitaListItem(BaseModel):
    """Schema para listado de citas (campos resumidos)."""

    id: uuid.UUID
    cliente_id: uuid.UUID
    vehiculo_id: uuid.UUID
    servicio_id: uuid.UUID
    tecnico_id: uuid.UUID | None
    fecha_hora: datetime
    duracion_estimada_horas: float
    estado: str
    puede_cancelar: bool

    # WHY: denormalizado para el calendario — ver nota en CitaResponse.
    cliente_nombre: str
    vehiculo_descripcion: str
    servicio_nombre: str
    tecnico_nombre: str | None = None

    model_config = ConfigDict(from_attributes=True)

    @field_serializer("fecha_hora")
    def _serializar_fecha_hora(self, v: datetime) -> datetime:
        return _fecha_hora_naive(v)


class CitaCancelRequest(BaseModel):
    """Schema para solicitud de cancelacion de cita."""

    motivo_cancelacion: str = Field(
        ..., min_length=5, description="Motivo de la cancelacion"
    )
    cancelada_por: str = Field(
        default="cliente",
        description="Quien cancela: cliente, taller, sistema",
    )

    @field_validator("cancelada_por")
    @classmethod
    def validate_cancelada_por(cls, v: str) -> str:
        """WHY: Solo valores permitidos para quien cancela."""
        permitidos = {"cliente", "taller", "sistema"}
        if v not in permitidos:
            raise ValueError(f"cancelada_por debe ser uno de: {', '.join(permitidos)}")
        return v


class CitaReprogramarRequest(BaseModel):
    """Schema para solicitud de reprogramacion de cita."""

    nueva_fecha_hora: datetime = Field(..., description="Nueva fecha y hora de la cita")
    nuevo_tecnico_id: uuid.UUID | None = Field(
        None, description="Nuevo tecnico asignado (opcional, mantiene el actual si no se envia)"
    )
    motivo: str | None = Field(None, description="Motivo de la reprogramacion")
