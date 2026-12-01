"""
src/api/vehiculo_fotos.py

WHY: Endpoints REST del registro fotográfico de vehículos — grilla de slots
     fijos (CATEGORIAS_FOTO_VEHICULO, ver models/vehiculos.py). Montado bajo
     el prefijo /vehiculos en api/router.py, mismo patrón que
     recepcion.py/diagnostico.py montados bajo /ordenes.

Responsabilidad única: endpoints HTTP de subida/listado/borrado de fotos.
NO hace: lógica de negocio (usa services/vehiculo_fotos.py).
"""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.database import get_db
from src.core.security import get_current_user
from src.schemas.common import ResponseEnvelope
from src.schemas.vehiculo_fotos import VehiculoFotoResponse
from src.services.vehiculo_fotos import VehiculoFotoService
from src.services.vehiculos import VehiculoService

router = APIRouter()


def _to_response(foto) -> VehiculoFotoResponse:
    return VehiculoFotoResponse(
        id=foto.id,
        vehiculo_id=foto.vehiculo_id,
        categoria=foto.categoria,
        url=VehiculoFotoService.construir_url(foto.ruta_archivo),
        created_at=foto.created_at,
    )


@router.post(
    "/{vehiculo_id}/fotos/{categoria}",
    response_model=ResponseEnvelope[VehiculoFotoResponse],
    status_code=status.HTTP_201_CREATED,
    summary="Agregar/reemplazar foto de una categoría del registro fotográfico",
)
async def agregar_foto(
    vehiculo_id: uuid.UUID,
    categoria: str,
    archivo: UploadFile,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[VehiculoFotoResponse]:
    vehiculo = await VehiculoService.get_by_id(db, vehiculo_id)
    if not vehiculo:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Vehículo no encontrado")

    try:
        foto = await VehiculoFotoService.agregar_foto(db, vehiculo_id, categoria, archivo)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    return ResponseEnvelope(data=_to_response(foto))


@router.get(
    "/{vehiculo_id}/fotos",
    response_model=ResponseEnvelope[list[VehiculoFotoResponse]],
    summary="Listar fotos del vehículo",
)
async def listar_fotos(
    vehiculo_id: uuid.UUID,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[list[VehiculoFotoResponse]]:
    vehiculo = await VehiculoService.get_by_id(db, vehiculo_id)
    if not vehiculo:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Vehículo no encontrado")

    fotos = await VehiculoFotoService.listar_fotos(db, vehiculo_id)
    return ResponseEnvelope(data=[_to_response(f) for f in fotos])


@router.delete(
    "/fotos/{foto_id}",
    response_model=ResponseEnvelope[dict],
    summary="Eliminar una foto del registro fotográfico",
)
async def eliminar_foto(
    foto_id: uuid.UUID,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[dict]:
    eliminado = await VehiculoFotoService.eliminar_foto(db, foto_id)
    if not eliminado:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Foto no encontrada")
    return ResponseEnvelope(data={"message": "Foto eliminada"})
