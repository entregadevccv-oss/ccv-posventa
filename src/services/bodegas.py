"""
src/services/bodegas.py

WHY: Servicio CRUD del catálogo de bodegas (Fase 10 CTI v2, RN-BOD-001 a
     008). Separado de services/inventario_bodegas.py: este módulo es el
     catálogo (crear/listar/inactivar bodegas), el otro es el saldo de
     stock por bodega y sus movimientos.

Responsabilidad única: operaciones CRUD de bodegas. NO hace: saldo de
stock (ver services/inventario_bodegas.py).
"""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.bodegas import Bodega
from src.models.inventario import ProductoBodegaStock
from src.schemas.bodegas import BodegaCreate, BodegaUpdate
from src.schemas.common import PaginationParams


class BodegaService:
    """WHY: encapsula el catálogo de bodegas — mismo patrón que ProveedorService."""

    @staticmethod
    async def get_by_id(db: AsyncSession, bodega_id: uuid.UUID) -> Bodega | None:
        query = select(Bodega).where(Bodega.id == bodega_id, Bodega.deleted_at.is_(None))
        result = await db.execute(query)
        return result.scalar_one_or_none()

    @staticmethod
    async def get_by_codigo(db: AsyncSession, codigo_bodega: str) -> Bodega | None:
        query = select(Bodega).where(
            Bodega.codigo_bodega == codigo_bodega.upper(), Bodega.deleted_at.is_(None)
        )
        result = await db.execute(query)
        return result.scalar_one_or_none()

    @staticmethod
    async def list_bodegas(
        db: AsyncSession, pagination: PaginationParams,
    ) -> tuple[Sequence[Bodega], int]:
        base_condition = Bodega.deleted_at.is_(None)

        count_result = await db.execute(select(func.count(Bodega.id)).where(base_condition))
        total = count_result.scalar_one()

        offset = (pagination.page - 1) * pagination.per_page
        query = (
            select(Bodega)
            .where(base_condition)
            .order_by(Bodega.nombre)
            .offset(offset)
            .limit(pagination.per_page)
        )
        result = await db.execute(query)
        return result.scalars().all(), total

    @staticmethod
    async def create_bodega(db: AsyncSession, data: BodegaCreate) -> Bodega:
        if await BodegaService.get_by_codigo(db, data.codigo_bodega):
            raise ValueError(f"El código de bodega '{data.codigo_bodega}' ya existe")
        existing_nombre = await db.execute(
            select(Bodega).where(func.lower(Bodega.nombre) == data.nombre.lower(), Bodega.deleted_at.is_(None))
        )
        if existing_nombre.scalar_one_or_none():
            raise ValueError(f"Ya existe una bodega con el nombre '{data.nombre}' (RN-BOD)")

        bodega = Bodega(**data.model_dump())
        db.add(bodega)
        await db.flush()
        await db.refresh(bodega)
        return bodega

    @staticmethod
    async def update_bodega(db: AsyncSession, bodega_id: uuid.UUID, data: BodegaUpdate) -> Bodega | None:
        bodega = await BodegaService.get_by_id(db, bodega_id)
        if not bodega:
            return None
        for field, value in data.model_dump(exclude_unset=True).items():
            setattr(bodega, field, value)
        await db.flush()
        await db.refresh(bodega)
        return bodega

    @staticmethod
    async def delete_bodega(db: AsyncSession, bodega_id: uuid.UUID) -> bool:
        """RN-BOD-006: no se puede inactivar una bodega con existencias (stock_actual > 0)."""
        bodega = await BodegaService.get_by_id(db, bodega_id)
        if not bodega:
            return False

        existencias = await db.execute(
            select(func.count(ProductoBodegaStock.id)).where(
                ProductoBodegaStock.bodega_id == bodega_id,
                ProductoBodegaStock.stock_actual > 0,
            )
        )
        if existencias.scalar_one() > 0:
            raise ValueError(
                "No se puede inactivar una bodega con existencias — traslada o agota el "
                "stock antes de inactivarla (RN-BOD-006)"
            )

        bodega.deleted_at = datetime.now(timezone.utc)
        await db.flush()
        return True

    @staticmethod
    async def reactivate_bodega(db: AsyncSession, bodega_id: uuid.UUID) -> bool:
        query = select(Bodega).where(Bodega.id == bodega_id)
        result = await db.execute(query)
        bodega = result.scalar_one_or_none()
        if not bodega or not bodega.deleted_at:
            return False
        bodega.deleted_at = None
        await db.flush()
        return True
