"""
src/services/empleados.py

WHY: Servicio para operaciones CRUD de empleados del taller.
     Centraliza la lógica de negocio de empleados separada de endpoints.

Responsabilidad única: operaciones de empleados y validaciones de negocio.
NO hace: autenticación, cálculos de nómina, validación de schemas (usa Pydantic).
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Sequence

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.empleados import Empleado, Seniority
from src.schemas.common import PaginationParams
from src.schemas.empleados import EmpleadoCreate, EmpleadoUpdate


class EmpleadoService:
    """
    WHY: Servicio que encapsula operaciones de empleados.
         Separar de endpoints facilita testing y reutilización.
    """

    @staticmethod
    async def get_by_id(db: AsyncSession, empleado_id: uuid.UUID) -> Empleado | None:
        """Obtener empleado por ID."""
        query = select(Empleado).where(
            Empleado.id == empleado_id,
            Empleado.deleted_at.is_(None)
        )
        result = await db.execute(query)
        return result.scalar_one_or_none()

    @staticmethod
    async def get_by_codigo(db: AsyncSession, codigo_empleado: str) -> Empleado | None:
        """Obtener empleado por código."""
        query = select(Empleado).where(
            Empleado.codigo_empleado == codigo_empleado.upper(),
            Empleado.deleted_at.is_(None)
        )
        result = await db.execute(query)
        return result.scalar_one_or_none()

    @staticmethod
    async def get_by_cedula(db: AsyncSession, cedula: str) -> Empleado | None:
        """Obtener empleado por cédula."""
        # WHY: Limpiar cédula para comparación consistente
        cedula_limpia = cedula.strip().replace("-", "").replace(".", "")
        query = select(Empleado).where(
            Empleado.cedula == cedula_limpia,
            Empleado.deleted_at.is_(None)
        )
        result = await db.execute(query)
        return result.scalar_one_or_none()

    @staticmethod
    async def list_empleados(
        db: AsyncSession,
        pagination: PaginationParams,
        activo: bool = True,
        cargo: str | None = None
    ) -> tuple[Sequence[Empleado], int]:
        """
        WHY: Listar empleados con paginación y filtros opcionales.
             Retorna (empleados, total) para construir metadata de paginación.
        """
        base_condition = Empleado.deleted_at.is_(None) & (Empleado.activo == activo)

        # WHY: Filtrar por cargo si se especifica
        if cargo:
            full_condition = base_condition & (
                func.lower(Empleado.cargo) == cargo.lower()
            )
        else:
            full_condition = base_condition

        # Query para contar total
        count_query = select(func.count(Empleado.id)).where(full_condition)
        count_result = await db.execute(count_query)
        total = count_result.scalar_one()

        # Query para obtener empleados paginados
        offset = (pagination.page - 1) * pagination.per_page
        query = (
            select(Empleado)
            .where(full_condition)
            .order_by(Empleado.nombre_completo)
            .offset(offset)
            .limit(pagination.per_page)
        )
        result = await db.execute(query)
        empleados = result.scalars().all()

        return empleados, total

    @staticmethod
    async def list_disponibles(
        db: AsyncSession,
        pagination: PaginationParams
    ) -> tuple[Sequence[Empleado], int]:
        """
        WHY: Listar empleados disponibles para recibir órdenes.
             Caso de uso frecuente al asignar órdenes de trabajo.
        """
        full_condition = (
            Empleado.deleted_at.is_(None)
            & (Empleado.activo == True)  # noqa: E712
            & (Empleado.puede_recibir_ordenes == True)  # noqa: E712
        )

        # Query para contar total
        count_query = select(func.count(Empleado.id)).where(full_condition)
        count_result = await db.execute(count_query)
        total = count_result.scalar_one()

        # Query para obtener empleados paginados
        offset = (pagination.page - 1) * pagination.per_page
        query = (
            select(Empleado)
            .where(full_condition)
            .order_by(Empleado.nombre_completo)
            .offset(offset)
            .limit(pagination.per_page)
        )
        result = await db.execute(query)
        empleados = result.scalars().all()

        return empleados, total

    @staticmethod
    async def create_empleado(db: AsyncSession, empleado_data: EmpleadoCreate) -> Empleado:
        """
        WHY: Crear empleado validando unicidad de código y cédula.
        """
        # Verificar que código no existe
        existing_codigo = await EmpleadoService.get_by_codigo(db, empleado_data.codigo_empleado)
        if existing_codigo:
            raise ValueError(f"El código de empleado '{empleado_data.codigo_empleado}' ya existe")

        # Verificar que cédula no existe
        existing_cedula = await EmpleadoService.get_by_cedula(db, empleado_data.cedula)
        if existing_cedula:
            raise ValueError(f"La cédula '{empleado_data.cedula}' ya está registrada")

        # RN-AST-005/006: técnico externo requiere especialidad
        if empleado_data.tipo_tecnico == "externo" and not (empleado_data.especialidades or "").strip():
            raise ValueError(
                "Un técnico externo requiere especialidades registradas (RN-AST-005/006)"
            )

        # Crear empleado
        empleado = Empleado(**empleado_data.model_dump())
        db.add(empleado)
        await db.flush()
        await db.refresh(empleado)
        return empleado

    @staticmethod
    async def update_empleado(
        db: AsyncSession,
        empleado_id: uuid.UUID,
        empleado_data: EmpleadoUpdate
    ) -> Empleado | None:
        """Actualizar datos de empleado."""
        empleado = await EmpleadoService.get_by_id(db, empleado_id)
        if not empleado:
            return None

        # Actualizar campos
        for field, value in empleado_data.model_dump(exclude_unset=True).items():
            setattr(empleado, field, value)

        # RN-AST-005/006: se valida el estado FINAL (no solo lo que llegó en
        # el payload) — una actualización parcial que solo cambia
        # tipo_tecnico a 'externo' sin tocar especialidades debe fallar
        # igual si especialidades ya estaba vacío de antes.
        if empleado.tipo_tecnico == "externo" and not (empleado.especialidades or "").strip():
            raise ValueError(
                "Un técnico externo requiere especialidades registradas (RN-AST-005/006)"
            )

        await db.flush()
        await db.refresh(empleado)
        return empleado

    @staticmethod
    async def delete_empleado(db: AsyncSession, empleado_id: uuid.UUID) -> bool:
        """
        WHY: Soft delete de empleado.
             No eliminar físicamente para mantener historial de órdenes de trabajo.
        """
        empleado = await EmpleadoService.get_by_id(db, empleado_id)
        if not empleado:
            return False

        empleado.deleted_at = datetime.now(timezone.utc)
        await db.flush()
        return True

    @staticmethod
    async def reactivate_empleado(db: AsyncSession, empleado_id: uuid.UUID) -> bool:
        """Reactivar empleado eliminado (soft delete)."""
        query = select(Empleado).where(Empleado.id == empleado_id)
        result = await db.execute(query)
        empleado = result.scalar_one_or_none()
        if not empleado or not empleado.deleted_at:
            return False
        empleado.deleted_at = None
        await db.flush()
        return True


class SeniorityService:
    """
    WHY: catálogo parametrizable de niveles de seniority — no se reutiliza
         CatalogoInventarioService (src/services/inventario_catalogos.py)
         porque su firma genérica solo maneja nombre/activo; Seniority agrega
         porcentaje_comision, que rompería los otros 5 usos genéricos.
    """

    @staticmethod
    async def listar(db: AsyncSession, solo_activos: bool = False) -> Sequence[Seniority]:
        query = select(Seniority).order_by(Seniority.nombre)
        if solo_activos:
            query = query.where(Seniority.activo.is_(True))
        result = await db.execute(query)
        return result.scalars().all()

    @staticmethod
    async def get_by_id(db: AsyncSession, seniority_id: uuid.UUID) -> Seniority | None:
        result = await db.execute(select(Seniority).where(Seniority.id == seniority_id))
        return result.scalar_one_or_none()

    @staticmethod
    async def crear(db: AsyncSession, nombre: str, porcentaje_comision) -> Seniority:
        existente = await db.execute(
            select(Seniority).where(func.lower(Seniority.nombre) == nombre.strip().lower())
        )
        if existente.scalar_one_or_none():
            raise ValueError(f"'{nombre}' ya existe como nivel de seniority")

        seniority = Seniority(nombre=nombre.strip(), porcentaje_comision=porcentaje_comision)
        db.add(seniority)
        await db.flush()
        await db.refresh(seniority)
        return seniority

    @staticmethod
    async def actualizar(
        db: AsyncSession,
        seniority_id: uuid.UUID,
        nombre: str | None = None,
        porcentaje_comision=None,
        activo: bool | None = None,
    ) -> Seniority | None:
        seniority = await SeniorityService.get_by_id(db, seniority_id)
        if not seniority:
            return None

        if nombre is not None and nombre.strip().lower() != seniority.nombre.lower():
            existente = await db.execute(
                select(Seniority).where(
                    func.lower(Seniority.nombre) == nombre.strip().lower(), Seniority.id != seniority_id
                )
            )
            if existente.scalar_one_or_none():
                raise ValueError(f"'{nombre}' ya existe como nivel de seniority")
            seniority.nombre = nombre.strip()

        if porcentaje_comision is not None:
            seniority.porcentaje_comision = porcentaje_comision
        if activo is not None:
            seniority.activo = activo

        await db.flush()
        await db.refresh(seniority)
        return seniority
