"""
src/api/dependencies.py

WHY: Dependencias inyectables de FastAPI — DB session, usuario actual, paginación.
      Centralizar dependencias evita duplicar `Depends(get_db)` en cada endpoint.
      Si una dependencia cambia (ej. nuevo método de auth), se cambia en un solo lugar.

Responsabilidad única: proveer dependencias reutilizables para endpoints.
NO hace: lógica de negocio, definición de rutas.
"""

from __future__ import annotations

from collections.abc import AsyncGenerator
from typing import Annotated

from fastapi import Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.database import get_db
from src.core.security import get_current_user
from src.schemas.common import PaginationParams

DBSession = Annotated[AsyncSession, Depends(get_db)]
CurrentUser = Annotated[dict, Depends(get_current_user)]


async def get_pagination(
    page: int = Query(default=1, ge=1),
    per_page: int = Query(default=50, ge=1, le=200),
) -> PaginationParams:
    """
    NOTE: Dependencia para endpoints paginados.
          Uso: pagination: PaginationParams = Depends(get_pagination)
    """
    return PaginationParams(page=page, per_page=per_page)


Pagination = Annotated[PaginationParams, Depends(get_pagination)]
