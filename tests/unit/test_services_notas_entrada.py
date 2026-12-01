"""
tests/unit/test_services_notas_entrada.py

WHY: Tests de Fase 10.3 CTI v2 (RN-ENT) — Nota de Entrada por Compra.
     Cubre la validación de proveedor/bodega/repuestos, el efecto
     combinado sobre stock/costo/Kardex/último precio de compra, y que
     cada línea quede referenciada a su movimiento de Kardex.
"""

from __future__ import annotations

import uuid
from decimal import Decimal

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.inventario import MovimientoInventario
from src.models.productos import Producto
from src.models.proveedores import Proveedor
from src.schemas.bodegas import BodegaCreate
from src.schemas.notas_entrada import NotaEntradaCreate, NotaEntradaItemCreate
from src.schemas.proveedores import ProveedorCreate
from src.services.bodegas import BodegaService
from src.services.notas_entrada import NotaEntradaService
from src.services.proveedores import ProveedorService


@pytest_asyncio.fixture
async def bodega_a(test_session: AsyncSession):
    return await BodegaService.create_bodega(
        test_session, BodegaCreate(codigo_bodega="bod-ent-a", nombre="Bodega Entradas A"),
    )


@pytest_asyncio.fixture
async def proveedor_test(test_session: AsyncSession) -> Proveedor:
    return await ProveedorService.create_proveedor(
        test_session,
        ProveedorCreate(codigo_proveedor="PROV-ENT-001", razon_social="Repuestos SA", tipo_proveedor="repuestos"),
    )


@pytest_asyncio.fixture
async def producto_test(
    test_session: AsyncSession, linea_producto_test, tipo_producto_test, unidad_medida_test,
) -> Producto:
    producto = Producto(
        linea_producto_id=linea_producto_test.id, tipo_producto_id=tipo_producto_test.id,
        descripcion="Filtro de aceite", unidad_medida_id=unidad_medida_test.id,
        precio_venta=Decimal("30000"), precio_compra=None,
        stock_actual=0, control_stock=True,
    )
    test_session.add(producto)
    await test_session.flush()
    await test_session.refresh(producto)
    return producto


@pytest_asyncio.fixture
async def producto_test_2(
    test_session: AsyncSession, linea_producto_test, tipo_producto_test, unidad_medida_test,
) -> Producto:
    producto = Producto(
        linea_producto_id=linea_producto_test.id, tipo_producto_id=tipo_producto_test.id,
        descripcion="Bujía de encendido", unidad_medida_id=unidad_medida_test.id,
        precio_venta=Decimal("15000"), precio_compra=None,
        stock_actual=0, control_stock=True,
    )
    test_session.add(producto)
    await test_session.flush()
    await test_session.refresh(producto)
    return producto


@pytest.mark.asyncio
async def test_crear_nota_entrada_nacional_ok(
    test_session: AsyncSession, bodega_a, proveedor_test: Proveedor, producto_test: Producto,
):
    data = NotaEntradaCreate(
        tipo_compra="nacional", proveedor_id=proveedor_test.id, bodega_id=bodega_a.id,
        numero_factura="FAC-001",
        items=[NotaEntradaItemCreate(producto_id=producto_test.id, cantidad=10, costo_unitario=Decimal("100"))],
    )
    nota = await NotaEntradaService.crear_nota_entrada(test_session, data, usuario_id=None)

    assert nota.numero_nota == "ENT-00001"
    assert nota.tipo_compra == "nacional"
    assert len(nota.items) == 1
    assert nota.items[0].movimiento_id is not None


@pytest.mark.asyncio
async def test_crear_nota_entrada_actualiza_stock_y_kardex(
    test_session: AsyncSession, bodega_a, proveedor_test: Proveedor, producto_test: Producto,
):
    data = NotaEntradaCreate(
        tipo_compra="nacional", proveedor_id=proveedor_test.id, bodega_id=bodega_a.id,
        items=[NotaEntradaItemCreate(producto_id=producto_test.id, cantidad=10, costo_unitario=Decimal("100"))],
    )
    nota = await NotaEntradaService.crear_nota_entrada(test_session, data, usuario_id=None)

    await test_session.refresh(producto_test)
    assert producto_test.stock_actual == 10
    assert producto_test.costo_promedio == Decimal("100.00")
    assert producto_test.precio_compra == Decimal("100")

    movimiento = await test_session.get(MovimientoInventario, nota.items[0].movimiento_id)
    assert movimiento.tipo == "entrada"
    assert movimiento.subtipo == "compra_nacional"
    assert movimiento.referencia_tipo == "nota_entrada"
    assert movimiento.referencia_id == nota.id
    assert movimiento.saldo_posterior == 10


@pytest.mark.asyncio
async def test_crear_nota_entrada_importacion_usa_subtipo_correcto(
    test_session: AsyncSession, bodega_a, proveedor_test: Proveedor, producto_test: Producto,
):
    data = NotaEntradaCreate(
        tipo_compra="importacion", proveedor_id=proveedor_test.id, bodega_id=bodega_a.id,
        items=[NotaEntradaItemCreate(producto_id=producto_test.id, cantidad=5, costo_unitario=Decimal("200"))],
    )
    nota = await NotaEntradaService.crear_nota_entrada(test_session, data, usuario_id=None)
    movimiento = await test_session.get(MovimientoInventario, nota.items[0].movimiento_id)
    assert movimiento.subtipo == "compra_importacion"


@pytest.mark.asyncio
async def test_crear_nota_entrada_multiples_lineas(
    test_session: AsyncSession, bodega_a, proveedor_test: Proveedor,
    producto_test: Producto, producto_test_2: Producto,
):
    data = NotaEntradaCreate(
        tipo_compra="nacional", proveedor_id=proveedor_test.id, bodega_id=bodega_a.id,
        items=[
            NotaEntradaItemCreate(producto_id=producto_test.id, cantidad=10, costo_unitario=Decimal("100")),
            NotaEntradaItemCreate(producto_id=producto_test_2.id, cantidad=4, costo_unitario=Decimal("50")),
        ],
    )
    nota = await NotaEntradaService.crear_nota_entrada(test_session, data, usuario_id=None)
    assert len(nota.items) == 2

    await test_session.refresh(producto_test)
    await test_session.refresh(producto_test_2)
    assert producto_test.stock_actual == 10
    assert producto_test_2.stock_actual == 4


@pytest.mark.asyncio
async def test_crear_nota_entrada_proveedor_inexistente_falla(
    test_session: AsyncSession, bodega_a, producto_test: Producto,
):
    data = NotaEntradaCreate(
        tipo_compra="nacional", proveedor_id=uuid.uuid4(), bodega_id=bodega_a.id,
        items=[NotaEntradaItemCreate(producto_id=producto_test.id, cantidad=1, costo_unitario=Decimal("100"))],
    )
    with pytest.raises(ValueError, match="Proveedor"):
        await NotaEntradaService.crear_nota_entrada(test_session, data, usuario_id=None)


@pytest.mark.asyncio
async def test_crear_nota_entrada_bodega_inexistente_falla(
    test_session: AsyncSession, proveedor_test: Proveedor, producto_test: Producto,
):
    data = NotaEntradaCreate(
        tipo_compra="nacional", proveedor_id=proveedor_test.id, bodega_id=uuid.uuid4(),
        items=[NotaEntradaItemCreate(producto_id=producto_test.id, cantidad=1, costo_unitario=Decimal("100"))],
    )
    with pytest.raises(ValueError, match="Bodega"):
        await NotaEntradaService.crear_nota_entrada(test_session, data, usuario_id=None)


@pytest.mark.asyncio
async def test_crear_nota_entrada_producto_inexistente_falla(
    test_session: AsyncSession, bodega_a, proveedor_test: Proveedor,
):
    data = NotaEntradaCreate(
        tipo_compra="nacional", proveedor_id=proveedor_test.id, bodega_id=bodega_a.id,
        items=[NotaEntradaItemCreate(producto_id=uuid.uuid4(), cantidad=1, costo_unitario=Decimal("100"))],
    )
    with pytest.raises(ValueError, match="Producto"):
        await NotaEntradaService.crear_nota_entrada(test_session, data, usuario_id=None)


@pytest.mark.asyncio
async def test_numeracion_consecutiva(
    test_session: AsyncSession, bodega_a, proveedor_test: Proveedor,
    producto_test: Producto, producto_test_2: Producto,
):
    data1 = NotaEntradaCreate(
        tipo_compra="nacional", proveedor_id=proveedor_test.id, bodega_id=bodega_a.id,
        items=[NotaEntradaItemCreate(producto_id=producto_test.id, cantidad=1, costo_unitario=Decimal("100"))],
    )
    data2 = NotaEntradaCreate(
        tipo_compra="nacional", proveedor_id=proveedor_test.id, bodega_id=bodega_a.id,
        items=[NotaEntradaItemCreate(producto_id=producto_test_2.id, cantidad=1, costo_unitario=Decimal("50"))],
    )
    nota1 = await NotaEntradaService.crear_nota_entrada(test_session, data1, usuario_id=None)
    nota2 = await NotaEntradaService.crear_nota_entrada(test_session, data2, usuario_id=None)
    assert nota1.numero_nota == "ENT-00001"
    assert nota2.numero_nota == "ENT-00002"


@pytest.mark.asyncio
async def test_get_by_id_no_encontrada(test_session: AsyncSession):
    assert await NotaEntradaService.get_by_id(test_session, uuid.uuid4()) is None
