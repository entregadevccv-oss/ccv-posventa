"""
tests/unit/test_services_empleados.py

WHY: EmpleadoService no tenía tests. Se agrega al introducir tipo_tecnico
     (interno/externo, RN-AST-003/004/005/006 — auditoría CTI v2) para
     cubrir la validación cross-field (externo requiere especialidades),
     evaluada tanto en creación como en actualización parcial.
"""

from __future__ import annotations

from datetime import date

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from src.schemas.empleados import EmpleadoCreate, EmpleadoUpdate
from src.services.empleados import EmpleadoService


def _data(**overrides) -> EmpleadoCreate:
    base = dict(
        codigo_empleado="EMP-TEST-001",
        cedula="11122233",
        nombre_completo="Empleado de Prueba",
        cargo="tecnico",
        fecha_ingreso=date(2024, 1, 1),
    )
    base.update(overrides)
    return EmpleadoCreate(**base)


@pytest.mark.asyncio
async def test_create_empleado_default_tipo_tecnico_interno(test_session: AsyncSession):
    empleado = await EmpleadoService.create_empleado(test_session, _data())
    assert empleado.tipo_tecnico == "interno"


@pytest.mark.asyncio
async def test_create_tecnico_externo_con_especialidades(test_session: AsyncSession):
    empleado = await EmpleadoService.create_empleado(
        test_session, _data(tipo_tecnico="externo", especialidades="Electrónica avanzada")
    )
    assert empleado.tipo_tecnico == "externo"


@pytest.mark.asyncio
async def test_create_tecnico_externo_sin_especialidades_rechaza(test_session: AsyncSession):
    with pytest.raises(ValueError, match="especialidades"):
        await EmpleadoService.create_empleado(test_session, _data(tipo_tecnico="externo"))


@pytest.mark.asyncio
async def test_create_tecnico_externo_especialidades_solo_espacios_rechaza(test_session: AsyncSession):
    """RN-AST-005/006: especialidades="   " no debe colarse como si tuviera valor."""
    with pytest.raises(ValueError, match="especialidades"):
        await EmpleadoService.create_empleado(
            test_session, _data(tipo_tecnico="externo", especialidades="   ")
        )


def test_tipo_tecnico_invalido_rechaza_en_schema():
    """RN-AST-003/004: solo interno | externo — falla antes de tocar la BD."""
    with pytest.raises(ValueError, match="tipo_tecnico"):
        _data(tipo_tecnico="freelance")


@pytest.mark.asyncio
async def test_update_a_externo_sin_especialidades_previas_rechaza(test_session: AsyncSession):
    """El empleado ya existía como interno sin especialidades — cambiarlo a
    externo sin agregar especialidades en el mismo payload debe fallar
    (se valida el estado FINAL, no solo lo que llegó en el update)."""
    empleado = await EmpleadoService.create_empleado(test_session, _data(codigo_empleado="EMP-TEST-002"))
    assert empleado.especialidades is None

    with pytest.raises(ValueError, match="especialidades"):
        await EmpleadoService.update_empleado(
            test_session, empleado.id, EmpleadoUpdate(tipo_tecnico="externo")
        )


@pytest.mark.asyncio
async def test_update_a_externo_con_especialidades_en_el_mismo_payload_permite(
    test_session: AsyncSession,
):
    empleado = await EmpleadoService.create_empleado(test_session, _data(codigo_empleado="EMP-TEST-003"))

    actualizado = await EmpleadoService.update_empleado(
        test_session, empleado.id,
        EmpleadoUpdate(tipo_tecnico="externo", especialidades="Diagnóstico electrónico"),
    )

    assert actualizado.tipo_tecnico == "externo"
    assert actualizado.especialidades == "Diagnóstico electrónico"
