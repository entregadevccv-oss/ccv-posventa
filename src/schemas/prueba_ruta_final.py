"""
src/schemas/prueba_ruta_final.py

WHY: Schemas de la Prueba de Ruta Final (Fase 11 CTI v2, RN-PRF-001 a
     013). Reutiliza el modelo PruebaRuta (con tipo='final') pero es un
     schema separado de PruebaRutaIniciar/Finalizar (Fase 5, tipo=
     'inicial') porque agrega el resultado binario (aprobada/no_aprobada)
     que no existe en la prueba de ruta de diagnóstico.

Responsabilidad única: validación de entrada/salida. NO hace: lógica de
negocio (ver services/prueba_ruta_final.py).
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class PruebaRutaFinalIniciar(BaseModel):
    """RN-PRF-001/003: solo procede sobre una orden 'en_reparacion'."""

    km_inicial: int = Field(..., ge=0)
    combustible_inicial: int = Field(..., ge=0, le=100, description="% de combustible (0-100)")
    realizado_por: str | None = Field(None, max_length=100)


class PruebaRutaFinalFinalizar(BaseModel):
    """RN-PRF-008/009: resultado binario obligatorio — no_aprobada exige observaciones."""

    km_final: int = Field(..., ge=0)
    combustible_final: int = Field(..., ge=0, le=100, description="% de combustible (0-100)")
    terreno: str | None = Field(None, max_length=100, description="urbano, carretera, mixto, etc.")
    en_presencia_cliente: bool = Field(..., description="Obligatorio indicarlo")
    nombre_acompanante: str | None = Field(None, max_length=150)
    resultado: Literal["aprobada", "no_aprobada"] = Field(..., description="RN-PRF-008: resultado binario")
    observaciones: str | None = None

    @model_validator(mode="after")
    def validar(self) -> PruebaRutaFinalFinalizar:
        if self.en_presencia_cliente and not (self.nombre_acompanante or "").strip():
            raise ValueError(
                "nombre_acompanante es obligatorio cuando en_presencia_cliente=True"
            )
        if self.resultado == "no_aprobada" and not (self.observaciones or "").strip():
            raise ValueError(
                "RN-PRF-008: observaciones obligatorias cuando el resultado es 'no_aprobada'"
            )
        return self


class PruebaRutaFinalResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    orden_id: uuid.UUID
    finalizada: bool
    resultado: str | None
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
