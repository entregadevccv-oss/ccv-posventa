"""
src/api/kardex.py

WHY: Endpoint REST del reporte de Kardex (Fase 10.7 CTI v2, RN-KDX).

Responsabilidad única: endpoint HTTP del reporte. NO hace: agregación
(ver services/kardex.py).
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.database import get_db
from src.core.security import get_current_user
from src.schemas.common import ResponseEnvelope
from src.schemas.kardex import KardexReporte
from src.services.kardex import KardexService

router = APIRouter()


@router.get("/kardex", response_model=ResponseEnvelope[KardexReporte])
async def get_kardex(
    bodega_id: Annotated[uuid.UUID, Query(description="Bodega a consultar (obligatorio, RN-KDX)")],
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    producto_id: Annotated[uuid.UUID | None, Query()] = None,
    desde: Annotated[datetime | None, Query()] = None,
    hasta: Annotated[datetime | None, Query()] = None,
) -> ResponseEnvelope[KardexReporte]:
    try:
        reporte = await KardexService.generar_reporte(db, bodega_id, producto_id, desde, hasta)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    return ResponseEnvelope(data=reporte)
