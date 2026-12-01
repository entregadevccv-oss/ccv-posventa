"""
tests/unit/test_services_concesionarios.py

WHY: Tests de Fase A del plan de multi-concesionario — catálogo de
     Concesionario (ConcesionarioService), mismo alcance de prueba que
     BodegaService/ProveedorService (CRUD + soft-delete + unicidad).
"""

from __future__ import annotations

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession

from src.schemas.common import PaginationParams
from src.schemas.concesionarios import ConcesionarioCreate, ConcesionarioUpdate
from src.services.concesionarios import ConcesionarioService


@pytest_asyncio.fixture
async def concesionario_a(test_session: AsyncSession):
    return await ConcesionarioService.create_concesionario(
        test_session, ConcesionarioCreate(codigo_concesionario="con-a", nombre="Concesionario A"),
    )


@pytest_asyncio.fixture
async def concesionario_b(test_session: AsyncSession):
    return await ConcesionarioService.create_concesionario(
        test_session, ConcesionarioCreate(codigo_concesionario="con-b", nombre="Concesionario B"),
    )


@pytest.mark.asyncio
async def test_crear_concesionario_normaliza_codigo_a_mayusculas(test_session: AsyncSession):
    concesionario = await ConcesionarioService.create_concesionario(
        test_session, ConcesionarioCreate(codigo_concesionario="con-001", nombre="Principal"),
    )
    assert concesionario.codigo_concesionario == "CON-001"
    assert concesionario.nombre == "Principal"


@pytest.mark.asyncio
async def test_crear_concesionario_codigo_duplicado_falla(test_session: AsyncSession, concesionario_a):
    with pytest.raises(ValueError, match="ya existe"):
        await ConcesionarioService.create_concesionario(
            test_session, ConcesionarioCreate(codigo_concesionario="con-a", nombre="Otro nombre"),
        )


@pytest.mark.asyncio
async def test_crear_concesionario_nombre_duplicado_falla(test_session: AsyncSession, concesionario_a):
    with pytest.raises(ValueError, match="Ya existe"):
        await ConcesionarioService.create_concesionario(
            test_session, ConcesionarioCreate(codigo_concesionario="con-otro", nombre="Concesionario A"),
        )


@pytest.mark.asyncio
async def test_actualizar_concesionario_ok(test_session: AsyncSession, concesionario_a):
    actualizado = await ConcesionarioService.update_concesionario(
        test_session, concesionario_a.id, ConcesionarioUpdate(direccion="Calle 10 # 20-30"),
    )
    assert actualizado.direccion == "Calle 10 # 20-30"


@pytest.mark.asyncio
async def test_eliminar_concesionario_ok(test_session: AsyncSession, concesionario_a):
    ok = await ConcesionarioService.delete_concesionario(test_session, concesionario_a.id)
    assert ok is True
    assert await ConcesionarioService.get_by_id(test_session, concesionario_a.id) is None


@pytest.mark.asyncio
async def test_reactivar_concesionario_ok(test_session: AsyncSession, concesionario_a):
    await ConcesionarioService.delete_concesionario(test_session, concesionario_a.id)
    ok = await ConcesionarioService.reactivate_concesionario(test_session, concesionario_a.id)
    assert ok is True
    assert await ConcesionarioService.get_by_id(test_session, concesionario_a.id) is not None


@pytest.mark.asyncio
async def test_listar_concesionarios_excluye_eliminados(
    test_session: AsyncSession, concesionario_a, concesionario_b
):
    await ConcesionarioService.delete_concesionario(test_session, concesionario_b.id)
    concesionarios, total = await ConcesionarioService.list_concesionarios(
        test_session, PaginationParams(page=1, per_page=10)
    )
    assert total == 1
    assert concesionarios[0].id == concesionario_a.id
