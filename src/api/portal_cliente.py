"""
src/api/portal_cliente.py

WHY: Endpoints PÚBLICOS (sin autenticación) para que el cliente vea y
     confirme su cotización vía el link mágico que recibió por WhatsApp —
     un cliente no es un usuario del sistema, no puede ni debe requerir
     login para esto (Documento 04 — Aprobación Cliente).

Responsabilidad única: exponer la cotización y recibir la confirmación
por token. NO hace: lógica de negocio (ver services/cotizacion.py).
IMPORTANTE: ningún endpoint de este archivo debe depender de
get_current_user — es la frontera de seguridad de "portal público".
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.database import get_db
from src.schemas.cotizacion import (
    ConfirmarCotizacionRequest,
    ConfirmarCotizacionResponse,
    CotizacionPublica,
)
from src.services.cotizacion import CotizacionService

router = APIRouter()


@router.get("/cotizacion/{token}", response_model=CotizacionPublica)
async def ver_cotizacion(
    token: str,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> CotizacionPublica:
    """WHY: vista de solo lectura — el cliente revisa antes de decidir."""
    try:
        return await CotizacionService.obtener_cotizacion_publica(db, token)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@router.post("/cotizacion/{token}/confirmar", response_model=ConfirmarCotizacionResponse)
async def confirmar_cotizacion(
    token: str,
    request: ConfirmarCotizacionRequest,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ConfirmarCotizacionResponse:
    """WHY: recibe el checklist por línea (aprobado/rechazado) del cliente."""
    try:
        orden = await CotizacionService.confirmar_cotizacion(db, token, request.aprobaciones)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

    aprobadas = sum(1 for a in request.aprobaciones if a.aprobado)
    rechazadas = len(request.aprobaciones) - aprobadas

    return ConfirmarCotizacionResponse(
        numero_orden=orden.numero_orden,
        estado_orden=orden.estado,
        lineas_aprobadas=aprobadas,
        lineas_rechazadas=rechazadas,
    )
