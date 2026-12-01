"""
src/schemas/diagnostico.py

WHY: Schemas Pydantic para el Módulo 2 — Diagnóstico Físico y Costeo de Taller.
     Validan entrada y formatean salida de asignación de técnico, tempario
     y mano de obra cotizada.

Responsabilidad única: validación y serialización de datos de diagnóstico.
NO hace: lógica de negocio, operaciones de base de datos.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, model_validator

# ── Inspección (Jefe Taller) / Asignación de Técnico ────────────────────────
# WHY (auditoría CTI v2): antes fusionadas en una sola llamada. RN-AST
# (6.3 del insumo) las separa: la inspección decide si se requiere prueba de
# ruta y la orden permanece 'abierta'; la asignación de técnico es un paso
# posterior que además bloquea si la prueba de ruta requerida aún no se
# finalizó (RN-INS-007/008, ver DiagnosticoService.asignar_tecnico).

class InspeccionRequest(BaseModel):
    """
    Schema para la inspección (RN-INS-001 a 011). RN-INS-005:
    requiere_prueba_ruta es obligatorio (sin default) — no se acepta
    omitirlo silenciosamente.
    """

    jefe_taller_id: uuid.UUID | None = Field(
        None, description="Jefe de taller que realiza la inspección"
    )
    requiere_prueba_ruta: bool = Field(
        ..., description="RN-INS-005: obligatorio indicar si requiere prueba de ruta"
    )
    observaciones_inspeccion: str | None = Field(
        None, description="RN-INS-006: observaciones libres de la inspección"
    )


class AsignacionTecnicoRequest(BaseModel):
    """Schema para asignar el técnico responsable (RN-AST-001 a 011)."""

    tecnico_id: uuid.UUID = Field(..., description="Técnico responsable (RN-AST-002)")


class OrdenAsignacionResponse(BaseModel):
    """Schema de respuesta tras inspeccionar/asignar técnico a una orden."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    tecnico_id: uuid.UUID | None
    jefe_taller_id: uuid.UUID | None
    requiere_prueba_ruta: bool
    fecha_inspeccion: datetime | None
    estado: str


# ── Catálogo de Tempario ───────────────────────────────────────────────────

class CatalogoTemparioResponse(BaseModel):
    """Schema de respuesta para una operación del catálogo de tempario."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    codigo_operacion: str
    nombre_operacion: str
    categoria: str | None
    valor_estandar: Decimal
    tiempo_estandar_horas: Decimal | None
    activo: bool


# ── Mano de Obra Cotizada ───────────────────────────────────────────────────

class ManoObraCotizadaCreate(BaseModel):
    """Schema para que el jefe de taller costee mano de obra de una orden."""

    operacion_id: uuid.UUID | None = Field(
        None, description="Operación del tempario usada como referencia (opcional)"
    )
    descripcion: str | None = Field(
        None, description="Descripción libre cuando no viene del tempario"
    )
    valor_final_aplicado: Decimal = Field(
        ..., gt=0, description="Valor final que el jefe de taller decide aplicar"
    )
    tiempo_horas: Decimal | None = Field(None, gt=0, description="Tiempo en horas")
    cotizado_por: str | None = Field(
        None, max_length=100, description="Nombre del jefe de taller que costeó"
    )

    @model_validator(mode="after")
    def validar_referencia(self) -> ManoObraCotizadaCreate:
        """WHY: Toda mano de obra debe poder identificarse, ya sea por operación
        del tempario o por una descripción libre — no puede quedar en blanco."""
        if not self.operacion_id and not self.descripcion:
            raise ValueError(
                "Debe indicar operacion_id (del tempario) o una descripcion libre"
            )
        return self


class ManoObraCotizadaResponse(BaseModel):
    """Schema de respuesta para mano de obra cotizada."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    orden_id: uuid.UUID
    operacion_id: uuid.UUID | None
    descripcion: str | None
    valor_sugerido: Decimal | None
    valor_final_aplicado: Decimal
    tiempo_horas: Decimal | None
    cotizado_por: str | None
    ejecutor_id: uuid.UUID | None
    created_at: datetime


# ── Prueba de Ruta Inicial (Documento 5, RN-PRI-001 a 010) ──────────────────
# WHY (auditoría CTI v2): antes un solo POST con todos los campos. v2 pide
# iniciar/finalizar en 2 pasos, con inmutabilidad tras finalizar
# (RN-PRI-009) — fecha_hora_inicial/fecha_hora_final las pone el servidor
# (datetime.now), no se aceptan del cliente (mismo criterio que
# InventarioRecepcion.fecha_finalizacion).

class PruebaRutaIniciar(BaseModel):
    """RN-PRI-001/005: solo procede sobre una orden en estado 'Abierta'."""

    km_inicial: int = Field(..., ge=0)
    combustible_inicial: int = Field(..., ge=0, le=100, description="% de combustible (0-100)")
    realizado_por: str | None = Field(None, max_length=100)


class PruebaRutaFinalizar(BaseModel):
    """RN-PRI-002/006/009: al finalizar, la prueba queda inmutable."""

    km_final: int = Field(..., ge=0)
    combustible_final: int = Field(..., ge=0, le=100, description="% de combustible (0-100)")
    terreno: str | None = Field(None, max_length=100, description="urbano, carretera, mixto, etc.")
    en_presencia_cliente: bool = Field(..., description="RN-PRI-006: obligatorio indicarlo")
    nombre_acompanante: str | None = Field(None, max_length=150)
    observaciones: str | None = None

    @model_validator(mode="after")
    def validar_acompanante(self) -> "PruebaRutaFinalizar":
        # RN-PRI-006: si fue en presencia del cliente, el acompañante es obligatorio
        if self.en_presencia_cliente and not (self.nombre_acompanante or "").strip():
            raise ValueError(
                "nombre_acompanante es obligatorio cuando en_presencia_cliente=True (RN-PRI-006)"
            )
        return self


class PruebaRutaResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    orden_id: uuid.UUID
    tipo: str
    finalizada: bool
    fecha_hora_inicial: datetime | None
    fecha_hora_final: datetime | None
    km_inicial: int | None
    km_final: int | None
    combustible_inicial: int | None
    combustible_final: int | None
    realizado_por: str | None
    terreno: str | None
    en_presencia_cliente: bool | None
    nombre_acompanante: str | None
    observaciones: str | None
    created_at: datetime
