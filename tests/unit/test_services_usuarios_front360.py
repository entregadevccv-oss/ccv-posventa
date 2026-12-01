"""
tests/unit/test_services_usuarios_front360.py

WHY: Tests de la fila "espejo" SSO con front360 (UsuarioService.
     get_or_create_from_front360, src/services/usuarios.py) y de
     get_current_user aceptando la cookie de front360 en vez del Bearer
     propio (src/core/security.py). Ver INTEGRACION_MODULOS_SSO.md en el
     repo front360app/front360ccv para el contrato del JWT.
"""

from __future__ import annotations

import uuid

import pytest
import pytest_asyncio
from fastapi import HTTPException, Request
from jose import jwt
from sqlalchemy.ext.asyncio import AsyncSession

from src.core import security
from src.schemas.auth import UserCreate
from src.schemas.concesionarios import ConcesionarioCreate
from src.services.concesionarios import ConcesionarioService
from src.services.usuarios import UsuarioService


@pytest_asyncio.fixture
async def concesionario_test(test_session: AsyncSession):
    return await ConcesionarioService.create_concesionario(
        test_session, ConcesionarioCreate(codigo_concesionario="con-test", nombre="Concesionario Test"),
    )


# ── UsuarioService.get_or_create_from_front360 ──────────────────────────────

@pytest.mark.asyncio
async def test_get_or_create_from_front360_crea_la_primera_vez(test_session: AsyncSession):
    front360_id = str(uuid.uuid4())

    usuario = await UsuarioService.get_or_create_from_front360(
        test_session, front360_id=front360_id, username="juan_perez", is_admin=False
    )

    assert usuario.front360_id == front360_id
    assert usuario.username == "juan_perez"
    assert usuario.is_admin is False
    assert usuario.email == "juan_perez@front360.local"


@pytest.mark.asyncio
async def test_get_or_create_from_front360_nace_sin_concesionario(test_session: AsyncSession):
    """WHY (multi-concesionario, Fase A): front360 no conoce el concepto de
    concesionario todavía — el usuario espejo nace con concesionario_id=None
    y un admin de Taller se lo asigna después vía Parametrización."""
    usuario = await UsuarioService.get_or_create_from_front360(
        test_session, front360_id=str(uuid.uuid4()), username="espejo_sso", is_admin=False
    )

    assert usuario.concesionario_id is None


@pytest.mark.asyncio
async def test_get_or_create_from_front360_reutiliza_no_duplica(test_session: AsyncSession):
    front360_id = str(uuid.uuid4())

    primero = await UsuarioService.get_or_create_from_front360(
        test_session, front360_id=front360_id, username="ana", is_admin=False
    )
    segundo = await UsuarioService.get_or_create_from_front360(
        test_session, front360_id=front360_id, username="ana", is_admin=False
    )

    assert primero.id == segundo.id


@pytest.mark.asyncio
async def test_get_or_create_from_front360_sincroniza_is_admin(test_session: AsyncSession):
    front360_id = str(uuid.uuid4())

    usuario = await UsuarioService.get_or_create_from_front360(
        test_session, front360_id=front360_id, username="carlos", is_admin=False
    )
    assert usuario.is_admin is False

    actualizado = await UsuarioService.get_or_create_from_front360(
        test_session, front360_id=front360_id, username="carlos", is_admin=True
    )
    assert actualizado.id == usuario.id
    assert actualizado.is_admin is True


@pytest.mark.asyncio
async def test_get_or_create_from_front360_username_duplicado_agrega_sufijo(
    test_session: AsyncSession, concesionario_test,
):
    # Usuario local (login propio) con ese mismo username
    await UsuarioService.create_user(
        test_session,
        UserCreate(
            username="pedro",
            email="pedro@taller.com",
            password="Segura123",
            nombre_completo="Pedro Local",
            is_admin=False,
            concesionario_id=concesionario_test.id,
        ),
    )

    usuario = await UsuarioService.get_or_create_from_front360(
        test_session, front360_id=str(uuid.uuid4()), username="pedro", is_admin=False
    )

    assert usuario.username != "pedro"
    assert usuario.username.startswith("pedro-")


# ── get_current_user con cookie de front360 ─────────────────────────────────

FRONT360_SECRET = "shared-secret-de-prueba"


def _crear_token_front360(payload: dict) -> str:
    return jwt.encode(payload, FRONT360_SECRET, algorithm="HS256")


class _RequestConCookie:
    """WHY: fake mínimo de Request -- solo se usa request.cookies.get(...)."""

    def __init__(self, cookies: dict[str, str]):
        self.cookies = cookies


@pytest.mark.asyncio
async def test_get_current_user_acepta_cookie_front360_con_modulo_permitido(
    test_session: AsyncSession, monkeypatch: pytest.MonkeyPatch
):
    monkeypatch.setattr(security.settings, "FRONT360_SECRET_KEY", FRONT360_SECRET)
    token = _crear_token_front360(
        {"sub": str(uuid.uuid4()), "username": "tecnico1", "is_superuser": False, "modules": ["carro-taller"]}
    )
    request = _RequestConCookie({"access_token": token})

    result = await security.get_current_user(request, test_session, token=None)

    assert result["username"] == "tecnico1"
    assert result["is_admin"] is False
    # WHY (multi-concesionario, Fase A): el dict de get_current_user debe
    # exponer concesionario_id igual que el payload del login propio —
    # nace en None porque front360 todavía no conoce el concepto.
    assert result["concesionario_id"] is None


@pytest.mark.asyncio
async def test_get_current_user_rechaza_cookie_sin_acceso_al_modulo(
    test_session: AsyncSession, monkeypatch: pytest.MonkeyPatch
):
    monkeypatch.setattr(security.settings, "FRONT360_SECRET_KEY", FRONT360_SECRET)
    token = _crear_token_front360(
        {"sub": str(uuid.uuid4()), "username": "otro_modulo", "is_superuser": False, "modules": ["ventas"]}
    )
    request = _RequestConCookie({"access_token": token})

    with pytest.raises(HTTPException) as exc_info:
        await security.get_current_user(request, test_session, token=None)
    assert exc_info.value.status_code == 403


@pytest.mark.asyncio
async def test_get_current_user_superuser_front360_entra_sin_estar_en_modules(
    test_session: AsyncSession, monkeypatch: pytest.MonkeyPatch
):
    monkeypatch.setattr(security.settings, "FRONT360_SECRET_KEY", FRONT360_SECRET)
    token = _crear_token_front360(
        {"sub": str(uuid.uuid4()), "username": "admin_front360", "is_superuser": True, "modules": ["ventas"]}
    )
    request = _RequestConCookie({"access_token": token})

    result = await security.get_current_user(request, test_session, token=None)

    assert result["is_admin"] is True


@pytest.mark.asyncio
async def test_get_current_user_cookie_invalida_rechaza_401(
    test_session: AsyncSession, monkeypatch: pytest.MonkeyPatch
):
    monkeypatch.setattr(security.settings, "FRONT360_SECRET_KEY", FRONT360_SECRET)
    request = _RequestConCookie({"access_token": "token-invalido"})

    with pytest.raises(HTTPException) as exc_info:
        await security.get_current_user(request, test_session, token=None)
    assert exc_info.value.status_code == 401


@pytest.mark.asyncio
async def test_get_current_user_sin_front360_secret_ignora_cookie_y_usa_bearer(
    test_session: AsyncSession, monkeypatch: pytest.MonkeyPatch
):
    """WHY: FRONT360_SECRET_KEY=None -- SSO deshabilitado, la cookie (si
    llegara) se ignora y se exige el Bearer propio como siempre."""
    monkeypatch.setattr(security.settings, "FRONT360_SECRET_KEY", None)
    request = _RequestConCookie({"access_token": "lo-que-sea"})

    with pytest.raises(HTTPException) as exc_info:
        await security.get_current_user(request, test_session, token=None)
    assert exc_info.value.status_code == 401
    assert "Token de acceso requerido" in exc_info.value.detail
