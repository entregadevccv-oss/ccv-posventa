"""
tests/unit/test_services_bodegas.py

WHY: Tests de Fase 10.1 CTI v2 (RN-BOD) — catálogo de bodegas (BodegaService)
     y saldo de stock por bodega (StockBodegaService), incluida la fórmula
     de costo promedio ponderado y la sincronización con el agregado
     global en Producto.
"""

from __future__ import annotations

from decimal import Decimal

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.productos import Producto
from src.schemas.bodegas import BodegaCreate, BodegaUpdate
from src.schemas.common import PaginationParams
from src.services.bodegas import BodegaService
from src.services.inventario_bodegas import StockBodegaService


@pytest_asyncio.fixture
async def bodega_a(test_session: AsyncSession):
    return await BodegaService.create_bodega(
        test_session, BodegaCreate(codigo_bodega="bod-a", nombre="Bodega A", responsable="Juan Pérez"),
    )


@pytest_asyncio.fixture
async def bodega_b(test_session: AsyncSession):
    return await BodegaService.create_bodega(
        test_session, BodegaCreate(codigo_bodega="bod-b", nombre="Bodega B"),
    )


@pytest_asyncio.fixture
async def producto_test(
    test_session: AsyncSession, linea_producto_test, tipo_producto_test, unidad_medida_test,
) -> Producto:
    producto = Producto(
        linea_producto_id=linea_producto_test.id, tipo_producto_id=tipo_producto_test.id,
        descripcion="Pastillas de freno delanteras", unidad_medida_id=unidad_medida_test.id,
        precio_venta=Decimal("60000"), precio_compra=Decimal("35000"),
        stock_actual=0, control_stock=True,
    )
    test_session.add(producto)
    await test_session.flush()
    await test_session.refresh(producto)
    return producto


# ── BodegaService — CRUD ────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_crear_bodega_ok(test_session: AsyncSession):
    bodega = await BodegaService.create_bodega(
        test_session, BodegaCreate(codigo_bodega="bod-001", nombre="Principal"),
    )
    assert bodega.codigo_bodega == "BOD-001"
    assert bodega.nombre == "Principal"


@pytest.mark.asyncio
async def test_crear_bodega_codigo_duplicado_falla(test_session: AsyncSession, bodega_a):
    with pytest.raises(ValueError, match="ya existe"):
        await BodegaService.create_bodega(
            test_session, BodegaCreate(codigo_bodega="bod-a", nombre="Otro nombre"),
        )


@pytest.mark.asyncio
async def test_crear_bodega_nombre_duplicado_falla(test_session: AsyncSession, bodega_a):
    """RN-BOD: el nombre también debe ser único, no solo el código."""
    with pytest.raises(ValueError, match="RN-BOD"):
        await BodegaService.create_bodega(
            test_session, BodegaCreate(codigo_bodega="bod-otro", nombre="Bodega A"),
        )


@pytest.mark.asyncio
async def test_actualizar_bodega_ok(test_session: AsyncSession, bodega_a):
    actualizada = await BodegaService.update_bodega(
        test_session, bodega_a.id, BodegaUpdate(responsable="María López"),
    )
    assert actualizada.responsable == "María López"


@pytest.mark.asyncio
async def test_eliminar_bodega_sin_existencias_ok(test_session: AsyncSession, bodega_a):
    ok = await BodegaService.delete_bodega(test_session, bodega_a.id)
    assert ok is True
    assert await BodegaService.get_by_id(test_session, bodega_a.id) is None


@pytest.mark.asyncio
async def test_eliminar_bodega_con_existencias_falla(
    test_session: AsyncSession, bodega_a, producto_test: Producto,
):
    """RN-BOD-006: no se puede inactivar una bodega con existencias."""
    await StockBodegaService.aplicar_entrada(
        test_session, producto_test.id, bodega_a.id, cantidad=5, costo_unitario=Decimal("100"),
        subtipo="ajuste_positivo",
    )
    with pytest.raises(ValueError, match="RN-BOD-006"):
        await BodegaService.delete_bodega(test_session, bodega_a.id)


@pytest.mark.asyncio
async def test_reactivar_bodega_ok(test_session: AsyncSession, bodega_a):
    await BodegaService.delete_bodega(test_session, bodega_a.id)
    ok = await BodegaService.reactivate_bodega(test_session, bodega_a.id)
    assert ok is True
    assert await BodegaService.get_by_id(test_session, bodega_a.id) is not None


@pytest.mark.asyncio
async def test_listar_bodegas_excluye_eliminadas(test_session: AsyncSession, bodega_a, bodega_b):
    await BodegaService.delete_bodega(test_session, bodega_b.id)
    bodegas, total = await BodegaService.list_bodegas(test_session, PaginationParams(page=1, per_page=10))
    assert total == 1
    assert bodegas[0].id == bodega_a.id


# ── StockBodegaService — entradas/salidas, costo promedio ponderado y Kardex ─

@pytest.mark.asyncio
async def test_aplicar_entrada_primera_vez_usa_costo_entrante(
    test_session: AsyncSession, bodega_a, producto_test: Producto,
):
    movimiento = await StockBodegaService.aplicar_entrada(
        test_session, producto_test.id, bodega_a.id, cantidad=10, costo_unitario=Decimal("100"),
        subtipo="compra_nacional",
    )
    assert movimiento.tipo == "entrada"
    assert movimiento.subtipo == "compra_nacional"
    assert movimiento.saldo_posterior == 10

    fila = await StockBodegaService.get_or_create(test_session, producto_test.id, bodega_a.id)
    assert fila.stock_actual == 10
    assert fila.costo_promedio == Decimal("100.00")


@pytest.mark.asyncio
async def test_aplicar_entrada_recalcula_costo_promedio_ponderado(
    test_session: AsyncSession, bodega_a, producto_test: Producto,
):
    """WHY: ejemplo exacto del insumo — 10x$100 luego 20x$120 -> promedio $113.33."""
    await StockBodegaService.aplicar_entrada(
        test_session, producto_test.id, bodega_a.id, cantidad=10, costo_unitario=Decimal("100"),
        subtipo="compra_nacional",
    )
    movimiento = await StockBodegaService.aplicar_entrada(
        test_session, producto_test.id, bodega_a.id, cantidad=20, costo_unitario=Decimal("120"),
        subtipo="compra_nacional",
    )
    assert movimiento.saldo_posterior == 30

    fila = await StockBodegaService.get_or_create(test_session, producto_test.id, bodega_a.id)
    assert fila.stock_actual == 30
    assert fila.costo_promedio == Decimal("113.33")


@pytest.mark.asyncio
async def test_aplicar_entrada_cantidad_invalida_falla(
    test_session: AsyncSession, bodega_a, producto_test: Producto,
):
    with pytest.raises(ValueError, match="mayor a cero"):
        await StockBodegaService.aplicar_entrada(
            test_session, producto_test.id, bodega_a.id, cantidad=0, costo_unitario=Decimal("100"),
            subtipo="compra_nacional",
        )


@pytest.mark.asyncio
async def test_aplicar_salida_descuenta_stock_sin_alterar_costo(
    test_session: AsyncSession, bodega_a, producto_test: Producto,
):
    await StockBodegaService.aplicar_entrada(
        test_session, producto_test.id, bodega_a.id, cantidad=10, costo_unitario=Decimal("100"),
        subtipo="compra_nacional",
    )
    movimiento = await StockBodegaService.aplicar_salida(
        test_session, producto_test.id, bodega_a.id, cantidad=4, subtipo="entrega_os",
    )
    assert movimiento.tipo == "salida"
    assert movimiento.saldo_posterior == 6
    assert movimiento.costo_unitario == Decimal("100.00")

    fila = await StockBodegaService.get_or_create(test_session, producto_test.id, bodega_a.id)
    assert fila.stock_actual == 6
    assert fila.costo_promedio == Decimal("100.00")


@pytest.mark.asyncio
async def test_aplicar_salida_stock_insuficiente_falla(
    test_session: AsyncSession, bodega_a, producto_test: Producto,
):
    await StockBodegaService.aplicar_entrada(
        test_session, producto_test.id, bodega_a.id, cantidad=3, costo_unitario=Decimal("100"),
        subtipo="compra_nacional",
    )
    with pytest.raises(ValueError, match="Stock insuficiente"):
        await StockBodegaService.aplicar_salida(
            test_session, producto_test.id, bodega_a.id, cantidad=5, subtipo="entrega_os",
        )


@pytest.mark.asyncio
async def test_sincroniza_agregado_global_en_producto(
    test_session: AsyncSession, bodega_a, bodega_b, producto_test: Producto,
):
    """WHY: Producto.stock_actual/costo_promedio deben reflejar la suma/promedio
    ponderado across TODAS las bodegas, no solo la última que se tocó."""
    await StockBodegaService.aplicar_entrada(
        test_session, producto_test.id, bodega_a.id, cantidad=10, costo_unitario=Decimal("100"),
        subtipo="compra_nacional",
    )
    await StockBodegaService.aplicar_entrada(
        test_session, producto_test.id, bodega_b.id, cantidad=20, costo_unitario=Decimal("120"),
        subtipo="compra_nacional",
    )
    await test_session.refresh(producto_test)
    assert producto_test.stock_actual == 30
    assert producto_test.costo_promedio == Decimal("113.33")


@pytest.mark.asyncio
async def test_sincroniza_agregado_global_stock_cero_deja_costo_none(
    test_session: AsyncSession, bodega_a, producto_test: Producto,
):
    await StockBodegaService.aplicar_entrada(
        test_session, producto_test.id, bodega_a.id, cantidad=5, costo_unitario=Decimal("100"),
        subtipo="compra_nacional",
    )
    await StockBodegaService.aplicar_salida(
        test_session, producto_test.id, bodega_a.id, cantidad=5, subtipo="entrega_os",
    )
    await test_session.refresh(producto_test)
    assert producto_test.stock_actual == 0
    assert producto_test.costo_promedio is None


@pytest.mark.asyncio
async def test_listar_por_bodega_solo_incluye_existencias_positivas(
    test_session: AsyncSession, bodega_a, producto_test: Producto,
):
    await StockBodegaService.aplicar_entrada(
        test_session, producto_test.id, bodega_a.id, cantidad=5, costo_unitario=Decimal("100"),
        subtipo="compra_nacional",
    )
    await StockBodegaService.aplicar_salida(
        test_session, producto_test.id, bodega_a.id, cantidad=5, subtipo="entrega_os",
    )

    filas = await StockBodegaService.listar_por_bodega(test_session, bodega_a.id)
    assert filas == []
