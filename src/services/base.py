"""
src/services/base.py

WHY: Clase base de servicio con operaciones CRUD genéricas.
      Cada servicio de dominio hereda de esta clase y solo sobrescribe
      lo que necesita personalizar. Evita reescribir get_by_id, list, etc.
      en cada módulo.

Responsabilidad única: proveer CRUD genérico sobre cualquier modelo SQLAlchemy.
NO hace: lógica de negocio específica de dominio, validación de schemas.
"""

from __future__ import annotations

import logging
from typing import Any, Generic, TypeVar
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from pydantic import BaseModel

from src.models.base import SoftDeleteMixin

logger = logging.getLogger(__name__)

ModelType = TypeVar("ModelType")
CreateSchemaType = TypeVar("CreateSchemaType", bound=BaseModel)
UpdateSchemaType = TypeVar("UpdateSchemaType", bound=BaseModel)


class BaseService(Generic[ModelType, CreateSchemaType, UpdateSchemaType]):
    """
    WHY: CRUD genérico — reduce boilerplate en servicios de dominio.
         Heredar y sobrescribir solo lo específico del dominio.

    Uso:
        class VehiculoService(BaseService[Vehiculo, VehiculoCreate, VehiculoUpdate]):
            def __init__(self, db: AsyncSession):
                super().__init__(Vehiculo, db)
    """

    def __init__(self, model: type[ModelType], db: AsyncSession):
        self.model = model
        self.db = db

    async def get_by_id(self, id: UUID) -> ModelType | None:
        stmt = select(self.model).where(self.model.id == id)  # type: ignore[union-attr]
        if hasattr(self.model, "deleted_at"):
            stmt = stmt.where(self.model.deleted_at.is_(None))  # type: ignore[union-attr]
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()

    async def list(
        self,
        skip: int = 0,
        limit: int = 50,
        filters: dict[str, Any] | None = None,
    ) -> list[ModelType]:
        stmt = select(self.model)
        if hasattr(self.model, "deleted_at"):
            stmt = stmt.where(self.model.deleted_at.is_(None))  # type: ignore[union-attr]
        if filters:
            for field, value in filters.items():
                if hasattr(self.model, field) and value is not None:
                    stmt = stmt.where(getattr(self.model, field) == value)
        stmt = stmt.offset(skip).limit(limit)
        result = await self.db.execute(stmt)
        return list(result.scalars().all())

    async def count(self, filters: dict[str, Any] | None = None) -> int:
        stmt = select(func.count()).select_from(self.model)
        if hasattr(self.model, "deleted_at"):
            stmt = stmt.where(self.model.deleted_at.is_(None))  # type: ignore[union-attr]
        if filters:
            for field, value in filters.items():
                if hasattr(self.model, field) and value is not None:
                    stmt = stmt.where(getattr(self.model, field) == value)
        result = await self.db.execute(stmt)
        return result.scalar_one()

    async def create(self, obj_in: CreateSchemaType) -> ModelType:
        db_obj = self.model(**obj_in.model_dump())
        self.db.add(db_obj)
        await self.db.flush()
        await self.db.refresh(db_obj)
        return db_obj

    async def update(
        self, db_obj: ModelType, obj_in: UpdateSchemaType
    ) -> ModelType:
        update_data = obj_in.model_dump(exclude_unset=True)
        for field, value in update_data.items():
            setattr(db_obj, field, value)
        self.db.add(db_obj)
        await self.db.flush()
        await self.db.refresh(db_obj)
        return db_obj

    async def delete(self, id: UUID, soft: bool = True) -> None:
        db_obj = await self.get_by_id(id)
        if db_obj is None:
            return
        if soft and hasattr(db_obj, "deleted_at"):
            from datetime import datetime, timezone
            setattr(db_obj, "deleted_at", datetime.now(timezone.utc))
            self.db.add(db_obj)
        else:
            await self.db.delete(db_obj)
        await self.db.flush()
