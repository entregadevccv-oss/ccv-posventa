"""
src/services/concesionarios.py

WHY: Servicio CRUD del catálogo de concesionarios (multi-tenancy,
     Fase A del plan de multi-concesionario). Mismo patrón que
     services/bodegas.py.

Responsabilidad única: operaciones CRUD de concesionarios. NO hace:
filtrado/aislamiento de datos por concesionario (eso vive en cada
servicio scoped, que exige concesionario_id como parámetro obligatorio).
"""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.concesionarios import Concesionario
from src.schemas.common import PaginationParams
from src.schemas.concesionarios import ConcesionarioCreate, ConcesionarioUpdate


class ConcesionarioService:
    """WHY: encapsula el catálogo de concesionarios — mismo patrón que BodegaService."""

    @staticmethod
    async def get_by_id(db: AsyncSession, concesionario_id: uuid.UUID) -> Concesionario | None:
        query = select(Concesionario).where(
            Concesionario.id == concesionario_id, Concesionario.deleted_at.is_(None)
        )
        result = await db.execute(query)
        return result.scalar_one_or_none()

    @staticmethod
    async def get_by_codigo(db: AsyncSession, codigo_concesionario: str) -> Concesionario | None:
        query = select(Concesionario).where(
            Concesionario.codigo_concesionario == codigo_concesionario.upper(),
            Concesionario.deleted_at.is_(None),
        )
        result = await db.execute(query)
        return result.scalar_one_or_none()

    @staticmethod
    async def list_concesionarios(
        db: AsyncSession, pagination: PaginationParams,
    ) -> tuple[Sequence[Concesionario], int]:
        base_condition = Concesionario.deleted_at.is_(None)

        count_result = await db.execute(select(func.count(Concesionario.id)).where(base_condition))
        total = count_result.scalar_one()

        offset = (pagination.page - 1) * pagination.per_page
        query = (
            select(Concesionario)
            .where(base_condition)
            .order_by(Concesionario.nombre)
            .offset(offset)
            .limit(pagination.per_page)
        )
        result = await db.execute(query)
        return result.scalars().all(), total

    @staticmethod
    async def create_concesionario(db: AsyncSession, data: ConcesionarioCreate) -> Concesionario:
        if await ConcesionarioService.get_by_codigo(db, data.codigo_concesionario):
            raise ValueError(f"El código de concesionario '{data.codigo_concesionario}' ya existe")
        existing_nombre = await db.execute(
            select(Concesionario).where(
                func.lower(Concesionario.nombre) == data.nombre.lower(), Concesionario.deleted_at.is_(None)
            )
        )
        if existing_nombre.scalar_one_or_none():
            raise ValueError(f"Ya existe un concesionario con el nombre '{data.nombre}'")

        concesionario = Concesionario(**data.model_dump())
        db.add(concesionario)
        await db.flush()
        await db.refresh(concesionario)
        return concesionario

    @staticmethod
    async def update_concesionario(
        db: AsyncSession, concesionario_id: uuid.UUID, data: ConcesionarioUpdate,
    ) -> Concesionario | None:
        concesionario = await ConcesionarioService.get_by_id(db, concesionario_id)
        if not concesionario:
            return None
        for field, value in data.model_dump(exclude_unset=True).items():
            setattr(concesionario, field, value)
        await db.flush()
        await db.refresh(concesionario)
        return concesionario

    @staticmethod
    async def delete_concesionario(db: AsyncSession, concesionario_id: uuid.UUID) -> bool:
        concesionario = await ConcesionarioService.get_by_id(db, concesionario_id)
        if not concesionario:
            return False
        concesionario.deleted_at = datetime.now(timezone.utc)
        await db.flush()
        return True

    @staticmethod
    async def reactivate_concesionario(db: AsyncSession, concesionario_id: uuid.UUID) -> bool:
        query = select(Concesionario).where(Concesionario.id == concesionario_id)
        result = await db.execute(query)
        concesionario = result.scalar_one_or_none()
        if not concesionario or not concesionario.deleted_at:
            return False
        concesionario.deleted_at = None
        await db.flush()
        return True
