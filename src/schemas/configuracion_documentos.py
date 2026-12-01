"""
src/schemas/configuracion_documentos.py

WHY: Schemas Pydantic de la configuración de empresa/logo/pie de página
     usada en los 7 formatos CCV en PDF.

Responsabilidad única: validación y serialización de la configuración de
documentos. NO hace: lógica de negocio (ver services/configuracion_documentos.py).
"""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, Field


class ConfiguracionDocumentosUpdate(BaseModel):
    nombre_empresa: str | None = Field(None, min_length=1, max_length=200)
    nit: str | None = Field(None, max_length=50)
    direccion: str | None = Field(None, max_length=200)
    telefono: str | None = Field(None, max_length=30)
    pie_pagina: str | None = None


class ConfiguracionDocumentosResponse(BaseModel):
    id: uuid.UUID
    nombre_empresa: str
    nit: str | None
    direccion: str | None
    telefono: str | None
    pie_pagina: str | None
    logo_url: str | None = Field(None, description="URL relativa servida vía /uploads")
    updated_at: datetime
