"""
tests/unit/test_services_servicios.py

WHY: Tests del catalogo de servicios — el codigo_servicio se genera
     automaticamente y de forma consecutiva (SRV-0001, SRV-0002...), el
     usuario no puede escribirlo (pedido explicito, ago 2026).
"""

from __future__ import annotations

from decimal import Decimal

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from src.schemas.servicios import ServicioCreate
from src.services.servicios import ServicioService


def _servicio_data(nombre: str = "Cambio de aceite") -> ServicioCreate:
    return ServicioCreate(
        nombre=nombre,
        descripcion="Cambio de aceite y filtro",
        categoria="mantenimiento",
        precio_mano_obra=Decimal("50000"),
        tiempo_estimado_horas=Decimal("1.0"),
    )


@pytest.mark.asyncio
async def test_create_servicio_genera_codigo_automatico(test_session: AsyncSession):
    servicio = await ServicioService.create_servicio(test_session, _servicio_data())

    assert servicio.id is not None
    assert servicio.codigo_servicio is not None
    assert servicio.codigo_servicio.startswith("SRV-")


@pytest.mark.asyncio
async def test_create_servicio_codigo_no_viene_del_input(test_session: AsyncSession):
    # WHY: ServicioCreate ni siquiera expone el campo — Pydantic lo ignora
    # si alguien lo manda, el codigo real siempre lo asigna el servicio.
    data = ServicioCreate.model_validate({**_servicio_data().model_dump(), "codigo_servicio": "SRV-9999"})
    servicio = await ServicioService.create_servicio(test_session, data)

    assert servicio.codigo_servicio != "SRV-9999"
    assert servicio.codigo_servicio.startswith("SRV-")


@pytest.mark.asyncio
async def test_create_servicio_codigos_consecutivos_y_unicos(test_session: AsyncSession):
    primero = await ServicioService.create_servicio(test_session, _servicio_data("Servicio A"))
    segundo = await ServicioService.create_servicio(test_session, _servicio_data("Servicio B"))

    assert primero.codigo_servicio != segundo.codigo_servicio

    numero_primero = int(primero.codigo_servicio.split("-")[1])
    numero_segundo = int(segundo.codigo_servicio.split("-")[1])
    assert numero_segundo == numero_primero + 1
