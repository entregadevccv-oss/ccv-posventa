"""
tests/unit/test_services_usuarios.py

WHY: UsuarioService no tenía tests — se agrega ahora al construir el
     módulo de Parametrización (gestión de usuarios admin-only), que
     reemplaza al antiguo POST /auth/register (público, permitía
     auto-asignarse is_admin).
"""

from __future__ import annotations

import uuid

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession

from src.schemas.auth import UserAdminUpdate, UserCreate, UserUpdate
from src.schemas.common import PaginationParams
from src.schemas.concesionarios import ConcesionarioCreate
from src.services.concesionarios import ConcesionarioService
from src.services.usuarios import UsuarioService


@pytest_asyncio.fixture
async def concesionario_test(test_session: AsyncSession):
    return await ConcesionarioService.create_concesionario(
        test_session, ConcesionarioCreate(codigo_concesionario="con-test", nombre="Concesionario Test"),
    )


@pytest.mark.asyncio
async def test_create_user_hashea_password_y_no_lo_expone(test_session: AsyncSession, concesionario_test):
    user = await UsuarioService.create_user(
        test_session,
        UserCreate(
            username="jperez", email="jperez@test.com", password="clave123", nombre_completo="Juan Perez",
            concesionario_id=concesionario_test.id,
        ),
    )
    assert user.hashed_password != "clave123"
    assert user.is_admin is False


@pytest.mark.asyncio
async def test_create_user_username_duplicado_rechaza(test_session: AsyncSession, concesionario_test):
    data = UserCreate(
        username="dup", email="a@test.com", password="clave123", nombre_completo="Ana Perez",
        concesionario_id=concesionario_test.id,
    )
    await UsuarioService.create_user(test_session, data)
    with pytest.raises(ValueError, match="ya existe"):
        await UsuarioService.create_user(
            test_session,
            UserCreate(
                username="dup", email="b@test.com", password="clave123", nombre_completo="Beto Gomez",
                concesionario_id=concesionario_test.id,
            ),
        )


@pytest.mark.asyncio
async def test_create_user_email_duplicado_rechaza(test_session: AsyncSession, concesionario_test):
    data = UserCreate(
        username="user1", email="dup@test.com", password="clave123", nombre_completo="Ana Perez",
        concesionario_id=concesionario_test.id,
    )
    await UsuarioService.create_user(test_session, data)
    with pytest.raises(ValueError, match="ya está registrado"):
        await UsuarioService.create_user(
            test_session,
            UserCreate(
                username="user2", email="dup@test.com", password="clave123", nombre_completo="Beto Gomez",
                concesionario_id=concesionario_test.id,
            ),
        )


@pytest.mark.asyncio
async def test_list_usuarios_pagina_y_ordena_por_nombre(test_session: AsyncSession, concesionario_test):
    await UsuarioService.create_user(
        test_session,
        UserCreate(
            username="zzz", email="z@test.com", password="clave123", nombre_completo="Zulema",
            concesionario_id=concesionario_test.id,
        ),
    )
    await UsuarioService.create_user(
        test_session,
        UserCreate(
            username="aaa", email="a2@test.com", password="clave123", nombre_completo="Andres",
            concesionario_id=concesionario_test.id,
        ),
    )

    usuarios, total = await UsuarioService.list_usuarios(test_session, PaginationParams(page=1, per_page=50))

    assert total == 2
    assert [u.nombre_completo for u in usuarios] == ["Andres", "Zulema"]


@pytest.mark.asyncio
async def test_deactivate_y_reactivate_user(test_session: AsyncSession, concesionario_test):
    user = await UsuarioService.create_user(
        test_session,
        UserCreate(
            username="temp", email="temp@test.com", password="clave123", nombre_completo="Temp",
            concesionario_id=concesionario_test.id,
        ),
    )

    assert await UsuarioService.deactivate_user(test_session, user.id) is True
    inactivo = await UsuarioService.get_by_id(test_session, user.id)
    assert inactivo.is_active is False

    assert await UsuarioService.reactivate_user(test_session, user.id) is True
    activo = await UsuarioService.get_by_id(test_session, user.id)
    assert activo.is_active is True


@pytest.mark.asyncio
async def test_update_user_email_duplicado_rechaza(test_session: AsyncSession, concesionario_test):
    await UsuarioService.create_user(
        test_session,
        UserCreate(
            username="usr1", email="existe@test.com", password="clave123", nombre_completo="Uno",
            concesionario_id=concesionario_test.id,
        ),
    )
    user2 = await UsuarioService.create_user(
        test_session,
        UserCreate(
            username="usr2", email="libre@test.com", password="clave123", nombre_completo="Dos",
            concesionario_id=concesionario_test.id,
        ),
    )

    with pytest.raises(ValueError, match="ya está registrado"):
        await UsuarioService.update_user(test_session, user2.id, UserUpdate(email="existe@test.com"))


@pytest.mark.asyncio
async def test_update_user_con_useradminupdate_cambia_rol(test_session: AsyncSession, concesionario_test):
    """WHY: is_admin solo se puede cambiar vía UserAdminUpdate (api/usuarios.py,
    admin-only) — UserUpdate (self-service /auth/me) no tiene ese campo, a
    propósito, para no permitir auto-escalación de privilegios."""
    user = await UsuarioService.create_user(
        test_session,
        UserCreate(
            username="promovido", email="promovido@test.com", password="clave123", nombre_completo="Promovido",
            concesionario_id=concesionario_test.id,
        ),
    )
    assert user.is_admin is False

    actualizado = await UsuarioService.update_user(test_session, user.id, UserAdminUpdate(is_admin=True))

    assert actualizado.is_admin is True


@pytest.mark.asyncio
async def test_user_update_no_permite_is_admin(test_session: AsyncSession):
    """WHY: UserUpdate (self-service) no debe aceptar is_admin en absoluto —
    ni siquiera como campo ignorado silenciosamente si alguien lo intentara
    inyectar; simplemente no existe en el schema."""
    assert "is_admin" not in UserUpdate.model_fields


# ── Multi-concesionario (Fase A) ─────────────────────────────────────────────

@pytest.mark.asyncio
async def test_create_user_no_admin_sin_concesionario_falla(test_session: AsyncSession):
    """WHY: RN nueva — un usuario no-administrador siempre debe pertenecer
    a un concesionario, nunca queda huérfano."""
    with pytest.raises(ValueError, match="concesionario"):
        await UsuarioService.create_user(
            test_session,
            UserCreate(
                username="sinconce", email="sinconce@test.com", password="clave123",
                nombre_completo="Sin Concesionario", is_admin=False,
            ),
        )


@pytest.mark.asyncio
async def test_create_user_admin_sin_concesionario_ok(test_session: AsyncSession):
    """WHY: solo un admin puede tener concesionario_id=None (super-admin,
    ve todos los concesionarios)."""
    user = await UsuarioService.create_user(
        test_session,
        UserCreate(
            username="superadmin", email="superadmin@test.com", password="clave123",
            nombre_completo="Super Admin", is_admin=True,
        ),
    )
    assert user.concesionario_id is None


@pytest.mark.asyncio
async def test_create_user_no_admin_con_concesionario_ok(
    test_session: AsyncSession, concesionario_test
):
    user = await UsuarioService.create_user(
        test_session,
        UserCreate(
            username="conconce", email="conconce@test.com", password="clave123",
            nombre_completo="Con Concesionario", is_admin=False,
            concesionario_id=concesionario_test.id,
        ),
    )
    assert user.concesionario_id == concesionario_test.id


@pytest.mark.asyncio
async def test_create_user_concesionario_inexistente_falla(test_session: AsyncSession):
    with pytest.raises(ValueError, match="no existe"):
        await UsuarioService.create_user(
            test_session,
            UserCreate(
                username="conceinventado", email="conceinventado@test.com", password="clave123",
                nombre_completo="Concesionario Inventado", is_admin=False,
                concesionario_id=uuid.uuid4(),
            ),
        )


@pytest.mark.asyncio
async def test_update_user_quitar_concesionario_sin_hacerlo_admin_falla(
    test_session: AsyncSession, concesionario_test
):
    """WHY: el estado EFECTIVO tras el PUT se valida, no solo los campos
    que llegaron — no se puede dejar a un usuario no-admin sin concesionario."""
    user = await UsuarioService.create_user(
        test_session,
        UserCreate(
            username="editable", email="editable@test.com", password="clave123",
            nombre_completo="Editable", is_admin=False, concesionario_id=concesionario_test.id,
        ),
    )
    with pytest.raises(ValueError, match="concesionario"):
        await UsuarioService.update_user(
            test_session, user.id, UserAdminUpdate(concesionario_id=None)
        )


@pytest.mark.asyncio
async def test_update_user_promover_a_admin_permite_quitar_concesionario(
    test_session: AsyncSession, concesionario_test
):
    user = await UsuarioService.create_user(
        test_session,
        UserCreate(
            username="promovido2", email="promovido2@test.com", password="clave123",
            nombre_completo="Promovido Dos", is_admin=False, concesionario_id=concesionario_test.id,
        ),
    )
    actualizado = await UsuarioService.update_user(
        test_session, user.id, UserAdminUpdate(is_admin=True, concesionario_id=None)
    )
    assert actualizado.is_admin is True
    assert actualizado.concesionario_id is None
