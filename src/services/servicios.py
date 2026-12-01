"""
src/services/servicios.py

WHY: Servicio para operaciones CRUD del catálogo de servicios del taller.
     Centraliza la lógica de negocio de servicios separada de endpoints.

Responsabilidad única: operaciones de servicios y validaciones de negocio.
NO hace: validación de schemas (usa Pydantic), definición de endpoints.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Sequence

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.servicios import Servicio
from src.schemas.common import PaginationParams
from src.schemas.servicios import ServicioCreate, ServicioUpdate


class ServicioService:
    """
    WHY: Servicio que encapsula operaciones del catálogo de servicios.
         Separar de endpoints facilita testing y reutilización.
    """

    @staticmethod
    async def get_by_id(db: AsyncSession, servicio_id: uuid.UUID) -> Servicio | None:
        """Obtener servicio por ID."""
        query = select(Servicio).where(
            Servicio.id == servicio_id,
            Servicio.deleted_at.is_(None)
        )
        result = await db.execute(query)
        return result.scalar_one_or_none()

    @staticmethod
    async def get_by_codigo(db: AsyncSession, codigo_servicio: str) -> Servicio | None:
        """Obtener servicio por código."""
        query = select(Servicio).where(
            Servicio.codigo_servicio == codigo_servicio.upper(),
            Servicio.deleted_at.is_(None)
        )
        result = await db.execute(query)
        return result.scalar_one_or_none()

    @staticmethod
    async def list_servicios(
        db: AsyncSession,
        pagination: PaginationParams,
        categoria: str | None = None,
        activo: bool = True
    ) -> tuple[Sequence[Servicio], int]:
        """
        WHY: Listar servicios con paginación y filtros opcionales.
             Retorna (servicios, total) para construir metadata de paginación.
        """
        base_condition = Servicio.deleted_at.is_(None) & (Servicio.activo == activo)

        # WHY: Filtrar por categoría si se especifica
        if categoria:
            full_condition = base_condition & (
                func.lower(Servicio.categoria) == categoria.lower()
            )
        else:
            full_condition = base_condition

        # Query para contar total
        count_query = select(func.count(Servicio.id)).where(full_condition)
        count_result = await db.execute(count_query)
        total = count_result.scalar_one()

        # Query para obtener servicios paginados
        offset = (pagination.page - 1) * pagination.per_page
        query = (
            select(Servicio)
            .where(full_condition)
            .order_by(Servicio.categoria, Servicio.nombre)
            .offset(offset)
            .limit(pagination.per_page)
        )
        result = await db.execute(query)
        servicios = result.scalars().all()

        return servicios, total

    @staticmethod
    async def search_servicios(
        db: AsyncSession,
        termino_busqueda: str,
        pagination: PaginationParams | None = None
    ) -> tuple[Sequence[Servicio], int]:
        """
        WHY: Buscar servicios en múltiples campos.
             Búsqueda flexible para encontrar servicios del catálogo rápidamente.
        """
        # WHY: Preparar término de búsqueda (case insensitive, con wildcards)
        termino = f"%{termino_busqueda.lower()}%"

        # WHY: Buscar en nombre, código, categoría y descripción
        search_condition = or_(
            func.lower(Servicio.nombre).like(termino),
            func.lower(Servicio.codigo_servicio).like(termino),
            func.lower(Servicio.categoria).like(termino),
            func.lower(Servicio.descripcion).like(termino)
        )

        full_condition = Servicio.deleted_at.is_(None) & search_condition

        # Query para contar total
        count_query = select(func.count(Servicio.id)).where(full_condition)
        count_result = await db.execute(count_query)
        total = count_result.scalar_one()

        # Query para obtener servicios
        query = (
            select(Servicio)
            .where(full_condition)
            .order_by(Servicio.nombre)
        )

        # Aplicar paginación si se proporciona
        if pagination:
            offset = (pagination.page - 1) * pagination.per_page
            query = query.offset(offset).limit(pagination.per_page)

        result = await db.execute(query)
        servicios = result.scalars().all()

        return servicios, total

    @staticmethod
    async def list_mantenimiento_preventivo(
        db: AsyncSession,
        pagination: PaginationParams
    ) -> tuple[Sequence[Servicio], int]:
        """
        WHY: Listar servicios de mantenimiento preventivo.
             Caso de uso frecuente para recordatorios y planes de mantenimiento.
        """
        full_condition = (
            Servicio.deleted_at.is_(None)
            & (Servicio.es_mantenimiento_preventivo == True)  # noqa: E712
            & (Servicio.activo == True)  # noqa: E712
        )

        # Query para contar total
        count_query = select(func.count(Servicio.id)).where(full_condition)
        count_result = await db.execute(count_query)
        total = count_result.scalar_one()

        # Query para obtener servicios paginados
        offset = (pagination.page - 1) * pagination.per_page
        query = (
            select(Servicio)
            .where(full_condition)
            .order_by(Servicio.intervalo_km.asc().nullslast(), Servicio.nombre)
            .offset(offset)
            .limit(pagination.per_page)
        )
        result = await db.execute(query)
        servicios = result.scalars().all()

        return servicios, total

    @staticmethod
    async def _generar_codigo_servicio(db: AsyncSession) -> str:
        """
        WHY: Codigo consecutivo y automatico — el usuario nunca lo escribe
             (pedido explicito, ago 2026). Mismo patron "COUNT + 1" que
             OrdenTrabajoService._generar_numero_orden (src/services/ordenes_trabajo.py),
             sin filtro de año porque el catalogo de servicios es un maestro
             estable, no un documento que se reinicia anualmente. Cuenta
             TODOS los servicios alguna vez creados (incluye soft-deleted)
             para no reutilizar un codigo ya asignado — la columna es unique
             a nivel de BD sin importar el estado de borrado.
        """
        count_query = select(func.count(Servicio.id))
        count_result = await db.execute(count_query)
        total = count_result.scalar_one()
        return f"SRV-{total + 1:04d}"

    @staticmethod
    async def create_servicio(db: AsyncSession, servicio_data: ServicioCreate) -> Servicio:
        """
        WHY: Crear servicio con codigo generado automaticamente y consecutivo.
        """
        codigo_servicio = await ServicioService._generar_codigo_servicio(db)
        servicio = Servicio(codigo_servicio=codigo_servicio, **servicio_data.model_dump())
        db.add(servicio)
        await db.flush()
        await db.refresh(servicio)
        return servicio

    @staticmethod
    async def update_servicio(
        db: AsyncSession,
        servicio_id: uuid.UUID,
        servicio_data: ServicioUpdate
    ) -> Servicio | None:
        """Actualizar datos de servicio."""
        servicio = await ServicioService.get_by_id(db, servicio_id)
        if not servicio:
            return None

        # Actualizar campos
        for field, value in servicio_data.model_dump(exclude_unset=True).items():
            setattr(servicio, field, value)

        await db.flush()
        await db.refresh(servicio)
        return servicio

    @staticmethod
    async def delete_servicio(db: AsyncSession, servicio_id: uuid.UUID) -> bool:
        """
        WHY: Soft delete de servicio.
             No eliminar físicamente para mantener historial de órdenes de trabajo.
        """
        servicio = await ServicioService.get_by_id(db, servicio_id)
        if not servicio:
            return False

        servicio.deleted_at = datetime.now(timezone.utc)
        await db.flush()
        return True

    @staticmethod
    async def reactivate_servicio(db: AsyncSession, servicio_id: uuid.UUID) -> bool:
        """Reactivar servicio eliminado (soft delete)."""
        query = select(Servicio).where(Servicio.id == servicio_id)
        result = await db.execute(query)
        servicio = result.scalar_one_or_none()
        if not servicio or not servicio.deleted_at:
            return False
        servicio.deleted_at = None
        await db.flush()
        return True
