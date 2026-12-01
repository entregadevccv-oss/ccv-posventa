"""
tests/unit/test_service_auth.py

WHY (ecosistema CCV): Tests del auth servicio-a-servicio del puente de
     Cliente — get_service_caller (src/core/security.py), usado por
     src/api/service.py. Completamente separado de get_current_user (auth
     de usuario humano) — nunca debe aceptar las mismas claves.
"""

from __future__ import annotations

import pytest
from fastapi import HTTPException

from src.core import security


@pytest.mark.asyncio
async def test_get_service_caller_acepta_clave_valida(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(
        security.settings, "SERVICE_API_KEYS", {"ventas": "clave-de-ventas", "marketing": "clave-de-marketing"}
    )

    caller = await security.get_service_caller(x_api_key="clave-de-ventas")

    assert caller == "ventas"


@pytest.mark.asyncio
async def test_get_service_caller_identifica_al_llamador_correcto(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(
        security.settings, "SERVICE_API_KEYS", {"ventas": "clave-de-ventas", "marketing": "clave-de-marketing"}
    )

    caller = await security.get_service_caller(x_api_key="clave-de-marketing")

    assert caller == "marketing"


@pytest.mark.asyncio
async def test_get_service_caller_rechaza_clave_invalida(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(security.settings, "SERVICE_API_KEYS", {"ventas": "clave-de-ventas"})

    with pytest.raises(HTTPException) as exc_info:
        await security.get_service_caller(x_api_key="clave-incorrecta")
    assert exc_info.value.status_code == 401


@pytest.mark.asyncio
async def test_get_service_caller_rechaza_sin_header(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(security.settings, "SERVICE_API_KEYS", {"ventas": "clave-de-ventas"})

    with pytest.raises(HTTPException) as exc_info:
        await security.get_service_caller(x_api_key=None)
    assert exc_info.value.status_code == 401


@pytest.mark.asyncio
async def test_get_service_caller_sin_claves_configuradas_rechaza_todo(monkeypatch: pytest.MonkeyPatch):
    """WHY: SERVICE_API_KEYS={} (default) = puente deshabilitado — ningún
    valor de X-API-Key debe pasar."""
    monkeypatch.setattr(security.settings, "SERVICE_API_KEYS", {})

    with pytest.raises(HTTPException) as exc_info:
        await security.get_service_caller(x_api_key="cualquier-cosa")
    assert exc_info.value.status_code == 401


@pytest.mark.asyncio
async def test_get_service_caller_no_acepta_front360_secret_ni_secret_key(monkeypatch: pytest.MonkeyPatch):
    """WHY: los tres mecanismos de auth (Bearer local, cookie front360,
    X-API-Key de servicio) deben ser completamente independientes — una
    clave válida para uno no debe colar como válida para otro."""
    monkeypatch.setattr(security.settings, "SERVICE_API_KEYS", {"ventas": "clave-de-ventas"})
    monkeypatch.setattr(security.settings, "SECRET_KEY", "mi-secret-key-local")
    monkeypatch.setattr(security.settings, "FRONT360_SECRET_KEY", "mi-front360-secret")

    for clave_ajena in ("mi-secret-key-local", "mi-front360-secret"):
        with pytest.raises(HTTPException) as exc_info:
            await security.get_service_caller(x_api_key=clave_ajena)
        assert exc_info.value.status_code == 401
