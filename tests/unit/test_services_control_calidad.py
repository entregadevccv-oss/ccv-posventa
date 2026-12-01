"""
tests/unit/test_services_control_calidad.py

WHY: Tests del Documento 6 — Control de Calidad en Reparación. Checklist
grande (~62 ítems agrupados) que se reemplaza completo en cada registro,
mismo criterio que el inventario de recepción.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

import pytest
import pytest_asyncio
from pydantic import ValidationError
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
from src.schemas.control_calidad import ControlCalidadCreate, ControlCalidadItemInput
from src.schemas.empleados import EmpleadoCreate
from src.schemas.ordenes_trabajo import OrdenCreate
from src.schemas.vehiculos import VehiculoCreate
from src.services.clientes import ClienteService
from src.services.control_calidad import ControlCalidadService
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
        numero_identificacion="55566677", razon_social="Cliente Test Control Calidad",
        direccion="Calle 1 #2-3", pais_id=pais_test.id, departamento_id=ciudad_test.departamento_id, ciudad_id=ciudad_test.id,
        telefono="3005556677", email="controlcalidad@test.com",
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
        propietario_nombre=cliente.razon_social, propietario_cliente_id=cliente.id, patente="QAL123", vin="1HGCM82633A000456", motor="MTR-QA-001",
        marca_id=marca_test.id, linea_id=linea_test.id, color_id=color_test.id, año=2022,
        clase_vehiculo_id=clase_vehiculo_test.id, tipo_carroceria_id=tipo_carroceria_test.id, combustible_id=combustible_test.id, kilometraje=20000,
    )
    vehiculo, _ = await VehiculoService.create_vehiculo(test_session, data)
    return vehiculo


@pytest_asyncio.fixture
async def asesor(test_session: AsyncSession) -> Empleado:
    data = EmpleadoCreate(
        codigo_empleado="EMP-ASESOR-QA", cedula="98444555", nombre_completo="Asesor Control Calidad",
        cargo="asesor posventa", fecha_ingreso=date(2024, 1, 1),
    )
    return await EmpleadoService.create_empleado(test_session, data)


@pytest_asyncio.fixture
async def orden(
    test_session: AsyncSession, cliente: Cliente, vehiculo: Vehiculo, asesor: Empleado,
) -> OrdenTrabajo:
    data = OrdenCreate(
        cliente_id=cliente.id, vehiculo_id=vehiculo.id, asesor_posventa_id=asesor.id,
        motivo_ingreso="Revision general antes de entrega", kilometraje_ingreso=20000,
        fecha_vencimiento_soat=datetime.now(timezone.utc) + timedelta(days=180),
        fecha_vencimiento_tecnomecanica=datetime.now(timezone.utc) + timedelta(days=90),
        sintomas=[{"descripcion": "Chirrido al frenar"}],
    )
    return await OrdenTrabajoService.create_orden(test_session, data)


@pytest.mark.asyncio
async def test_registrar_control_calidad_guarda_checklist(test_session: AsyncSession, orden: OrdenTrabajo):
    data = ControlCalidadCreate(
        numero_incidentes_reportados=2, numero_incidentes_resueltos=2, requiere_retrabajo=False,
        items=[
            ControlCalidadItemInput(grupo="instrumentos", item="velocimetro", resultado="ok"),
            ControlCalidadItemInput(grupo="luces", item="freno", resultado="mal"),
        ],
    )

    control = await ControlCalidadService.registrar(test_session, orden.id, data)

    assert control.orden_id == orden.id
    assert control.numero_incidentes_reportados == 2
    assert len(control.items) == 2
    resultados = {i.item: i.resultado for i in control.items}
    assert resultados["velocimetro"] == "ok"
    assert resultados["freno"] == "mal"


@pytest.mark.asyncio
async def test_registrar_dos_veces_reemplaza_checklist(test_session: AsyncSession, orden: OrdenTrabajo):
    """WHY: el checklist se reemplaza completo, no se acumula historial —
    mismo criterio que el inventario de recepción."""
    primero = ControlCalidadCreate(
        items=[ControlCalidadItemInput(grupo="instrumentos", item="velocimetro", resultado="ok")],
    )
    await ControlCalidadService.registrar(test_session, orden.id, primero)

    segundo = ControlCalidadCreate(
        items=[
            ControlCalidadItemInput(grupo="luces", item="freno", resultado="ok"),
            ControlCalidadItemInput(grupo="puertas", item="bateria", resultado="mal"),
        ],
    )
    control = await ControlCalidadService.registrar(test_session, orden.id, segundo)

    assert len(control.items) == 2
    items = {i.item for i in control.items}
    assert items == {"freno", "bateria"}  # "velocimetro" del primer registro ya no está


@pytest.mark.asyncio
async def test_registrar_actualiza_existente_no_duplica(test_session: AsyncSession, orden: OrdenTrabajo):
    await ControlCalidadService.registrar(test_session, orden.id, ControlCalidadCreate(numero_incidentes_reportados=1))
    actualizado = await ControlCalidadService.registrar(test_session, orden.id, ControlCalidadCreate(numero_incidentes_reportados=5))

    assert actualizado.numero_incidentes_reportados == 5
    encontrado = await ControlCalidadService.get_control_calidad(test_session, orden.id)
    assert encontrado.id == actualizado.id


@pytest.mark.asyncio
async def test_get_control_calidad_trae_items_sin_lazy_load(test_session: AsyncSession, orden: OrdenTrabajo):
    """WHY: get_control_calidad debe eager-cargar 'items' — accederlo aquí,
    fuera de cualquier await posterior, no debe reventar con MissingGreenlet."""
    await ControlCalidadService.registrar(
        test_session, orden.id,
        ControlCalidadCreate(items=[ControlCalidadItemInput(grupo="prueba_ruta", item="temperatura_motor", resultado="ok")]),
    )

    control = await ControlCalidadService.get_control_calidad(test_session, orden.id)

    assert control is not None
    assert len(control.items) == 1
    assert control.items[0].item == "temperatura_motor"


def test_item_grupo_invalido_rechaza():
    with pytest.raises(ValidationError, match="grupo"):
        ControlCalidadItemInput(grupo="motor", item="velocimetro", resultado="ok")


def test_item_resultado_invalido_rechaza():
    with pytest.raises(ValidationError, match="resultado"):
        ControlCalidadItemInput(grupo="instrumentos", item="velocimetro", resultado="regular")


def test_item_no_pertenece_al_grupo_rechaza():
    """WHY: 'velocimetro' es de 'instrumentos', no de 'luces'."""
    with pytest.raises(ValidationError, match="no es un ítem válido"):
        ControlCalidadItemInput(grupo="luces", item="velocimetro", resultado="ok")
