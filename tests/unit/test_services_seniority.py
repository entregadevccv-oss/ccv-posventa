"""
tests/unit/test_services_seniority.py

WHY: Tests de SeniorityService — catálogo parametrizable de niveles de
     experiencia + % de comisión (Parametrización). No se reutiliza
     CatalogoInventarioService porque agrega porcentaje_comision, un campo
     que los otros 5 maestros de inventario no tienen.
"""

from __future__ import annotations

import uuid
from decimal import Decimal

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from src.services.empleados import SeniorityService


@pytest.mark.asyncio
async def test_crear_y_listar(test_session: AsyncSession):
    await SeniorityService.crear(test_session, "Junior", Decimal("5.5"))
    items = await SeniorityService.listar(test_session)

    assert len(items) == 1
    assert items[0].nombre == "Junior"
    assert items[0].porcentaje_comision == Decimal("5.5")
    assert items[0].activo is True


@pytest.mark.asyncio
async def test_crear_default_comision_cero(test_session: AsyncSession):
    item = await SeniorityService.crear(test_session, "Senior", Decimal("0"))
    assert item.porcentaje_comision == Decimal("0")


@pytest.mark.asyncio
async def test_crear_duplicado_case_insensitive_rechaza(test_session: AsyncSession):
    await SeniorityService.crear(test_session, "Master", Decimal("10"))
    with pytest.raises(ValueError, match="ya existe"):
        await SeniorityService.crear(test_session, "  master  ", Decimal("0"))


@pytest.mark.asyncio
async def test_listar_solo_activos(test_session: AsyncSession):
    item = await SeniorityService.crear(test_session, "Descontinuado", Decimal("0"))
    await SeniorityService.actualizar(test_session, item.id, activo=False)

    activos = await SeniorityService.listar(test_session, solo_activos=True)
    todos = await SeniorityService.listar(test_session, solo_activos=False)

    assert activos == []
    assert len(todos) == 1
    assert todos[0].activo is False


@pytest.mark.asyncio
async def test_actualizar_porcentaje_comision(test_session: AsyncSession):
    item = await SeniorityService.crear(test_session, "Junior", Decimal("0"))

    actualizado = await SeniorityService.actualizar(test_session, item.id, porcentaje_comision=Decimal("7.25"))

    assert actualizado.porcentaje_comision == Decimal("7.25")


@pytest.mark.asyncio
async def test_actualizar_renombra_y_valida_unicidad(test_session: AsyncSession):
    a = await SeniorityService.crear(test_session, "Nivel A", Decimal("0"))
    await SeniorityService.crear(test_session, "Nivel B", Decimal("0"))

    renombrado = await SeniorityService.actualizar(test_session, a.id, nombre="Renombrado")
    assert renombrado.nombre == "Renombrado"

    with pytest.raises(ValueError, match="ya existe"):
        await SeniorityService.actualizar(test_session, a.id, nombre="nivel b")


@pytest.mark.asyncio
async def test_actualizar_inexistente_retorna_none(test_session: AsyncSession):
    resultado = await SeniorityService.actualizar(test_session, uuid.uuid4(), nombre="X")
    assert resultado is None
