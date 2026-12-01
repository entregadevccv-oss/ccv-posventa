"""
src/services/productos.py

WHY: Servicio para operaciones CRUD de productos del taller.
     Centraliza la lógica de inventario separada de endpoints.

Responsabilidad única: operaciones de productos y control de inventario.
NO hace: validación de schemas (usa Pydantic), definición de endpoints.
"""

from __future__ import annotations

import uuid
from typing import Sequence

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from src.models.inventario_catalogos import (
    CategoriaProducto, LineaProducto, MarcaProducto, TipoProducto, UnidadMedida,
)
from src.models.productos import Producto
from src.schemas.common import PaginationParams
from src.schemas.productos import ProductoCreate, ProductoStock, ProductoUpdate

# WHY: toda lectura de Producto que se vaya a serializar (ProductoResponse/
# ProductoListItem leen .marca.nombre, .categoria.nombre, etc.) necesita
# estas 5 relaciones eager-cargadas — si no, un lazy-load síncrono revienta
# con MissingGreenlet al construir la respuesta (ver
# feedback_selectinload_refresh_staleness).
_EAGER_CATALOGOS = (
    joinedload(Producto.linea_producto),
    joinedload(Producto.tipo_producto),
    joinedload(Producto.unidad_medida),
    joinedload(Producto.categoria),
    joinedload(Producto.marca),
)


class ProductoService:
    """
    WHY: Servicio que encapsula operaciones de productos e inventario.
         Separar de endpoints facilita testing y reutilización.
    """

    @staticmethod
    async def get_by_id(db: AsyncSession, producto_id: uuid.UUID) -> Producto | None:
        """
        WHY: populate_existing=True — sin esto, si el objeto Producto ya
        está en el identity map de la sesión (ej. luego de create_producto/
        update_producto mutar sus *_id), un joinedload NO sobrescribe una
        relación ya cargada (aunque sea None/desactualizada) — quedaría
        stale en vez de reflejar el nuevo *_id (ver
        feedback_selectinload_refresh_staleness).
        """
        query = (
            select(Producto)
            .options(*_EAGER_CATALOGOS)
            .where(Producto.id == producto_id, Producto.deleted_at.is_(None))
            .execution_options(populate_existing=True)
        )
        result = await db.execute(query)
        return result.unique().scalar_one_or_none()

    @staticmethod
    async def list_productos(
        db: AsyncSession,
        pagination: PaginationParams,
        categoria: str | None = None,
        solo_con_stock: bool = False
    ) -> tuple[Sequence[Producto], int]:
        """Listar productos con filtros opcionales."""

        # Condiciones base
        conditions = [Producto.deleted_at.is_(None)]

        if categoria:
            conditions.append(func.lower(CategoriaProducto.nombre) == categoria.lower())

        if solo_con_stock:
            # WHY: M3 - solo mostrar lo realmente disponible, no lo ya reservado
            conditions.append((Producto.stock_actual - Producto.stock_reservado) > 0)

        def _con_joins(q):
            return (
                q
                .join(Producto.tipo_producto.of_type(TipoProducto))
                .join(Producto.categoria.of_type(CategoriaProducto), isouter=True)
            )

        # Query para contar total
        count_query = _con_joins(select(func.count(Producto.id.distinct()))).where(*conditions)
        count_result = await db.execute(count_query)
        total = count_result.scalar_one()

        # Query para obtener productos paginados
        offset = (pagination.page - 1) * pagination.per_page
        query = _con_joins(select(Producto).options(*_EAGER_CATALOGOS)).where(*conditions).order_by(
            CategoriaProducto.nombre, TipoProducto.nombre, Producto.descripcion
        ).offset(offset).limit(pagination.per_page)

        result = await db.execute(query)
        productos = result.unique().scalars().all()

        return productos, total

    @staticmethod
    async def search_productos(
        db: AsyncSession,
        termino_busqueda: str,
        campo_busqueda: str = "descripcion",
        categoria: str | None = None,
        solo_con_stock: bool = False,
        pagination: PaginationParams | None = None
    ) -> tuple[Sequence[Producto], int]:
        """Buscar productos por diferentes campos."""

        # Preparar término de búsqueda
        termino = f"%{termino_busqueda.lower()}%"

        # Construir condición de búsqueda
        if campo_busqueda == "descripcion":
            search_condition = func.lower(Producto.descripcion).like(termino)
        elif campo_busqueda == "tipo_producto":
            search_condition = func.lower(TipoProducto.nombre).like(termino)
        elif campo_busqueda == "marca":
            search_condition = func.lower(MarcaProducto.nombre).like(termino)
        elif campo_busqueda == "categoria":
            search_condition = func.lower(CategoriaProducto.nombre).like(termino)
        elif campo_busqueda == "codigo_proveedor":
            search_condition = func.lower(Producto.codigo_proveedor).like(termino)
        else:
            # Búsqueda general
            search_condition = or_(
                func.lower(Producto.descripcion).like(termino),
                func.lower(TipoProducto.nombre).like(termino),
                func.lower(MarcaProducto.nombre).like(termino),
                func.lower(CategoriaProducto.nombre).like(termino),
                func.lower(Producto.codigo_proveedor).like(termino)
            )

        # Condiciones base
        conditions = [
            Producto.deleted_at.is_(None),
            search_condition
        ]

        if categoria:
            conditions.append(func.lower(CategoriaProducto.nombre) == categoria.lower())

        if solo_con_stock:
            # WHY: M3 - solo mostrar lo realmente disponible, no lo ya reservado
            conditions.append((Producto.stock_actual - Producto.stock_reservado) > 0)

        def _con_joins(q):
            return (
                q
                .join(Producto.tipo_producto.of_type(TipoProducto))
                .join(Producto.marca.of_type(MarcaProducto), isouter=True)
                .join(Producto.categoria.of_type(CategoriaProducto), isouter=True)
            )

        # Query para contar total
        count_query = _con_joins(select(func.count(Producto.id.distinct()))).where(*conditions)
        count_result = await db.execute(count_query)
        total = count_result.scalar_one()

        # Query para obtener productos
        query = _con_joins(select(Producto).options(*_EAGER_CATALOGOS)).where(*conditions).order_by(
            CategoriaProducto.nombre, TipoProducto.nombre
        )

        # Aplicar paginación si se proporciona
        if pagination:
            offset = (pagination.page - 1) * pagination.per_page
            query = query.offset(offset).limit(pagination.per_page)

        result = await db.execute(query)
        productos = result.unique().scalars().all()

        return productos, total

    @staticmethod
    async def _validar_catalogos(db: AsyncSession, data: dict) -> None:
        """WHY: los *_id llegan validados como UUID por Pydantic, pero no
        como referencias existentes — sin este chequeo, un id inventado
        pasaría silenciosamente hasta romper con un IntegrityError críptico
        al hacer flush."""
        pares = [
            ("linea_producto_id", LineaProducto, "Línea de producto"),
            ("tipo_producto_id", TipoProducto, "Tipo de producto"),
            ("unidad_medida_id", UnidadMedida, "Unidad de medida"),
            ("categoria_id", CategoriaProducto, "Categoría"),
            ("marca_id", MarcaProducto, "Marca"),
        ]
        for campo, modelo, etiqueta in pares:
            valor = data.get(campo)
            if valor is None:
                continue
            existe = await db.execute(select(modelo.id).where(modelo.id == valor))
            if existe.scalar_one_or_none() is None:
                raise ValueError(f"{etiqueta} '{valor}' no existe")

    @staticmethod
    async def create_producto(db: AsyncSession, producto_data: ProductoCreate) -> Producto:
        """Crear producto nuevo."""
        data = producto_data.model_dump()
        await ProductoService._validar_catalogos(db, data)

        producto = Producto(**data)
        db.add(producto)
        await db.flush()
        return await ProductoService.get_by_id(db, producto.id)

    @staticmethod
    async def update_producto(
        db: AsyncSession,
        producto_id: uuid.UUID,
        producto_data: ProductoUpdate
    ) -> Producto | None:
        """Actualizar datos de producto."""
        producto = await ProductoService.get_by_id(db, producto_id)
        if not producto:
            return None

        data = producto_data.model_dump(exclude_unset=True)
        await ProductoService._validar_catalogos(db, data)

        # Actualizar campos
        for field, value in data.items():
            setattr(producto, field, value)

        await db.flush()
        return await ProductoService.get_by_id(db, producto_id)

    @staticmethod
    async def update_stock(
        db: AsyncSession,
        producto_id: uuid.UUID,
        stock_data: ProductoStock
    ) -> Producto | None:
        """
        WHY: Actualizar stock de producto con control de movimientos.
             Método especializado para operaciones de inventario.
        """
        producto = await ProductoService.get_by_id(db, producto_id)
        if not producto:
            return None

        # Validar que el producto controla stock
        if not producto.control_stock:
            raise ValueError("Este producto no maneja control de stock")

        # Aplicar movimiento según el tipo
        if stock_data.tipo_movimiento == "entrada":
            producto.stock_actual += stock_data.cantidad
            # Actualizar costo promedio si se proporciona
            if stock_data.costo_unitario:
                if producto.costo_promedio and producto.stock_actual > stock_data.cantidad:
                    # Calcular costo promedio ponderado
                    stock_anterior = producto.stock_actual - stock_data.cantidad
                    costo_total_anterior = producto.costo_promedio * stock_anterior
                    costo_total_nuevo = stock_data.costo_unitario * stock_data.cantidad
                    producto.costo_promedio = (costo_total_anterior + costo_total_nuevo) / producto.stock_actual
                else:
                    producto.costo_promedio = stock_data.costo_unitario

        elif stock_data.tipo_movimiento == "salida":
            if producto.stock_actual < stock_data.cantidad:
                raise ValueError(f"Stock insuficiente. Disponible: {producto.stock_actual}")
            producto.stock_actual -= stock_data.cantidad

        elif stock_data.tipo_movimiento == "ajuste":
            # Ajuste directo del stock
            producto.stock_actual = stock_data.cantidad

        await db.flush()
        await db.refresh(producto, attribute_names=["stock_actual", "costo_promedio", "updated_at"])
        return producto

    @staticmethod
    async def get_productos_bajo_stock(
        db: AsyncSession,
        pagination: PaginationParams | None = None
    ) -> tuple[Sequence[Producto], int]:
        """
        WHY: Obtener productos que necesitan reabastecimiento.
             Para alertas y gestión proactiva de inventario.
        """
        # Condición: productos con stock por debajo del mínimo
        conditions = [
            Producto.deleted_at.is_(None),
            Producto.control_stock == True,
            Producto.stock_minimo.is_not(None),
            Producto.stock_actual <= Producto.stock_minimo
        ]

        # Query para contar total
        count_query = select(func.count(Producto.id)).where(*conditions)
        count_result = await db.execute(count_query)
        total = count_result.scalar_one()

        # Query para obtener productos
        query = (
            select(Producto)
            .options(*_EAGER_CATALOGOS)
            .where(*conditions)
            .order_by((Producto.stock_minimo - Producto.stock_actual).desc())
        )

        # Aplicar paginación si se proporciona
        if pagination:
            offset = (pagination.page - 1) * pagination.per_page
            query = query.offset(offset).limit(pagination.per_page)

        result = await db.execute(query)
        productos = result.unique().scalars().all()

        return productos, total

    @staticmethod
    async def delete_producto(db: AsyncSession, producto_id: uuid.UUID) -> bool:
        """Soft delete de producto."""
        producto = await ProductoService.get_by_id(db, producto_id)
        if not producto:
            return False

        # Soft delete
        from datetime import datetime, timezone
        producto.deleted_at = datetime.now(timezone.utc)
        await db.flush()
        return True

    @staticmethod
    async def reactivate_producto(db: AsyncSession, producto_id: uuid.UUID) -> bool:
        """Reactivar producto eliminado (soft delete)."""
        query = select(Producto).where(Producto.id == producto_id)
        result = await db.execute(query)
        producto = result.scalar_one_or_none()
        if not producto or not producto.deleted_at:
            return False
        producto.deleted_at = None
        await db.flush()
        return True
