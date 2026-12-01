"""
tests/unit/test_services_catalogos_ubicacion.py

WHY: Departamento y Ciudad ahora se administran desde Parametrización
     (pedido explícito del usuario, ago 2026) — antes eran catálogos
     semilla fijos sin CRUD. Mismo patrón administrado que
     Aseguradora/Perito: unicidad case-insensitive, soft-delete via
     `activo`, Ciudad siempre atada a un Departamento existente.
"""

from __future__ import annotations

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.catalogos import Departamento
from src.services.catalogos import CatalogoService


# ── Departamento ────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_crear_departamento_ok(test_session: AsyncSession):
    departamento = await CatalogoService.crear_departamento(test_session, "Antioquia")
    assert departamento.nombre == "Antioquia"
    assert departamento.activo is True


@pytest.mark.asyncio
async def test_crear_departamento_duplicado_case_insensitive_falla(
    test_session: AsyncSession, departamento_test: Departamento,
):
    with pytest.raises(ValueError, match="ya existe"):
        await CatalogoService.crear_departamento(test_session, departamento_test.nombre.upper())


@pytest.mark.asyncio
async def test_actualizar_departamento_renombrar_ok(
    test_session: AsyncSession, departamento_test: Departamento,
):
    actualizado = await CatalogoService.actualizar_departamento(
        test_session, departamento_test.id, nombre="Bogotá",
    )
    assert actualizado.nombre == "Bogotá"


@pytest.mark.asyncio
async def test_actualizar_departamento_desactivar_ok(
    test_session: AsyncSession, departamento_test: Departamento,
):
    actualizado = await CatalogoService.actualizar_departamento(
        test_session, departamento_test.id, activo=False,
    )
    assert actualizado.activo is False


@pytest.mark.asyncio
async def test_list_departamentos_solo_activos_excluye_inactivos(
    test_session: AsyncSession, departamento_test: Departamento,
):
    await CatalogoService.actualizar_departamento(test_session, departamento_test.id, activo=False)

    solo_activos = await CatalogoService.list_departamentos(test_session)
    todos = await CatalogoService.list_departamentos(test_session, solo_activos=False)

    assert departamento_test.id not in [d.id for d in solo_activos]
    assert departamento_test.id in [d.id for d in todos]


@pytest.mark.asyncio
async def test_actualizar_departamento_inexistente_retorna_none(test_session: AsyncSession):
    import uuid
    resultado = await CatalogoService.actualizar_departamento(test_session, uuid.uuid4(), nombre="X")
    assert resultado is None


# ── Ciudad ───────────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_crear_ciudad_ok(test_session: AsyncSession, departamento_test: Departamento):
    ciudad = await CatalogoService.crear_ciudad(test_session, departamento_test.id, "Medellín")
    assert ciudad.nombre == "Medellín"
    assert ciudad.departamento_id == departamento_test.id
    assert ciudad.activo is True


@pytest.mark.asyncio
async def test_crear_ciudad_duplicada_en_mismo_departamento_falla(
    test_session: AsyncSession, departamento_test: Departamento,
):
    await CatalogoService.crear_ciudad(test_session, departamento_test.id, "Envigado")
    with pytest.raises(ValueError, match="ya existe"):
        await CatalogoService.crear_ciudad(test_session, departamento_test.id, "ENVIGADO")


@pytest.mark.asyncio
async def test_crear_ciudad_mismo_nombre_en_otro_departamento_ok(
    test_session: AsyncSession, departamento_test: Departamento,
):
    # WHY: la unicidad de Ciudad.nombre es compuesta con departamento_id —
    # "La Unión" puede existir en más de un departamento.
    otro_depto = await CatalogoService.crear_departamento(test_session, "Valle del Cauca")
    await CatalogoService.crear_ciudad(test_session, departamento_test.id, "La Unión")
    ciudad_otro_depto = await CatalogoService.crear_ciudad(test_session, otro_depto.id, "La Unión")
    assert ciudad_otro_depto.nombre == "La Unión"


@pytest.mark.asyncio
async def test_list_ciudades_filtra_por_departamento(
    test_session: AsyncSession, departamento_test: Departamento,
):
    otro_depto = await CatalogoService.crear_departamento(test_session, "Santander")
    await CatalogoService.crear_ciudad(test_session, departamento_test.id, "Itagüí")
    await CatalogoService.crear_ciudad(test_session, otro_depto.id, "Bucaramanga")

    ciudades_depto = await CatalogoService.list_ciudades(test_session, departamento_test.id)
    assert [c.nombre for c in ciudades_depto] == ["Itagüí"]


@pytest.mark.asyncio
async def test_actualizar_ciudad_desactivar_excluye_de_list_activos(
    test_session: AsyncSession, departamento_test: Departamento,
):
    ciudad = await CatalogoService.crear_ciudad(test_session, departamento_test.id, "Soledad")
    await CatalogoService.actualizar_ciudad(test_session, ciudad.id, activo=False)

    solo_activas = await CatalogoService.list_ciudades(test_session, departamento_test.id)
    todas = await CatalogoService.list_ciudades(test_session, departamento_test.id, solo_activos=False)

    assert ciudad.id not in [c.id for c in solo_activas]
    assert ciudad.id in [c.id for c in todas]
