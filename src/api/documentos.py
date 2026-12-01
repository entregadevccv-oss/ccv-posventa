"""
src/api/documentos.py

WHY: Endpoints de expedición de formatos CCV (docs/FORMATOS_CCV_Yas_16072026)
     — piloto de 2 formatos (Síntomas y Solicitud de Reparación, Cotización).
     Montado bajo /ordenes en api/router.py, mismo patrón que
     cotizacion.py/diagnostico.py (sub-recurso de una orden).

Responsabilidad única: endpoints HTTP de firmas y generación de PDF.
NO hace: lógica de negocio (usa services/documentos.py).
"""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Form, HTTPException, Query, UploadFile, status
from fastapi.responses import Response
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.database import get_db
from src.core.security import get_current_user
from src.models.documentos import TIPOS_DOCUMENTO
from src.schemas.common import ResponseEnvelope
from src.schemas.documentos import DocumentoFirmaResponse, EnviarEmailRequest, EnviarWhatsAppRequest
from src.services.documentos import DocumentoService

router = APIRouter()


def _validar_tipo_documento(tipo_documento: str) -> None:
    if tipo_documento not in TIPOS_DOCUMENTO:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"tipo_documento debe ser uno de: {', '.join(TIPOS_DOCUMENTO)}",
        )


def _to_response(firma) -> DocumentoFirmaResponse:
    return DocumentoFirmaResponse(
        id=firma.id,
        orden_id=firma.orden_id,
        tipo_documento=firma.tipo_documento,
        rol_firmante=firma.rol_firmante,
        nombre_firmante=firma.nombre_firmante,
        numero_identificacion=firma.numero_identificacion,
        url=f"/uploads/{firma.ruta_archivo}",
        created_at=firma.created_at,
    )


@router.post(
    "/{orden_id}/documentos/{tipo_documento}/firmas",
    response_model=ResponseEnvelope[DocumentoFirmaResponse],
    status_code=status.HTTP_201_CREATED,
    summary="Capturar (o reemplazar) la firma digital de un rol para un formato",
)
async def agregar_firma(
    orden_id: uuid.UUID,
    tipo_documento: str,
    archivo: UploadFile,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    rol_firmante: Annotated[str, Form()],
    nombre_firmante: Annotated[str | None, Form()] = None,
    numero_identificacion: Annotated[str | None, Form()] = None,
    referencia_id: Annotated[
        uuid.UUID | None,
        Form(description="paquete_aplicado_id cuando tipo_documento='paquete_reparacion'"),
    ] = None,
) -> ResponseEnvelope[DocumentoFirmaResponse]:
    _validar_tipo_documento(tipo_documento)
    try:
        firma = await DocumentoService.agregar_firma(
            db, orden_id, tipo_documento, rol_firmante, archivo,
            nombre_firmante=nombre_firmante, numero_identificacion=numero_identificacion,
            referencia_id=referencia_id,
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    return ResponseEnvelope(data=_to_response(firma))


@router.get(
    "/{orden_id}/documentos/{tipo_documento}/firmas",
    response_model=ResponseEnvelope[list[DocumentoFirmaResponse]],
    summary="Listar firmas capturadas para un formato de una orden",
)
async def listar_firmas(
    orden_id: uuid.UUID,
    tipo_documento: str,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    referencia_id: Annotated[
        uuid.UUID | None,
        Query(description="paquete_aplicado_id cuando tipo_documento='paquete_reparacion'"),
    ] = None,
) -> ResponseEnvelope[list[DocumentoFirmaResponse]]:
    _validar_tipo_documento(tipo_documento)
    firmas = await DocumentoService.listar_firmas(db, orden_id, tipo_documento, referencia_id=referencia_id)
    return ResponseEnvelope(data=[_to_response(f) for f in firmas])


@router.get(
    "/{orden_id}/documentos/{tipo_documento}/pdf",
    summary="Generar y descargar el PDF de un formato para una orden",
)
async def generar_pdf(
    orden_id: uuid.UUID,
    tipo_documento: str,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    paquete_aplicado_id: Annotated[
        uuid.UUID | None,
        Query(description="Obligatorio cuando tipo_documento='paquete_reparacion'"),
    ] = None,
) -> Response:
    _validar_tipo_documento(tipo_documento)
    try:
        pdf_bytes = await DocumentoService.generar_pdf(db, orden_id, tipo_documento, paquete_aplicado_id)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'inline; filename="{tipo_documento}_{orden_id}.pdf"'},
    )


@router.post(
    "/{orden_id}/documentos/{tipo_documento}/enviar-email",
    response_model=ResponseEnvelope[dict],
    summary="Enviar el PDF de un formato por correo electrónico",
)
async def enviar_email(
    orden_id: uuid.UUID,
    tipo_documento: str,
    data: EnviarEmailRequest,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[dict]:
    _validar_tipo_documento(tipo_documento)
    try:
        await DocumentoService.enviar_por_email(
            db, orden_id, tipo_documento, data.email, data.paquete_aplicado_id
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    return ResponseEnvelope(data={"message": f"Documento enviado a {data.email}"})


@router.post(
    "/{orden_id}/documentos/{tipo_documento}/enviar-whatsapp",
    response_model=ResponseEnvelope[dict],
    summary="Enviar el PDF de un formato por WhatsApp",
)
async def enviar_whatsapp(
    orden_id: uuid.UUID,
    tipo_documento: str,
    data: EnviarWhatsAppRequest,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[dict]:
    _validar_tipo_documento(tipo_documento)
    try:
        await DocumentoService.enviar_por_whatsapp(
            db, orden_id, tipo_documento, data.telefono, data.paquete_aplicado_id
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    return ResponseEnvelope(data={"message": f"Documento enviado a {data.telefono}"})
