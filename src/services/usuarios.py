"""
src/services/usuarios.py

WHY: Servicio para operaciones CRUD de usuarios y autenticación.
     Centraliza la lógica de negocio de usuarios separada de endpoints.

Responsabilidad única: operaciones de usuarios y validación de credenciales.
NO hace: hash de passwords (usa security.py), definición de schemas.
"""

from __future__ import annotations

import secrets
import uuid
from typing import TYPE_CHECKING, Sequence

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.security import hash_password, verify_password
from src.models.usuarios import Usuario
from src.schemas.auth import UserCreate, UserUpdate
from src.schemas.common import PaginationParams
from src.services.concesionarios import ConcesionarioService

if TYPE_CHECKING:
    from src.schemas.auth import UserResponse


class UsuarioService:
    """
    WHY: Servicio que encapsula operaciones de usuarios.
         Separar de endpoints facilita testing y reutilización.
    """

    @staticmethod
    async def get_by_id(db: AsyncSession, user_id: uuid.UUID) -> Usuario | None:
        """Obtener usuario por ID."""
        query = select(Usuario).where(
            Usuario.id == user_id,
            Usuario.deleted_at.is_(None)
        )
        result = await db.execute(query)
        return result.scalar_one_or_none()

    @staticmethod
    async def get_by_username(db: AsyncSession, username: str) -> Usuario | None:
        """Obtener usuario por nombre de usuario."""
        query = select(Usuario).where(
            Usuario.username == username,
            Usuario.deleted_at.is_(None)
        )
        result = await db.execute(query)
        return result.scalar_one_or_none()

    @staticmethod
    async def get_by_email(db: AsyncSession, email: str) -> Usuario | None:
        """Obtener usuario por email."""
        query = select(Usuario).where(
            Usuario.email == email,
            Usuario.deleted_at.is_(None)
        )
        result = await db.execute(query)
        return result.scalar_one_or_none()

    @staticmethod
    async def get_by_front360_id(db: AsyncSession, front360_id: str) -> Usuario | None:
        """WHY: lookup de la fila espejo SSO — ver get_or_create_from_front360."""
        query = select(Usuario).where(Usuario.front360_id == front360_id)
        result = await db.execute(query)
        return result.scalar_one_or_none()

    @staticmethod
    async def get_or_create_from_front360(
        db: AsyncSession, front360_id: str, username: str, is_admin: bool
    ) -> Usuario:
        """
        WHY: normaliza una sesión de front360 a una fila real de Usuario —
        get_current_user (src/core/security.py) necesita devolver un `sub`
        que sea el UUID de una fila propia, para que el resto de la app
        (que asume ese shape) no tenga que cambiar. Se busca por
        `front360_id` (el `sub` de front360, estable) en vez de por
        username (que sí podría cambiar del lado de front360).
        """
        usuario = await UsuarioService.get_by_front360_id(db, front360_id)
        if usuario:
            # WHY: is_admin puede haber cambiado en front360 desde el último
            # login — se sincroniza en cada llamada, no solo al crear.
            if usuario.is_admin != is_admin:
                usuario.is_admin = is_admin
                await db.flush()
            return usuario

        # WHY: username único en Pit Stop IA — si ya existe uno local con ese
        # mismo nombre (coincidencia, no la misma persona necesariamente),
        # se le agrega un sufijo corto en vez de fallar la creación.
        username_final = username
        if await UsuarioService.get_by_username(db, username_final):
            username_final = f"{username}-{secrets.token_hex(3)}"

        usuario = Usuario(
            front360_id=front360_id,
            username=username_final,
            # WHY: front360 no manda email en el claim del JWT — placeholder
            # determinístico, nunca se usa para notificar ni para login
            # propio (ver hashed_password abajo).
            email=f"{username_final}@front360.local",
            # WHY: hash de un valor aleatorio — esta cuenta solo debe poder
            # autenticarse vía la cookie de front360, nunca con password propio.
            hashed_password=hash_password(secrets.token_hex(32)),
            nombre_completo=username,
            is_admin=is_admin,
        )
        db.add(usuario)
        await db.flush()
        await db.refresh(usuario)
        return usuario

    @staticmethod
    async def list_usuarios(
        db: AsyncSession, pagination: PaginationParams
    ) -> tuple[Sequence[Usuario], int]:
        """WHY: no existía — necesario para el listado admin-only de
        Parametrización (ver api/usuarios.py)."""
        conditions = [Usuario.deleted_at.is_(None)]

        count_result = await db.execute(select(func.count(Usuario.id)).where(*conditions))
        total = count_result.scalar_one()

        offset = (pagination.page - 1) * pagination.per_page
        query = (
            select(Usuario)
            .where(*conditions)
            .order_by(Usuario.nombre_completo)
            .offset(offset)
            .limit(pagination.per_page)
        )
        result = await db.execute(query)
        return result.scalars().all(), total

    @staticmethod
    async def _validar_concesionario(
        db: AsyncSession, is_admin: bool, concesionario_id: uuid.UUID | None
    ) -> None:
        """WHY (multi-concesionario, Fase A): regla RN única — un usuario
        no-admin siempre pertenece a un concesionario; solo un admin puede
        tener concesionario_id=None (super-admin, ve todos). Se valida acá
        y no en el modelo/BD porque depende de otro campo (is_admin), y el
        patrón del proyecto es capa de servicio para reglas de negocio."""
        if not is_admin and concesionario_id is None:
            raise ValueError(
                "Un usuario no-administrador debe pertenecer a un concesionario"
            )
        if concesionario_id is not None:
            concesionario = await ConcesionarioService.get_by_id(db, concesionario_id)
            if not concesionario:
                raise ValueError(f"El concesionario '{concesionario_id}' no existe")

    @staticmethod
    async def create_user(db: AsyncSession, user_data: UserCreate) -> Usuario:
        """
        WHY: Crear usuario con password hasheado.
             Valida que username y email sean únicos.
        """
        # Verificar que username no existe
        existing_user = await UsuarioService.get_by_username(db, user_data.username)
        if existing_user:
            raise ValueError(f"El nombre de usuario '{user_data.username}' ya existe")

        # Verificar que email no existe
        existing_email = await UsuarioService.get_by_email(db, user_data.email)
        if existing_email:
            raise ValueError(f"El email '{user_data.email}' ya está registrado")

        await UsuarioService._validar_concesionario(
            db, user_data.is_admin, user_data.concesionario_id
        )

        # Crear usuario
        hashed_password = hash_password(user_data.password)
        usuario = Usuario(
            username=user_data.username,
            email=user_data.email,
            hashed_password=hashed_password,
            nombre_completo=user_data.nombre_completo,
            is_admin=user_data.is_admin,
            concesionario_id=user_data.concesionario_id,
        )

        db.add(usuario)
        await db.flush()
        await db.refresh(usuario)
        return usuario

    @staticmethod
    async def authenticate_user(
        db: AsyncSession,
        username: str,
        password: str
    ) -> Usuario | None:
        """
        WHY: Autenticar usuario con username/password.
             Retorna usuario si credenciales son válidas, None en caso contrario.
        """
        user = await UsuarioService.get_by_username(db, username)
        if not user:
            return None

        if not user.is_active:
            return None

        if not verify_password(password, user.hashed_password):
            return None

        return user

    @staticmethod
    async def update_user(
        db: AsyncSession,
        user_id: uuid.UUID,
        user_data: UserUpdate
    ) -> Usuario | None:
        """Actualizar datos de usuario."""
        user = await UsuarioService.get_by_id(db, user_id)
        if not user:
            return None

        # Verificar email único si se está cambiando
        if user_data.email and user_data.email != user.email:
            existing_email = await UsuarioService.get_by_email(db, user_data.email)
            if existing_email:
                raise ValueError(f"El email '{user_data.email}' ya está registrado")

        # Actualizar campos
        updates = user_data.model_dump(exclude_unset=True)
        for field, value in updates.items():
            setattr(user, field, value)

        # WHY (multi-concesionario, Fase A): se valida el estado EFECTIVO
        # resultante (is_admin/concesionario_id ya combinados en `user`),
        # no solo los campos que llegaron en este PUT — un UserAdminUpdate
        # puede mandar solo uno de los dos y dejar al otro en un estado
        # inválido (ej. quitar concesionario_id sin también poner is_admin).
        if "is_admin" in updates or "concesionario_id" in updates:
            await UsuarioService._validar_concesionario(db, user.is_admin, user.concesionario_id)

        await db.flush()
        await db.refresh(user)
        return user

    @staticmethod
    async def change_password(
        db: AsyncSession,
        user_id: uuid.UUID,
        current_password: str,
        new_password: str
    ) -> bool:
        """
        WHY: Cambiar password verificando el password actual.
             Retorna True si exitoso, False si password actual es incorrecto.
        """
        user = await UsuarioService.get_by_id(db, user_id)
        if not user:
            return False

        if not verify_password(current_password, user.hashed_password):
            return False

        user.hashed_password = hash_password(new_password)
        await db.flush()
        return True

    @staticmethod
    async def deactivate_user(db: AsyncSession, user_id: uuid.UUID) -> bool:
        """Desactivar usuario (soft delete)."""
        user = await UsuarioService.get_by_id(db, user_id)
        if not user:
            return False

        user.is_active = False
        await db.flush()
        return True

    @staticmethod
    async def reactivate_user(db: AsyncSession, user_id: uuid.UUID) -> bool:
        """Reactivar usuario previamente desactivado."""
        user = await UsuarioService.get_by_id(db, user_id)
        if not user:
            return False

        user.is_active = True
        await db.flush()
        return True