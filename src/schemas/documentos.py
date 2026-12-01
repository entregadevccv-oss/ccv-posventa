"""
src/schemas/documentos.py

WHY: Schemas Pydantic para la expedición de formatos CCV (firmas digitales
     capturadas en pantalla). Ver docs/FORMATOS_CCV_Yas_16072026.

Responsabilidad única: validación y serialización de firmas de documentos.
NO hace: lógica de negocio ni generación de PDF (ver services/documentos.py).
"""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from src.models.documentos import ROLES_FIRMANTE, TIPOS_DOCUMENTO

EXTENSION_FIRMA_PERMITIDA = ".png"

__all__ = [
    "TIPOS_DOCUMENTO", "ROLES_FIRMANTE", "EXTENSION_FIRMA_PERMITIDA", "DocumentoFirmaResponse",
    "EnviarEmailRequest", "EnviarWhatsAppRequest",
]


class DocumentoFirmaResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    orden_id: uuid.UUID
    tipo_documento: str
    rol_firmante: str
    nombre_firmante: str | None
    numero_identificacion: str | None
    url: str
    created_at: datetime


class EnviarEmailRequest(BaseModel):
    email: EmailStr
    # WHY: solo aplica cuando tipo_documento='paquete_reparacion' — ver
    # DocumentoFirma.referencia_id, mismo motivo (una orden puede tener
    # varias aplicaciones de paquete, cada una con su propio checklist/PDF).
    paquete_aplicado_id: uuid.UUID | None = None


class EnviarWhatsAppRequest(BaseModel):
    telefono: str = Field(..., min_length=7, max_length=30)
    paquete_aplicado_id: uuid.UUID | None = None
