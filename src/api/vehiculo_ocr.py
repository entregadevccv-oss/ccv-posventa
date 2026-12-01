"""
src/api/vehiculo_ocr.py

WHY: Endpoint de extracción de datos desde la foto de la tarjeta de
     propiedad (Claude Vision). Devuelve un borrador para precargar el
     formulario de registro — nunca crea ni modifica un vehículo.

Responsabilidad única: endpoint HTTP. NO hace: lógica de negocio (usa
services/vehiculo_ocr.py) ni valida contra el catálogo de marcas/líneas.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, UploadFile, status

from src.core.security import get_current_user
from src.schemas.common import ResponseEnvelope
from src.schemas.vehiculo_ocr import TarjetaPropiedadExtraida
from src.services.vehiculo_ocr import (
    MEDIA_TYPES_PERMITIDOS,
    detectar_media_type,
    extraer_datos_tarjeta_propiedad,
)

router = APIRouter()


@router.post(
    "/extraer-tarjeta-propiedad",
    response_model=ResponseEnvelope[TarjetaPropiedadExtraida],
    summary="Extraer datos de vehículo desde una foto de la tarjeta de propiedad (IA)",
)
async def extraer_tarjeta_propiedad(
    archivo: UploadFile,
    current_user: Annotated[dict, Depends(get_current_user)],
) -> ResponseEnvelope[TarjetaPropiedadExtraida]:
    contenido = await archivo.read()
    # WHY: el Content-Type del navegador es solo un respaldo — se prioriza
    # la firma real de los bytes (ver detectar_media_type) porque llega
    # vacío en fotos de cámara en algunos celulares (RN reportado: 400
    # espurio al cargar foto en Registrar Vehículo).
    media_type = detectar_media_type(contenido) or archivo.content_type or ""
    if media_type not in MEDIA_TYPES_PERMITIDOS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Formato no soportado ({media_type}). Use JPG, PNG o WEBP.",
        )

    try:
        extraido = await extraer_datos_tarjeta_propiedad(contenido, media_type)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    return ResponseEnvelope(data=extraido)
