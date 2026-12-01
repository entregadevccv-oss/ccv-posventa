"""
tests/unit/test_services_kardex.py

WHY: Tests del reporte de Kardex (Fase 10.7 CTI v2, RN-KDX) — filtros,
     agrupación por producto, subtotales mensuales y resumen final.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.productos import Producto
from src.schemas.bodegas import BodegaCreate
from src.services.bodegas import BodegaService
from src.services.inventario_bodegas import StockBodegaService
from src.services.kardex import KardexService


@pytest_asyncio.fixture
async def bodega_a(test_session: AsyncSession):
    return await BodegaService.create_bodega(
        test_session, BodegaCreate(codigo_bodega="bod-kdx-a", nombre="Bodega Kardex A"),
    )


@pytest_asyncio.fixture
async def producto_a(
    test_session: AsyncSession, linea_producto_test, tipo_producto_test, unidad_medida_test,
) -> Producto:
    producto = Producto(
        linea_producto_id=linea_producto_test.id, tipo_producto_id=tipo_producto_test.id,
        descripcion="Amortiguador delantero", unidad_medida_id=unidad_medida_test.id,
        precio_venta=Decimal("150000"), precio_compra=None, stock_actual=0, control_stock=True,
    )
    test_session.add(producto)
    await test_session.flush()
    await test_session.refresh(producto)
    return producto


@pytest_asyncio.fixture
async def producto_b(
    test_session: AsyncSession, linea_producto_test, tipo_producto_test, unidad_medida_test,
) -> Producto:
    producto = Producto(
        linea_producto_id=linea_producto_test.id, tipo_producto_id=tipo_producto_test.id,
        descripcion="Bujía de encendido", unidad_medida_id=unidad_medida_test.id,
        precio_venta=Decimal("15000"), precio_compra=None, stock_actual=0, control_stock=True,
    )
    test_session.add(producto)
    await test_session.flush()
    await test_session.refresh(producto)
    return producto


@pytest.mark.asyncio
async def test_generar_reporte_bodega_inexistente_falla(test_session: AsyncSession):
    with pytest.raises(ValueError, match="Bodega"):
        await KardexService.generar_reporte(test_session, uuid.uuid4())


@pytest.mark.asyncio
async def test_generar_reporte_sin_movimientos_lista_vacia(test_session: AsyncSession, bodega_a):
    reporte = await KardexService.generar_reporte(test_session, bodega_a.id)
    assert reporte.bodega_nombre == "Bodega Kardex A"
    assert reporte.productos == []


@pytest.mark.asyncio
async def test_generar_reporte_agrupa_por_producto(
    test_session: AsyncSession, bodega_a, producto_a: Producto, producto_b: Producto,
):
    await StockBodegaService.aplicar_entrada(
        test_session, producto_a.id, bodega_a.id, cantidad=5, costo_unitario=Decimal("100"),
        subtipo="compra_nacional",
    )
    await StockBodegaService.aplicar_entrada(
        test_session, producto_b.id, bodega_a.id, cantidad=8, costo_unitario=Decimal("20"),
        subtipo="compra_nacional",
    )

    reporte = await KardexService.generar_reporte(test_session, bodega_a.id)
    assert len(reporte.productos) == 2
    descripciones = {g.producto_descripcion for g in reporte.productos}
    assert descripciones == {"Amortiguador delantero", "Bujía de encendido"}


@pytest.mark.asyncio
async def test_generar_reporte_totales_y_saldo_final(
    test_session: AsyncSession, bodega_a, producto_a: Producto,
):
    await StockBodegaService.aplicar_entrada(
        test_session, producto_a.id, bodega_a.id, cantidad=10, costo_unitario=Decimal("100"),
        subtipo="compra_nacional",
    )
    await StockBodegaService.aplicar_salida(
        test_session, producto_a.id, bodega_a.id, cantidad=3, subtipo="entrega_os",
    )

    reporte = await KardexService.generar_reporte(test_session, bodega_a.id)
    grupo = reporte.productos[0]
    assert grupo.total_entradas == 10
    assert grupo.total_salidas == 3
    assert grupo.saldo_final == 7
    assert len(grupo.movimientos) == 2
    # WHY: orden cronológico — la entrada debe aparecer antes que la salida.
    assert grupo.movimientos[0].tipo == "entrada"
    assert grupo.movimientos[1].tipo == "salida"


@pytest.mark.asyncio
async def test_generar_reporte_valor_total_usa_costo_promedio_actual(
    test_session: AsyncSession, bodega_a, producto_a: Producto,
):
    await StockBodegaService.aplicar_entrada(
        test_session, producto_a.id, bodega_a.id, cantidad=10, costo_unitario=Decimal("100"),
        subtipo="compra_nacional",
    )
    reporte = await KardexService.generar_reporte(test_session, bodega_a.id)
    grupo = reporte.productos[0]
    assert grupo.costo_promedio_actual == Decimal("100.00")
    assert grupo.valor_total == Decimal("1000.00")


@pytest.mark.asyncio
async def test_generar_reporte_filtra_por_producto(
    test_session: AsyncSession, bodega_a, producto_a: Producto, producto_b: Producto,
):
    await StockBodegaService.aplicar_entrada(
        test_session, producto_a.id, bodega_a.id, cantidad=5, costo_unitario=Decimal("100"),
        subtipo="compra_nacional",
    )
    await StockBodegaService.aplicar_entrada(
        test_session, producto_b.id, bodega_a.id, cantidad=8, costo_unitario=Decimal("20"),
        subtipo="compra_nacional",
    )

    reporte = await KardexService.generar_reporte(test_session, bodega_a.id, producto_id=producto_a.id)
    assert len(reporte.productos) == 1
    assert reporte.productos[0].producto_id == producto_a.id


@pytest.mark.asyncio
async def test_generar_reporte_filtra_por_fecha_excluye_fuera_de_rango(
    test_session: AsyncSession, bodega_a, producto_a: Producto,
):
    movimiento = await StockBodegaService.aplicar_entrada(
        test_session, producto_a.id, bodega_a.id, cantidad=5, costo_unitario=Decimal("100"),
        subtipo="compra_nacional",
    )
    # WHY: se retrocede la fecha del movimiento a hace 60 días para poder
    # probar el filtro `desde` sin depender de temporizadores reales.
    movimiento.created_at = datetime.now(timezone.utc) - timedelta(days=60)
    await test_session.flush()

    desde = datetime.now(timezone.utc) - timedelta(days=1)
    reporte = await KardexService.generar_reporte(test_session, bodega_a.id, desde=desde)
    assert reporte.productos == []


@pytest.mark.asyncio
async def test_generar_reporte_subtotales_mensuales_separa_por_mes(
    test_session: AsyncSession, bodega_a, producto_a: Producto,
):
    mov1 = await StockBodegaService.aplicar_entrada(
        test_session, producto_a.id, bodega_a.id, cantidad=5, costo_unitario=Decimal("100"),
        subtipo="compra_nacional",
    )
    mov1.created_at = datetime(2026, 6, 15, tzinfo=timezone.utc)
    await test_session.flush()

    mov2 = await StockBodegaService.aplicar_entrada(
        test_session, producto_a.id, bodega_a.id, cantidad=3, costo_unitario=Decimal("100"),
        subtipo="ajuste_positivo",
    )
    mov2.created_at = datetime(2026, 7, 10, tzinfo=timezone.utc)
    await test_session.flush()

    reporte = await KardexService.generar_reporte(test_session, bodega_a.id)
    subtotales = reporte.productos[0].subtotales_mensuales
    assert len(subtotales) == 2
    assert (subtotales[0].anio, subtotales[0].mes) == (2026, 6)
    assert subtotales[0].total_entradas == 5
    assert (subtotales[1].anio, subtotales[1].mes) == (2026, 7)
    assert subtotales[1].total_entradas == 3
    assert subtotales[1].saldo_final_mes == 8
