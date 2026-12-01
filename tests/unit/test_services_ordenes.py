"""
tests/unit/test_services_ordenes.py

WHY: Tests para el servicio de órdenes de trabajo — máquina de estados, CRUD y totales.
"""

from __future__ import annotations

import uuid
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

import pytest
import pytest_asyncio
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.catalogos import (
    Aseguradora,
    Ciudad,
    ClaseVehiculo,
    Color,
    Combustible,
    Linea,
    Marca,
    Pais,
    TipoCarroceria,
    TipoIdentificacion,
    TipoPersona,
)
from src.models.clientes import Cliente
from src.models.empleados import Empleado
from src.models.productos import Producto
from src.models.recepcion import SintomaSolicitud
from src.models.terceros import TipoRelacion, VehiculoTerceroRelacion
from src.models.vehiculos import Vehiculo
from src.schemas.clientes import ClienteCreate
from src.schemas.common import PaginationParams
from src.schemas.constancia import ConstanciaReparacionCreate
from src.schemas.control_calidad import ControlCalidadCreate
from src.schemas.diagnostico import ManoObraCotizadaCreate
from src.schemas.empleados import EmpleadoCreate
from src.schemas.ordenes_trabajo import OrdenCreate, OrdenProductoAdd
from src.schemas.vehiculos import VehiculoCreate
from src.services.clientes import ClienteService
from src.services.constancia import ConstanciaService
from src.services.control_calidad import ControlCalidadService
from src.services.control_diagnostico import ControlDiagnosticoService
from src.services.diagnostico import DiagnosticoService
from src.services.empleados import EmpleadoService
from src.services.ordenes_trabajo import OrdenTrabajoService
from src.services.vehiculos import VehiculoService


@pytest_asyncio.fixture
async def cliente(
    test_session: AsyncSession,
    tipo_persona_natural: TipoPersona,
    tipo_identificacion_cc: TipoIdentificacion,
    ciudad_test: Ciudad,
    pais_test: Pais,
) -> Cliente:
    data = ClienteCreate(
        tipo_persona_id=tipo_persona_natural.id,
        tipo_identificacion_id=tipo_identificacion_cc.id,
        numero_identificacion="22222222",
        razon_social="Cliente Test Órdenes",
        direccion="Calle 1 #2-3",
        pais_id=pais_test.id,
        departamento_id=ciudad_test.departamento_id,
        ciudad_id=ciudad_test.id,
        telefono="3001111111",
        email="ordenes@test.com",
    )
    cliente, _ = await ClienteService.create_cliente(test_session, data)
    return cliente


@pytest_asyncio.fixture
async def vehiculo(
    test_session: AsyncSession,
    cliente: Cliente,
    marca_test: Marca,
    linea_test: Linea,
    color_test: Color,
    clase_vehiculo_test: ClaseVehiculo, tipo_carroceria_test: TipoCarroceria,
    combustible_test: Combustible,
) -> Vehiculo:
    data = VehiculoCreate(
        propietario_nombre=cliente.razon_social,
        propietario_cliente_id=cliente.id,
        patente="ORD123",
        vin="1HGCM82633A000001",
        motor="MTR-ORD-001",
        marca_id=marca_test.id,
        linea_id=linea_test.id,
        color_id=color_test.id,
        año=2019,
        clase_vehiculo_id=clase_vehiculo_test.id,

        tipo_carroceria_id=tipo_carroceria_test.id,

        combustible_id=combustible_test.id,
        kilometraje=60000,
    )
    vehiculo, _ = await VehiculoService.create_vehiculo(test_session, data)
    return vehiculo


@pytest_asyncio.fixture
async def asesor(test_session: AsyncSession) -> Empleado:
    data = EmpleadoCreate(
        codigo_empleado="EMP-ASESOR",
        cedula="98765432",
        nombre_completo="Asesor Test",
        cargo="asesor posventa",
        fecha_ingreso=date(2024, 1, 1),
    )
    return await EmpleadoService.create_empleado(test_session, data)


@pytest_asyncio.fixture
async def tecnico(test_session: AsyncSession) -> Empleado:
    data = EmpleadoCreate(
        codigo_empleado="EMP-TEC-ORD",
        cedula="99999998",
        nombre_completo="Técnico Test Órdenes",
        cargo="tecnico mecanico",
        fecha_ingreso=date(2024, 1, 1),
    )
    return await EmpleadoService.create_empleado(test_session, data)


@pytest_asyncio.fixture
async def producto_test(
    test_session: AsyncSession, linea_producto_test, tipo_producto_test, unidad_medida_test,
) -> Producto:
    producto = Producto(
        linea_producto_id=linea_producto_test.id,
        tipo_producto_id=tipo_producto_test.id,
        descripcion="Pastillas de freno delanteras",
        unidad_medida_id=unidad_medida_test.id,
        precio_venta=Decimal("80000"),
        stock_actual=10,
    )
    test_session.add(producto)
    await test_session.flush()
    await test_session.refresh(producto)
    return producto


async def _asignar_tecnico_directo(session: AsyncSession, orden_id: uuid.UUID, tecnico_id: uuid.UUID) -> None:
    """WHY: helper de test — simula que la orden ya paso por la inspeccion
    (Fase 4, RN-INS-007) sin repetir el flujo completo de asignar_tecnico
    en tests que solo verifican transiciones posteriores a en_diagnostico."""
    orden = await OrdenTrabajoService.get_by_id(session, orden_id)
    orden.tecnico_id = tecnico_id
    await session.flush()


@pytest_asyncio.fixture
async def orden_data(cliente: Cliente, vehiculo: Vehiculo, asesor: Empleado) -> OrdenCreate:
    return OrdenCreate(
        cliente_id=cliente.id,
        vehiculo_id=vehiculo.id,
        asesor_posventa_id=asesor.id,
        motivo_ingreso="Revisión general y cambio de aceite",
        kilometraje_ingreso=60000,
        fecha_vencimiento_soat=datetime.now(timezone.utc) + timedelta(days=180),
        fecha_vencimiento_tecnomecanica=datetime.now(timezone.utc) + timedelta(days=90),
        sintomas=[{"descripcion": "Ruido en el motor al frenar"}],
    )


# ── CRUD básico ─────────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_create_orden(test_session: AsyncSession, orden_data: OrdenCreate):
    orden = await OrdenTrabajoService.create_orden(test_session, orden_data)

    assert orden.id is not None
    assert orden.numero_orden is not None
    assert orden.numero_orden.startswith("ORD-")
    assert orden.estado == "abierta"
    assert orden.motivo_ingreso == "Revisión general y cambio de aceite"


@pytest.mark.asyncio
async def test_get_by_id(test_session: AsyncSession, orden_data: OrdenCreate):
    orden = await OrdenTrabajoService.create_orden(test_session, orden_data)
    found = await OrdenTrabajoService.get_by_id(test_session, orden.id)

    assert found is not None
    assert found.id == orden.id


@pytest.mark.asyncio
async def test_get_by_numero(test_session: AsyncSession, orden_data: OrdenCreate):
    orden = await OrdenTrabajoService.create_orden(test_session, orden_data)
    found = await OrdenTrabajoService.get_by_numero(test_session, orden.numero_orden)

    assert found is not None
    assert found.id == orden.id


@pytest.mark.asyncio
async def test_list_ordenes(test_session: AsyncSession, orden_data: OrdenCreate):
    await OrdenTrabajoService.create_orden(test_session, orden_data)

    pagination = PaginationParams(page=1, per_page=10)
    ordenes, total = await OrdenTrabajoService.list_ordenes(test_session, pagination)

    assert total == 1
    assert len(ordenes) == 1


@pytest.mark.asyncio
async def test_list_ordenes_incluye_placa_y_cliente(
    test_session: AsyncSession, orden_data: OrdenCreate, vehiculo: Vehiculo, cliente: Cliente,
):
    await OrdenTrabajoService.create_orden(test_session, orden_data)

    pagination = PaginationParams(page=1, per_page=10)
    ordenes, _ = await OrdenTrabajoService.list_ordenes(test_session, pagination)

    assert ordenes[0].vehiculo.patente == vehiculo.patente
    assert ordenes[0].cliente.razon_social == cliente.razon_social


@pytest.mark.asyncio
async def test_list_ordenes_busqueda_por_placa(
    test_session: AsyncSession, orden_data: OrdenCreate, vehiculo: Vehiculo,
):
    await OrdenTrabajoService.create_orden(test_session, orden_data)

    pagination = PaginationParams(page=1, per_page=10)
    ordenes, total = await OrdenTrabajoService.list_ordenes(
        test_session, pagination, q=vehiculo.patente.lower(),
    )

    assert total == 1
    assert ordenes[0].vehiculo_id == vehiculo.id


@pytest.mark.asyncio
async def test_list_ordenes_busqueda_por_cliente(
    test_session: AsyncSession, orden_data: OrdenCreate, cliente: Cliente,
):
    await OrdenTrabajoService.create_orden(test_session, orden_data)

    pagination = PaginationParams(page=1, per_page=10)
    # WHY: substring en ASCII a propósito — SQLite LOWER() no acentua
    # unicode (a diferencia de Postgres en prod), "Órdenes" con tilde
    # daría un falso negativo aquí por el mismatch de mayúscula acentuada.
    ordenes, total = await OrdenTrabajoService.list_ordenes(test_session, pagination, q="cliente test")

    assert total == 1
    assert ordenes[0].cliente_id == cliente.id


@pytest.mark.asyncio
async def test_list_ordenes_busqueda_sin_coincidencias(test_session: AsyncSession, orden_data: OrdenCreate):
    await OrdenTrabajoService.create_orden(test_session, orden_data)

    pagination = PaginationParams(page=1, per_page=10)
    ordenes, total = await OrdenTrabajoService.list_ordenes(test_session, pagination, q="no-existe-xyz")

    assert total == 0
    assert ordenes == []


@pytest.mark.asyncio
async def test_get_ordenes_activas(test_session: AsyncSession, orden_data: OrdenCreate):
    await OrdenTrabajoService.create_orden(test_session, orden_data)

    activas = await OrdenTrabajoService.get_ordenes_activas(test_session)
    assert len(activas) == 1


# ── Máquina de estados (tabla oficial CTI, sección 6) ───────────────────────


@pytest.mark.asyncio
async def test_transicion_abierta_a_en_diagnostico(
    test_session: AsyncSession, orden_data: OrdenCreate, tecnico: Empleado
):
    orden = await OrdenTrabajoService.create_orden(test_session, orden_data)
    await _asignar_tecnico_directo(test_session, orden.id, tecnico.id)

    actualizada = await OrdenTrabajoService.cambiar_estado(
        test_session, orden.id, "en_diagnostico"
    )

    assert actualizada is not None
    assert actualizada.estado == "en_diagnostico"


@pytest.mark.asyncio
async def test_transicion_a_en_diagnostico_sin_tecnico_rechaza(
    test_session: AsyncSession, orden_data: OrdenCreate
):
    """RN-INS-007: el atajo generico de cambio de estado no puede saltar la inspeccion."""
    orden = await OrdenTrabajoService.create_orden(test_session, orden_data)

    with pytest.raises(ValueError, match="RN-INS-007"):
        await OrdenTrabajoService.cambiar_estado(test_session, orden.id, "en_diagnostico")


@pytest.mark.asyncio
async def test_transicion_invalida_raises(test_session: AsyncSession, orden_data: OrdenCreate):
    orden = await OrdenTrabajoService.create_orden(test_session, orden_data)

    with pytest.raises(ValueError, match="No se puede cambiar"):
        await OrdenTrabajoService.cambiar_estado(test_session, orden.id, "cerrada")


@pytest.mark.asyncio
async def test_transicion_a_cancelada(test_session: AsyncSession, orden_data: OrdenCreate):
    orden = await OrdenTrabajoService.create_orden(test_session, orden_data)

    cancelada = await OrdenTrabajoService.cambiar_estado(test_session, orden.id, "cancelada")
    assert cancelada.estado == "cancelada"

    with pytest.raises(ValueError, match="No se puede cambiar"):
        await OrdenTrabajoService.cambiar_estado(test_session, orden.id, "en_diagnostico")


@pytest.mark.asyncio
async def test_flujo_rechazado_hasta_cerrada(
    test_session: AsyncSession, orden_data: OrdenCreate, tecnico: Empleado
):
    orden = await OrdenTrabajoService.create_orden(test_session, orden_data)
    await _asignar_tecnico_directo(test_session, orden.id, tecnico.id)

    for estado in ("en_diagnostico", "pendiente_aprobacion", "rechazada", "cerrada"):
        actualizada = await OrdenTrabajoService.cambiar_estado(test_session, orden.id, estado)

    assert actualizada.estado == "cerrada"


@pytest.mark.asyncio
async def test_flujo_completo_hasta_cerrada(
    test_session: AsyncSession, orden_data: OrdenCreate, tecnico: Empleado
):
    orden = await OrdenTrabajoService.create_orden(test_session, orden_data)
    await _asignar_tecnico_directo(test_session, orden.id, tecnico.id)

    for estado in (
        "en_diagnostico",
        "pendiente_aprobacion",
        "aprobada",
        "en_reparacion",
    ):
        await OrdenTrabajoService.cambiar_estado(test_session, orden.id, estado)

    listo = await OrdenTrabajoService.cambiar_estado(test_session, orden.id, "control_calidad")
    # WHY (Fase 12, alcance acordado): 'lista_entrega' exige un Control de
    # Calidad registrado con requiere_retrabajo=False.
    await ControlCalidadService.registrar(test_session, orden.id, ControlCalidadCreate(requiere_retrabajo=False))
    listo = await OrdenTrabajoService.cambiar_estado(test_session, orden.id, "lista_entrega")
    assert listo.fecha_completada is not None

    # WHY (Fase 12, alcance acordado): 'entregada' exige una Constancia de
    # Reparación registrada.
    await ConstanciaService.registrar(test_session, orden.id, ConstanciaReparacionCreate())
    entregada = await OrdenTrabajoService.cambiar_estado(test_session, orden.id, "entregada")
    assert entregada.fecha_entrega is not None

    cerrada = await OrdenTrabajoService.cambiar_estado(test_session, orden.id, "cerrada")
    assert cerrada.estado == "cerrada"


@pytest.mark.asyncio
async def test_pendiente_repuestos_bloquea_y_libera_trabajo(
    test_session: AsyncSession, orden_data: OrdenCreate, tecnico: Empleado
):
    orden = await OrdenTrabajoService.create_orden(test_session, orden_data)
    await _asignar_tecnico_directo(test_session, orden.id, tecnico.id)

    for estado in (
        "en_diagnostico",
        "pendiente_aprobacion",
        "aprobada",
        "en_reparacion",
    ):
        await OrdenTrabajoService.cambiar_estado(test_session, orden.id, estado)

    pendiente = await OrdenTrabajoService.cambiar_estado(test_session, orden.id, "pendiente_repuestos")
    assert pendiente.bloqueo_trabajo is True

    reanudada = await OrdenTrabajoService.cambiar_estado(test_session, orden.id, "en_reparacion")
    assert reanudada.bloqueo_trabajo is False
    assert reanudada.fecha_inicio is not None


@pytest.mark.asyncio
async def test_estado_terminal_no_transiciona(
    test_session: AsyncSession, orden_data: OrdenCreate, tecnico: Empleado
):
    orden = await OrdenTrabajoService.create_orden(test_session, orden_data)
    await _asignar_tecnico_directo(test_session, orden.id, tecnico.id)

    for estado in (
        "en_diagnostico",
        "pendiente_aprobacion",
        "aprobada",
        "en_reparacion",
        "control_calidad",
        "lista_entrega",
        "entregada",
        "cerrada",
    ):
        # WHY (Fase 12, alcance acordado): sembrar los registros que ahora
        # exige el gate justo antes de la transición que los necesita.
        if estado == "lista_entrega":
            await ControlCalidadService.registrar(test_session, orden.id, ControlCalidadCreate(requiere_retrabajo=False))
        elif estado == "entregada":
            await ConstanciaService.registrar(test_session, orden.id, ConstanciaReparacionCreate())
        await OrdenTrabajoService.cambiar_estado(test_session, orden.id, estado)

    with pytest.raises(ValueError, match="No se puede cambiar"):
        await OrdenTrabajoService.cambiar_estado(test_session, orden.id, "abierta")


# ── Fase 12 (alcance acordado con el usuario) — gates de cierre ────────────

async def _orden_en_control_calidad(test_session: AsyncSession, orden_data: OrdenCreate, tecnico: Empleado):
    orden = await OrdenTrabajoService.create_orden(test_session, orden_data)
    await _asignar_tecnico_directo(test_session, orden.id, tecnico.id)
    for estado in ("en_diagnostico", "pendiente_aprobacion", "aprobada", "en_reparacion", "control_calidad"):
        await OrdenTrabajoService.cambiar_estado(test_session, orden.id, estado)
    return orden


@pytest.mark.asyncio
async def test_lista_entrega_sin_control_calidad_falla(
    test_session: AsyncSession, orden_data: OrdenCreate, tecnico: Empleado,
):
    orden = await _orden_en_control_calidad(test_session, orden_data, tecnico)
    with pytest.raises(ValueError, match="Control de Calidad"):
        await OrdenTrabajoService.cambiar_estado(test_session, orden.id, "lista_entrega")


@pytest.mark.asyncio
async def test_lista_entrega_requiere_retrabajo_true_falla(
    test_session: AsyncSession, orden_data: OrdenCreate, tecnico: Empleado,
):
    orden = await _orden_en_control_calidad(test_session, orden_data, tecnico)
    await ControlCalidadService.registrar(test_session, orden.id, ControlCalidadCreate(requiere_retrabajo=True))
    with pytest.raises(ValueError, match="Control de Calidad"):
        await OrdenTrabajoService.cambiar_estado(test_session, orden.id, "lista_entrega")


@pytest.mark.asyncio
async def test_lista_entrega_requiere_retrabajo_sin_evaluar_falla(
    test_session: AsyncSession, orden_data: OrdenCreate, tecnico: Empleado,
):
    """WHY: requiere_retrabajo=None ("sin evaluar todavía") también bloquea
    — el gate exige un veredicto explícito, no solo que exista el registro."""
    orden = await _orden_en_control_calidad(test_session, orden_data, tecnico)
    await ControlCalidadService.registrar(test_session, orden.id, ControlCalidadCreate())
    with pytest.raises(ValueError, match="Control de Calidad"):
        await OrdenTrabajoService.cambiar_estado(test_session, orden.id, "lista_entrega")


@pytest.mark.asyncio
async def test_lista_entrega_ok_con_control_calidad_aprobado(
    test_session: AsyncSession, orden_data: OrdenCreate, tecnico: Empleado,
):
    orden = await _orden_en_control_calidad(test_session, orden_data, tecnico)
    await ControlCalidadService.registrar(test_session, orden.id, ControlCalidadCreate(requiere_retrabajo=False))
    actualizada = await OrdenTrabajoService.cambiar_estado(test_session, orden.id, "lista_entrega")
    assert actualizada.estado == "lista_entrega"


@pytest.mark.asyncio
async def test_entregada_sin_constancia_falla(
    test_session: AsyncSession, orden_data: OrdenCreate, tecnico: Empleado,
):
    orden = await _orden_en_control_calidad(test_session, orden_data, tecnico)
    await ControlCalidadService.registrar(test_session, orden.id, ControlCalidadCreate(requiere_retrabajo=False))
    await OrdenTrabajoService.cambiar_estado(test_session, orden.id, "lista_entrega")
    with pytest.raises(ValueError, match="Constancia de Reparación"):
        await OrdenTrabajoService.cambiar_estado(test_session, orden.id, "entregada")


@pytest.mark.asyncio
async def test_entregada_ok_con_constancia(
    test_session: AsyncSession, orden_data: OrdenCreate, tecnico: Empleado,
):
    orden = await _orden_en_control_calidad(test_session, orden_data, tecnico)
    await ControlCalidadService.registrar(test_session, orden.id, ControlCalidadCreate(requiere_retrabajo=False))
    await OrdenTrabajoService.cambiar_estado(test_session, orden.id, "lista_entrega")
    await ConstanciaService.registrar(test_session, orden.id, ConstanciaReparacionCreate())
    actualizada = await OrdenTrabajoService.cambiar_estado(test_session, orden.id, "entregada")
    assert actualizada.estado == "entregada"
    assert actualizada.fecha_entrega is not None


@pytest.mark.asyncio
async def test_cambiar_estado_con_observaciones(
    test_session: AsyncSession, orden_data: OrdenCreate, tecnico: Empleado
):
    orden = await OrdenTrabajoService.create_orden(test_session, orden_data)
    await _asignar_tecnico_directo(test_session, orden.id, tecnico.id)

    actualizada = await OrdenTrabajoService.cambiar_estado(
        test_session, orden.id, "en_diagnostico", observaciones="Iniciando diagnóstico"
    )

    assert "Iniciando diagnóstico" in actualizada.observaciones_tecnico


# ── Autorización ────────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_autorizar_orden(
    test_session: AsyncSession, orden_data: OrdenCreate, tecnico: Empleado
):
    orden = await OrdenTrabajoService.create_orden(test_session, orden_data)
    await _asignar_tecnico_directo(test_session, orden.id, tecnico.id)

    for estado in ("en_diagnostico", "pendiente_aprobacion"):
        await OrdenTrabajoService.cambiar_estado(test_session, orden.id, estado)

    autorizada = await OrdenTrabajoService.autorizar_orden(test_session, orden.id)

    assert autorizada.autorizada_cliente is True
    assert autorizada.fecha_autorizacion is not None
    assert autorizada.estado == "aprobada"


# ── Validaciones ────────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_orden_not_found(test_session: AsyncSession):
    found = await OrdenTrabajoService.get_by_id(test_session, uuid.uuid4())
    assert found is None


@pytest.mark.asyncio
async def test_invalid_cliente_raises(test_session: AsyncSession, vehiculo: Vehiculo, asesor: Empleado):
    data = OrdenCreate(
        cliente_id=uuid.uuid4(),  # Cliente inexistente
        vehiculo_id=vehiculo.id,
        asesor_posventa_id=asesor.id,
        motivo_ingreso="Test orden invalida",
        kilometraje_ingreso=1000,
        fecha_vencimiento_soat=datetime.now(timezone.utc) + timedelta(days=180),
        fecha_vencimiento_tecnomecanica=datetime.now(timezone.utc) + timedelta(days=90),
        sintomas=[{"descripcion": "Sintoma de prueba"}],
    )
    with pytest.raises(ValueError, match="no encontrado"):
        await OrdenTrabajoService.create_orden(test_session, data)


# ── Fase 3 CTI (Recepción) — escenarios REC001-REC009 y reglas RN-REC-* ─────


@pytest_asyncio.fixture
async def aseguradora_test(test_session: AsyncSession) -> Aseguradora:
    aseguradora = Aseguradora(nombre="Seguros Test", tiene_convenio=True)
    test_session.add(aseguradora)
    await test_session.flush()
    await test_session.refresh(aseguradora)
    return aseguradora


@pytest_asyncio.fixture
async def tipo_relacion_test(test_session: AsyncSession) -> TipoRelacion:
    tipo = TipoRelacion(codigo="conductor", nombre="Conductor")
    test_session.add(tipo)
    await test_session.flush()
    await test_session.refresh(tipo)
    return tipo


def _fechas_vigentes() -> dict:
    ahora = datetime.now(timezone.utc)
    return {
        "fecha_vencimiento_soat": ahora + timedelta(days=180),
        "fecha_vencimiento_tecnomecanica": ahora + timedelta(days=90),
    }


@pytest.mark.asyncio
async def test_rec001_recepcion_completa_sintomas_y_operaciones(
    test_session: AsyncSession, cliente: Cliente, vehiculo: Vehiculo, asesor: Empleado
):
    data = OrdenCreate(
        cliente_id=cliente.id, vehiculo_id=vehiculo.id, asesor_posventa_id=asesor.id,
        motivo_ingreso="Revisión completa", kilometraje_ingreso=45000,
        sintomas=[{"descripcion": "Ruido en el motor al frenar"}],
        operaciones_solicitadas=[{"descripcion": "Cambio de aceite y filtro"}],
        **_fechas_vigentes(),
    )
    orden = await OrdenTrabajoService.create_orden(test_session, data)

    assert orden.estado == "abierta"  # RN-REC-010
    sintomas = await test_session.execute(
        select(SintomaSolicitud).where(SintomaSolicitud.orden_id == orden.id)
    )
    registros = sintomas.scalars().all()
    assert len(registros) == 2
    assert {r.tipo_registro for r in registros} == {"sintoma", "operacion_solicitada"}


@pytest.mark.asyncio
async def test_rec002_solo_operaciones_sin_sintomas(
    test_session: AsyncSession, cliente: Cliente, vehiculo: Vehiculo, asesor: Empleado
):
    data = OrdenCreate(
        cliente_id=cliente.id, vehiculo_id=vehiculo.id, asesor_posventa_id=asesor.id,
        motivo_ingreso="Mantenimiento preventivo", kilometraje_ingreso=45000,
        operaciones_solicitadas=[{"descripcion": "Cambio de aceite"}],
        **_fechas_vigentes(),
    )
    orden = await OrdenTrabajoService.create_orden(test_session, data)
    assert orden.id is not None


@pytest.mark.asyncio
async def test_rec003_solo_sintomas_sin_operaciones(
    test_session: AsyncSession, cliente: Cliente, vehiculo: Vehiculo, asesor: Empleado
):
    data = OrdenCreate(
        cliente_id=cliente.id, vehiculo_id=vehiculo.id, asesor_posventa_id=asesor.id,
        motivo_ingreso="Revisión por ruido", kilometraje_ingreso=45000,
        sintomas=[{"descripcion": "Ruido extraño en la suspensión"}],
        **_fechas_vigentes(),
    )
    orden = await OrdenTrabajoService.create_orden(test_session, data)
    assert orden.id is not None


@pytest.mark.asyncio
async def test_rec004_multiples_sintomas_y_operaciones(
    test_session: AsyncSession, cliente: Cliente, vehiculo: Vehiculo, asesor: Empleado
):
    data = OrdenCreate(
        cliente_id=cliente.id, vehiculo_id=vehiculo.id, asesor_posventa_id=asesor.id,
        motivo_ingreso="Revisión general", kilometraje_ingreso=45000,
        sintomas=[
            {"descripcion": "Ruido en el motor al frenar"},
            {"descripcion": "Vibración al acelerar"},
        ],
        operaciones_solicitadas=[
            {"descripcion": "Cambio de aceite"},
            {"descripcion": "Alineación y balanceo"},
        ],
        **_fechas_vigentes(),
    )
    orden = await OrdenTrabajoService.create_orden(test_session, data)

    sintomas = await test_session.execute(
        select(SintomaSolicitud).where(SintomaSolicitud.orden_id == orden.id)
    )
    assert len(sintomas.scalars().all()) == 4


@pytest.mark.asyncio
async def test_rec005_sin_lectura_odometro_exige_motivo_excepcion(
    test_session: AsyncSession, cliente: Cliente, vehiculo: Vehiculo, asesor: Empleado
):
    data = OrdenCreate(
        cliente_id=cliente.id, vehiculo_id=vehiculo.id, asesor_posventa_id=asesor.id,
        motivo_ingreso="Revisión general", motivo_excepcion_km="Odómetro dañado",
        sintomas=[{"descripcion": "Ruido en el motor"}],
        **_fechas_vigentes(),
    )
    orden = await OrdenTrabajoService.create_orden(test_session, data)
    assert orden.kilometraje_ingreso is None
    assert orden.motivo_excepcion_km == "Odómetro dañado"


@pytest.mark.asyncio
async def test_rec006_sin_sintomas_ni_operaciones_rechazado():
    with pytest.raises(Exception):  # RN-REC-013: ValidationError de Pydantic
        OrdenCreate(
            cliente_id=uuid.uuid4(), vehiculo_id=uuid.uuid4(), asesor_posventa_id=uuid.uuid4(),
            motivo_ingreso="Revisión general", kilometraje_ingreso=1000,
            **_fechas_vigentes(),
        )


@pytest.mark.asyncio
async def test_rec007_informacion_obligatoria_incompleta_rechazado():
    with pytest.raises(Exception):  # falta fecha_vencimiento_soat/tecnomecanica
        OrdenCreate(
            cliente_id=uuid.uuid4(), vehiculo_id=uuid.uuid4(), asesor_posventa_id=uuid.uuid4(),
            motivo_ingreso="Revisión general", kilometraje_ingreso=1000,
            sintomas=[{"descripcion": "Ruido en el motor"}],
        )


@pytest.mark.asyncio
async def test_rec008_vehiculo_con_os_activa_rechaza_nueva_recepcion(
    test_session: AsyncSession, cliente: Cliente, vehiculo: Vehiculo, asesor: Empleado
):
    primera = OrdenCreate(
        cliente_id=cliente.id, vehiculo_id=vehiculo.id, asesor_posventa_id=asesor.id,
        motivo_ingreso="Primera recepción", kilometraje_ingreso=45000,
        sintomas=[{"descripcion": "Ruido en el motor"}],
        **_fechas_vigentes(),
    )
    await OrdenTrabajoService.create_orden(test_session, primera)

    segunda = OrdenCreate(
        cliente_id=cliente.id, vehiculo_id=vehiculo.id, asesor_posventa_id=asesor.id,
        motivo_ingreso="Segunda recepción, mismo vehículo", kilometraje_ingreso=45010,
        operaciones_solicitadas=[{"descripcion": "Revisión adicional"}],
        **_fechas_vigentes(),
    )
    with pytest.raises(ValueError, match="RN-REC-017"):
        await OrdenTrabajoService.create_orden(test_session, segunda)


@pytest.mark.asyncio
async def test_rec009_consultar_recepcion_por_numero_os(
    test_session: AsyncSession, cliente: Cliente, vehiculo: Vehiculo, asesor: Empleado
):
    data = OrdenCreate(
        cliente_id=cliente.id, vehiculo_id=vehiculo.id, asesor_posventa_id=asesor.id,
        motivo_ingreso="Revisión general", kilometraje_ingreso=45000,
        sintomas=[{"descripcion": "Ruido en el motor"}],
        **_fechas_vigentes(),
    )
    orden = await OrdenTrabajoService.create_orden(test_session, data)

    encontrada = await OrdenTrabajoService.get_by_numero(test_session, orden.numero_orden)
    assert encontrada is not None
    assert encontrada.id == orden.id


@pytest.mark.asyncio
async def test_aseguradora_con_aseguradora_y_terceros(
    test_session: AsyncSession, cliente: Cliente, vehiculo: Vehiculo, asesor: Empleado,
    aseguradora_test: Aseguradora, tipo_relacion_test: TipoRelacion,
):
    data = OrdenCreate(
        cliente_id=cliente.id, vehiculo_id=vehiculo.id, asesor_posventa_id=asesor.id,
        motivo_ingreso="Ingreso por siniestro", kilometraje_ingreso=45000,
        sintomas=[{"descripcion": "Golpe en el paragolpes delantero"}],
        tipo_ingreso="aseguradora",
        aseguradora_id=aseguradora_test.id,
        identificador_siniestro="SIN-2026-001",
        numero_poliza="POL-998877",
        terceros=[{"nombre": "Juan Conductor", "tipo_relacion_id": tipo_relacion_test.id}],
        **_fechas_vigentes(),
    )
    orden = await OrdenTrabajoService.create_orden(test_session, data)

    assert orden.tipo_ingreso == "aseguradora"
    assert orden.aseguradora_id == aseguradora_test.id
    assert orden.identificador_siniestro == "SIN-2026-001"
    assert orden.numero_poliza == "POL-998877"

    relaciones = await test_session.execute(
        select(VehiculoTerceroRelacion).where(
            VehiculoTerceroRelacion.vehiculo_id == vehiculo.id
        )
    )
    assert len(relaciones.scalars().all()) == 1


@pytest.mark.asyncio
async def test_aseguradora_en_ingreso_mantenimiento_rechazado(aseguradora_test: Aseguradora):
    with pytest.raises(Exception):  # aseguradora_id solo aplica si tipo_ingreso='aseguradora'
        OrdenCreate(
            cliente_id=uuid.uuid4(), vehiculo_id=uuid.uuid4(), asesor_posventa_id=uuid.uuid4(),
            motivo_ingreso="Revisión general", kilometraje_ingreso=1000,
            sintomas=[{"descripcion": "Ruido en el motor"}],
            tipo_ingreso="mantenimiento",
            aseguradora_id=aseguradora_test.id,
            **_fechas_vigentes(),
        )


def test_aseguradora_con_aseguradora_id_sin_siniestro_rechaza(aseguradora_test: Aseguradora):
    """RN-REC-024/025: si hay aseguradora asociada, identificador_siniestro
    y numero_poliza son obligatorios."""
    with pytest.raises(ValueError, match="identificador_siniestro, numero_poliza"):
        OrdenCreate(
            cliente_id=uuid.uuid4(), vehiculo_id=uuid.uuid4(), asesor_posventa_id=uuid.uuid4(),
            motivo_ingreso="Choque leve", kilometraje_ingreso=1000,
            sintomas=[{"descripcion": "Golpe en la puerta"}],
            tipo_ingreso="aseguradora", aseguradora_id=aseguradora_test.id,
            **_fechas_vigentes(),
        )


def test_aseguradora_sin_aseguradora_id_no_exige_siniestro():
    """WHY: 'Sin aseguradora' es una opción válida dentro de
    tipo_ingreso='aseguradora' (siniestro sin todo riesgo, el cliente paga
    y reclama después) — ya modelada en el frontend antes de esta
    auditoría. No se le puede exigir identificador_siniestro/numero_poliza
    a un caso donde no hay aseguradora que los pida."""
    data = OrdenCreate(
        cliente_id=uuid.uuid4(), vehiculo_id=uuid.uuid4(), asesor_posventa_id=uuid.uuid4(),
        motivo_ingreso="Choque leve, sin aseguradora", kilometraje_ingreso=1000,
        sintomas=[{"descripcion": "Golpe en la puerta"}],
        tipo_ingreso="aseguradora",
        **_fechas_vigentes(),
    )
    assert data.aseguradora_id is None
    assert data.identificador_siniestro is None


# ── M3 — Presupuesto y Repuestos (docs/Requerimientos/03_presupuesto_y_repuestos.md) ──


@pytest.mark.asyncio
async def test_agregar_producto_reserva_stock_sin_descontar_actual(
    test_session: AsyncSession, orden_data: OrdenCreate, producto_test: Producto
):
    """M3: vincular un repuesto al presupuesto reserva stock, no lo descuenta."""
    orden = await OrdenTrabajoService.create_orden(test_session, orden_data)

    await OrdenTrabajoService.agregar_producto(
        test_session, orden.id, OrdenProductoAdd(producto_id=producto_test.id, cantidad=3)
    )
    await test_session.refresh(producto_test)

    assert producto_test.stock_actual == 10
    assert producto_test.stock_reservado == 3
    assert producto_test.stock_disponible == 7


@pytest.mark.asyncio
async def test_agregar_producto_sin_stock_disponible_rechaza(
    test_session: AsyncSession, orden_data: OrdenCreate, producto_test: Producto
):
    orden = await OrdenTrabajoService.create_orden(test_session, orden_data)
    producto_test.stock_reservado = 8
    await test_session.flush()

    with pytest.raises(ValueError, match="Stock insuficiente"):
        await OrdenTrabajoService.agregar_producto(
            test_session, orden.id, OrdenProductoAdd(producto_id=producto_test.id, cantidad=3)
        )


@pytest.mark.asyncio
async def test_quitar_producto_libera_stock_reservado(
    test_session: AsyncSession, orden_data: OrdenCreate, producto_test: Producto
):
    """WHY: quitar un repuesto debe liberar exactamente lo que reservó
    agregar_producto — sin esto, el stock quedaría reservado para siempre
    aunque el repuesto ya no esté en la orden."""
    orden = await OrdenTrabajoService.create_orden(test_session, orden_data)
    orden = await OrdenTrabajoService.agregar_producto(
        test_session, orden.id, OrdenProductoAdd(producto_id=producto_test.id, cantidad=3)
    )
    orden_producto_id = orden.productos[0].id

    orden = await OrdenTrabajoService.quitar_producto(test_session, orden.id, orden_producto_id)

    await test_session.refresh(producto_test)
    assert producto_test.stock_reservado == 0
    assert producto_test.stock_disponible == 10
    assert len(orden.productos) == 0
    assert orden.total_repuestos == Decimal("0.00")


@pytest.mark.asyncio
async def test_quitar_producto_agregado_por_paquete_tambien_se_puede_quitar(
    test_session: AsyncSession, orden_data: OrdenCreate, producto_test: Producto
):
    """WHY: OrdenProducto no distingue si vino de "Agregar repuesto" manual o
    de aplicar un paquete de servicio — quitar_producto debe funcionar igual
    en ambos casos, pedido explícito del usuario."""
    orden = await OrdenTrabajoService.create_orden(test_session, orden_data)
    # WHY: simula lo que hace PaqueteServicioService.aplicar_a_orden —
    # mismo agregar_producto que usa el flujo manual, sin distinción de origen.
    orden = await OrdenTrabajoService.agregar_producto(
        test_session, orden.id, OrdenProductoAdd(producto_id=producto_test.id, cantidad=1)
    )
    orden_producto_id = orden.productos[0].id

    orden = await OrdenTrabajoService.quitar_producto(test_session, orden.id, orden_producto_id)

    assert len(orden.productos) == 0


@pytest.mark.asyncio
async def test_quitar_producto_inexistente_rechaza(
    test_session: AsyncSession, orden_data: OrdenCreate
):
    orden = await OrdenTrabajoService.create_orden(test_session, orden_data)

    with pytest.raises(ValueError, match="no encontrado"):
        await OrdenTrabajoService.quitar_producto(test_session, orden.id, uuid.uuid4())


@pytest.mark.asyncio
async def test_quitar_producto_despachado_rechaza(
    test_session: AsyncSession, orden_data: OrdenCreate, producto_test: Producto
):
    orden = await OrdenTrabajoService.create_orden(test_session, orden_data)
    orden = await OrdenTrabajoService.agregar_producto(
        test_session, orden.id, OrdenProductoAdd(producto_id=producto_test.id, cantidad=2)
    )
    orden_producto = orden.productos[0]
    orden_producto.despachado = True
    await test_session.flush()

    with pytest.raises(ValueError, match="despachado"):
        await OrdenTrabajoService.quitar_producto(test_session, orden.id, orden_producto.id)


@pytest.mark.asyncio
async def test_consolidar_presupuesto_vacio_rechaza(
    test_session: AsyncSession, orden_data: OrdenCreate, tecnico: Empleado
):
    orden = await OrdenTrabajoService.create_orden(test_session, orden_data)
    await _asignar_tecnico_directo(test_session, orden.id, tecnico.id)
    await OrdenTrabajoService.cambiar_estado(test_session, orden.id, "en_diagnostico")

    with pytest.raises(ValueError, match="presupuesto vacio"):
        await OrdenTrabajoService.consolidar_presupuesto(test_session, orden.id)


@pytest.mark.asyncio
async def test_consolidar_presupuesto_fuera_de_en_diagnostico_rechaza(
    test_session: AsyncSession, orden_data: OrdenCreate
):
    orden = await OrdenTrabajoService.create_orden(test_session, orden_data)

    with pytest.raises(ValueError, match="en_diagnostico"):
        await OrdenTrabajoService.consolidar_presupuesto(test_session, orden.id)


@pytest.mark.asyncio
async def test_consolidar_presupuesto_con_mano_de_obra(
    test_session: AsyncSession, orden_data: OrdenCreate, tecnico: Empleado
):
    orden = await OrdenTrabajoService.create_orden(test_session, orden_data)
    await _asignar_tecnico_directo(test_session, orden.id, tecnico.id)
    await OrdenTrabajoService.cambiar_estado(test_session, orden.id, "en_diagnostico")
    # WHY (Fase 5.4, RN-CDG-016): agregar mano de obra ahora exige que el
    # diagnóstico esté confirmado.
    await ControlDiagnosticoService.confirmar_finalizacion(test_session, orden.id, tecnico.id)

    await DiagnosticoService.agregar_mano_obra(
        test_session, orden.id,
        ManoObraCotizadaCreate(descripcion="Cambio de pastillas", valor_final_aplicado=Decimal("50000")),
    )

    consolidada = await OrdenTrabajoService.consolidar_presupuesto(test_session, orden.id)

    assert consolidada.presupuesto_consolidado is True
    assert consolidada.estado == "en_diagnostico"


# ── QA Yasmin (docs/CTI_Fixes_QA_Yasmin.md, ago 2026) — Módulo Órdenes de Servicio ─


@pytest.mark.asyncio
async def test_yasmin_48_sintomas_y_operaciones_quedan_en_mayusculas(
    test_session: AsyncSession, cliente: Cliente, vehiculo: Vehiculo, asesor: Empleado,
):
    """Ítem 48: síntomas/operaciones quedaban en minúscula — el backend
    debe normalizarlos a mayúsculas (misma regla general del ítem 5)."""
    data = OrdenCreate(
        cliente_id=cliente.id,
        vehiculo_id=vehiculo.id,
        asesor_posventa_id=asesor.id,
        motivo_ingreso="Revisión general",
        kilometraje_ingreso=1000,
        fecha_vencimiento_soat=datetime.now(timezone.utc) + timedelta(days=180),
        fecha_vencimiento_tecnomecanica=datetime.now(timezone.utc) + timedelta(days=90),
        sintomas=[{"descripcion": "ruido en el motor al frenar"}],
        operaciones_solicitadas=[{"descripcion": "cambio de aceite y filtro"}],
    )
    orden = await OrdenTrabajoService.create_orden(test_session, data)

    result = await test_session.execute(
        select(SintomaSolicitud).where(SintomaSolicitud.orden_id == orden.id)
    )
    descripciones = {s.descripcion_problema for s in result.scalars().all()}
    assert descripciones == {"RUIDO EN EL MOTOR AL FRENAR", "CAMBIO DE ACEITE Y FILTRO"}


@pytest.mark.asyncio
async def test_yasmin_47_operaciones_sugeridas_se_guarda_en_mayusculas(
    test_session: AsyncSession, cliente: Cliente, vehiculo: Vehiculo, asesor: Empleado,
):
    """Ítem 47: campo nuevo, distinto de síntomas/operaciones solicitadas."""
    data = OrdenCreate(
        cliente_id=cliente.id,
        vehiculo_id=vehiculo.id,
        asesor_posventa_id=asesor.id,
        motivo_ingreso="Revisión general",
        kilometraje_ingreso=1000,
        fecha_vencimiento_soat=datetime.now(timezone.utc) + timedelta(days=180),
        fecha_vencimiento_tecnomecanica=datetime.now(timezone.utc) + timedelta(days=90),
        sintomas=[{"descripcion": "Ruido en el motor al frenar"}],
        operaciones_sugeridas="revisar bandas de frenos por desgaste",
    )
    orden = await OrdenTrabajoService.create_orden(test_session, data)

    assert orden.operaciones_sugeridas == "REVISAR BANDAS DE FRENOS POR DESGASTE"


@pytest.mark.asyncio
async def test_yasmin_47_operaciones_sugeridas_es_opcional(
    test_session: AsyncSession, orden_data: OrdenCreate,
):
    orden = await OrdenTrabajoService.create_orden(test_session, orden_data)
    assert orden.operaciones_sugeridas is None
