"""
src/api/configuracion_documentos.py

WHY: Endpoints REST de la configuración de empresa/logo/pie de página
     usada en los 7 formatos CCV en PDF — módulo de Parametrización.

Responsabilidad única: endpoints HTTP. NO hace: lógica de negocio (usa
services/configuracion_documentos.py), generación del PDF en sí.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.database import get_db
from src.core.security import get_current_user
from src.models.configuracion_documentos import ConfiguracionDocumentos
from src.schemas.common import ResponseEnvelope
from src.schemas.configuracion_documentos import (
    ConfiguracionDocumentosResponse, ConfiguracionDocumentosUpdate,
)
from src.services.configuracion_documentos import ConfiguracionDocumentosService

router = APIRouter()


def _requiere_admin(current_user: dict) -> None:
    if not current_user.get("is_admin", False):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Solo administradores pueden realizar esta acción",
        )


def _to_response(config: ConfiguracionDocumentos) -> ConfiguracionDocumentosResponse:
    return ConfiguracionDocumentosResponse(
        id=config.id,
        nombre_empresa=config.nombre_empresa,
        nit=config.nit,
        direccion=config.direccion,
        telefono=config.telefono,
        pie_pagina=config.pie_pagina,
        logo_url=f"/uploads/{config.logo_ruta}" if config.logo_ruta else None,
        updated_at=config.updated_at,
    )


@router.get("", response_model=ResponseEnvelope[ConfiguracionDocumentosResponse])
async def obtener_configuracion(
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[ConfiguracionDocumentosResponse]:
    config = await ConfiguracionDocumentosService.get_or_create(db)
    return ResponseEnvelope(data=_to_response(config))


@router.put("", response_model=ResponseEnvelope[ConfiguracionDocumentosResponse])
async def actualizar_configuracion(
    data: ConfiguracionDocumentosUpdate,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[ConfiguracionDocumentosResponse]:
    _requiere_admin(current_user)
    config = await ConfiguracionDocumentosService.update(db, data)
    return ResponseEnvelope(data=_to_response(config))


@router.post("/logo", response_model=ResponseEnvelope[ConfiguracionDocumentosResponse])
async def subir_logo(
    archivo: UploadFile,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[ConfiguracionDocumentosResponse]:
    _requiere_admin(current_user)
    try:
        config = await ConfiguracionDocumentosService.actualizar_logo(db, archivo)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    return ResponseEnvelope(data=_to_response(config))


@router.delete("/logo", response_model=ResponseEnvelope[ConfiguracionDocumentosResponse])
async def quitar_logo(
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[ConfiguracionDocumentosResponse]:
    _requiere_admin(current_user)
    config = await ConfiguracionDocumentosService.eliminar_logo(db)
    return ResponseEnvelope(data=_to_response(config))
