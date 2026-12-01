"""
src/api/recepcion.py

WHY: Endpoints del Módulo 1 — Recepción y Registro.
     Expone las operaciones de síntomas e inventario de recepción
     vinculadas a la Llave ID (OrdenTrabajo).

Responsabilidad única: endpoints HTTP de recepción.
NO hace: lógica de negocio (usa services/recepcion.py).
"""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.database import get_db
from src.core.security import get_current_user
from src.schemas.common import ResponseEnvelope
from src.schemas.recepcion import (
    InventarioFotoGeneralResponse,
    InventarioRecepcionCreate,
    InventarioRecepcionResponse,
    InventarioZonaFotoResponse,
    SintomaSolicitudCreate,
    SintomaSolicitudResponse,
    SintomaSolicitudUpdate,
)
from src.services.recepcion import RecepcionService

router = APIRouter()


# ── Síntomas / Solicitudes ─────────────────────────────────────────────────

@router.post(
    "/{orden_id}/sintomas",
    response_model=ResponseEnvelope[SintomaSolicitudResponse],
    status_code=status.HTTP_201_CREATED,
    summary="Agregar síntoma o solicitud a la Llave ID",
)
async def agregar_sintoma(
    orden_id: uuid.UUID,
    data: SintomaSolicitudCreate,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[SintomaSolicitudResponse]:
    """
    Registra un síntoma o solicitud (Documento 1.3 — Llave ID). Por defecto
    origen='recepcion'; durante la inspección (Fase 4 CTI) se debe enviar
    origen='inspeccion' para agregar hallazgos adicionales sin tocar los de
    recepción (RN-INS-002/003/004 — append-only).
    """
    orden = await RecepcionService.get_orden_activa(db, orden_id)
    if not orden:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Orden {orden_id} no encontrada"
        )

    sintoma = await RecepcionService.agregar_sintoma(db, orden_id, data)
    return ResponseEnvelope(data=SintomaSolicitudResponse.model_validate(sintoma))


@router.get(
    "/{orden_id}/sintomas",
    response_model=ResponseEnvelope[list[SintomaSolicitudResponse]],
    summary="Listar síntomas de una Llave ID",
)
async def listar_sintomas(
    orden_id: uuid.UUID,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[list[SintomaSolicitudResponse]]:
    """Lista todos los síntomas y solicitudes registrados para una orden."""
    orden = await RecepcionService.get_orden_activa(db, orden_id)
    if not orden:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Orden {orden_id} no encontrada"
        )

    sintomas = await RecepcionService.listar_sintomas(db, orden_id)
    return ResponseEnvelope(
        data=[SintomaSolicitudResponse.model_validate(s) for s in sintomas]
    )


@router.patch(
    "/sintomas/{sintoma_id}",
    response_model=ResponseEnvelope[SintomaSolicitudResponse],
    summary="Actualizar síntoma (uso del técnico)",
)
async def actualizar_sintoma(
    sintoma_id: uuid.UUID,
    data: SintomaSolicitudUpdate,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[SintomaSolicitudResponse]:
    """
    El técnico actualiza el estado (verificado / descartado) y agrega
    notas sobre un síntoma específico durante la inspección.
    """
    sintoma = await RecepcionService.actualizar_sintoma(db, sintoma_id, data)
    if not sintoma:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Síntoma {sintoma_id} no encontrado"
        )
    return ResponseEnvelope(data=SintomaSolicitudResponse.model_validate(sintoma))


# ── Inventario de Recepción ────────────────────────────────────────────────

@router.post(
    "/{orden_id}/inventario-recepcion",
    response_model=ResponseEnvelope[InventarioRecepcionResponse],
    status_code=status.HTTP_201_CREATED,
    summary="Registrar estado físico del vehículo al ingreso",
)
async def registrar_inventario(
    orden_id: uuid.UUID,
    data: InventarioRecepcionCreate,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[InventarioRecepcionResponse]:
    """
    Registra el estado físico del vehículo al momento de ingresar
    al taller (Documento 1.4 — Inventario de Vehículo Llave ID).
    Si ya existe un inventario para esta orden, lo actualiza.
    """
    orden = await RecepcionService.get_orden_activa(db, orden_id)
    if not orden:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Orden {orden_id} no encontrada"
        )

    try:
        inventario = await RecepcionService.registrar_inventario(db, orden_id, data)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    return ResponseEnvelope(data=InventarioRecepcionResponse.model_validate(inventario))


@router.post(
    "/{orden_id}/inventario-recepcion/finalizar",
    response_model=ResponseEnvelope[InventarioRecepcionResponse],
    summary="Finalizar inventario de recepción (exige firma de asesor y cliente)",
)
async def finalizar_inventario(
    orden_id: uuid.UUID,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[InventarioRecepcionResponse]:
    """
    RN-INV-001/005/006/008: finaliza el inventario de ingreso — exige que
    ya existan las firmas de asesor y cliente (capturadas vía
    /documentos/inventario/firmas). A partir de acá el inventario es
    inmutable y, si la orden lo marcó como requerido, deja de bloquear el
    avance a inspección (ver DiagnosticoService.asignar_tecnico).
    """
    orden = await RecepcionService.get_orden_activa(db, orden_id)
    if not orden:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Orden {orden_id} no encontrada"
        )

    try:
        inventario = await RecepcionService.finalizar_inventario(db, orden_id)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    return ResponseEnvelope(data=InventarioRecepcionResponse.model_validate(inventario))


@router.get(
    "/{orden_id}/inventario-recepcion",
    response_model=ResponseEnvelope[InventarioRecepcionResponse],
    summary="Consultar inventario de recepción de una Llave ID",
)
async def get_inventario(
    orden_id: uuid.UUID,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[InventarioRecepcionResponse]:
    """Obtiene el inventario físico registrado al recibir el vehículo."""
    orden = await RecepcionService.get_orden_activa(db, orden_id)
    if not orden:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Orden {orden_id} no encontrada"
        )

    inventario = await RecepcionService.get_inventario(db, orden_id)
    if not inventario:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No hay inventario de recepción registrado para esta orden"
        )
    return ResponseEnvelope(data=InventarioRecepcionResponse.model_validate(inventario))


# ── Fotos por zona / generales / video ──────────────────────────────────────

@router.post(
    "/{orden_id}/inventario-recepcion/zonas/{zona}/fotos",
    response_model=ResponseEnvelope[InventarioZonaFotoResponse],
    status_code=status.HTTP_201_CREATED,
    summary="Agregar foto a una zona del diagrama de daños (máx. 2 por zona)",
)
async def agregar_foto_zona(
    orden_id: uuid.UUID,
    zona: str,
    archivo: UploadFile,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[InventarioZonaFotoResponse]:
    orden = await RecepcionService.get_orden_activa(db, orden_id)
    if not orden:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Orden {orden_id} no encontrada")

    try:
        foto = await RecepcionService.agregar_foto_zona(db, orden_id, zona, archivo)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    return ResponseEnvelope(data=InventarioZonaFotoResponse.model_validate(foto))


@router.delete(
    "/{orden_id}/inventario-recepcion/fotos/{foto_id}",
    response_model=ResponseEnvelope[dict],
    summary="Eliminar una foto de zona",
)
async def eliminar_foto_zona(
    orden_id: uuid.UUID,
    foto_id: uuid.UUID,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[dict]:
    eliminado = await RecepcionService.eliminar_foto_zona(db, foto_id)
    if not eliminado:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Foto no encontrada")
    return ResponseEnvelope(data={"message": "Foto eliminada"})


@router.post(
    "/{orden_id}/inventario-recepcion/fotos-generales/{categoria}",
    response_model=ResponseEnvelope[InventarioFotoGeneralResponse],
    status_code=status.HTTP_201_CREATED,
    summary="Agregar/reemplazar foto general de una categoría",
)
async def agregar_foto_general(
    orden_id: uuid.UUID,
    categoria: str,
    archivo: UploadFile,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[InventarioFotoGeneralResponse]:
    orden = await RecepcionService.get_orden_activa(db, orden_id)
    if not orden:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Orden {orden_id} no encontrada")

    try:
        foto = await RecepcionService.agregar_foto_general(db, orden_id, categoria, archivo)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    return ResponseEnvelope(data=InventarioFotoGeneralResponse.model_validate(foto))


@router.delete(
    "/{orden_id}/inventario-recepcion/fotos-generales/{foto_id}",
    response_model=ResponseEnvelope[dict],
    summary="Eliminar una foto general",
)
async def eliminar_foto_general(
    orden_id: uuid.UUID,
    foto_id: uuid.UUID,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[dict]:
    eliminado = await RecepcionService.eliminar_foto_general(db, foto_id)
    if not eliminado:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Foto no encontrada")
    return ResponseEnvelope(data={"message": "Foto eliminada"})


@router.post(
    "/{orden_id}/inventario-recepcion/video",
    response_model=ResponseEnvelope[InventarioRecepcionResponse],
    summary="Subir (o reemplazar) el video de recepción (máx. 100MB)",
)
async def subir_video(
    orden_id: uuid.UUID,
    archivo: UploadFile,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[InventarioRecepcionResponse]:
    orden = await RecepcionService.get_orden_activa(db, orden_id)
    if not orden:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Orden {orden_id} no encontrada")

    try:
        await RecepcionService.subir_video(db, orden_id, archivo)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

    inventario = await RecepcionService.get_inventario(db, orden_id)
    return ResponseEnvelope(data=InventarioRecepcionResponse.model_validate(inventario))


@router.delete(
    "/{orden_id}/inventario-recepcion/video",
    response_model=ResponseEnvelope[dict],
    summary="Eliminar el video de recepción",
)
async def eliminar_video(
    orden_id: uuid.UUID,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[dict]:
    eliminado = await RecepcionService.eliminar_video(db, orden_id)
    if not eliminado:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No hay video registrado para esta orden")
    return ResponseEnvelope(data={"message": "Video eliminado"})
