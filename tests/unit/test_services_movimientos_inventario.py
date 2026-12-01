"""
tests/unit/test_services_movimientos_inventario.py

WHY: Tests de Otros Movimientos de Entrada/Salida (Fase 10.4/10.6 CTI
     v2, RN-MEN/RN-OMS) — un test por cada validación específica de
     subtipo, más los casos compartidos (producto/bodega inexistentes).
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
from src.schemas.movimientos_inventario import MovimientoEntradaCreate, MovimientoSalidaCreate
from src.schemas.ordenes_trabajo import OrdenCreate, OrdenProductoAdd
from src.schemas.vehiculos import VehiculoCreate
from src.services.bodegas import BodegaService
from src.services.clientes import ClienteService
from src.services.control_diagnostico import ControlDiagnosticoService
from src.services.cotizacion import CotizacionService
from src.services.diagnostico import DiagnosticoService
from src.services.empleados import EmpleadoService
from src.services.inventario_bodegas import StockBodegaService
from src.services.movimientos_inventario import MovimientosInventarioService
from src.services.notas_salida import NotaSalidaService
from src.services.ordenes_trabajo import OrdenTrabajoService
from src.services.planificacion import PlanificacionService
from src.services.vehiculos import VehiculoService


@pytest_asyncio.fixture
async def bodega_a(test_session: AsyncSession):
    return await BodegaService.create_bodega(
        test_session, BodegaCreate(codigo_bodega="bod-men-a", nombre="Bodega MEN A"),
    )


@pytest_asyncio.fixture
async def bodega_b(test_session: AsyncSession):
    return await BodegaService.create_bodega(
        test_session, BodegaCreate(codigo_bodega="bod-men-b", nombre="Bodega MEN B"),
    )


@pytest_asyncio.fixture
async def producto_test(
    test_session: AsyncSession, linea_producto_test, tipo_producto_test, unidad_medida_test,
) -> Producto:
    producto = Producto(
        linea_producto_id=linea_producto_test.id, tipo_producto_id=tipo_producto_test.id,
        descripcion="Correa de distribución", unidad_medida_id=unidad_medida_test.id,
        precio_venta=Decimal("80000"), precio_compra=None,
        stock_actual=0, control_stock=True,
    )
    test_session.add(producto)
    await test_session.flush()
    await test_session.refresh(producto)
    return producto


# ── Otros Movimientos de Entrada (MEN) ──────────────────────────────────────

@pytest.mark.asyncio
async def test_inventario_inicial_ok(test_session: AsyncSession, bodega_a, producto_test: Producto):
    movimiento = await MovimientosInventarioService.registrar_entrada(
        test_session,
        MovimientoEntradaCreate(
            subtipo="inventario_inicial", producto_id=producto_test.id, bodega_id=bodega_a.id,
            cantidad=15, costo_unitario=Decimal("90"),
        ),
        usuario_id=None,
    )
    assert movimiento.subtipo == "inventario_inicial"
    assert movimiento.saldo_posterior == 15


@pytest.mark.asyncio
async def test_inventario_inicial_duplicado_falla(test_session: AsyncSession, bodega_a, producto_test: Producto):
    data = MovimientoEntradaCreate(
        subtipo="inventario_inicial", producto_id=producto_test.id, bodega_id=bodega_a.id,
        cantidad=5, costo_unitario=Decimal("90"),
    )
    await MovimientosInventarioService.registrar_entrada(test_session, data, usuario_id=None)
    with pytest.raises(ValueError, match="RN-MEN-009"):
        await MovimientosInventarioService.registrar_entrada(test_session, data, usuario_id=None)


@pytest.mark.asyncio
async def test_ajuste_positivo_requiere_motivo(test_session: AsyncSession, bodega_a, producto_test: Producto):
    with pytest.raises(ValueError, match="motivo"):
        await MovimientosInventarioService.registrar_entrada(
            test_session,
            MovimientoEntradaCreate(
                subtipo="ajuste_positivo", producto_id=producto_test.id, bodega_id=bodega_a.id, cantidad=3,
            ),
            usuario_id=None,
        )


@pytest.mark.asyncio
async def test_ajuste_positivo_ok(test_session: AsyncSession, bodega_a, producto_test: Producto):
    movimiento = await MovimientosInventarioService.registrar_entrada(
        test_session,
        MovimientoEntradaCreate(
            subtipo="ajuste_positivo", producto_id=producto_test.id, bodega_id=bodega_a.id,
            cantidad=3, motivo="Conteo físico encontró excedente",
        ),
        usuario_id=None,
    )
    assert movimiento.saldo_posterior == 3
    assert movimiento.observaciones == "Conteo físico encontró excedente"


@pytest.mark.asyncio
async def test_traslado_recibido_ok(
    test_session: AsyncSession, bodega_a, bodega_b, producto_test: Producto,
):
    await StockBodegaService.aplicar_entrada(
        test_session, producto_test.id, bodega_a.id, cantidad=10, costo_unitario=Decimal("50"),
        subtipo="compra_nacional",
    )
    envio = await MovimientosInventarioService.registrar_salida(
        test_session,
        MovimientoSalidaCreate(
            subtipo="traslado_enviado", producto_id=producto_test.id, bodega_id=bodega_a.id,
            cantidad=4, bodega_destino_id=bodega_b.id,
        ),
        usuario_id=None,
    )
    recibo = await MovimientosInventarioService.registrar_entrada(
        test_session,
        MovimientoEntradaCreate(
            subtipo="traslado_recibido", producto_id=producto_test.id, bodega_id=bodega_b.id,
            cantidad=4, referencia_movimiento_id=envio.id,
        ),
        usuario_id=None,
    )
    assert recibo.costo_unitario == Decimal("50.00")
    assert recibo.saldo_posterior == 4


@pytest.mark.asyncio
async def test_traslado_recibido_sin_referencia_falla(test_session: AsyncSession, bodega_b, producto_test: Producto):
    with pytest.raises(ValueError, match="Debe indicar el movimiento"):
        await MovimientosInventarioService.registrar_entrada(
            test_session,
            MovimientoEntradaCreate(
                subtipo="traslado_recibido", producto_id=producto_test.id, bodega_id=bodega_b.id, cantidad=1,
            ),
            usuario_id=None,
        )


@pytest.mark.asyncio
async def test_traslado_recibido_bodega_incorrecta_falla(
    test_session: AsyncSession, bodega_a, bodega_b, producto_test: Producto,
):
    """WHY: se creó una tercera bodega y se intenta recibir ahí un traslado
    que en realidad iba dirigido a bodega_b."""
    bodega_c = await BodegaService.create_bodega(
        test_session, BodegaCreate(codigo_bodega="bod-men-c", nombre="Bodega MEN C"),
    )
    await StockBodegaService.aplicar_entrada(
        test_session, producto_test.id, bodega_a.id, cantidad=10, costo_unitario=Decimal("50"),
        subtipo="compra_nacional",
    )
    envio = await MovimientosInventarioService.registrar_salida(
        test_session,
        MovimientoSalidaCreate(
            subtipo="traslado_enviado", producto_id=producto_test.id, bodega_id=bodega_a.id,
            cantidad=4, bodega_destino_id=bodega_b.id,
        ),
        usuario_id=None,
    )
    with pytest.raises(ValueError, match="no fue enviado a la bodega indicada"):
        await MovimientosInventarioService.registrar_entrada(
            test_session,
            MovimientoEntradaCreate(
                subtipo="traslado_recibido", producto_id=producto_test.id, bodega_id=bodega_c.id,
                cantidad=4, referencia_movimiento_id=envio.id,
            ),
            usuario_id=None,
        )


@pytest.mark.asyncio
async def test_traslado_recibido_duplicado_falla(
    test_session: AsyncSession, bodega_a, bodega_b, producto_test: Producto,
):
    await StockBodegaService.aplicar_entrada(
        test_session, producto_test.id, bodega_a.id, cantidad=10, costo_unitario=Decimal("50"),
        subtipo="compra_nacional",
    )
    envio = await MovimientosInventarioService.registrar_salida(
        test_session,
        MovimientoSalidaCreate(
            subtipo="traslado_enviado", producto_id=producto_test.id, bodega_id=bodega_a.id,
            cantidad=4, bodega_destino_id=bodega_b.id,
        ),
        usuario_id=None,
    )
    data_recibo = MovimientoEntradaCreate(
        subtipo="traslado_recibido", producto_id=producto_test.id, bodega_id=bodega_b.id,
        cantidad=4, referencia_movimiento_id=envio.id,
    )
    await MovimientosInventarioService.registrar_entrada(test_session, data_recibo, usuario_id=None)
    with pytest.raises(ValueError, match="ya fue recibido"):
        await MovimientosInventarioService.registrar_entrada(test_session, data_recibo, usuario_id=None)


@pytest.mark.asyncio
async def test_traslado_recibido_cantidad_distinta_falla(
    test_session: AsyncSession, bodega_a, bodega_b, producto_test: Producto,
):
    await StockBodegaService.aplicar_entrada(
        test_session, producto_test.id, bodega_a.id, cantidad=10, costo_unitario=Decimal("50"),
        subtipo="compra_nacional",
    )
    envio = await MovimientosInventarioService.registrar_salida(
        test_session,
        MovimientoSalidaCreate(
            subtipo="traslado_enviado", producto_id=producto_test.id, bodega_id=bodega_a.id,
            cantidad=4, bodega_destino_id=bodega_b.id,
        ),
        usuario_id=None,
    )
    with pytest.raises(ValueError, match="debe coincidir"):
        await MovimientosInventarioService.registrar_entrada(
            test_session,
            MovimientoEntradaCreate(
                subtipo="traslado_recibido", producto_id=producto_test.id, bodega_id=bodega_b.id,
                cantidad=2, referencia_movimiento_id=envio.id,
            ),
            usuario_id=None,
        )


@pytest.mark.asyncio
async def test_obsequio_entrada_ok(test_session: AsyncSession, bodega_a, producto_test: Producto):
    movimiento = await MovimientosInventarioService.registrar_entrada(
        test_session,
        MovimientoEntradaCreate(
            subtipo="obsequio_entrada", producto_id=producto_test.id, bodega_id=bodega_a.id, cantidad=2,
        ),
        usuario_id=None,
    )
    assert movimiento.saldo_posterior == 2


@pytest.mark.asyncio
async def test_prestamo_recibido_ok(test_session: AsyncSession, bodega_a, producto_test: Producto):
    movimiento = await MovimientosInventarioService.registrar_entrada(
        test_session,
        MovimientoEntradaCreate(
            subtipo="prestamo_recibido", producto_id=producto_test.id, bodega_id=bodega_a.id, cantidad=6,
        ),
        usuario_id=None,
    )
    assert movimiento.saldo_posterior == 6


@pytest.mark.asyncio
async def test_aprovechamiento_entrada_fuerza_costo_cero(
    test_session: AsyncSession, bodega_a, producto_test: Producto,
):
    movimiento = await MovimientosInventarioService.registrar_entrada(
        test_session,
        MovimientoEntradaCreate(
            subtipo="aprovechamiento_entrada", producto_id=producto_test.id, bodega_id=bodega_a.id,
            cantidad=1, costo_unitario=Decimal("999"),
        ),
        usuario_id=None,
    )
    assert movimiento.costo_unitario == Decimal("0")


@pytest.mark.asyncio
async def test_registrar_entrada_producto_inexistente_falla(test_session: AsyncSession, bodega_a):
    with pytest.raises(ValueError, match="Producto"):
        await MovimientosInventarioService.registrar_entrada(
            test_session,
            MovimientoEntradaCreate(
                subtipo="obsequio_entrada", producto_id=uuid.uuid4(), bodega_id=bodega_a.id, cantidad=1,
            ),
            usuario_id=None,
        )


@pytest.mark.asyncio
async def test_registrar_entrada_bodega_inexistente_falla(test_session: AsyncSession, producto_test: Producto):
    with pytest.raises(ValueError, match="Bodega"):
        await MovimientosInventarioService.registrar_entrada(
            test_session,
            MovimientoEntradaCreate(
                subtipo="obsequio_entrada", producto_id=producto_test.id, bodega_id=uuid.uuid4(), cantidad=1,
            ),
            usuario_id=None,
        )


# ── Otros Movimientos de Salida (OMS) ───────────────────────────────────────

@pytest.mark.asyncio
async def test_ajuste_negativo_requiere_motivo(test_session: AsyncSession, bodega_a, producto_test: Producto):
    await StockBodegaService.aplicar_entrada(
        test_session, producto_test.id, bodega_a.id, cantidad=5, costo_unitario=Decimal("50"),
        subtipo="compra_nacional",
    )
    with pytest.raises(ValueError, match="motivo"):
        await MovimientosInventarioService.registrar_salida(
            test_session,
            MovimientoSalidaCreate(
                subtipo="ajuste_negativo", producto_id=producto_test.id, bodega_id=bodega_a.id, cantidad=1,
            ),
            usuario_id=None,
        )


@pytest.mark.asyncio
async def test_ajuste_negativo_ok(test_session: AsyncSession, bodega_a, producto_test: Producto):
    await StockBodegaService.aplicar_entrada(
        test_session, producto_test.id, bodega_a.id, cantidad=5, costo_unitario=Decimal("50"),
        subtipo="compra_nacional",
    )
    movimiento = await MovimientosInventarioService.registrar_salida(
        test_session,
        MovimientoSalidaCreate(
            subtipo="ajuste_negativo", producto_id=producto_test.id, bodega_id=bodega_a.id,
            cantidad=1, motivo="Rotura detectada en conteo físico",
        ),
        usuario_id=None,
    )
    assert movimiento.saldo_posterior == 4


@pytest.mark.asyncio
async def test_traslado_enviado_sin_bodega_destino_falla(
    test_session: AsyncSession, bodega_a, producto_test: Producto,
):
    await StockBodegaService.aplicar_entrada(
        test_session, producto_test.id, bodega_a.id, cantidad=5, costo_unitario=Decimal("50"),
        subtipo="compra_nacional",
    )
    with pytest.raises(ValueError, match="bodega destino"):
        await MovimientosInventarioService.registrar_salida(
            test_session,
            MovimientoSalidaCreate(
                subtipo="traslado_enviado", producto_id=producto_test.id, bodega_id=bodega_a.id, cantidad=1,
            ),
            usuario_id=None,
        )


@pytest.mark.asyncio
async def test_traslado_enviado_bodega_igual_origen_falla(
    test_session: AsyncSession, bodega_a, producto_test: Producto,
):
    await StockBodegaService.aplicar_entrada(
        test_session, producto_test.id, bodega_a.id, cantidad=5, costo_unitario=Decimal("50"),
        subtipo="compra_nacional",
    )
    with pytest.raises(ValueError, match="distinta"):
        await MovimientosInventarioService.registrar_salida(
            test_session,
            MovimientoSalidaCreate(
                subtipo="traslado_enviado", producto_id=producto_test.id, bodega_id=bodega_a.id,
                cantidad=1, bodega_destino_id=bodega_a.id,
            ),
            usuario_id=None,
        )


@pytest.mark.asyncio
async def test_traslado_enviado_bodega_destino_inexistente_falla(
    test_session: AsyncSession, bodega_a, producto_test: Producto,
):
    await StockBodegaService.aplicar_entrada(
        test_session, producto_test.id, bodega_a.id, cantidad=5, costo_unitario=Decimal("50"),
        subtipo="compra_nacional",
    )
    with pytest.raises(ValueError, match="Bodega destino"):
        await MovimientosInventarioService.registrar_salida(
            test_session,
            MovimientoSalidaCreate(
                subtipo="traslado_enviado", producto_id=producto_test.id, bodega_id=bodega_a.id,
                cantidad=1, bodega_destino_id=uuid.uuid4(),
            ),
            usuario_id=None,
        )


@pytest.mark.asyncio
async def test_obsequio_salida_ok(test_session: AsyncSession, bodega_a, producto_test: Producto):
    await StockBodegaService.aplicar_entrada(
        test_session, producto_test.id, bodega_a.id, cantidad=5, costo_unitario=Decimal("50"),
        subtipo="compra_nacional",
    )
    movimiento = await MovimientosInventarioService.registrar_salida(
        test_session,
        MovimientoSalidaCreate(
            subtipo="obsequio_salida", producto_id=producto_test.id, bodega_id=bodega_a.id, cantidad=1,
        ),
        usuario_id=None,
    )
    assert movimiento.saldo_posterior == 4


@pytest.mark.asyncio
async def test_prestamo_devolucion_ok(test_session: AsyncSession, bodega_a, producto_test: Producto):
    prestamo = await MovimientosInventarioService.registrar_entrada(
        test_session,
        MovimientoEntradaCreate(
            subtipo="prestamo_recibido", producto_id=producto_test.id, bodega_id=bodega_a.id, cantidad=5,
        ),
        usuario_id=None,
    )
    devolucion = await MovimientosInventarioService.registrar_salida(
        test_session,
        MovimientoSalidaCreate(
            subtipo="prestamo_devolucion", producto_id=producto_test.id, bodega_id=bodega_a.id,
            cantidad=3, referencia_movimiento_id=prestamo.id,
        ),
        usuario_id=None,
    )
    assert devolucion.saldo_posterior == 2


@pytest.mark.asyncio
async def test_prestamo_devolucion_excede_pendiente_falla(
    test_session: AsyncSession, bodega_a, producto_test: Producto,
):
    prestamo = await MovimientosInventarioService.registrar_entrada(
        test_session,
        MovimientoEntradaCreate(
            subtipo="prestamo_recibido", producto_id=producto_test.id, bodega_id=bodega_a.id, cantidad=5,
        ),
        usuario_id=None,
    )
    with pytest.raises(ValueError, match="excede lo pendiente"):
        await MovimientosInventarioService.registrar_salida(
            test_session,
            MovimientoSalidaCreate(
                subtipo="prestamo_devolucion", producto_id=producto_test.id, bodega_id=bodega_a.id,
                cantidad=6, referencia_movimiento_id=prestamo.id,
            ),
            usuario_id=None,
        )


@pytest.mark.asyncio
async def test_prestamo_devolucion_sin_referencia_falla(
    test_session: AsyncSession, bodega_a, producto_test: Producto,
):
    await StockBodegaService.aplicar_entrada(
        test_session, producto_test.id, bodega_a.id, cantidad=5, costo_unitario=Decimal("50"),
        subtipo="compra_nacional",
    )
    with pytest.raises(ValueError, match="Debe indicar el préstamo"):
        await MovimientosInventarioService.registrar_salida(
            test_session,
            MovimientoSalidaCreate(
                subtipo="prestamo_devolucion", producto_id=producto_test.id, bodega_id=bodega_a.id, cantidad=1,
            ),
            usuario_id=None,
        )


@pytest.mark.asyncio
async def test_aprovechamiento_salida_ok(test_session: AsyncSession, bodega_a, producto_test: Producto):
    await StockBodegaService.aplicar_entrada(
        test_session, producto_test.id, bodega_a.id, cantidad=5, costo_unitario=Decimal("50"),
        subtipo="aprovechamiento_entrada",
    )
    movimiento = await MovimientosInventarioService.registrar_salida(
        test_session,
        MovimientoSalidaCreate(
            subtipo="aprovechamiento_salida", producto_id=producto_test.id, bodega_id=bodega_a.id, cantidad=2,
        ),
        usuario_id=None,
    )
    assert movimiento.saldo_posterior == 3


@pytest.mark.asyncio
async def test_obsolescencia_requiere_motivo(test_session: AsyncSession, bodega_a, producto_test: Producto):
    await StockBodegaService.aplicar_entrada(
        test_session, producto_test.id, bodega_a.id, cantidad=5, costo_unitario=Decimal("50"),
        subtipo="compra_nacional",
    )
    with pytest.raises(ValueError, match="motivo"):
        await MovimientosInventarioService.registrar_salida(
            test_session,
            MovimientoSalidaCreate(
                subtipo="obsolescencia", producto_id=producto_test.id, bodega_id=bodega_a.id, cantidad=1,
            ),
            usuario_id=None,
        )


@pytest.mark.asyncio
async def test_obsolescencia_ok(test_session: AsyncSession, bodega_a, producto_test: Producto):
    await StockBodegaService.aplicar_entrada(
        test_session, producto_test.id, bodega_a.id, cantidad=5, costo_unitario=Decimal("50"),
        subtipo="compra_nacional",
    )
    movimiento = await MovimientosInventarioService.registrar_salida(
        test_session,
        MovimientoSalidaCreate(
            subtipo="obsolescencia", producto_id=producto_test.id, bodega_id=bodega_a.id,
            cantidad=1, motivo="Vencido — retiro definitivo",
        ),
        usuario_id=None,
    )
    assert movimiento.saldo_posterior == 4


@pytest.mark.asyncio
async def test_registrar_salida_producto_inexistente_falla(test_session: AsyncSession, bodega_a):
    with pytest.raises(ValueError, match="Producto"):
        await MovimientosInventarioService.registrar_salida(
            test_session,
            MovimientoSalidaCreate(
                subtipo="obsequio_salida", producto_id=uuid.uuid4(), bodega_id=bodega_a.id, cantidad=1,
            ),
            usuario_id=None,
        )


# ── devolucion (referencia a una entrega ya despachada a una OS) ───────────

@pytest_asyncio.fixture
async def cliente(
    test_session: AsyncSession, tipo_persona_natural: TipoPersona,
    tipo_identificacion_cc: TipoIdentificacion, ciudad_test: Ciudad,
    pais_test: Pais,
) -> Cliente:
    data = ClienteCreate(
        tipo_persona_id=tipo_persona_natural.id, tipo_identificacion_id=tipo_identificacion_cc.id,
        numero_identificacion="55711155", razon_social="Cliente Test Devolucion",
        direccion="Calle 1 #2-3", pais_id=pais_test.id, departamento_id=ciudad_test.departamento_id, ciudad_id=ciudad_test.id,
        telefono="3005556700", email="devolucion@test.com",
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
        propietario_nombre=cliente.razon_social, propietario_cliente_id=cliente.id, patente="MEN123", vin="1HGCM82633A000399", motor="MTR-MEN-001",
        marca_id=marca_test.id, linea_id=linea_test.id, color_id=color_test.id, año=2020,
        clase_vehiculo_id=clase_vehiculo_test.id, tipo_carroceria_id=tipo_carroceria_test.id,
        combustible_id=combustible_test.id, kilometraje=40000,
    )
    vehiculo, _ = await VehiculoService.create_vehiculo(test_session, data)
    return vehiculo


@pytest_asyncio.fixture
async def asesor(test_session: AsyncSession) -> Empleado:
    data = EmpleadoCreate(
        codigo_empleado="EMP-ASESOR-MEN", cedula="98422333", nombre_completo="Asesor Devolucion",
        cargo="asesor posventa", fecha_ingreso=date(2024, 1, 1),
    )
    return await EmpleadoService.create_empleado(test_session, data)


@pytest_asyncio.fixture
async def tecnico(test_session: AsyncSession) -> Empleado:
    data = EmpleadoCreate(
        codigo_empleado="EMP-TEC-MEN", cedula="99422333", nombre_completo="Tecnico Devolucion",
        cargo="tecnico mecanico", fecha_ingreso=date(2024, 1, 1),
    )
    return await EmpleadoService.create_empleado(test_session, data)


async def _asignar_tecnico_directo(session: AsyncSession, orden_id: uuid.UUID, tecnico_id: uuid.UUID) -> None:
    orden = await OrdenTrabajoService.get_by_id(session, orden_id)
    orden.tecnico_id = tecnico_id
    await session.flush()


@pytest_asyncio.fixture
async def nota_salida_item_con_entrega(
    test_session: AsyncSession, cliente: Cliente, vehiculo: Vehiculo, asesor: Empleado,
    tecnico: Empleado, producto_test: Producto, bodega_a,
):
    """WHY: para probar 'devolucion' hace falta una línea de nota de salida
    ya entregada de verdad — se arma el flujo completo (orden -> en_reparacion
    -> nota de salida -> entrega) en vez de insertar filas sueltas, para que
    la línea quede consistente con lo que el resto del sistema espera."""
    orden_data = OrdenCreate(
        cliente_id=cliente.id, vehiculo_id=vehiculo.id, asesor_posventa_id=asesor.id,
        motivo_ingreso="Cambio de correa", kilometraje_ingreso=40000,
        fecha_vencimiento_soat=datetime.now(timezone.utc) + timedelta(days=180),
        fecha_vencimiento_tecnomecanica=datetime.now(timezone.utc) + timedelta(days=90),
        sintomas=[{"descripcion": "Ruido en el motor"}],
    )
    # WHY: sembrar stock ANTES de agregar el repuesto al presupuesto — la
    # reserva de presupuesto (OrdenTrabajoService.agregar_producto) valida
    # contra Producto.stock_actual (agregado global) y el producto arranca
    # en 0.
    await StockBodegaService.aplicar_entrada(
        test_session, producto_test.id, bodega_a.id, cantidad=10, costo_unitario=Decimal("50"),
        subtipo="compra_nacional",
    )

    orden = await OrdenTrabajoService.create_orden(test_session, orden_data)
    await _asignar_tecnico_directo(test_session, orden.id, tecnico.id)
    await OrdenTrabajoService.cambiar_estado(test_session, orden.id, "en_diagnostico")
    # WHY (Fase 5.4, RN-CDG-016): agregar mano de obra/servicios/repuestos
    # ahora exige que el diagnóstico esté confirmado.
    await ControlDiagnosticoService.confirmar_finalizacion(test_session, orden.id, tecnico.id)
    await DiagnosticoService.agregar_mano_obra(
        test_session, orden.id,
        ManoObraCotizadaCreate(descripcion="Cambio de correa", valor_final_aplicado=Decimal("50000")),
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

    nota = await NotaSalidaService.generar_nota_salida(test_session, orden.id, usuario_id=None)
    item = await NotaSalidaService.entregar_item(
        test_session, orden.id, nota.items[0].id, bodega_a.id, cantidad=2, usuario_id=None,
    )
    return item


@pytest.mark.asyncio
async def test_devolucion_ok(
    test_session: AsyncSession, bodega_a, producto_test: Producto, nota_salida_item_con_entrega,
):
    movimiento = await MovimientosInventarioService.registrar_entrada(
        test_session,
        MovimientoEntradaCreate(
            subtipo="devolucion", producto_id=producto_test.id, bodega_id=bodega_a.id,
            cantidad=1, nota_salida_item_id=nota_salida_item_con_entrega.id,
        ),
        usuario_id=None,
    )
    assert movimiento.subtipo == "devolucion"
    assert movimiento.referencia_tipo == "nota_salida_item"


@pytest.mark.asyncio
async def test_devolucion_excede_pendiente_falla(
    test_session: AsyncSession, bodega_a, producto_test: Producto, nota_salida_item_con_entrega,
):
    # WHY: solo se entregaron 2 unidades en el fixture — pedir 3 de vuelta debe fallar.
    with pytest.raises(ValueError, match="excede lo entregado pendiente"):
        await MovimientosInventarioService.registrar_entrada(
            test_session,
            MovimientoEntradaCreate(
                subtipo="devolucion", producto_id=producto_test.id, bodega_id=bodega_a.id,
                cantidad=3, nota_salida_item_id=nota_salida_item_con_entrega.id,
            ),
            usuario_id=None,
        )


@pytest.mark.asyncio
async def test_devolucion_sin_referencia_falla(test_session: AsyncSession, bodega_a, producto_test: Producto):
    with pytest.raises(ValueError, match="Debe indicar la línea"):
        await MovimientosInventarioService.registrar_entrada(
            test_session,
            MovimientoEntradaCreate(
                subtipo="devolucion", producto_id=producto_test.id, bodega_id=bodega_a.id, cantidad=1,
            ),
            usuario_id=None,
        )
