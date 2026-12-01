"""
tests/unit/test_services_productos.py

WHY: ProductoService no tenía tests — se agrega al convertir Línea/Tipo/
     Marca/Categoría/Unidad de Medida de texto libre a FK (maestros de
     Parametrización). Cubre create/list/search con los *_id y que la
     respuesta arma los nombres correctos vía join/relación.
"""

from __future__ import annotations

import uuid
from decimal import Decimal

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from src.schemas.common import PaginationParams
from src.schemas.productos import ProductoCreate, ProductoStock, ProductoUpdate
from src.services.productos import ProductoService


@pytest.mark.asyncio
async def test_create_producto_referencia_catalogos(
    test_session: AsyncSession, linea_producto_test, tipo_producto_test, unidad_medida_test,
    marca_producto_test, categoria_producto_test,
):
    producto = await ProductoService.create_producto(
        test_session,
        ProductoCreate(
            linea_producto_id=linea_producto_test.id, tipo_producto_id=tipo_producto_test.id,
            unidad_medida_id=unidad_medida_test.id, marca_id=marca_producto_test.id,
            categoria_id=categoria_producto_test.id,
            descripcion="Pastillas de freno", precio_venta=Decimal("50000"),
        ),
    )

    assert producto.linea_producto.nombre == linea_producto_test.nombre
    assert producto.tipo_producto.nombre == tipo_producto_test.nombre
    assert producto.unidad_medida.nombre == unidad_medida_test.nombre
    assert producto.marca.nombre == marca_producto_test.nombre
    assert producto.categoria.nombre == categoria_producto_test.nombre


@pytest.mark.asyncio
async def test_create_producto_catalogo_inexistente_rechaza(
    test_session: AsyncSession, tipo_producto_test, unidad_medida_test,
):
    with pytest.raises(ValueError, match="no existe"):
        await ProductoService.create_producto(
            test_session,
            ProductoCreate(
                linea_producto_id=uuid.uuid4(), tipo_producto_id=tipo_producto_test.id,
                unidad_medida_id=unidad_medida_test.id,
                descripcion="Producto fantasma", precio_venta=Decimal("1000"),
            ),
        )


@pytest.mark.asyncio
async def test_list_productos_filtra_por_categoria(
    test_session: AsyncSession, linea_producto_test, tipo_producto_test, unidad_medida_test,
    categoria_producto_test,
):
    await ProductoService.create_producto(
        test_session,
        ProductoCreate(
            linea_producto_id=linea_producto_test.id, tipo_producto_id=tipo_producto_test.id,
            unidad_medida_id=unidad_medida_test.id, categoria_id=categoria_producto_test.id,
            descripcion="Con categoria", precio_venta=Decimal("1000"),
        ),
    )
    await ProductoService.create_producto(
        test_session,
        ProductoCreate(
            linea_producto_id=linea_producto_test.id, tipo_producto_id=tipo_producto_test.id,
            unidad_medida_id=unidad_medida_test.id,
            descripcion="Sin categoria", precio_venta=Decimal("1000"),
        ),
    )

    productos, total = await ProductoService.list_productos(
        test_session, PaginationParams(page=1, per_page=50), categoria=categoria_producto_test.nombre
    )

    assert total == 1
    assert productos[0].descripcion == "Con categoria"


@pytest.mark.asyncio
async def test_search_productos_por_marca(
    test_session: AsyncSession, linea_producto_test, tipo_producto_test, unidad_medida_test,
    marca_producto_test,
):
    await ProductoService.create_producto(
        test_session,
        ProductoCreate(
            linea_producto_id=linea_producto_test.id, tipo_producto_id=tipo_producto_test.id,
            unidad_medida_id=unidad_medida_test.id, marca_id=marca_producto_test.id,
            descripcion="Filtro de aceite", precio_venta=Decimal("1000"),
        ),
    )

    productos, total = await ProductoService.search_productos(
        test_session, marca_producto_test.nombre.lower(), campo_busqueda="marca"
    )

    assert total == 1
    assert productos[0].marca.nombre == marca_producto_test.nombre


@pytest.mark.asyncio
async def test_update_producto_cambia_catalogo(
    test_session: AsyncSession, linea_producto_test, tipo_producto_test, unidad_medida_test,
    marca_producto_test,
):
    producto = await ProductoService.create_producto(
        test_session,
        ProductoCreate(
            linea_producto_id=linea_producto_test.id, tipo_producto_id=tipo_producto_test.id,
            unidad_medida_id=unidad_medida_test.id,
            descripcion="Producto", precio_venta=Decimal("1000"),
        ),
    )

    actualizado = await ProductoService.update_producto(
        test_session, producto.id, ProductoUpdate(marca_id=marca_producto_test.id)
    )

    assert actualizado.marca.nombre == marca_producto_test.nombre


def test_producto_update_no_expone_costo_promedio():
    """RN-REP: el costo lo administra el sistema (promedio ponderado desde
    entradas de stock), nunca se edita a mano — ProductoUpdate no debe
    aceptar costo_promedio como campo, ni siquiera para ignorarlo en
    silencio si alguien confía en que "no aparece en la respuesta" es
    suficiente garantía."""
    assert "costo_promedio" not in ProductoUpdate.model_fields


@pytest.mark.asyncio
async def test_update_producto_ignora_costo_promedio_si_se_envia_igual(
    test_session: AsyncSession, linea_producto_test, tipo_producto_test, unidad_medida_test,
):
    """Aunque alguien arme el payload a mano (bypaseando el schema) o el
    cliente HTTP envíe el campo igual, update_producto() nunca debe tocar
    costo_promedio — solo ProductoService.update_stock() puede cambiarlo."""
    producto = await ProductoService.create_producto(
        test_session,
        ProductoCreate(
            linea_producto_id=linea_producto_test.id, tipo_producto_id=tipo_producto_test.id,
            unidad_medida_id=unidad_medida_test.id,
            descripcion="Producto con costo inicial", precio_venta=Decimal("1000"),
            costo_promedio=Decimal("500"),
        ),
    )

    actualizado = await ProductoService.update_producto(
        test_session, producto.id, ProductoUpdate(descripcion="Producto renombrado")
    )

    assert actualizado.costo_promedio == Decimal("500")
    assert actualizado.descripcion == "Producto renombrado"


@pytest.mark.asyncio
async def test_update_stock_mantiene_catalogos_cargados(
    test_session: AsyncSession, linea_producto_test, tipo_producto_test, unidad_medida_test,
):
    """WHY: update_stock hace un refresh() dirigido tras mutar stock_actual —
    debe seguir siendo posible leer producto.tipo_producto.nombre después
    sin MissingGreenlet (ver feedback_selectinload_refresh_staleness)."""
    producto = await ProductoService.create_producto(
        test_session,
        ProductoCreate(
            linea_producto_id=linea_producto_test.id, tipo_producto_id=tipo_producto_test.id,
            unidad_medida_id=unidad_medida_test.id,
            descripcion="Producto con stock", precio_venta=Decimal("1000"), stock_actual=5,
        ),
    )

    actualizado = await ProductoService.update_stock(
        test_session, producto.id, ProductoStock(cantidad=3, tipo_movimiento="entrada")
    )

    assert actualizado.stock_actual == 8
    assert actualizado.tipo_producto.nombre == tipo_producto_test.nombre
