"""
tests/unit/test_require_concesionario_id.py

WHY: Tests de la dependencia require_concesionario_id (src/core/security.py,
     Fase A del plan de multi-concesionario) — resuelve el concesionario_id
     EFECTIVO de una request: el de la sesión para un usuario regular, o
     el query param explícito para un admin (que no tiene uno propio).
"""

from __future__ import annotations

import uuid

import pytest
from fastapi import HTTPException

from src.core.security import require_concesionario_id


@pytest.mark.asyncio
async def test_usuario_regular_usa_el_concesionario_de_su_sesion():
    concesionario_id = uuid.uuid4()
    current_user = {"sub": "x", "is_admin": False, "concesionario_id": str(concesionario_id)}

    resultado = await require_concesionario_id(current_user, concesionario_id=None)

    assert resultado == concesionario_id


@pytest.mark.asyncio
async def test_usuario_regular_ignora_query_param_ajeno():
    """WHY: un usuario regular nunca debe poder operar en nombre de otro
    concesionario mandando ?concesionario_id= — siempre se usa el de sesión."""
    propio = uuid.uuid4()
    ajeno = uuid.uuid4()
    current_user = {"sub": "x", "is_admin": False, "concesionario_id": str(propio)}

    resultado = await require_concesionario_id(current_user, concesionario_id=ajeno)

    assert resultado == propio


@pytest.mark.asyncio
async def test_usuario_regular_sin_concesionario_asignado_rechaza_403():
    current_user = {"sub": "x", "is_admin": False, "concesionario_id": None}

    with pytest.raises(HTTPException) as exc_info:
        await require_concesionario_id(current_user, concesionario_id=None)
    assert exc_info.value.status_code == 403


@pytest.mark.asyncio
async def test_admin_debe_indicar_concesionario_explicitamente():
    current_user = {"sub": "x", "is_admin": True, "concesionario_id": None}

    with pytest.raises(HTTPException) as exc_info:
        await require_concesionario_id(current_user, concesionario_id=None)
    assert exc_info.value.status_code == 400


@pytest.mark.asyncio
async def test_admin_con_query_param_usa_el_indicado():
    current_user = {"sub": "x", "is_admin": True, "concesionario_id": None}
    concesionario_id = uuid.uuid4()

    resultado = await require_concesionario_id(current_user, concesionario_id=concesionario_id)

    assert resultado == concesionario_id
