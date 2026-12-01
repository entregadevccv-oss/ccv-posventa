"""
src/schemas/vehiculo_fotos.py

WHY: Schemas Pydantic para el registro fotográfico de vehículos — grilla de
     slots fijos (CATEGORIAS_FOTO_VEHICULO, ver src/models/vehiculos.py).

Responsabilidad única: validación y serialización de datos de fotos.
NO hace: lógica de negocio, manejo de archivos (ver services/vehiculo_fotos.py).
"""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict

EXTENSIONES_PERMITIDAS = (".jpg", ".jpeg", ".png", ".webp")
CATEGORIAS_FOTO_VEHICULO = ("frontal", "trasera", "izquierdo", "derecho", "interior", "motor")
MAX_FOTOS_POR_VEHICULO = len(CATEGORIAS_FOTO_VEHICULO)  # WHY: derivado, nunca se desincroniza


class VehiculoFotoResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    vehiculo_id: uuid.UUID
    categoria: str
    url: str
    created_at: datetime
