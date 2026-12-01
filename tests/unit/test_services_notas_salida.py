"""
tests/unit/test_services_notas_salida.py

WHY: Tests de Fase 10.5 CTI v2 (RN-SAL) — Nota de Salida (entrega de
     repuestos a la OS). Cubre generación idempotente, el gate de estado
     'en_reparacion', entregas parciales, marcar OrdenProducto.despachado
     y el paso a estado 'completa'.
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
from src.models.vehiculos import Vehiculo
from src.schemas.bodegas import BodegaCreate
from src.schemas.clientes import ClienteCreate
from src.schemas.cotizacion import LineaAprobacion
from src.schemas.diagnostico import ManoObraCotizadaCreate
from src.schemas.empleados import EmpleadoCreate
from src.schemas.ordenes_trabajo import OrdenCreate, OrdenProductoAdd
from src.schemas.vehiculos import VehiculoCreate
from src.services.bodegas import BodegaService
from src.services.clientes import ClienteService
from src.services.control_diagnostico import ControlDiagnosticoService
from src.services.cotizacion import CotizacionService
from src.services.diagnostico import DiagnosticoService
from src.services.empleados import EmpleadoService
from src.services.inventario_bodegas import StockBodegaService
from src.services.notas_salida import NotaSalidaService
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
        numero_identificacion="55611144", razon_social="Cliente Test Nota Salida",
        direccion="Calle 1 #2-3", pais_id=pais_test.id, departamento_id=ciudad_test.departamento_id, ciudad_id=ciudad_test.id,
        telefono="3005556699", email="notasalida@test.com",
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
        propietario_nombre=cliente.razon_social, propietario_cliente_id=cliente.id, patente="SAL123", vin="1HGCM82633A000299", motor="MTR-SAL-001",
        marca_id=marca_test.id, linea_id=linea_test.id, color_id=color_test.id, año=2020,
        clase_vehiculo_id=clase_vehiculo_test.id, tipo_carroceria_id=tipo_carroceria_test.id,
        combustible_id=combustible_test.id, kilometraje=40000,
    )
    vehiculo, _ = await VehiculoService.create_vehiculo(test_session, data)
    return vehiculo


@pytest_asyncio.fixture
async def asesor(test_session: AsyncSession) -> Empleado:
    data = EmpleadoCreate(
        codigo_empleado="EMP-ASESOR-SAL", cedula="98322333", nombre_completo="Asesor Nota Salida",
        cargo="asesor posventa", fecha_ingreso=date(2024, 1, 1),
    )
    return await EmpleadoService.create_empleado(test_session, data)


@pytest_asyncio.fixture
async def tecnico(test_session: AsyncSession) -> Empleado:
    data = EmpleadoCreate(
        codigo_empleado="EMP-TEC-SAL", cedula="99322333", nombre_completo="Tecnico Nota Salida",
        cargo="tecnico mecanico", fecha_ingreso=date(2024, 1, 1),
    )
    return await EmpleadoService.create_empleado(test_session, data)


@pytest_asyncio.fixture
async def producto_test(
    test_session: AsyncSession, linea_producto_test, tipo_producto_test, unidad_medida_test,
) -> Producto:
    producto = Producto(
        linea_producto_id=linea_producto_test.id, tipo_producto_id=tipo_producto_test.id,
        descripcion="Pastillas de freno traseras", unidad_medida_id=unidad_medida_test.id,
        precio_venta=Decimal("60000"), precio_compra=Decimal("35000"),
        stock_actual=10, control_stock=True,
    )
    test_session.add(producto)
    await test_session.flush()
    await test_session.refresh(producto)
    return producto


@pytest_asyncio.fixture
async def bodega_a(test_session: AsyncSession):
    return await BodegaService.create_bodega(
        test_session, BodegaCreate(codigo_bodega="bod-sal-a", nombre="Bodega Salidas A"),
    )


async def _asignar_tecnico_directo(session: AsyncSession, orden_id: uuid.UUID, tecnico_id: uuid.UUID) -> None:
    orden = await OrdenTrabajoService.get_by_id(session, orden_id)
    orden.tecnico_id = tecnico_id
    await session.flush()


@pytest_asyncio.fixture
async def orden_data(cliente: Cliente, vehiculo: Vehiculo, asesor: Empleado) -> OrdenCreate:
    return OrdenCreate(
        cliente_id=cliente.id, vehiculo_id=vehiculo.id, asesor_posventa_id=asesor.id,
        motivo_ingreso="Cambio de pastillas de freno", kilometraje_ingreso=40000,
        fecha_vencimiento_soat=datetime.now(timezone.utc) + timedelta(days=180),
        fecha_vencimiento_tecnomecanica=datetime.now(timezone.utc) + timedelta(days=90),
        sintomas=[{"descripcion": "Chirrido al frenar"}],
    )


@pytest_asyncio.fixture
async def orden_en_reparacion(
    test_session: AsyncSession, orden_data: OrdenCreate, tecnico: Empleado, producto_test: Producto,
):
    """WHY: orden con 1 repuesto aprobado y ejecutor asignado, ya en
    'en_reparacion' — el punto de partida real para generar la nota de
    salida (RN-SAL-002)."""
    orden = await OrdenTrabajoService.create_orden(test_session, orden_data)
    await _asignar_tecnico_directo(test_session, orden.id, tecnico.id)
    await OrdenTrabajoService.cambiar_estado(test_session, orden.id, "en_diagnostico")
    # WHY (Fase 5.4, RN-CDG-016): agregar mano de obra/servicios/repuestos
    # ahora exige que el diagnóstico esté confirmado.
    await ControlDiagnosticoService.confirmar_finalizacion(test_session, orden.id, tecnico.id)

    await DiagnosticoService.agregar_mano_obra(
        test_session, orden.id,
        ManoObraCotizadaCreate(descripcion="Cambio de pastillas", valor_final_aplicado=Decimal("50000")),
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
            LineaAprobacion(tipo="producto", id=orden.productos[0].id, aprobado=True),
        ],
    )

    orden = await OrdenTrabajoService.get_by_id(test_session, orden.id)
    await PlanificacionService.asignar_ejecutor_mano_obra(
        test_session, orden.id, orden.mano_obra_cotizada[0].id, tecnico.id,
    )
    await OrdenTrabajoService.cambiar_estado(test_session, orden.id, "en_reparacion")
    return await OrdenTrabajoService.get_by_id(test_session, orden.id)


@pytest.mark.asyncio
async def test_generar_nota_salida_ok(test_session: AsyncSession, orden_en_reparacion):
    nota = await NotaSalidaService.generar_nota_salida(test_session, orden_en_reparacion.id, usuario_id=None)
    assert nota.numero_nota == "SAL-00001"
    assert nota.estado == "pendiente"
    assert len(nota.items) == 1
    assert nota.items[0].cantidad_solicitada == 2
    assert nota.items[0].cantidad_entregada == 0


@pytest.mark.asyncio
async def test_generar_nota_salida_idempotente(test_session: AsyncSession, orden_en_reparacion):
    nota1 = await NotaSalidaService.generar_nota_salida(test_session, orden_en_reparacion.id, usuario_id=None)
    nota2 = await NotaSalidaService.generar_nota_salida(test_session, orden_en_reparacion.id, usuario_id=None)
    assert nota1.id == nota2.id


@pytest.mark.asyncio
async def test_generar_nota_salida_fuera_de_en_reparacion_falla(
    test_session: AsyncSession, orden_data: OrdenCreate,
):
    orden = await OrdenTrabajoService.create_orden(test_session, orden_data)
    with pytest.raises(ValueError, match="RN-SAL-002"):
        await NotaSalidaService.generar_nota_salida(test_session, orden.id, usuario_id=None)


@pytest.mark.asyncio
async def test_generar_nota_salida_sin_repuestos_aprobados_falla(
    test_session: AsyncSession, orden_en_reparacion,
):
    """WHY: se fuerza directamente a rechazada la única línea de producto
    para probar el guard, sin depender de otro flujo de confirmación."""
    orden_en_reparacion.productos[0].aprobado_cliente = False
    await test_session.flush()
    with pytest.raises(ValueError, match="no tiene repuestos aprobados"):
        await NotaSalidaService.generar_nota_salida(test_session, orden_en_reparacion.id, usuario_id=None)


@pytest.mark.asyncio
async def test_entregar_item_parcial_no_completa_nota(
    test_session: AsyncSession, orden_en_reparacion, bodega_a,
):
    await StockBodegaService.aplicar_entrada(
        test_session, orden_en_reparacion.productos[0].producto_id, bodega_a.id,
        cantidad=10, costo_unitario=Decimal("100"), subtipo="compra_nacional",
    )
    nota = await NotaSalidaService.generar_nota_salida(test_session, orden_en_reparacion.id, usuario_id=None)
    item = nota.items[0]

    actualizado = await NotaSalidaService.entregar_item(
        test_session, orden_en_reparacion.id, item.id, bodega_a.id, cantidad=1, usuario_id=None,
    )
    assert actualizado.cantidad_entregada == 1

    nota_refrescada = await NotaSalidaService.get_by_orden(test_session, orden_en_reparacion.id)
    assert nota_refrescada.estado == "pendiente"


@pytest.mark.asyncio
async def test_entregar_item_completa_marca_despachado_y_nota_completa(
    test_session: AsyncSession, orden_en_reparacion, bodega_a,
):
    producto_id = orden_en_reparacion.productos[0].producto_id
    await StockBodegaService.aplicar_entrada(
        test_session, producto_id, bodega_a.id, cantidad=10, costo_unitario=Decimal("100"),
        subtipo="compra_nacional",
    )
    nota = await NotaSalidaService.generar_nota_salida(test_session, orden_en_reparacion.id, usuario_id=None)
    item = nota.items[0]

    await NotaSalidaService.entregar_item(
        test_session, orden_en_reparacion.id, item.id, bodega_a.id, cantidad=2, usuario_id=None,
    )

    nota_refrescada = await NotaSalidaService.get_by_orden(test_session, orden_en_reparacion.id)
    assert nota_refrescada.estado == "completa"
    assert nota_refrescada.items[0].cantidad_entregada == 2

    await test_session.refresh(orden_en_reparacion.productos[0])
    assert orden_en_reparacion.productos[0].despachado is True


@pytest.mark.asyncio
async def test_entregar_item_excede_pendiente_falla(
    test_session: AsyncSession, orden_en_reparacion, bodega_a,
):
    await StockBodegaService.aplicar_entrada(
        test_session, orden_en_reparacion.productos[0].producto_id, bodega_a.id,
        cantidad=10, costo_unitario=Decimal("100"), subtipo="compra_nacional",
    )
    nota = await NotaSalidaService.generar_nota_salida(test_session, orden_en_reparacion.id, usuario_id=None)
    item = nota.items[0]

    with pytest.raises(ValueError, match="supera lo pendiente"):
        await NotaSalidaService.entregar_item(
            test_session, orden_en_reparacion.id, item.id, bodega_a.id, cantidad=3, usuario_id=None,
        )


@pytest.mark.asyncio
async def test_entregar_item_stock_insuficiente_en_bodega_falla(
    test_session: AsyncSession, orden_en_reparacion, bodega_a,
):
    """WHY: la bodega existe pero no tiene existencias de este producto —
    distinto del caso "cantidad excede lo solicitado"."""
    nota = await NotaSalidaService.generar_nota_salida(test_session, orden_en_reparacion.id, usuario_id=None)
    item = nota.items[0]

    with pytest.raises(ValueError, match="Stock insuficiente"):
        await NotaSalidaService.entregar_item(
            test_session, orden_en_reparacion.id, item.id, bodega_a.id, cantidad=1, usuario_id=None,
        )


@pytest.mark.asyncio
async def test_entregar_item_nota_inexistente_falla(test_session: AsyncSession, orden_en_reparacion, bodega_a):
    with pytest.raises(ValueError, match="todavía no tiene una nota de salida"):
        await NotaSalidaService.entregar_item(
            test_session, orden_en_reparacion.id, uuid.uuid4(), bodega_a.id, cantidad=1, usuario_id=None,
        )


@pytest.mark.asyncio
async def test_entregar_item_id_invalido_falla(test_session: AsyncSession, orden_en_reparacion, bodega_a):
    await NotaSalidaService.generar_nota_salida(test_session, orden_en_reparacion.id, usuario_id=None)
    with pytest.raises(ValueError, match="no encontrada"):
        await NotaSalidaService.entregar_item(
            test_session, orden_en_reparacion.id, uuid.uuid4(), bodega_a.id, cantidad=1, usuario_id=None,
        )
