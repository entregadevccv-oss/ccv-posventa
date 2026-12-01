"""
src/services/proveedores.py

WHY: Servicio para operaciones CRUD de proveedores del taller.
     Centraliza la lógica de negocio de proveedores separada de endpoints.

Responsabilidad única: operaciones de proveedores y validaciones de negocio.
NO hace: validación de schemas (usa Pydantic), definición de endpoints.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Sequence

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.proveedores import Proveedor
from src.schemas.common import PaginationParams
from src.schemas.proveedores import ProveedorCreate, ProveedorUpdate


class ProveedorService:
    """
    WHY: Servicio que encapsula operaciones de proveedores.
         Separar de endpoints facilita testing y reutilización.
    """

    @staticmethod
    async def get_by_id(db: AsyncSession, proveedor_id: uuid.UUID) -> Proveedor | None:
        """Obtener proveedor por ID."""
        query = select(Proveedor).where(
            Proveedor.id == proveedor_id,
            Proveedor.deleted_at.is_(None)
        )
        result = await db.execute(query)
        return result.scalar_one_or_none()

    @staticmethod
    async def get_by_codigo(db: AsyncSession, codigo_proveedor: str) -> Proveedor | None:
        """Obtener proveedor por código."""
        query = select(Proveedor).where(
            Proveedor.codigo_proveedor == codigo_proveedor.upper(),
            Proveedor.deleted_at.is_(None)
        )
        result = await db.execute(query)
        return result.scalar_one_or_none()

    @staticmethod
    async def list_proveedores(
        db: AsyncSession,
        pagination: PaginationParams,
        tipo_proveedor: str | None = None
    ) -> tuple[Sequence[Proveedor], int]:
        """
        WHY: Listar proveedores con paginación y filtro opcional por tipo.
             Retorna (proveedores, total) para construir metadata de paginación.
        """
        base_condition = Proveedor.deleted_at.is_(None)

        # WHY: Filtrar por tipo_proveedor si se especifica
        if tipo_proveedor:
            full_condition = base_condition & (
                func.lower(Proveedor.tipo_proveedor) == tipo_proveedor.lower()
            )
        else:
            full_condition = base_condition

        # Query para contar total
        count_query = select(func.count(Proveedor.id)).where(full_condition)
        count_result = await db.execute(count_query)
        total = count_result.scalar_one()

        # Query para obtener proveedores paginados
        offset = (pagination.page - 1) * pagination.per_page
        query = (
            select(Proveedor)
            .where(full_condition)
            .order_by(Proveedor.razon_social)
            .offset(offset)
            .limit(pagination.per_page)
        )
        result = await db.execute(query)
        proveedores = result.scalars().all()

        return proveedores, total

    @staticmethod
    async def search_proveedores(
        db: AsyncSession,
        termino_busqueda: str,
        campo_busqueda: str = "razon_social",
        pagination: PaginationParams | None = None
    ) -> tuple[Sequence[Proveedor], int]:
        """
        WHY: Buscar proveedores por diferentes campos.
             Búsqueda flexible para encontrar proveedores rápidamente.
        """
        # WHY: Preparar término de búsqueda (case insensitive, con wildcards)
        termino = f"%{termino_busqueda.lower()}%"

        # WHY: Construir condición de búsqueda según campo
        if campo_busqueda == "razon_social":
            search_condition = func.lower(Proveedor.razon_social).like(termino)
        elif campo_busqueda == "codigo_proveedor":
            search_condition = func.lower(Proveedor.codigo_proveedor).like(termino)
        elif campo_busqueda == "tipo_proveedor":
            search_condition = func.lower(Proveedor.tipo_proveedor).like(termino)
        elif campo_busqueda == "email":
            search_condition = func.lower(Proveedor.email).like(termino)
        else:
            # WHY: Búsqueda general en múltiples campos
            search_condition = or_(
                func.lower(Proveedor.razon_social).like(termino),
                func.lower(Proveedor.codigo_proveedor).like(termino),
                func.lower(Proveedor.tipo_proveedor).like(termino),
                func.lower(Proveedor.email).like(termino)
            )

        base_condition = Proveedor.deleted_at.is_(None)
        full_condition = base_condition & search_condition

        # Query para contar total
        count_query = select(func.count(Proveedor.id)).where(full_condition)
        count_result = await db.execute(count_query)
        total = count_result.scalar_one()

        # Query para obtener proveedores
        query = (
            select(Proveedor)
            .where(full_condition)
            .order_by(Proveedor.razon_social)
        )

        # Aplicar paginación si se proporciona
        if pagination:
            offset = (pagination.page - 1) * pagination.per_page
            query = query.offset(offset).limit(pagination.per_page)

        result = await db.execute(query)
        proveedores = result.scalars().all()

        return proveedores, total

    @staticmethod
    async def create_proveedor(db: AsyncSession, proveedor_data: ProveedorCreate) -> Proveedor:
        """
        WHY: Crear proveedor validando unicidad de código.
        """
        # Verificar que código no existe
        existing_codigo = await ProveedorService.get_by_codigo(db, proveedor_data.codigo_proveedor)
        if existing_codigo:
            raise ValueError(f"El código de proveedor '{proveedor_data.codigo_proveedor}' ya existe")

        # Crear proveedor
        proveedor = Proveedor(**proveedor_data.model_dump())
        db.add(proveedor)
        await db.flush()
        await db.refresh(proveedor)
        return proveedor

    @staticmethod
    async def update_proveedor(
        db: AsyncSession,
        proveedor_id: uuid.UUID,
        proveedor_data: ProveedorUpdate
    ) -> Proveedor | None:
        """Actualizar datos de proveedor."""
        proveedor = await ProveedorService.get_by_id(db, proveedor_id)
        if not proveedor:
            return None

        # Actualizar campos
        for field, value in proveedor_data.model_dump(exclude_unset=True).items():
            setattr(proveedor, field, value)

        await db.flush()
        await db.refresh(proveedor)
        return proveedor

    @staticmethod
    async def delete_proveedor(db: AsyncSession, proveedor_id: uuid.UUID) -> bool:
        """
        WHY: Soft delete de proveedor.
             No eliminar físicamente para mantener integridad referencial e historial.
        """
        proveedor = await ProveedorService.get_by_id(db, proveedor_id)
        if not proveedor:
            return False

        proveedor.deleted_at = datetime.now(timezone.utc)
        await db.flush()
        return True

    @staticmethod
    async def reactivate_proveedor(db: AsyncSession, proveedor_id: uuid.UUID) -> bool:
        """Reactivar proveedor eliminado (soft delete)."""
        query = select(Proveedor).where(Proveedor.id == proveedor_id)
        result = await db.execute(query)
        proveedor = result.scalar_one_or_none()
        if not proveedor or not proveedor.deleted_at:
            return False
        proveedor.deleted_at = None
        await db.flush()
        return True
