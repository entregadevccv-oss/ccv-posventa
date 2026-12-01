"""
src/api/productos.py

WHY: Endpoints REST para gestión de productos e inventario del taller.
     CRUD completo con control de stock y alertas.

Responsabilidad única: endpoints HTTP de productos.
NO hace: lógica de negocio (usa services/), validaciones (usa schemas/).
"""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.database import get_db
from src.core.security import get_current_user
from src.models.productos import Producto
from src.schemas.common import PaginatedResponse, PaginationMeta, PaginationParams, ResponseEnvelope
from src.schemas.productos import (
    ProductoCreate,
    ProductoListItem,
    ProductoResponse,
    ProductoStock,
    ProductoUpdate,
)
from src.services.productos import ProductoService

router = APIRouter()


def _to_list_item(producto: Producto, forzar_reabastecimiento: bool = False) -> ProductoListItem:
    return ProductoListItem(
        id=str(producto.id),
        tipo_producto=producto.tipo_producto.nombre,
        descripcion=producto.descripcion,
        unidad_medida=producto.unidad_medida.nombre,
        precio_venta=producto.precio_venta,
        stock_actual=producto.stock_actual,
        stock_reservado=producto.stock_reservado,
        stock_disponible=producto.stock_disponible,
        necesita_reabastecimiento=True if forzar_reabastecimiento else producto.necesita_reabastecimiento,
        categoria=producto.categoria.nombre if producto.categoria else None,
        marca=producto.marca.nombre if producto.marca else None,
        created_at=producto.created_at,
    )


def _to_response(producto: Producto) -> ProductoResponse:
    return ProductoResponse(
        id=str(producto.id),
        linea_producto_id=producto.linea_producto_id,
        linea_producto=producto.linea_producto.nombre,
        tipo_producto_id=producto.tipo_producto_id,
        tipo_producto=producto.tipo_producto.nombre,
        descripcion=producto.descripcion,
        codigo_proveedor=producto.codigo_proveedor,
        unidad_medida_id=producto.unidad_medida_id,
        unidad_medida=producto.unidad_medida.nombre,
        precio_compra=producto.precio_compra,
        precio_venta=producto.precio_venta,
        lista_precio_publico=producto.lista_precio_publico,
        afecto_impuesto=producto.afecto_impuesto,
        porcentaje_impuesto=producto.porcentaje_impuesto,
        almacenable=producto.almacenable,
        control_stock=producto.control_stock,
        stock_actual=producto.stock_actual,
        stock_minimo=producto.stock_minimo,
        stock_maximo=producto.stock_maximo,
        costo_promedio=producto.costo_promedio,
        tiempo_instalacion_horas=producto.tiempo_instalacion_horas,
        categoria_id=producto.categoria_id,
        categoria=producto.categoria.nombre if producto.categoria else None,
        marca_id=producto.marca_id,
        marca=producto.marca.nombre if producto.marca else None,
        modelo_compatibilidad=producto.modelo_compatibilidad,
        necesita_reabastecimiento=producto.necesita_reabastecimiento,
        stock_reservado=producto.stock_reservado,
        stock_disponible=producto.stock_disponible,
        created_at=producto.created_at,
        updated_at=producto.updated_at,
    )


@router.get("/", response_model=PaginatedResponse[ProductoListItem])
async def list_productos(
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    pagination: Annotated[PaginationParams, Depends()] = PaginationParams(),
    categoria: Annotated[str | None, Query(description="Filtrar por categoría")] = None,
    solo_con_stock: Annotated[bool, Query(description="Solo con stock > 0")] = False
) -> PaginatedResponse[ProductoListItem]:
    """Listar productos con filtros opcionales."""

    productos, total = await ProductoService.list_productos(
        db, pagination, categoria, solo_con_stock
    )

    total_pages = (total + pagination.per_page - 1) // pagination.per_page
    meta = PaginationMeta(
        page=pagination.page, per_page=pagination.per_page, total=total, total_pages=total_pages
    )
    return PaginatedResponse(data=[_to_list_item(p) for p in productos], meta=meta)


@router.get("/search", response_model=PaginatedResponse[ProductoListItem])
async def search_productos(
    q: Annotated[str, Query(min_length=2, description="Término de búsqueda")],
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    campo: Annotated[str, Query(description="Campo a buscar")] = "descripcion",
    categoria: Annotated[str | None, Query(description="Filtrar por categoría")] = None,
    solo_con_stock: Annotated[bool, Query(description="Solo con stock")] = False,
    pagination: Annotated[PaginationParams, Depends()] = PaginationParams()
) -> PaginatedResponse[ProductoListItem]:
    """Buscar productos por diferentes campos."""

    # Validar campo de búsqueda
    campos_permitidos = {"descripcion", "tipo_producto", "marca", "categoria", "codigo_proveedor", "all"}
    if campo not in campos_permitidos:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Campo debe ser uno de: {', '.join(campos_permitidos)}"
        )

    productos, total = await ProductoService.search_productos(
        db, q, campo, categoria, solo_con_stock, pagination
    )

    total_pages = (total + pagination.per_page - 1) // pagination.per_page
    meta = PaginationMeta(
        page=pagination.page, per_page=pagination.per_page, total=total, total_pages=total_pages
    )
    return PaginatedResponse(data=[_to_list_item(p) for p in productos], meta=meta)


@router.get("/bajo-stock", response_model=PaginatedResponse[ProductoListItem])
async def get_productos_bajo_stock(
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    pagination: Annotated[PaginationParams, Depends()] = PaginationParams()
) -> PaginatedResponse[ProductoListItem]:
    """
    WHY: Productos que necesitan reabastecimiento.
         Dashboard de alertas para gestión de inventario.
    """
    productos, total = await ProductoService.get_productos_bajo_stock(db, pagination)

    total_pages = (total + pagination.per_page - 1) // pagination.per_page
    meta = PaginationMeta(
        page=pagination.page, per_page=pagination.per_page, total=total, total_pages=total_pages
    )
    return PaginatedResponse(
        data=[_to_list_item(p, forzar_reabastecimiento=True) for p in productos], meta=meta
    )


@router.post("/", response_model=ResponseEnvelope[ProductoResponse], status_code=status.HTTP_201_CREATED)
async def create_producto(
    producto_data: ProductoCreate,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)]
) -> ResponseEnvelope[ProductoResponse]:
    """
    WHY: M3 — si un repuesto/servicio no esta en el catalogo maestro, solo un
         Admin puede crearlo (evita que cualquier usuario infle el catalogo
         durante la digitacion de un presupuesto).
    """
    if not current_user.get("is_admin", False):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Solo administradores pueden crear productos nuevos en el catálogo"
        )
    try:
        producto = await ProductoService.create_producto(db, producto_data)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

    return ResponseEnvelope(data=_to_response(producto))


@router.get("/{producto_id}", response_model=ResponseEnvelope[ProductoResponse])
async def get_producto(
    producto_id: uuid.UUID,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)]
) -> ResponseEnvelope[ProductoResponse]:
    """Obtener producto por ID."""
    producto = await ProductoService.get_by_id(db, producto_id)
    if not producto:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Producto no encontrado")

    return ResponseEnvelope(data=_to_response(producto))


@router.put("/{producto_id}", response_model=ResponseEnvelope[ProductoResponse])
async def update_producto(
    producto_id: uuid.UUID,
    producto_data: ProductoUpdate,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)]
) -> ResponseEnvelope[ProductoResponse]:
    """Actualizar producto."""
    try:
        producto = await ProductoService.update_producto(db, producto_id, producto_data)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

    if not producto:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Producto no encontrado")

    return ResponseEnvelope(data=_to_response(producto))


@router.put("/{producto_id}/stock", response_model=ResponseEnvelope[ProductoResponse])
async def update_stock_producto(
    producto_id: uuid.UUID,
    stock_data: ProductoStock,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)]
) -> ResponseEnvelope[ProductoResponse]:
    """Actualizar stock de producto (entrada/salida/ajuste)."""
    try:
        producto = await ProductoService.update_stock(db, producto_id, stock_data)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

    if not producto:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Producto no encontrado")

    return ResponseEnvelope(data=_to_response(producto))


@router.delete("/{producto_id}", response_model=ResponseEnvelope[dict])
async def delete_producto(
    producto_id: uuid.UUID,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)]
) -> ResponseEnvelope[dict]:
    """Soft delete de producto."""
    # Solo admins pueden eliminar productos
    if not current_user.get("is_admin", False):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Solo administradores pueden eliminar productos"
        )

    success = await ProductoService.delete_producto(db, producto_id)
    if not success:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Producto no encontrado")

    return ResponseEnvelope(data={"message": "Producto eliminado exitosamente"})


@router.post("/{producto_id}/reactivate", response_model=ResponseEnvelope[dict])
async def reactivate_producto(
    producto_id: uuid.UUID,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)]
) -> ResponseEnvelope[dict]:
    """Reactivar producto eliminado (soft delete)."""
    if not current_user.get("is_admin", False):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Solo administradores pueden reactivar productos"
        )
    success = await ProductoService.reactivate_producto(db, producto_id)
    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Producto no encontrado o no está eliminado"
        )
    return ResponseEnvelope(data={"message": "Producto reactivado exitosamente"})
