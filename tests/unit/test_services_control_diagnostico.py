"""
tests/unit/test_services_control_diagnostico.py

WHY: Tests del Control del Diagnóstico — SLA (Fase 5.4 CTI v2, RN-CDG).
     Cubre el arranque automático al pasar a 'en_diagnostico', el cálculo
     on-demand de vencido/minutos_restantes, prórrogas (máximo 2),
     confirmación (detiene el control), reasignación de técnico, y el
     gate RN-CDG-016 sobre agregar_mano_obra/servicio/producto.
"""

from __future__ import annotations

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
from src.schemas.diagnostico import AsignacionTecnicoRequest, ManoObraCotizadaCreate
from src.schemas.empleados import EmpleadoCreate
from src.schemas.ordenes_trabajo import OrdenCreate, OrdenProductoAdd, OrdenServicioAdd
from src.schemas.vehiculos import VehiculoCreate
from src.services.clientes import ClienteService
from src.services.control_diagnostico import (
    DURACION_PRORROGA_MINUTOS,
    MAX_PRORROGAS,
    TIEMPO_MAXIMO_MINUTOS,
    ControlDiagnosticoService,
)
from src.services.diagnostico import DiagnosticoService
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
        numero_identificacion="55911177", razon_social="Cliente Test CDG",
        direccion="Calle 1 #2-3", pais_id=pais_test.id, departamento_id=ciudad_test.departamento_id, ciudad_id=ciudad_test.id,
        telefono="3005556722", email="cdg@test.com",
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
        propietario_nombre=cliente.razon_social, propietario_cliente_id=cliente.id, patente="CDG123", vin="1HGCM82633A000599", motor="MTR-CDG-001",
        marca_id=marca_test.id, linea_id=linea_test.id, color_id=color_test.id, año=2020,
        clase_vehiculo_id=clase_vehiculo_test.id, tipo_carroceria_id=tipo_carroceria_test.id,
        combustible_id=combustible_test.id, kilometraje=40000,
    )
    vehiculo, _ = await VehiculoService.create_vehiculo(test_session, data)
    return vehiculo


@pytest_asyncio.fixture
async def asesor(test_session: AsyncSession) -> Empleado:
    data = EmpleadoCreate(
        codigo_empleado="EMP-ASESOR-CDG", cedula="98622333", nombre_completo="Asesor CDG",
        cargo="asesor posventa", fecha_ingreso=date(2024, 1, 1),
    )
    return await EmpleadoService.create_empleado(test_session, data)


@pytest_asyncio.fixture
async def tecnico(test_session: AsyncSession) -> Empleado:
    data = EmpleadoCreate(
        codigo_empleado="EMP-TEC-CDG", cedula="99622333", nombre_completo="Tecnico CDG",
        cargo="tecnico mecanico", fecha_ingreso=date(2024, 1, 1),
    )
    return await EmpleadoService.create_empleado(test_session, data)


@pytest_asyncio.fixture
async def tecnico_2(test_session: AsyncSession) -> Empleado:
    data = EmpleadoCreate(
        codigo_empleado="EMP-TEC2-CDG", cedula="99633444", nombre_completo="Tecnico CDG Dos",
        cargo="tecnico mecanico", fecha_ingreso=date(2024, 1, 1),
    )
    return await EmpleadoService.create_empleado(test_session, data)


@pytest_asyncio.fixture
async def jefe_taller(test_session: AsyncSession) -> Empleado:
    data = EmpleadoCreate(
        codigo_empleado="EMP-JEFE-CDG", cedula="97622333", nombre_completo="Jefe Taller CDG",
        cargo="jefe de taller", fecha_ingreso=date(2024, 1, 1),
    )
    return await EmpleadoService.create_empleado(test_session, data)


@pytest_asyncio.fixture
async def jefe_taller_inactivo(test_session: AsyncSession) -> Empleado:
    data = EmpleadoCreate(
        codigo_empleado="EMP-JEFEINA-CDG", cedula="97633444", nombre_completo="Jefe Inactivo CDG",
        cargo="jefe de taller", fecha_ingreso=date(2024, 1, 1),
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
        descripcion="Filtro de aire", unidad_medida_id=unidad_medida_test.id,
        precio_venta=Decimal("25000"), precio_compra=Decimal("15000"),
        stock_actual=10, control_stock=True,
    )
    test_session.add(producto)
    await test_session.flush()
    await test_session.refresh(producto)
    return producto


@pytest_asyncio.fixture
async def servicio_test(test_session: AsyncSession) -> Servicio:
    servicio = Servicio(
        codigo_servicio="SRV-CDG-001", nombre="Cambio de filtro",
        descripcion="Cambio de filtro de aire", categoria="mantenimiento",
        precio_mano_obra=Decimal("20000"), tiempo_estimado_horas=Decimal("0.5"),
    )
    test_session.add(servicio)
    await test_session.flush()
    await test_session.refresh(servicio)
    return servicio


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
async def orden_en_diagnostico(test_session: AsyncSession, orden_data: OrdenCreate, tecnico: Empleado):
    """WHY: orden recién asignada — DiagnosticoService.asignar_tecnico exige
    inspeccionar() primero (RN-INS-001), y al confirmar la asignación
    transiciona a 'en_diagnostico', creando el control de SLA (RN-CDG-001)."""
    orden = await OrdenTrabajoService.create_orden(test_session, orden_data)
    from src.schemas.diagnostico import InspeccionRequest
    await DiagnosticoService.inspeccionar(
        test_session, orden.id, InspeccionRequest(requiere_prueba_ruta=False),
    )
    orden = await DiagnosticoService.asignar_tecnico(
        test_session, orden.id, AsignacionTecnicoRequest(tecnico_id=tecnico.id),
    )
    return orden


# ── iniciar_control (RN-CDG-001) ────────────────────────────────────────────

@pytest.mark.asyncio
async def test_asignar_tecnico_crea_control_automaticamente(test_session: AsyncSession, orden_en_diagnostico):
    control = await ControlDiagnosticoService.get_por_orden(test_session, orden_en_diagnostico.id)
    assert control is not None
    assert control.confirmado is False
    assert control.prorrogas_autorizadas == 0


# ── calcular_estado (on-demand, sin scheduler) ──────────────────────────────

@pytest.mark.asyncio
async def test_calcular_estado_recien_iniciado_no_vencido(test_session: AsyncSession, orden_en_diagnostico):
    control = await ControlDiagnosticoService.get_por_orden(test_session, orden_en_diagnostico.id)
    calculado = ControlDiagnosticoService.calcular_estado(control)
    assert calculado["vencido"] is False
    assert calculado["minutos_restantes"] > 0
    assert calculado["prorrogas_disponibles"] == MAX_PRORROGAS


@pytest.mark.asyncio
async def test_calcular_estado_vencido_tras_tiempo_maximo(test_session: AsyncSession, orden_en_diagnostico):
    control = await ControlDiagnosticoService.get_por_orden(test_session, orden_en_diagnostico.id)
    control.fecha_inicio = datetime.now(timezone.utc) - timedelta(minutes=TIEMPO_MAXIMO_MINUTOS + 5)
    await test_session.flush()

    calculado = ControlDiagnosticoService.calcular_estado(control)
    assert calculado["vencido"] is True
    assert calculado["minutos_restantes"] == 0


@pytest.mark.asyncio
async def test_calcular_estado_confirmado_nunca_vencido(test_session: AsyncSession, orden_en_diagnostico, jefe_taller):
    control = await ControlDiagnosticoService.get_por_orden(test_session, orden_en_diagnostico.id)
    control.fecha_inicio = datetime.now(timezone.utc) - timedelta(minutes=TIEMPO_MAXIMO_MINUTOS + 5)
    await test_session.flush()
    await ControlDiagnosticoService.confirmar_finalizacion(test_session, orden_en_diagnostico.id, jefe_taller.id)

    control = await ControlDiagnosticoService.get_por_orden(test_session, orden_en_diagnostico.id)
    calculado = ControlDiagnosticoService.calcular_estado(control)
    assert calculado["vencido"] is False
    assert calculado["minutos_restantes"] is None


@pytest.mark.asyncio
async def test_calcular_estado_prorroga_extiende_limite(test_session: AsyncSession, orden_en_diagnostico, jefe_taller):
    control = await ControlDiagnosticoService.get_por_orden(test_session, orden_en_diagnostico.id)
    fecha_inicio = control.fecha_inicio.replace(tzinfo=timezone.utc)
    await ControlDiagnosticoService.autorizar_prorroga(test_session, orden_en_diagnostico.id, jefe_taller.id)

    control = await ControlDiagnosticoService.get_por_orden(test_session, orden_en_diagnostico.id)
    calculado = ControlDiagnosticoService.calcular_estado(control)
    esperado = fecha_inicio + timedelta(minutes=TIEMPO_MAXIMO_MINUTOS + DURACION_PRORROGA_MINUTOS)
    assert calculado["fecha_limite"] == esperado


# ── autorizar_prorroga (RN-CDG-004/005) ─────────────────────────────────────

@pytest.mark.asyncio
async def test_autorizar_prorroga_ok(test_session: AsyncSession, orden_en_diagnostico, jefe_taller):
    control = await ControlDiagnosticoService.autorizar_prorroga(test_session, orden_en_diagnostico.id, jefe_taller.id)
    assert control.prorrogas_autorizadas == 1
    assert len(control.prorrogas) == 1
    assert control.prorrogas[0].numero == 1
    assert control.prorrogas[0].autorizada_por_id == jefe_taller.id


@pytest.mark.asyncio
async def test_autorizar_prorroga_maximo_2_falla(test_session: AsyncSession, orden_en_diagnostico, jefe_taller):
    await ControlDiagnosticoService.autorizar_prorroga(test_session, orden_en_diagnostico.id, jefe_taller.id)
    await ControlDiagnosticoService.autorizar_prorroga(test_session, orden_en_diagnostico.id, jefe_taller.id)
    with pytest.raises(ValueError, match="RN-CDG-004/005"):
        await ControlDiagnosticoService.autorizar_prorroga(test_session, orden_en_diagnostico.id, jefe_taller.id)


@pytest.mark.asyncio
async def test_autorizar_prorroga_ya_confirmado_falla(test_session: AsyncSession, orden_en_diagnostico, jefe_taller):
    await ControlDiagnosticoService.confirmar_finalizacion(test_session, orden_en_diagnostico.id, jefe_taller.id)
    with pytest.raises(ValueError, match="ya fue confirmado"):
        await ControlDiagnosticoService.autorizar_prorroga(test_session, orden_en_diagnostico.id, jefe_taller.id)


@pytest.mark.asyncio
async def test_autorizar_prorroga_empleado_inactivo_falla(
    test_session: AsyncSession, orden_en_diagnostico, jefe_taller_inactivo,
):
    with pytest.raises(ValueError, match="inactivo"):
        await ControlDiagnosticoService.autorizar_prorroga(test_session, orden_en_diagnostico.id, jefe_taller_inactivo.id)


@pytest.mark.asyncio
async def test_autorizar_prorroga_sin_control_falla(test_session: AsyncSession, orden_data, jefe_taller):
    orden = await OrdenTrabajoService.create_orden(test_session, orden_data)
    with pytest.raises(ValueError, match="no tiene control de diagnóstico"):
        await ControlDiagnosticoService.autorizar_prorroga(test_session, orden.id, jefe_taller.id)


# ── confirmar_finalizacion (RN-CDG-009/016) ─────────────────────────────────

@pytest.mark.asyncio
async def test_confirmar_finalizacion_ok(test_session: AsyncSession, orden_en_diagnostico, jefe_taller):
    control = await ControlDiagnosticoService.confirmar_finalizacion(test_session, orden_en_diagnostico.id, jefe_taller.id)
    assert control.confirmado is True
    assert control.confirmado_por_id == jefe_taller.id
    assert control.fecha_confirmacion is not None


@pytest.mark.asyncio
async def test_confirmar_finalizacion_dos_veces_falla(test_session: AsyncSession, orden_en_diagnostico, jefe_taller):
    await ControlDiagnosticoService.confirmar_finalizacion(test_session, orden_en_diagnostico.id, jefe_taller.id)
    with pytest.raises(ValueError, match="ya fue confirmado"):
        await ControlDiagnosticoService.confirmar_finalizacion(test_session, orden_en_diagnostico.id, jefe_taller.id)


@pytest.mark.asyncio
async def test_esta_confirmado_refleja_estado(test_session: AsyncSession, orden_en_diagnostico, jefe_taller):
    assert await ControlDiagnosticoService.esta_confirmado(test_session, orden_en_diagnostico.id) is False
    await ControlDiagnosticoService.confirmar_finalizacion(test_session, orden_en_diagnostico.id, jefe_taller.id)
    assert await ControlDiagnosticoService.esta_confirmado(test_session, orden_en_diagnostico.id) is True


@pytest.mark.asyncio
async def test_esta_confirmado_false_sin_control(test_session: AsyncSession, orden_data):
    orden = await OrdenTrabajoService.create_orden(test_session, orden_data)
    assert await ControlDiagnosticoService.esta_confirmado(test_session, orden.id) is False


# ── reasignar_tecnico (RN-CDG-014/015) ──────────────────────────────────────

@pytest.mark.asyncio
async def test_reasignar_tecnico_ok(test_session: AsyncSession, orden_en_diagnostico, tecnico, tecnico_2):
    orden = await ControlDiagnosticoService.reasignar_tecnico(
        test_session, orden_en_diagnostico.id, tecnico_2.id, motivo="Tecnico original de vacaciones",
    )
    assert orden.tecnico_id == tecnico_2.id

    historial = await ControlDiagnosticoService.listar_reasignaciones(test_session, orden_en_diagnostico.id)
    assert len(historial) == 1
    assert historial[0].tecnico_anterior_id == tecnico.id
    assert historial[0].tecnico_nuevo_id == tecnico_2.id


@pytest.mark.asyncio
async def test_reasignar_tecnico_fuera_de_en_diagnostico_falla(test_session: AsyncSession, orden_data, tecnico_2):
    orden = await OrdenTrabajoService.create_orden(test_session, orden_data)
    with pytest.raises(ValueError, match="RN-CDG-014"):
        await ControlDiagnosticoService.reasignar_tecnico(test_session, orden.id, tecnico_2.id, motivo=None)


@pytest.mark.asyncio
async def test_reasignar_tecnico_diagnostico_confirmado_falla(
    test_session: AsyncSession, orden_en_diagnostico, jefe_taller, tecnico_2,
):
    await ControlDiagnosticoService.confirmar_finalizacion(test_session, orden_en_diagnostico.id, jefe_taller.id)
    with pytest.raises(ValueError, match="ya fue confirmado"):
        await ControlDiagnosticoService.reasignar_tecnico(test_session, orden_en_diagnostico.id, tecnico_2.id, motivo=None)


@pytest.mark.asyncio
async def test_reasignar_tecnico_inactivo_falla(test_session: AsyncSession, orden_en_diagnostico, jefe_taller_inactivo):
    with pytest.raises(ValueError, match="inactivo"):
        await ControlDiagnosticoService.reasignar_tecnico(
            test_session, orden_en_diagnostico.id, jefe_taller_inactivo.id, motivo=None,
        )


# ── Gate RN-CDG-016 sobre el presupuesto ────────────────────────────────────

@pytest.mark.asyncio
async def test_agregar_mano_obra_en_diagnostico_sin_confirmar_falla(test_session: AsyncSession, orden_en_diagnostico):
    with pytest.raises(ValueError, match="RN-CDG-016"):
        await DiagnosticoService.agregar_mano_obra(
            test_session, orden_en_diagnostico.id,
            ManoObraCotizadaCreate(descripcion="Cambio de filtro", valor_final_aplicado=Decimal("20000")),
        )


@pytest.mark.asyncio
async def test_agregar_mano_obra_en_diagnostico_confirmado_ok(
    test_session: AsyncSession, orden_en_diagnostico, jefe_taller,
):
    await ControlDiagnosticoService.confirmar_finalizacion(test_session, orden_en_diagnostico.id, jefe_taller.id)
    mano_obra = await DiagnosticoService.agregar_mano_obra(
        test_session, orden_en_diagnostico.id,
        ManoObraCotizadaCreate(descripcion="Cambio de filtro", valor_final_aplicado=Decimal("20000")),
    )
    assert mano_obra.id is not None


@pytest.mark.asyncio
async def test_agregar_servicio_en_diagnostico_sin_confirmar_falla(
    test_session: AsyncSession, orden_en_diagnostico, servicio_test: Servicio,
):
    with pytest.raises(ValueError, match="RN-CDG-016"):
        await OrdenTrabajoService.agregar_servicio(
            test_session, orden_en_diagnostico.id, OrdenServicioAdd(servicio_id=servicio_test.id),
        )


@pytest.mark.asyncio
async def test_agregar_producto_en_diagnostico_sin_confirmar_falla(
    test_session: AsyncSession, orden_en_diagnostico, producto_test: Producto,
):
    with pytest.raises(ValueError, match="RN-CDG-016"):
        await OrdenTrabajoService.agregar_producto(
            test_session, orden_en_diagnostico.id, OrdenProductoAdd(producto_id=producto_test.id, cantidad=Decimal("1")),
        )


@pytest.mark.asyncio
async def test_agregar_producto_estado_abierta_no_requiere_confirmacion(
    test_session: AsyncSession, orden_data, producto_test: Producto,
):
    """WHY: el gate RN-CDG-016 solo aplica en 'en_diagnostico' — en 'abierta'
    (sin control de SLA todavía) el flujo existente sigue igual."""
    orden = await OrdenTrabajoService.create_orden(test_session, orden_data)
    resultado = await OrdenTrabajoService.agregar_producto(
        test_session, orden.id, OrdenProductoAdd(producto_id=producto_test.id, cantidad=Decimal("1")),
    )
    assert resultado is not None
