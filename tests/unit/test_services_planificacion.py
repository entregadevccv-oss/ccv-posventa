"""
tests/unit/test_services_planificacion.py

WHY: Tests de asignación de ejecutor por línea (Fase 9 CTI v2, RN-PLA) —
     PlanificacionService y el gate RN-PLA-014 en
     OrdenTrabajoService.cambiar_estado (transición 'aprobada' ->
     'en_reparacion', que en este alcance incremental representa "generar
     la Orden de Trabajo").
"""

from __future__ import annotations

import uuid
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.catalogos import (
    ClaseVehiculo, Combustible, Ciudad, Color, Linea, Marca, Pais, TipoCarroceria,
    TipoIdentificacion, TipoPersona,
)
from src.models.clientes import Cliente
from src.models.empleados import Empleado
from src.models.productos import Producto
from src.models.servicios import Servicio
from src.models.vehiculos import Vehiculo
from src.schemas.clientes import ClienteCreate
from src.schemas.cotizacion import LineaAprobacion
from src.schemas.diagnostico import ManoObraCotizadaCreate
from src.schemas.empleados import EmpleadoCreate
from src.schemas.ordenes_trabajo import OrdenCreate, OrdenProductoAdd, OrdenServicioAdd
from src.schemas.vehiculos import VehiculoCreate
from src.services.clientes import ClienteService
from src.services.control_diagnostico import ControlDiagnosticoService
from src.services.cotizacion import CotizacionService
from src.services.diagnostico import DiagnosticoService
from src.services.empleados import EmpleadoService
from src.services.ordenes_trabajo import OrdenTrabajoService
from src.services.planificacion import PlanificacionService
from src.services.vehiculos import VehiculoService


@pytest_asyncio.fixture
async def cliente(
    test_session: AsyncSession, tipo_persona_natural: TipoPersona,
    tipo_identificacion_cc: TipoIdentificacion, ciudad_test: Ciudad,
    pais_test: Pais,
) -> Cliente:
    data = ClienteCreate(
        tipo_persona_id=tipo_persona_natural.id, tipo_identificacion_id=tipo_identificacion_cc.id,
        numero_identificacion="55522233", razon_social="Cliente Test Planificacion",
        direccion="Calle 1 #2-3", pais_id=pais_test.id, departamento_id=ciudad_test.departamento_id, ciudad_id=ciudad_test.id,
        telefono="3005556688", email="planificacion@test.com",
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
        propietario_nombre=cliente.razon_social, propietario_cliente_id=cliente.id, patente="PLA123", vin="1HGCM82633A000199", motor="MTR-PLA-001",
        marca_id=marca_test.id, linea_id=linea_test.id, color_id=color_test.id, año=2020,
        clase_vehiculo_id=clase_vehiculo_test.id, tipo_carroceria_id=tipo_carroceria_test.id,
        combustible_id=combustible_test.id, kilometraje=40000,
    )
    vehiculo, _ = await VehiculoService.create_vehiculo(test_session, data)
    return vehiculo


@pytest_asyncio.fixture
async def asesor(test_session: AsyncSession) -> Empleado:
    data = EmpleadoCreate(
        codigo_empleado="EMP-ASESOR-PLA", cedula="98222333", nombre_completo="Asesor Planificacion",
        cargo="asesor posventa", fecha_ingreso=date(2024, 1, 1),
    )
    return await EmpleadoService.create_empleado(test_session, data)


@pytest_asyncio.fixture
async def tecnico(test_session: AsyncSession) -> Empleado:
    data = EmpleadoCreate(
        codigo_empleado="EMP-TEC-PLA", cedula="99222333", nombre_completo="Tecnico Planificacion",
        cargo="tecnico mecanico", fecha_ingreso=date(2024, 1, 1),
    )
    return await EmpleadoService.create_empleado(test_session, data)


@pytest_asyncio.fixture
async def ejecutor_externo(test_session: AsyncSession) -> Empleado:
    data = EmpleadoCreate(
        codigo_empleado="EMP-EXT-PLA", cedula="99333444", nombre_completo="Tecnico Externo Planificacion",
        cargo="tecnico externo", fecha_ingreso=date(2024, 1, 1), tipo_tecnico="externo",
        especialidades="Latoneria y pintura",
    )
    return await EmpleadoService.create_empleado(test_session, data)


@pytest_asyncio.fixture
async def ejecutor_inactivo(test_session: AsyncSession) -> Empleado:
    data = EmpleadoCreate(
        codigo_empleado="EMP-INA-PLA", cedula="99444555", nombre_completo="Tecnico Inactivo Planificacion",
        cargo="tecnico mecanico", fecha_ingreso=date(2024, 1, 1),
    )
    empleado = await EmpleadoService.create_empleado(test_session, data)
    empleado.activo = False
    await test_session.flush()
    return empleado


@pytest_asyncio.fixture
async def producto_test(
    test_session: AsyncSession, linea_producto_test, tipo_producto_test, unidad_medida_test,
) -> Producto:
    producto = Producto(
        linea_producto_id=linea_producto_test.id, tipo_producto_id=tipo_producto_test.id,
        descripcion="Pastillas de freno delanteras", unidad_medida_id=unidad_medida_test.id,
        precio_venta=Decimal("60000"), precio_compra=Decimal("35000"),
        stock_actual=10, control_stock=True,
    )
    test_session.add(producto)
    await test_session.flush()
    await test_session.refresh(producto)
    return producto


@pytest_asyncio.fixture
async def servicio_test(test_session: AsyncSession) -> Servicio:
    servicio = Servicio(
        codigo_servicio="SRV-PLA-001", nombre="Cambio de aceite",
        descripcion="Cambio de aceite y filtro", categoria="mantenimiento",
        precio_mano_obra=Decimal("50000"), tiempo_estimado_horas=Decimal("1.0"),
    )
    test_session.add(servicio)
    await test_session.flush()
    await test_session.refresh(servicio)
    return servicio


async def _asignar_tecnico_directo(session: AsyncSession, orden_id: uuid.UUID, tecnico_id: uuid.UUID) -> None:
    orden = await OrdenTrabajoService.get_by_id(session, orden_id)
    orden.tecnico_id = tecnico_id
    await session.flush()


@pytest_asyncio.fixture
async def orden_data(cliente: Cliente, vehiculo: Vehiculo, asesor: Empleado) -> OrdenCreate:
    return OrdenCreate(
        cliente_id=cliente.id, vehiculo_id=vehiculo.id, asesor_posventa_id=asesor.id,
        motivo_ingreso="Revision general", kilometraje_ingreso=40000,
        fecha_vencimiento_soat=datetime.now(timezone.utc) + timedelta(days=180),
        fecha_vencimiento_tecnomecanica=datetime.now(timezone.utc) + timedelta(days=90),
        sintomas=[{"descripcion": "Revision de rutina"}],
    )


@pytest_asyncio.fixture
async def orden_aprobada(
    test_session: AsyncSession, orden_data: OrdenCreate, tecnico: Empleado,
    producto_test: Producto, servicio_test: Servicio,
):
    """WHY: orden con mano de obra + servicio + repuesto, todo aprobado por
    el cliente (estado 'aprobada') — el punto de partida real para asignar
    ejecutores (RN-PLA-001)."""
    orden = await OrdenTrabajoService.create_orden(test_session, orden_data)
    await _asignar_tecnico_directo(test_session, orden.id, tecnico.id)
    await OrdenTrabajoService.cambiar_estado(test_session, orden.id, "en_diagnostico")
    # WHY (Fase 5.4, RN-CDG-016): agregar mano de obra/servicios/repuestos
    # ahora exige que el diagnóstico esté confirmado.
    await ControlDiagnosticoService.confirmar_finalizacion(test_session, orden.id, tecnico.id)

    await DiagnosticoService.agregar_mano_obra(
        test_session, orden.id,
        ManoObraCotizadaCreate(descripcion="Diagnostico general", valor_final_aplicado=Decimal("50000")),
    )
    await OrdenTrabajoService.agregar_servicio(
        test_session, orden.id, OrdenServicioAdd(servicio_id=servicio_test.id),
    )
    await OrdenTrabajoService.agregar_producto(
        test_session, orden.id, OrdenProductoAdd(producto_id=producto_test.id, cantidad=Decimal("2")),
    )
    await OrdenTrabajoService.consolidar_presupuesto(test_session, orden.id)
    await OrdenTrabajoService.cambiar_estado(test_session, orden.id, "pendiente_aprobacion")

    orden = await OrdenTrabajoService.get_by_id(test_session, orden.id)
    token_obj = await CotizacionService.generar_token(test_session, orden.id)
    await CotizacionService.confirmar_cotizacion(
        test_session, token_obj.token,
        [
            LineaAprobacion(tipo="mano_obra", id=orden.mano_obra_cotizada[0].id, aprobado=True),
            LineaAprobacion(tipo="servicio", id=orden.servicios[0].id, aprobado=True),
            LineaAprobacion(tipo="producto", id=orden.productos[0].id, aprobado=True),
        ],
    )
    return await OrdenTrabajoService.get_by_id(test_session, orden.id)


# ── asignar_ejecutor_mano_obra / asignar_ejecutor_servicio ─────────────────

@pytest.mark.asyncio
async def test_asignar_ejecutor_mano_obra_ok(test_session: AsyncSession, orden_aprobada, tecnico: Empleado):
    mo_id = orden_aprobada.mano_obra_cotizada[0].id
    mano_obra = await PlanificacionService.asignar_ejecutor_mano_obra(
        test_session, orden_aprobada.id, mo_id, tecnico.id
    )
    assert mano_obra.ejecutor_id == tecnico.id


@pytest.mark.asyncio
async def test_asignar_ejecutor_servicio_ok(
    test_session: AsyncSession, orden_aprobada, ejecutor_externo: Empleado,
):
    servicio_id = orden_aprobada.servicios[0].id
    servicio = await PlanificacionService.asignar_ejecutor_servicio(
        test_session, orden_aprobada.id, servicio_id, ejecutor_externo.id
    )
    assert servicio.ejecutor_id == ejecutor_externo.id


@pytest.mark.asyncio
async def test_asignar_ejecutor_fuera_de_aprobada_falla(
    test_session: AsyncSession, orden_data: OrdenCreate, tecnico: Empleado,
):
    orden = await OrdenTrabajoService.create_orden(test_session, orden_data)
    with pytest.raises(ValueError, match="RN-PLA-001"):
        await PlanificacionService.asignar_ejecutor_mano_obra(
            test_session, orden.id, uuid.uuid4(), tecnico.id
        )


@pytest.mark.asyncio
async def test_asignar_ejecutor_linea_no_aprobada_falla(
    test_session: AsyncSession, orden_aprobada, tecnico: Empleado,
):
    """WHY: el producto no se incluyó en confirmar_cotizacion como
    aprobado=False en esta suite, así que se fuerza aquí directamente para
    probar RN-PLA-009 sin depender de otro fixture — cualquier línea con
    aprobado_cliente != True debe bloquear la asignación de ejecutor."""
    servicio = orden_aprobada.servicios[0]
    servicio.aprobado_cliente = False
    await test_session.flush()

    with pytest.raises(ValueError, match="RN-PLA-009"):
        await PlanificacionService.asignar_ejecutor_servicio(
            test_session, orden_aprobada.id, servicio.id, tecnico.id
        )


@pytest.mark.asyncio
async def test_asignar_ejecutor_id_invalido_falla(test_session: AsyncSession, orden_aprobada):
    mo_id = orden_aprobada.mano_obra_cotizada[0].id
    with pytest.raises(ValueError, match="no encontrado"):
        await PlanificacionService.asignar_ejecutor_mano_obra(
            test_session, orden_aprobada.id, mo_id, uuid.uuid4()
        )


@pytest.mark.asyncio
async def test_asignar_ejecutor_empleado_inactivo_falla(
    test_session: AsyncSession, orden_aprobada, ejecutor_inactivo: Empleado,
):
    mo_id = orden_aprobada.mano_obra_cotizada[0].id
    with pytest.raises(ValueError, match="inactivo"):
        await PlanificacionService.asignar_ejecutor_mano_obra(
            test_session, orden_aprobada.id, mo_id, ejecutor_inactivo.id
        )


@pytest.mark.asyncio
async def test_asignar_ejecutor_mano_obra_ajena_a_la_orden_falla(
    test_session: AsyncSession, orden_aprobada, tecnico: Empleado,
):
    with pytest.raises(ValueError, match="no encontrada"):
        await PlanificacionService.asignar_ejecutor_mano_obra(
            test_session, orden_aprobada.id, uuid.uuid4(), tecnico.id
        )


# ── Gate RN-PLA-014 en OrdenTrabajoService.cambiar_estado ──────────────────

@pytest.mark.asyncio
async def test_cambiar_estado_en_reparacion_sin_ejecutor_falla(
    test_session: AsyncSession, orden_aprobada,
):
    with pytest.raises(ValueError, match="RN-PLA-014"):
        await OrdenTrabajoService.cambiar_estado(test_session, orden_aprobada.id, "en_reparacion")


@pytest.mark.asyncio
async def test_cambiar_estado_en_reparacion_con_ejecutores_ok(
    test_session: AsyncSession, orden_aprobada, tecnico: Empleado, ejecutor_externo: Empleado,
):
    await PlanificacionService.asignar_ejecutor_mano_obra(
        test_session, orden_aprobada.id, orden_aprobada.mano_obra_cotizada[0].id, tecnico.id
    )
    await PlanificacionService.asignar_ejecutor_servicio(
        test_session, orden_aprobada.id, orden_aprobada.servicios[0].id, ejecutor_externo.id
    )

    orden = await OrdenTrabajoService.cambiar_estado(test_session, orden_aprobada.id, "en_reparacion")
    assert orden.estado == "en_reparacion"


@pytest.mark.asyncio
async def test_cambiar_estado_en_reparacion_ignora_lineas_rechazadas(
    test_session: AsyncSession, orden_aprobada, tecnico: Empleado,
):
    """WHY: una línea rechazada por el cliente (aprobado_cliente=False) no
    necesita ejecutor — RN-PLA-014 solo exige ejecutor en las líneas
    aprobadas. Aquí se rechaza el servicio y solo se asigna ejecutor a la
    mano de obra para confirmar que la transición no queda bloqueada por
    la línea rechazada."""
    servicio = orden_aprobada.servicios[0]
    servicio.aprobado_cliente = False
    await test_session.flush()

    await PlanificacionService.asignar_ejecutor_mano_obra(
        test_session, orden_aprobada.id, orden_aprobada.mano_obra_cotizada[0].id, tecnico.id
    )

    orden = await OrdenTrabajoService.cambiar_estado(test_session, orden_aprobada.id, "en_reparacion")
    assert orden.estado == "en_reparacion"
