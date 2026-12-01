"""
tests/unit/test_services_cotizacion.py

WHY: Tests del módulo de cotización — link mágico, vista pública (sin
datos internos) y aprobación por línea individual (mano de obra +
repuestos), incluida la liberación de stock reservado al rechazar.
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
from src.schemas.diagnostico import ManoObraCotizadaCreate
from src.schemas.empleados import EmpleadoCreate
from src.schemas.cotizacion import LineaAprobacion
from src.schemas.ordenes_trabajo import OrdenCreate, OrdenProductoAdd, OrdenServicioAdd
from src.schemas.vehiculos import VehiculoCreate
from src.services.clientes import ClienteService
from src.services.control_diagnostico import ControlDiagnosticoService
from src.services.cotizacion import CotizacionService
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
        numero_identificacion="55511122", razon_social="Cliente Test Cotizacion",
        direccion="Calle 1 #2-3", pais_id=pais_test.id, departamento_id=ciudad_test.departamento_id, ciudad_id=ciudad_test.id,
        telefono="3005556677", email="cotizacion@test.com",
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
        propietario_nombre=cliente.razon_social, propietario_cliente_id=cliente.id, patente="COT123", vin="1HGCM82633A000099", motor="MTR-COT-001",
        marca_id=marca_test.id, linea_id=linea_test.id, color_id=color_test.id, año=2020,
        clase_vehiculo_id=clase_vehiculo_test.id, tipo_carroceria_id=tipo_carroceria_test.id, combustible_id=combustible_test.id, kilometraje=40000,
    )
    vehiculo, _ = await VehiculoService.create_vehiculo(test_session, data)
    return vehiculo


@pytest_asyncio.fixture
async def asesor(test_session: AsyncSession) -> Empleado:
    data = EmpleadoCreate(
        codigo_empleado="EMP-ASESOR-COT", cedula="98111222", nombre_completo="Asesor Cotizacion",
        cargo="asesor posventa", fecha_ingreso=date(2024, 1, 1),
    )
    return await EmpleadoService.create_empleado(test_session, data)


@pytest_asyncio.fixture
async def tecnico(test_session: AsyncSession) -> Empleado:
    data = EmpleadoCreate(
        codigo_empleado="EMP-TEC-COT", cedula="99111222", nombre_completo="Tecnico Cotizacion",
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
async def servicio_test(test_session: AsyncSession) -> Servicio:
    servicio = Servicio(
        codigo_servicio="SRV-COT-001", nombre="Cambio de aceite",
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
        motivo_ingreso="Cambio de pastillas de freno", kilometraje_ingreso=40000,
        fecha_vencimiento_soat=datetime.now(timezone.utc) + timedelta(days=180),
        fecha_vencimiento_tecnomecanica=datetime.now(timezone.utc) + timedelta(days=90),
        sintomas=[{"descripcion": "Chirrido al frenar"}],
    )


@pytest_asyncio.fixture
async def orden_pendiente_aprobacion(
    test_session: AsyncSession, orden_data: OrdenCreate, tecnico: Empleado, producto_test: Producto,
):
    """WHY: orden con 1 línea de mano de obra + 1 de repuesto, ya en
    'pendiente_aprobacion' — el punto de partida real para compartir una
    cotización (no se puede compartir antes)."""
    orden = await OrdenTrabajoService.create_orden(test_session, orden_data)
    await _asignar_tecnico_directo(test_session, orden.id, tecnico.id)
    await OrdenTrabajoService.cambiar_estado(test_session, orden.id, "en_diagnostico")
    # WHY (Fase 5.4, RN-CDG-016): agregar mano de obra/servicios/repuestos
    # ahora exige que el diagnóstico esté confirmado — cualquier empleado
    # activo sirve para el gate en este contexto de test.
    await ControlDiagnosticoService.confirmar_finalizacion(test_session, orden.id, tecnico.id)

    await DiagnosticoService.agregar_mano_obra(
        test_session, orden.id,
        ManoObraCotizadaCreate(descripcion="Cambio de pastillas de freno", valor_final_aplicado=Decimal("50000")),
    )
    await OrdenTrabajoService.agregar_producto(
        test_session, orden.id, OrdenProductoAdd(producto_id=producto_test.id, cantidad=Decimal("2")),
    )
    await OrdenTrabajoService.consolidar_presupuesto(test_session, orden.id)
    await OrdenTrabajoService.cambiar_estado(test_session, orden.id, "pendiente_aprobacion")

    return await OrdenTrabajoService.get_by_id(test_session, orden.id)


@pytest_asyncio.fixture
async def orden_pendiente_aprobacion_con_servicio(
    test_session: AsyncSession, orden_pendiente_aprobacion, servicio_test: Servicio,
):
    """WHY: agrega también un OrdenServicio (M1, catálogo "Servicios") a una
    orden ya cotizable — para probar que el módulo de cotización también ve
    y permite aprobar/rechazar estas líneas, no solo mano_obra_cotizada/
    productos (M2/M3)."""
    await OrdenTrabajoService.agregar_servicio(
        test_session, orden_pendiente_aprobacion.id, OrdenServicioAdd(servicio_id=servicio_test.id),
    )
    return await OrdenTrabajoService.get_by_id(test_session, orden_pendiente_aprobacion.id)


# ── generar_token ─────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_generar_token_ok(test_session: AsyncSession, orden_pendiente_aprobacion):
    token_obj = await CotizacionService.generar_token(test_session, orden_pendiente_aprobacion.id)
    assert token_obj.token
    assert token_obj.orden_id == orden_pendiente_aprobacion.id
    assert token_obj.fecha_confirmacion is None
    expiracion = token_obj.fecha_expiracion.replace(tzinfo=timezone.utc) if token_obj.fecha_expiracion.tzinfo is None else token_obj.fecha_expiracion
    assert expiracion > datetime.now(timezone.utc)


@pytest.mark.asyncio
async def test_generar_token_fuera_de_pendiente_aprobacion_falla(
    test_session: AsyncSession, orden_data: OrdenCreate,
):
    orden = await OrdenTrabajoService.create_orden(test_session, orden_data)
    with pytest.raises(ValueError, match="pendiente_aprobacion"):
        await CotizacionService.generar_token(test_session, orden.id)


@pytest.mark.asyncio
async def test_generar_token_orden_inexistente_falla(test_session: AsyncSession):
    with pytest.raises(ValueError, match="no encontrada"):
        await CotizacionService.generar_token(test_session, uuid.uuid4())


@pytest.mark.asyncio
async def test_generar_token_con_solo_servicio_ok(
    test_session: AsyncSession, orden_data: OrdenCreate, tecnico: Empleado, servicio_test: Servicio,
):
    """WHY: antes de este fix, una orden con SOLO un OrdenServicio (agregado
    vía la sección "Servicios", sin pasar por diagnóstico ni un paquete) no
    se podía compartir — generar_token fallaba con "cotización vacía"
    porque solo miraba mano_obra_cotizada/productos, ignorando servicios."""
    orden = await OrdenTrabajoService.create_orden(test_session, orden_data)
    await _asignar_tecnico_directo(test_session, orden.id, tecnico.id)
    await OrdenTrabajoService.cambiar_estado(test_session, orden.id, "en_diagnostico")
    # WHY (Fase 5.4, RN-CDG-016): agregar mano de obra/servicios/repuestos
    # ahora exige que el diagnóstico esté confirmado — cualquier empleado
    # activo sirve para el gate en este contexto de test.
    await ControlDiagnosticoService.confirmar_finalizacion(test_session, orden.id, tecnico.id)
    await OrdenTrabajoService.agregar_servicio(
        test_session, orden.id, OrdenServicioAdd(servicio_id=servicio_test.id),
    )
    await OrdenTrabajoService.cambiar_estado(test_session, orden.id, "pendiente_aprobacion")

    token_obj = await CotizacionService.generar_token(test_session, orden.id)

    assert token_obj.token


# ── obtener_cotizacion_publica ───────────────────────────────────────────

@pytest.mark.asyncio
async def test_obtener_cotizacion_publica_incluye_lineas(
    test_session: AsyncSession, orden_pendiente_aprobacion,
):
    token_obj = await CotizacionService.generar_token(test_session, orden_pendiente_aprobacion.id)
    vista = await CotizacionService.obtener_cotizacion_publica(test_session, token_obj.token)

    assert vista.numero_orden == orden_pendiente_aprobacion.numero_orden
    assert len(vista.mano_obra) == 1
    assert len(vista.productos) == 1
    assert vista.mano_obra[0].aprobado_cliente is None  # pendiente
    assert vista.productos[0].aprobado_cliente is None
    assert vista.ya_confirmada is False


@pytest.mark.asyncio
async def test_obtener_cotizacion_publica_no_expone_datos_internos(
    test_session: AsyncSession, orden_pendiente_aprobacion,
):
    """WHY: el schema público no debe traer costo_unitario/cotizado_por —
    verificado indirectamente: el schema Pydantic ni siquiera define esos
    campos, así que construirlo ya prueba que no se filtran."""
    token_obj = await CotizacionService.generar_token(test_session, orden_pendiente_aprobacion.id)
    vista = await CotizacionService.obtener_cotizacion_publica(test_session, token_obj.token)
    dumped = vista.model_dump()
    assert "costo_unitario" not in str(dumped)
    assert "cotizado_por" not in str(dumped)


@pytest.mark.asyncio
async def test_obtener_cotizacion_publica_incluye_servicios(
    test_session: AsyncSession, orden_pendiente_aprobacion_con_servicio,
):
    token_obj = await CotizacionService.generar_token(test_session, orden_pendiente_aprobacion_con_servicio.id)
    vista = await CotizacionService.obtener_cotizacion_publica(test_session, token_obj.token)

    assert len(vista.servicios) == 1
    assert vista.servicios[0].descripcion == "Cambio de aceite"
    assert vista.servicios[0].subtotal == Decimal("50000")
    assert vista.servicios[0].aprobado_cliente is None


@pytest.mark.asyncio
async def test_obtener_cotizacion_token_invalido_falla(test_session: AsyncSession):
    with pytest.raises(ValueError, match="no es válido"):
        await CotizacionService.obtener_cotizacion_publica(test_session, "token-inventado")


@pytest.mark.asyncio
async def test_obtener_cotizacion_token_expirado_falla(
    test_session: AsyncSession, orden_pendiente_aprobacion,
):
    token_obj = await CotizacionService.generar_token(test_session, orden_pendiente_aprobacion.id, dias_validez=-1)
    with pytest.raises(ValueError, match="expiró"):
        await CotizacionService.obtener_cotizacion_publica(test_session, token_obj.token)


# ── confirmar_cotizacion ──────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_confirmar_todo_aprobado_pasa_a_aprobada(
    test_session: AsyncSession, orden_pendiente_aprobacion,
):
    token_obj = await CotizacionService.generar_token(test_session, orden_pendiente_aprobacion.id)
    mo_id = orden_pendiente_aprobacion.mano_obra_cotizada[0].id
    prod_id = orden_pendiente_aprobacion.productos[0].id

    orden = await CotizacionService.confirmar_cotizacion(
        test_session, token_obj.token,
        [LineaAprobacion(tipo="mano_obra", id=mo_id, aprobado=True),
         LineaAprobacion(tipo="producto", id=prod_id, aprobado=True)],
    )

    assert orden.estado == "aprobada"
    assert orden.autorizada_cliente is True


@pytest.mark.asyncio
async def test_confirmar_todo_rechazado_pasa_a_rechazada_y_libera_stock(
    test_session: AsyncSession, orden_pendiente_aprobacion, producto_test: Producto,
):
    stock_reservado_antes = producto_test.stock_reservado
    assert stock_reservado_antes == 2  # reservado al agregar el producto a la orden

    token_obj = await CotizacionService.generar_token(test_session, orden_pendiente_aprobacion.id)
    mo_id = orden_pendiente_aprobacion.mano_obra_cotizada[0].id
    prod_id = orden_pendiente_aprobacion.productos[0].id

    orden = await CotizacionService.confirmar_cotizacion(
        test_session, token_obj.token,
        [LineaAprobacion(tipo="mano_obra", id=mo_id, aprobado=False),
         LineaAprobacion(tipo="producto", id=prod_id, aprobado=False)],
    )

    assert orden.estado == "rechazada"
    await test_session.refresh(producto_test)
    assert producto_test.stock_reservado == 0  # liberado


@pytest.mark.asyncio
async def test_confirmar_parcial_aprueba_orden_pero_marca_lineas_correctamente(
    test_session: AsyncSession, orden_pendiente_aprobacion, producto_test: Producto,
):
    """WHY: el cliente puede aprobar la mano de obra pero rechazar el
    repuesto — la orden pasa a 'aprobada' (al menos 1 línea aprobada) pero
    cada línea guarda su propia decisión, y el repuesto rechazado libera
    su stock aunque el resto de la cotización sí siga adelante."""
    token_obj = await CotizacionService.generar_token(test_session, orden_pendiente_aprobacion.id)
    mo_id = orden_pendiente_aprobacion.mano_obra_cotizada[0].id
    prod_id = orden_pendiente_aprobacion.productos[0].id

    orden = await CotizacionService.confirmar_cotizacion(
        test_session, token_obj.token,
        [LineaAprobacion(tipo="mano_obra", id=mo_id, aprobado=True),
         LineaAprobacion(tipo="producto", id=prod_id, aprobado=False)],
    )

    assert orden.estado == "aprobada"
    mo = next(m for m in orden.mano_obra_cotizada if m.id == mo_id)
    prod = next(p for p in orden.productos if p.id == prod_id)
    assert mo.aprobado_cliente is True
    assert prod.aprobado_cliente is False
    await test_session.refresh(producto_test)
    assert producto_test.stock_reservado == 0


@pytest.mark.asyncio
async def test_confirmar_rechaza_servicio_individual(
    test_session: AsyncSession, orden_pendiente_aprobacion_con_servicio,
):
    """WHY: pedido explícito del usuario — el cliente debe poder retirar
    (rechazar) un servicio del catálogo M1 igual que rechaza mano de obra
    libre o un repuesto, sin que eso tumbe el resto de la cotización."""
    orden = orden_pendiente_aprobacion_con_servicio
    token_obj = await CotizacionService.generar_token(test_session, orden.id)
    mo_id = orden.mano_obra_cotizada[0].id
    servicio_id = orden.servicios[0].id
    prod_id = orden.productos[0].id

    resultado = await CotizacionService.confirmar_cotizacion(
        test_session, token_obj.token,
        [
            LineaAprobacion(tipo="mano_obra", id=mo_id, aprobado=True),
            LineaAprobacion(tipo="servicio", id=servicio_id, aprobado=False),
            LineaAprobacion(tipo="producto", id=prod_id, aprobado=True),
        ],
    )

    assert resultado.estado == "aprobada"
    servicio_linea = next(s for s in resultado.servicios if s.id == servicio_id)
    assert servicio_linea.aprobado_cliente is False


@pytest.mark.asyncio
async def test_confirmar_dos_veces_falla(test_session: AsyncSession, orden_pendiente_aprobacion):
    token_obj = await CotizacionService.generar_token(test_session, orden_pendiente_aprobacion.id)
    mo_id = orden_pendiente_aprobacion.mano_obra_cotizada[0].id
    prod_id = orden_pendiente_aprobacion.productos[0].id
    aprobaciones = [
        LineaAprobacion(tipo="mano_obra", id=mo_id, aprobado=True),
        LineaAprobacion(tipo="producto", id=prod_id, aprobado=True),
    ]

    await CotizacionService.confirmar_cotizacion(test_session, token_obj.token, aprobaciones)
    with pytest.raises(ValueError, match="ya fue confirmada"):
        await CotizacionService.confirmar_cotizacion(test_session, token_obj.token, aprobaciones)


@pytest.mark.asyncio
async def test_confirmar_con_lineas_incompletas_falla(
    test_session: AsyncSession, orden_pendiente_aprobacion,
):
    token_obj = await CotizacionService.generar_token(test_session, orden_pendiente_aprobacion.id)
    mo_id = orden_pendiente_aprobacion.mano_obra_cotizada[0].id

    with pytest.raises(ValueError, match="todas las líneas"):
        await CotizacionService.confirmar_cotizacion(
            test_session, token_obj.token, [LineaAprobacion(tipo="mano_obra", id=mo_id, aprobado=True)],
        )


@pytest.mark.asyncio
async def test_confirmar_linea_ajena_a_la_orden_falla(
    test_session: AsyncSession, orden_pendiente_aprobacion,
):
    token_obj = await CotizacionService.generar_token(test_session, orden_pendiente_aprobacion.id)
    with pytest.raises(ValueError, match="todas las líneas"):
        await CotizacionService.confirmar_cotizacion(
            test_session, token_obj.token,
            [LineaAprobacion(tipo="mano_obra", id=uuid.uuid4(), aprobado=True)],
        )


# ── get_token_vigente ─────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_get_token_vigente_sin_tokens_retorna_none(
    test_session: AsyncSession, orden_pendiente_aprobacion,
):
    token_obj = await CotizacionService.get_token_vigente(test_session, orden_pendiente_aprobacion.id)
    assert token_obj is None


@pytest.mark.asyncio
async def test_get_token_vigente_retorna_token_activo(
    test_session: AsyncSession, orden_pendiente_aprobacion,
):
    generado = await CotizacionService.generar_token(test_session, orden_pendiente_aprobacion.id)
    encontrado = await CotizacionService.get_token_vigente(test_session, orden_pendiente_aprobacion.id)
    assert encontrado is not None
    assert encontrado.token == generado.token


@pytest.mark.asyncio
async def test_get_token_vigente_ignora_expirado(
    test_session: AsyncSession, orden_pendiente_aprobacion,
):
    await CotizacionService.generar_token(test_session, orden_pendiente_aprobacion.id, dias_validez=-1)
    encontrado = await CotizacionService.get_token_vigente(test_session, orden_pendiente_aprobacion.id)
    assert encontrado is None


@pytest.mark.asyncio
async def test_get_token_vigente_ignora_confirmado(
    test_session: AsyncSession, orden_pendiente_aprobacion,
):
    token_obj = await CotizacionService.generar_token(test_session, orden_pendiente_aprobacion.id)
    mo_id = orden_pendiente_aprobacion.mano_obra_cotizada[0].id
    prod_id = orden_pendiente_aprobacion.productos[0].id
    await CotizacionService.confirmar_cotizacion(
        test_session, token_obj.token,
        [LineaAprobacion(tipo="mano_obra", id=mo_id, aprobado=True),
         LineaAprobacion(tipo="producto", id=prod_id, aprobado=True)],
    )
    encontrado = await CotizacionService.get_token_vigente(test_session, orden_pendiente_aprobacion.id)
    assert encontrado is None


# ── Inmutabilidad post-respuesta (RN-PRE-011/012, auditoría CTI v2) ────────
# WHY: una vez que el cliente respondió (aprobada/rechazada) el presupuesto
# no debe poder seguir editándose por fuera del flujo de nueva versión —
# si no, "nueva versión" no significaría nada.

async def _rechazar_todo(session: AsyncSession, orden) -> None:
    token_obj = await CotizacionService.generar_token(session, orden.id)
    aprobaciones = (
        [LineaAprobacion(tipo="mano_obra", id=m.id, aprobado=False) for m in orden.mano_obra_cotizada]
        + [LineaAprobacion(tipo="servicio", id=s.id, aprobado=False) for s in orden.servicios]
        + [LineaAprobacion(tipo="producto", id=p.id, aprobado=False) for p in orden.productos]
    )
    await CotizacionService.confirmar_cotizacion(session, token_obj.token, aprobaciones)


@pytest.mark.asyncio
async def test_agregar_producto_sobre_orden_aprobada_rechaza(
    test_session: AsyncSession, orden_pendiente_aprobacion, producto_test: Producto,
):
    token_obj = await CotizacionService.generar_token(test_session, orden_pendiente_aprobacion.id)
    mo_id = orden_pendiente_aprobacion.mano_obra_cotizada[0].id
    prod_id = orden_pendiente_aprobacion.productos[0].id
    await CotizacionService.confirmar_cotizacion(
        test_session, token_obj.token,
        [LineaAprobacion(tipo="mano_obra", id=mo_id, aprobado=True),
         LineaAprobacion(tipo="producto", id=prod_id, aprobado=True)],
    )

    with pytest.raises(ValueError, match="nueva versión"):
        await OrdenTrabajoService.agregar_producto(
            test_session, orden_pendiente_aprobacion.id,
            OrdenProductoAdd(producto_id=producto_test.id, cantidad=Decimal("1")),
        )


@pytest.mark.asyncio
async def test_agregar_mano_obra_sobre_orden_rechazada_rechaza(
    test_session: AsyncSession, orden_pendiente_aprobacion,
):
    await _rechazar_todo(test_session, orden_pendiente_aprobacion)

    with pytest.raises(ValueError, match="nueva versión"):
        await DiagnosticoService.agregar_mano_obra(
            test_session, orden_pendiente_aprobacion.id,
            ManoObraCotizadaCreate(descripcion="Otra reparación", valor_final_aplicado=Decimal("20000")),
        )


@pytest.mark.asyncio
async def test_quitar_producto_sobre_orden_rechazada_rechaza(
    test_session: AsyncSession, orden_pendiente_aprobacion,
):
    prod_id = orden_pendiente_aprobacion.productos[0].id
    await _rechazar_todo(test_session, orden_pendiente_aprobacion)

    with pytest.raises(ValueError, match="nueva versión"):
        await OrdenTrabajoService.quitar_producto(test_session, orden_pendiente_aprobacion.id, prod_id)


# ── generar_nueva_version (RN-PREV, Fase 8, alcance incremental) ──────────

@pytest.mark.asyncio
async def test_generar_nueva_version_fuera_de_rechazada_falla(
    test_session: AsyncSession, orden_pendiente_aprobacion,
):
    with pytest.raises(ValueError, match="RN-PREV-001"):
        await CotizacionService.generar_nueva_version(test_session, orden_pendiente_aprobacion.id)


@pytest.mark.asyncio
async def test_generar_nueva_version_orden_inexistente_falla(test_session: AsyncSession):
    with pytest.raises(ValueError, match="no encontrada"):
        await CotizacionService.generar_nueva_version(test_session, uuid.uuid4())


@pytest.mark.asyncio
async def test_generar_nueva_version_reabre_a_pendiente_aprobacion(
    test_session: AsyncSession, orden_pendiente_aprobacion,
):
    assert orden_pendiente_aprobacion.version_cotizacion == 1
    await _rechazar_todo(test_session, orden_pendiente_aprobacion)

    orden = await CotizacionService.generar_nueva_version(test_session, orden_pendiente_aprobacion.id)

    assert orden.estado == "pendiente_aprobacion"
    assert orden.version_cotizacion == 2


@pytest.mark.asyncio
async def test_generar_nueva_version_resetea_rechazadas_a_pendiente(
    test_session: AsyncSession, orden_pendiente_aprobacion,
):
    """RN-PREV-031: conceptos rechazados que se reincorporan quedan
    'Pendiente de Revisión' (aprobado_cliente=None) y se etiquetan con la
    nueva versión."""
    await _rechazar_todo(test_session, orden_pendiente_aprobacion)

    orden = await CotizacionService.generar_nueva_version(test_session, orden_pendiente_aprobacion.id)

    assert orden.mano_obra_cotizada[0].aprobado_cliente is None
    assert orden.mano_obra_cotizada[0].version == 2
    assert orden.productos[0].aprobado_cliente is None
    assert orden.productos[0].version == 2


@pytest.mark.asyncio
async def test_generar_nueva_version_mantiene_lineas_ya_aprobadas(
    test_session: AsyncSession, orden_pendiente_aprobacion,
):
    """
    RN-PREV-009/010: solo las líneas RECHAZADAS se resetean al generar una
    nueva versión — una línea ya aprobada se mantiene aprobada, en su
    versión original.

    WHY se fuerza el estado a mano en vez de pasar por confirmar_cotizacion:
    con el flujo público actual, 'rechazada' solo se alcanza cuando TODAS
    las líneas se rechazaron (aprobados == 0) — no hay hoy un camino público
    donde una orden 'rechazada' tenga alguna línea ya aprobada. Este test
    verifica la lógica de generar_nueva_version() en aislamiento (qué hace
    con cada línea según su aprobado_cliente), no el camino para llegar ahí
    — relevante si en el futuro se separan responsables de pago (fuera de
    alcance de este bloque) y una orden puede tener aprobaciones mixtas
    conviviendo con 'rechazada'.
    """
    orden = orden_pendiente_aprobacion
    orden.mano_obra_cotizada[0].aprobado_cliente = True
    orden.productos[0].aprobado_cliente = False
    orden.estado = "rechazada"
    await test_session.flush()

    actualizada = await CotizacionService.generar_nueva_version(test_session, orden.id)

    mo = next(m for m in actualizada.mano_obra_cotizada if m.id == orden.mano_obra_cotizada[0].id)
    prod = next(p for p in actualizada.productos if p.id == orden.productos[0].id)
    assert mo.aprobado_cliente is True  # no se tocó
    assert mo.version == 1  # se queda en la versión original
    assert prod.aprobado_cliente is None  # se reincorpora pendiente
    assert prod.version == 2
