"""
tests/unit/test_services_constancia.py

WHY: Tests del Documento 4 — Constancia de Reparación. Se reemplaza
completo en cada registro, mismo criterio que Inventario/Control de Calidad.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.catalogos import (
    ClaseVehiculo, Combustible, Ciudad, Color, Linea, Marca, Pais, TipoCarroceria,
    TipoIdentificacion, TipoPersona,
)
from src.models.clientes import Cliente
from src.models.empleados import Empleado
from src.models.ordenes_trabajo import OrdenTrabajo
from src.models.vehiculos import Vehiculo
from src.schemas.clientes import ClienteCreate
from src.schemas.constancia import ConstanciaReparacionCreate
from src.schemas.empleados import EmpleadoCreate
from src.schemas.ordenes_trabajo import OrdenCreate
from src.schemas.vehiculos import VehiculoCreate
from src.services.clientes import ClienteService
from src.services.constancia import ConstanciaService
from src.services.empleados import EmpleadoService
from src.services.ordenes_trabajo import OrdenTrabajoService
from src.services.vehiculos import VehiculoService


@pytest_asyncio.fixture
async def cliente(
    test_session: AsyncSession, tipo_persona_natural: TipoPersona,
    tipo_identificacion_cc: TipoIdentificacion, ciudad_test: Ciudad,
    pais_test: Pais,
) -> Cliente:
    data = ClienteCreate(
        tipo_persona_id=tipo_persona_natural.id, tipo_identificacion_id=tipo_identificacion_cc.id,
        numero_identificacion="44455566", razon_social="Cliente Test Constancia",
        direccion="Calle 1 #2-3", pais_id=pais_test.id, departamento_id=ciudad_test.departamento_id, ciudad_id=ciudad_test.id,
        telefono="3004445566", email="constancia@test.com",
    )
    cliente, _ = await ClienteService.create_cliente(test_session, data)
    return cliente


@pytest_asyncio.fixture
async def vehiculo(
    test_session: AsyncSession, cliente: Cliente, marca_test: Marca, linea_test: Linea, color_test: Color,
    clase_vehiculo_test: ClaseVehiculo, tipo_carroceria_test: TipoCarroceria,
    combustible_test: Combustible,
) -> Vehiculo:
    data = VehiculoCreate(
        propietario_nombre=cliente.razon_social, propietario_cliente_id=cliente.id, patente="CST123", vin="1HGCM82633A000789", motor="MTR-CST-001",
        marca_id=marca_test.id, linea_id=linea_test.id, color_id=color_test.id, año=2023,
        clase_vehiculo_id=clase_vehiculo_test.id, tipo_carroceria_id=tipo_carroceria_test.id, combustible_id=combustible_test.id, kilometraje=25000,
    )
    vehiculo, _ = await VehiculoService.create_vehiculo(test_session, data)
    return vehiculo


@pytest_asyncio.fixture
async def asesor(test_session: AsyncSession) -> Empleado:
    data = EmpleadoCreate(
        codigo_empleado="EMP-ASESOR-CST", cedula="98555666", nombre_completo="Asesor Constancia",
        cargo="asesor posventa", fecha_ingreso=date(2024, 1, 1),
    )
    return await EmpleadoService.create_empleado(test_session, data)


@pytest_asyncio.fixture
async def orden(
    test_session: AsyncSession, cliente: Cliente, vehiculo: Vehiculo, asesor: Empleado,
) -> OrdenTrabajo:
    data = OrdenCreate(
        cliente_id=cliente.id, vehiculo_id=vehiculo.id, asesor_posventa_id=asesor.id,
        motivo_ingreso="Listo para entrega", kilometraje_ingreso=25000,
        fecha_vencimiento_soat=datetime.now(timezone.utc) + timedelta(days=180),
        fecha_vencimiento_tecnomecanica=datetime.now(timezone.utc) + timedelta(days=90),
        sintomas=[{"descripcion": "Revision final"}],
    )
    return await OrdenTrabajoService.create_orden(test_session, data)


@pytest.mark.asyncio
async def test_registrar_constancia_con_autorizacion_a_tercero(test_session: AsyncSession, orden: OrdenTrabajo):
    data = ConstanciaReparacionCreate(
        persona_autorizada_retiro="Maria Perez", direccion_autorizada_retiro="Cll 10 #5-20",
        telefono_autorizada_retiro="3001234567",
        inspeccion_5000=True, inspeccion_10000=True, inspeccion_15000=False,
        entrega_repuestos=True,
    )

    constancia = await ConstanciaService.registrar(test_session, orden.id, data)

    assert constancia.orden_id == orden.id
    assert constancia.persona_autorizada_retiro == "Maria Perez"
    assert constancia.inspeccion_5000 is True
    assert constancia.inspeccion_15000 is False


@pytest.mark.asyncio
async def test_registrar_dos_veces_reemplaza_no_duplica(test_session: AsyncSession, orden: OrdenTrabajo):
    await ConstanciaService.registrar(test_session, orden.id, ConstanciaReparacionCreate(entrega_repuestos=False))
    actualizada = await ConstanciaService.registrar(test_session, orden.id, ConstanciaReparacionCreate(entrega_repuestos=True))

    assert actualizada.entrega_repuestos is True
    encontrada = await ConstanciaService.get_constancia(test_session, orden.id)
    assert encontrada.id == actualizada.id


@pytest.mark.asyncio
async def test_registrar_constancia_sin_tercero_campos_opcionales(test_session: AsyncSession, orden: OrdenTrabajo):
    """WHY: el caso normal es que el propio cliente retire el vehículo —
    los campos de autorización a tercero quedan vacíos."""
    constancia = await ConstanciaService.registrar(test_session, orden.id, ConstanciaReparacionCreate())

    assert constancia.persona_autorizada_retiro is None


@pytest.mark.asyncio
async def test_get_constancia_inexistente_retorna_none(test_session: AsyncSession, orden: OrdenTrabajo):
    encontrada = await ConstanciaService.get_constancia(test_session, orden.id)
    assert encontrada is None
