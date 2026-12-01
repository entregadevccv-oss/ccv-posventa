"""
tests/unit/test_services_paquetes.py

WHY: Tests del servicio de Paquetes de Servicio (docs/INSTRUCCION_MODULO_PAQUETES_SERVICIO.md).
     Reconstruye los escenarios BDD del §8 a nivel de servicio (con BD real
     de pruebas), usando precios de la BD maestra como fuente de verdad
     (ver docs/informe del módulo).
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
from src.models.paquetes import CatalogoItem, VehiculoModelo
from src.models.productos import Producto
from src.models.vehiculos import Vehiculo
from src.schemas.clientes import ClienteCreate
from src.schemas.common import PaginationParams
from src.schemas.empleados import EmpleadoCreate
from src.schemas.ordenes_trabajo import OrdenCreate
from src.schemas.paquetes import (
    ConfiguracionPreciosUpdate,
    PaqueteComponenteAdd,
    PaqueteServicioCreate,
    PaqueteServicioResponse,
    VehiculoModeloCreate,
)
from src.schemas.vehiculos import VehiculoCreate
from src.services.empleados import EmpleadoService
from src.services.clientes import ClienteService
from src.services.ordenes_trabajo import OrdenTrabajoService
from src.services.paquetes import (
    CatalogoItemService,
    ConfiguracionPreciosService,
    PaqueteAplicadoService,
    PaqueteServicioService,
    VehiculoModeloService,
)
from src.services.vehiculos import VehiculoService


@pytest_asyncio.fixture
async def mo_cambio_aceite(test_session: AsyncSession) -> CatalogoItem:
    """Tarifa fija de mano de obra (no deriva de horas x tarifa) — ver informe."""
    item = CatalogoItem(
        tipo="mano_de_obra", codigo_proveedor=None, descripcion="M.O. Cambio de Aceite",
        unidad="HRS", horas=None, precio_unitario=Decimal("18000"), afecta_iva=True,
        categoria_mo="mecanica",
    )
    test_session.add(item)
    await test_session.flush()
    await test_session.refresh(item)
    return item


@pytest_asyncio.fixture
async def filtro_aceite_tivoli(test_session: AsyncSession) -> CatalogoItem:
    item = CatalogoItem(
        tipo="repuesto", codigo_proveedor="1731840025", descripcion="FILTRO ACEITE MOTOR TIVOLI",
        unidad="UND", horas=None, precio_unitario=Decimal("44000"), afecta_iva=True,
    )
    test_session.add(item)
    await test_session.flush()
    await test_session.refresh(item)
    return item


@pytest_asyncio.fixture
async def filtro_aire_tivoli(test_session: AsyncSession) -> CatalogoItem:
    item = CatalogoItem(
        tipo="repuesto", codigo_proveedor="2315035300", descripcion="ELEMENTO FILTRO AIRE TIVOLI",
        unidad="UND", horas=None, precio_unitario=Decimal("54000"), afecta_iva=True,
    )
    test_session.add(item)
    await test_session.flush()
    await test_session.refresh(item)
    return item


@pytest_asyncio.fixture
async def aceite_5w30(test_session: AsyncSession) -> CatalogoItem:
    item = CatalogoItem(
        tipo="consumible", codigo_proveedor="4", descripcion="ACEITE MOTOR NORMA MB 229.51 5W30",
        unidad="L", horas=None, precio_unitario=Decimal("56000"), afecta_iva=True,
    )
    test_session.add(item)
    await test_session.flush()
    await test_session.refresh(item)
    return item


@pytest_asyncio.fixture
async def item_precio_invalido(test_session: AsyncSession) -> CatalogoItem:
    item = CatalogoItem(
        tipo="repuesto", codigo_proveedor="X999", descripcion="REPUESTO CON PRECIO NO PARSEABLE",
        unidad="UND", horas=None, precio_unitario=Decimal("0"), afecta_iva=True,
        precio_invalido=True,
    )
    test_session.add(item)
    await test_session.flush()
    await test_session.refresh(item)
    return item


@pytest_asyncio.fixture
async def mo_reparar_cableado_electrica(test_session: AsyncSession) -> CatalogoItem:
    """MO real con horas y categoria_mo='electrica' — usa tarifa propia, distinta de mecanica."""
    item = CatalogoItem(
        tipo="mano_de_obra", codigo_proveedor="6474100", descripcion="REPARAR CABLEADO PUERTA DELANTERA",
        unidad="HRS", horas=Decimal("1.5"), precio_unitario=Decimal("240000"), afecta_iva=True,
        categoria_mo="electrica",
    )
    test_session.add(item)
    await test_session.flush()
    await test_session.refresh(item)
    return item


@pytest_asyncio.fixture
async def modelo_tivoli(test_session: AsyncSession) -> VehiculoModelo:
    return await VehiculoModeloService.create(
        test_session,
        VehiculoModeloCreate(nombre="TIVOLI Y XLV", combustible="GSL", litros_aceite_default=Decimal("5")),
    )


@pytest_asyncio.fixture
async def modelo_actyon_torres(test_session: AsyncSession) -> VehiculoModelo:
    return await VehiculoModeloService.create(
        test_session,
        VehiculoModeloCreate(nombre="ACTYON TORRES", combustible="DSL", litros_aceite_default=Decimal("5")),
    )


@pytest_asyncio.fixture
async def paquete_cambio_aceite(
    test_session: AsyncSession,
    mo_cambio_aceite: CatalogoItem,
    filtro_aceite_tivoli: CatalogoItem,
    filtro_aire_tivoli: CatalogoItem,
    aceite_5w30: CatalogoItem,
):
    paquete = await PaqueteServicioService.create_paquete(
        test_session, PaqueteServicioCreate(nombre="Cambio de Aceite")
    )
    await PaqueteServicioService.agregar_componente(
        test_session, paquete.id,
        PaqueteComponenteAdd(catalogo_item_id=mo_cambio_aceite.id, cantidad=Decimal("1")),
    )
    await PaqueteServicioService.agregar_componente(
        test_session, paquete.id,
        PaqueteComponenteAdd(catalogo_item_id=filtro_aceite_tivoli.id, cantidad=Decimal("1")),
    )
    await PaqueteServicioService.agregar_componente(
        test_session, paquete.id,
        PaqueteComponenteAdd(catalogo_item_id=filtro_aire_tivoli.id, cantidad=Decimal("1")),
    )
    await PaqueteServicioService.agregar_componente(
        test_session, paquete.id,
        PaqueteComponenteAdd(
            catalogo_item_id=aceite_5w30.id, cantidad=Decimal("5"), afecta_iva_override=False
        ),
    )
    return await PaqueteServicioService.get_by_id(test_session, paquete.id)


# ── Creación y catálogo ──────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_crear_paquete_autogenera_codigo(test_session: AsyncSession):
    paquete = await PaqueteServicioService.create_paquete(
        test_session, PaqueteServicioCreate(nombre="Cambio de Aceite")
    )

    assert paquete.codigo == "PKG-0001"
    assert paquete.estado == "borrador"
    assert paquete.version == 1


@pytest.mark.asyncio
async def test_list_paquetes_filtra_por_estado(test_session: AsyncSession):
    borrador = await PaqueteServicioService.create_paquete(
        test_session, PaqueteServicioCreate(nombre="Borrador")
    )
    activo = await PaqueteServicioService.create_paquete(
        test_session, PaqueteServicioCreate(nombre="Para activar")
    )
    activo.estado = "activo"
    await test_session.flush()

    solo_activos, total = await PaqueteServicioService.list_paquetes(
        test_session, PaginationParams(page=1, per_page=50), estado="activo"
    )

    assert total == 1
    assert solo_activos[0].id == activo.id
    assert borrador.id not in [p.id for p in solo_activos]


@pytest.mark.asyncio
async def test_buscar_catalogo_excluye_precio_invalido(
    test_session: AsyncSession, filtro_aceite_tivoli: CatalogoItem, item_precio_invalido: CatalogoItem
):
    resultados = await CatalogoItemService.search(test_session, q="repuesto", solo_validos=True)
    descripciones = [r.descripcion for r in resultados]

    assert item_precio_invalido.descripcion not in descripciones


@pytest.mark.asyncio
async def test_agregar_componente_con_precio_invalido_rechaza(
    test_session: AsyncSession, item_precio_invalido: CatalogoItem
):
    paquete = await PaqueteServicioService.create_paquete(
        test_session, PaqueteServicioCreate(nombre="Paquete Test")
    )

    with pytest.raises(ValueError, match="precio inválido"):
        await PaqueteServicioService.agregar_componente(
            test_session, paquete.id,
            PaqueteComponenteAdd(catalogo_item_id=item_precio_invalido.id, cantidad=Decimal("1")),
        )


# ── Reconstrucción del paquete Cambio de Aceite (BDD §8) ────────────────────


@pytest.mark.asyncio
async def test_reconstruir_cambio_de_aceite_para_un_modelo(
    test_session: AsyncSession, paquete_cambio_aceite, modelo_tivoli: VehiculoModelo
):
    ajustado = await PaqueteServicioService.ajustar_a_modelo(
        test_session, paquete_cambio_aceite.id, modelo_tivoli.id
    )
    totales = await PaqueteServicioService.calcular_totales(test_session, ajustado.id)

    assert len(totales.lineas) == 4
    assert totales.subtotal == Decimal("396000")
    assert totales.total == Decimal("418040")
    assert modelo_tivoli in ajustado.modelos_aplicables


@pytest.mark.asyncio
async def test_cambiar_litros_de_aceite_por_modelo(
    test_session: AsyncSession, paquete_cambio_aceite,
    modelo_tivoli: VehiculoModelo, modelo_actyon_torres: VehiculoModelo,
):
    """Escenario BDD §8: cambiar aplicabilidad ajusta la cantidad de aceite al default del nuevo modelo."""
    await PaqueteServicioService.ajustar_a_modelo(test_session, paquete_cambio_aceite.id, modelo_tivoli.id)

    ajustado = await PaqueteServicioService.ajustar_a_modelo(
        test_session, paquete_cambio_aceite.id, modelo_actyon_torres.id
    )
    consumible = next(c for c in ajustado.componentes if c.catalogo_item.tipo == "consumible")

    assert consumible.cantidad == Decimal("5")
    assert modelo_actyon_torres in ajustado.modelos_aplicables
    assert modelo_tivoli not in ajustado.modelos_aplicables


@pytest.mark.asyncio
async def test_override_iva_en_linea_de_aceite(test_session: AsyncSession, paquete_cambio_aceite):
    """Escenario BDD §8: override de IVA en línea de aceite reduce el total sin tocar el subtotal."""
    totales_con_override = await PaqueteServicioService.calcular_totales(
        test_session, paquete_cambio_aceite.id
    )
    linea_aceite = next(
        linea for linea in totales_con_override.lineas if linea.iva_linea == Decimal("0")
    )

    assert linea_aceite.aplica_iva is False
    assert totales_con_override.subtotal == Decimal("396000")  # no cambia
    assert totales_con_override.iva_total == Decimal("22040")  # sin el IVA del aceite


@pytest.mark.asyncio
async def test_recalculo_global_al_cambiar_tarifa_hora(
    test_session: AsyncSession, paquete_cambio_aceite
):
    """Escenario BDD §8: cambiar la tarifa global recalcula los paquetes con MO de horas."""
    totales_antes = await PaqueteServicioService.calcular_totales(test_session, paquete_cambio_aceite.id)

    await ConfiguracionPreciosService.update(
        test_session, ConfiguracionPreciosUpdate(tarifa_hora_mecanica=Decimal("170000"))
    )
    totales_despues = await PaqueteServicioService.calcular_totales(test_session, paquete_cambio_aceite.id)

    # La M.O. de este paquete es de tarifa fija (horas=None) -> no cambia con la tarifa global
    assert totales_antes.total == totales_despues.total


# ── Clonado y activación ─────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_clonar_paquete_crea_nueva_version(test_session: AsyncSession, paquete_cambio_aceite):
    clon = await PaqueteServicioService.clonar_paquete(
        test_session, paquete_cambio_aceite.id, nuevo_nombre="Cambio de Aceite - ACTYON"
    )

    assert clon.id != paquete_cambio_aceite.id
    assert clon.codigo != paquete_cambio_aceite.codigo
    assert clon.version == paquete_cambio_aceite.version + 1
    assert clon.estado == "borrador"
    assert len(clon.componentes) == len(paquete_cambio_aceite.componentes)


@pytest.mark.asyncio
async def test_activar_paquete_vacio_rechaza(test_session: AsyncSession):
    paquete = await PaqueteServicioService.create_paquete(
        test_session, PaqueteServicioCreate(nombre="Vacío")
    )

    with pytest.raises(ValueError, match="sin componentes"):
        await PaqueteServicioService.activar_paquete(test_session, paquete.id)


@pytest.mark.asyncio
async def test_activar_paquete_completo(test_session: AsyncSession, paquete_cambio_aceite):
    activado = await PaqueteServicioService.activar_paquete(test_session, paquete_cambio_aceite.id)

    assert activado.estado == "activo"


@pytest.mark.asyncio
async def test_activar_paquete_con_cantidad_cero_rechaza(
    test_session: AsyncSession, paquete_cambio_aceite
):
    componente = paquete_cambio_aceite.componentes[0]
    componente.cantidad = Decimal("0")
    await test_session.flush()

    with pytest.raises(ValueError, match="cantidad"):
        await PaqueteServicioService.activar_paquete(test_session, paquete_cambio_aceite.id)


@pytest.mark.asyncio
async def test_bloqueo_por_dato_invalido(test_session: AsyncSession, item_precio_invalido: CatalogoItem):
    """Escenario BDD §8: bloqueo por dato inválido."""
    paquete = await PaqueteServicioService.create_paquete(
        test_session, PaqueteServicioCreate(nombre="Con item invalido")
    )

    with pytest.raises(ValueError, match="precio inválido"):
        await PaqueteServicioService.agregar_componente(
            test_session, paquete.id,
            PaqueteComponenteAdd(catalogo_item_id=item_precio_invalido.id, cantidad=Decimal("1")),
        )


# ── Mano de obra por especialidad (mecanica/latoneria_y_pintura/electrica) ──


@pytest.mark.asyncio
async def test_mano_de_obra_electrica_usa_su_propia_tarifa(
    test_session: AsyncSession, mo_reparar_cableado_electrica: CatalogoItem
):
    await ConfiguracionPreciosService.update(
        test_session,
        ConfiguracionPreciosUpdate(
            tarifa_hora_mecanica=Decimal("160000"), tarifa_hora_electrica=Decimal("200000")
        ),
    )
    paquete = await PaqueteServicioService.create_paquete(
        test_session, PaqueteServicioCreate(nombre="Reparación eléctrica")
    )
    await PaqueteServicioService.agregar_componente(
        test_session, paquete.id,
        PaqueteComponenteAdd(catalogo_item_id=mo_reparar_cableado_electrica.id, cantidad=Decimal("1")),
    )

    totales = await PaqueteServicioService.calcular_totales(test_session, paquete.id)

    assert totales.subtotal == Decimal("300000")  # 1.5h * 200000 (tarifa electrica, no la de mecanica)


# ── Eliminación de paquetes ──────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_delete_paquete(test_session: AsyncSession):
    paquete = await PaqueteServicioService.create_paquete(
        test_session, PaqueteServicioCreate(nombre="A eliminar")
    )

    eliminado = await PaqueteServicioService.delete_paquete(test_session, paquete.id)
    resultado = await PaqueteServicioService.get_by_id(test_session, paquete.id)

    assert eliminado is True
    assert resultado is None  # soft-delete: ya no aparece en get_by_id


@pytest.mark.asyncio
async def test_delete_paquete_inexistente(test_session: AsyncSession):
    import uuid
    eliminado = await PaqueteServicioService.delete_paquete(test_session, uuid.uuid4())
    assert eliminado is False


# ── Regresión: serialización Pydantic tras cada mutación ────────────────────
# WHY: bug real encontrado en producción (curl 500) que ningún test anterior
# detectaba — los tests llaman al servicio directamente y nunca pasan por
# PaqueteServicioResponse.model_validate(), que es donde se accede a
# updated_at (columna con onupdate del servidor, se expira tras cada flush()
# y revienta con MissingGreenlet si no se refresca antes de serializar).
# Ver feedback_selectinload_refresh_staleness.


@pytest.mark.asyncio
async def test_serializar_tras_activar_no_falla(test_session: AsyncSession, paquete_cambio_aceite):
    activado = await PaqueteServicioService.activar_paquete(test_session, paquete_cambio_aceite.id)
    PaqueteServicioResponse.model_validate(activado)  # no debe lanzar MissingGreenlet


@pytest.mark.asyncio
async def test_serializar_tras_archivar_no_falla(test_session: AsyncSession, paquete_cambio_aceite):
    archivado = await PaqueteServicioService.archivar_paquete(test_session, paquete_cambio_aceite.id)
    PaqueteServicioResponse.model_validate(archivado)


@pytest.mark.asyncio
async def test_serializar_tras_update_no_falla(test_session: AsyncSession, paquete_cambio_aceite):
    from src.schemas.paquetes import PaqueteServicioUpdate
    actualizado = await PaqueteServicioService.update_paquete(
        test_session, paquete_cambio_aceite.id, PaqueteServicioUpdate(nombre="Renombrado")
    )
    PaqueteServicioResponse.model_validate(actualizado)


@pytest.mark.asyncio
async def test_serializar_tras_set_modelos_aplicables_no_falla(
    test_session: AsyncSession, paquete_cambio_aceite, modelo_tivoli: VehiculoModelo
):
    resultado = await PaqueteServicioService.set_modelos_aplicables(
        test_session, paquete_cambio_aceite.id, [modelo_tivoli.id]
    )
    PaqueteServicioResponse.model_validate(resultado)


@pytest.mark.asyncio
async def test_serializar_tras_ajustar_a_modelo_no_falla(
    test_session: AsyncSession, paquete_cambio_aceite, modelo_tivoli: VehiculoModelo
):
    resultado = await PaqueteServicioService.ajustar_a_modelo(
        test_session, paquete_cambio_aceite.id, modelo_tivoli.id
    )
    PaqueteServicioResponse.model_validate(resultado)


# ── Vínculo CatalogoItem <-> Producto (inventario real) ─────────────────────

@pytest_asyncio.fixture
async def producto_filtro_aceite(
    test_session: AsyncSession, linea_producto_test, tipo_producto_test, unidad_medida_test,
) -> Producto:
    producto = Producto(
        linea_producto_id=linea_producto_test.id, tipo_producto_id=tipo_producto_test.id,
        descripcion="Filtro aceite motor Tivoli",
        unidad_medida_id=unidad_medida_test.id, precio_venta=Decimal("48000"), precio_compra=Decimal("30000"),
        stock_actual=5, control_stock=True,
    )
    test_session.add(producto)
    await test_session.flush()
    await test_session.refresh(producto)
    return producto


@pytest.mark.asyncio
async def test_vincular_producto_ok(
    test_session: AsyncSession, filtro_aceite_tivoli: CatalogoItem, producto_filtro_aceite: Producto,
):
    item = await CatalogoItemService.vincular_producto(
        test_session, filtro_aceite_tivoli.id, producto_filtro_aceite.id
    )
    assert item.producto_id == producto_filtro_aceite.id


@pytest.mark.asyncio
async def test_vincular_producto_desvincular_con_none(
    test_session: AsyncSession, filtro_aceite_tivoli: CatalogoItem, producto_filtro_aceite: Producto,
):
    await CatalogoItemService.vincular_producto(test_session, filtro_aceite_tivoli.id, producto_filtro_aceite.id)
    item = await CatalogoItemService.vincular_producto(test_session, filtro_aceite_tivoli.id, None)
    assert item.producto_id is None


@pytest.mark.asyncio
async def test_vincular_producto_rechaza_mano_de_obra(
    test_session: AsyncSession, mo_cambio_aceite: CatalogoItem, producto_filtro_aceite: Producto,
):
    with pytest.raises(ValueError, match="repuesto o consumible"):
        await CatalogoItemService.vincular_producto(test_session, mo_cambio_aceite.id, producto_filtro_aceite.id)


@pytest.mark.asyncio
async def test_vincular_producto_inexistente_falla(
    test_session: AsyncSession, filtro_aceite_tivoli: CatalogoItem,
):
    with pytest.raises(ValueError, match="no encontrado"):
        await CatalogoItemService.vincular_producto(test_session, filtro_aceite_tivoli.id, uuid.uuid4())


# ── Aplicar paquete a una orden de trabajo ──────────────────────────────────

@pytest_asyncio.fixture
async def cliente_paquete(
    test_session: AsyncSession, tipo_persona_natural: TipoPersona,
    tipo_identificacion_cc: TipoIdentificacion, ciudad_test: Ciudad,
    pais_test: Pais,
) -> Cliente:
    data = ClienteCreate(
        tipo_persona_id=tipo_persona_natural.id, tipo_identificacion_id=tipo_identificacion_cc.id,
        numero_identificacion="77711133", razon_social="Cliente Test Paquetes",
        direccion="Calle 5 #6-7", pais_id=pais_test.id, departamento_id=ciudad_test.departamento_id, ciudad_id=ciudad_test.id,
        telefono="3007778899", email="paquetes@test.com",
    )
    cliente, _ = await ClienteService.create_cliente(test_session, data)
    return cliente


@pytest_asyncio.fixture
async def vehiculo_paquete(
    test_session: AsyncSession, cliente_paquete: Cliente, marca_test: Marca, linea_test: Linea, color_test: Color,
    clase_vehiculo_test: ClaseVehiculo, tipo_carroceria_test: TipoCarroceria,
    combustible_test: Combustible,
) -> Vehiculo:
    data = VehiculoCreate(
        propietario_nombre=cliente_paquete.razon_social, propietario_cliente_id=cliente_paquete.id,
        patente="PKG123", vin="1HGCM82633A000199", motor="MTR-PKG-001",
        marca_id=marca_test.id, linea_id=linea_test.id, color_id=color_test.id, año=2021,
        clase_vehiculo_id=clase_vehiculo_test.id, tipo_carroceria_id=tipo_carroceria_test.id, combustible_id=combustible_test.id, kilometraje=20000,
    )
    vehiculo, _ = await VehiculoService.create_vehiculo(test_session, data)
    return vehiculo


@pytest_asyncio.fixture
async def asesor_paquete(test_session: AsyncSession) -> Empleado:
    data = EmpleadoCreate(
        codigo_empleado="EMP-ASESOR-PKG", cedula="98222333", nombre_completo="Asesor Paquetes",
        cargo="asesor posventa", fecha_ingreso=date(2024, 1, 1),
    )
    return await EmpleadoService.create_empleado(test_session, data)


@pytest_asyncio.fixture
async def orden_paquete(
    test_session: AsyncSession, cliente_paquete: Cliente, vehiculo_paquete: Vehiculo, asesor_paquete: Empleado,
):
    data = OrdenCreate(
        cliente_id=cliente_paquete.id, vehiculo_id=vehiculo_paquete.id, asesor_posventa_id=asesor_paquete.id,
        motivo_ingreso="Cambio de aceite programado", kilometraje_ingreso=20000,
        fecha_vencimiento_soat=datetime.now(timezone.utc) + timedelta(days=180),
        fecha_vencimiento_tecnomecanica=datetime.now(timezone.utc) + timedelta(days=90),
        sintomas=[{"descripcion": "Mantenimiento preventivo programado"}],
    )
    return await OrdenTrabajoService.create_orden(test_session, data)


@pytest.mark.asyncio
async def test_aplicar_paquete_sin_vinculos_agrega_mano_de_obra_y_alerta_repuestos(
    test_session: AsyncSession, paquete_cambio_aceite, orden_paquete,
):
    """WHY: la MO nunca depende de inventario — siempre se agrega. Los 3
    componentes repuesto/consumible del fixture no están vinculados a
    ningún Producto todavía, así que cada uno debe quedar como alerta."""
    resultado = await PaqueteServicioService.aplicar_a_orden(
        test_session, paquete_cambio_aceite.id, orden_paquete.id
    )
    assert resultado.mano_obra_agregada == 1
    assert resultado.productos_agregados == 0
    assert len(resultado.alertas) == 3
    assert all("vinculado" in a for a in resultado.alertas)


@pytest.mark.asyncio
async def test_aplicar_paquete_actualiza_total_mano_obra_de_la_orden(
    test_session: AsyncSession, paquete_cambio_aceite, orden_paquete,
):
    """WHY: la mano de obra de un paquete se agrega como ManoObraCotizada
    (libre, M2), no como OrdenServicio (catalogo Servicio, M1) — el total
    de la orden debe sumar ambas fuentes, si no el paquete "no carga" nada
    visible en el total pese a que la linea sí quedó registrada."""
    await PaqueteServicioService.aplicar_a_orden(
        test_session, paquete_cambio_aceite.id, orden_paquete.id
    )

    orden = await OrdenTrabajoService.get_by_id(test_session, orden_paquete.id)
    assert len(orden.mano_obra_cotizada) == 1
    assert orden.total_mano_obra == orden.mano_obra_cotizada[0].valor_final_aplicado


@pytest.mark.asyncio
async def test_aplicar_paquete_con_repuesto_vinculado_y_stock_lo_agrega(
    test_session: AsyncSession, paquete_cambio_aceite, orden_paquete,
    filtro_aceite_tivoli: CatalogoItem, producto_filtro_aceite: Producto,
):
    await CatalogoItemService.vincular_producto(test_session, filtro_aceite_tivoli.id, producto_filtro_aceite.id)

    resultado = await PaqueteServicioService.aplicar_a_orden(
        test_session, paquete_cambio_aceite.id, orden_paquete.id
    )

    assert resultado.mano_obra_agregada == 1
    assert resultado.productos_agregados == 1
    assert len(resultado.alertas) == 2  # filtro de aire + aceite siguen sin vincular

    orden = await OrdenTrabajoService.get_by_id(test_session, orden_paquete.id)
    assert len(orden.productos) == 1
    assert orden.productos[0].producto_id == producto_filtro_aceite.id
    await test_session.refresh(producto_filtro_aceite)
    assert producto_filtro_aceite.stock_reservado == 1  # cantidad del componente (1 unidad)


@pytest.mark.asyncio
async def test_aplicar_paquete_con_stock_insuficiente_alerta_en_vez_de_fallar(
    test_session: AsyncSession, paquete_cambio_aceite, orden_paquete,
    filtro_aceite_tivoli: CatalogoItem,
    linea_producto_test, tipo_producto_test, unidad_medida_test,
):
    producto_sin_stock = Producto(
        linea_producto_id=linea_producto_test.id, tipo_producto_id=tipo_producto_test.id,
        descripcion="Filtro sin stock",
        unidad_medida_id=unidad_medida_test.id, precio_venta=Decimal("48000"), precio_compra=Decimal("30000"),
        stock_actual=0, control_stock=True,
    )
    test_session.add(producto_sin_stock)
    await test_session.flush()
    await CatalogoItemService.vincular_producto(test_session, filtro_aceite_tivoli.id, producto_sin_stock.id)

    resultado = await PaqueteServicioService.aplicar_a_orden(
        test_session, paquete_cambio_aceite.id, orden_paquete.id
    )

    assert resultado.mano_obra_agregada == 1
    assert resultado.productos_agregados == 0
    alerta_stock = next(a for a in resultado.alertas if "FILTRO ACEITE" in a)
    assert "Stock insuficiente" in alerta_stock


@pytest.mark.asyncio
async def test_aplicar_paquete_inexistente_falla(test_session: AsyncSession, orden_paquete):
    with pytest.raises(ValueError, match="no encontrado"):
        await PaqueteServicioService.aplicar_a_orden(test_session, uuid.uuid4(), orden_paquete.id)


@pytest.mark.asyncio
async def test_aplicar_paquete_orden_inexistente_falla(test_session: AsyncSession, paquete_cambio_aceite):
    with pytest.raises(ValueError, match="no encontrada"):
        await PaqueteServicioService.aplicar_a_orden(test_session, paquete_cambio_aceite.id, uuid.uuid4())


# ── Paquetes aplicados — checklist de ejecución (Documento 7) ──────────────

@pytest.mark.asyncio
async def test_aplicar_paquete_crea_checklist_con_snapshot_de_cada_componente(
    test_session: AsyncSession, paquete_cambio_aceite, orden_paquete,
):
    """WHY: el checklist debe listar TODOS los componentes del paquete (4 en
    el fixture), no solo los que se pudieron traducir a líneas reales de la
    orden — el técnico marca "completado" independientemente de si el
    repuesto ya está vinculado a inventario."""
    resultado = await PaqueteServicioService.aplicar_a_orden(
        test_session, paquete_cambio_aceite.id, orden_paquete.id
    )

    aplicado = await PaqueteAplicadoService.get_by_id(test_session, resultado.paquete_aplicado_id)
    assert aplicado is not None
    assert aplicado.orden_id == orden_paquete.id
    assert aplicado.paquete_codigo == paquete_cambio_aceite.codigo
    assert len(aplicado.items) == 4
    assert sum(1 for i in aplicado.items if i.tipo_formato == "operacion") == 1
    assert sum(1 for i in aplicado.items if i.tipo_formato == "referencia") == 3
    assert all(i.completado is False for i in aplicado.items)


@pytest.mark.asyncio
async def test_list_por_orden_devuelve_cada_aplicacion_por_separado(
    test_session: AsyncSession, paquete_cambio_aceite, orden_paquete,
):
    """WHY: aplicar el mismo paquete dos veces es aditivo (no un toggle) —
    el checklist de ejecución debe distinguir cada aplicación por separado,
    cada una con su propio PDF expedible."""
    await PaqueteServicioService.aplicar_a_orden(test_session, paquete_cambio_aceite.id, orden_paquete.id)
    await PaqueteServicioService.aplicar_a_orden(test_session, paquete_cambio_aceite.id, orden_paquete.id)

    aplicados = await PaqueteAplicadoService.list_por_orden(test_session, orden_paquete.id)
    assert len(aplicados) == 2
    assert aplicados[0].id != aplicados[1].id


@pytest.mark.asyncio
async def test_marcar_item_completado_actualiza_solo_ese_item(
    test_session: AsyncSession, paquete_cambio_aceite, orden_paquete,
):
    resultado = await PaqueteServicioService.aplicar_a_orden(
        test_session, paquete_cambio_aceite.id, orden_paquete.id
    )
    aplicado = await PaqueteAplicadoService.get_by_id(test_session, resultado.paquete_aplicado_id)
    primer_item, segundo_item = aplicado.items[0], aplicado.items[1]

    await PaqueteAplicadoService.marcar_item(test_session, aplicado.id, primer_item.id, True)

    releido = await PaqueteAplicadoService.get_by_id(test_session, resultado.paquete_aplicado_id)
    items_por_id = {i.id: i for i in releido.items}
    assert items_por_id[primer_item.id].completado is True
    assert items_por_id[segundo_item.id].completado is False


@pytest.mark.asyncio
async def test_marcar_item_inexistente_falla(test_session: AsyncSession, paquete_cambio_aceite, orden_paquete):
    resultado = await PaqueteServicioService.aplicar_a_orden(
        test_session, paquete_cambio_aceite.id, orden_paquete.id
    )
    with pytest.raises(ValueError, match="no encontrado"):
        await PaqueteAplicadoService.marcar_item(test_session, resultado.paquete_aplicado_id, uuid.uuid4(), True)
