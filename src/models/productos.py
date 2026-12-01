"""
src/models/productos.py

WHY: Modelo de productos basado en tablasmin.txt del cliente.
     Incluye repuestos y servicios que maneja el taller.

Responsabilidad única: catálogo de productos y servicios.
NO hace: lógica de inventario, cálculos de precios.
"""

from __future__ import annotations

import uuid
from decimal import Decimal

from sqlalchemy import Boolean, ForeignKey, Integer, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.core.database import Base
from src.models.base import SoftDeleteMixin, TimestampMixin, UUIDMixin


class Producto(Base, UUIDMixin, TimestampMixin, SoftDeleteMixin):
    """
    WHY: Producto o servicio del taller con control de inventario.
         Basado en campos mínimos requeridos en tablasmin.txt.
    """

    __tablename__ = "productos"

    # Información básica del producto — maestros administrados desde
    # Parametrización (ver src/models/inventario_catalogos.py). RESTRICT:
    # un maestro en uso no se puede eliminar (se desactiva, ver `activo`).
    linea_producto_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("lineas_producto.id", ondelete="RESTRICT"),
        nullable=False,
        comment="Línea de producto (ej: aceites, filtros, servicios)"
    )
    tipo_producto_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("tipos_producto.id", ondelete="RESTRICT"),
        nullable=False,
        comment="Tipo específico de producto"
    )
    descripcion: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        comment="Descripción detallada del producto"
    )

    # Códigos y referencias
    codigo_proveedor: Mapped[str | None] = mapped_column(
        String(50),
        nullable=True,
        comment="Código del producto según proveedor"
    )

    # Unidades de medida
    unidad_medida_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("unidades_medida.id", ondelete="RESTRICT"),
        nullable=False,
        comment="Unidad de medida (ej: litros, unidades, horas)"
    )

    # Precios
    precio_compra: Mapped[Decimal | None] = mapped_column(
        Numeric(10, 2),
        nullable=True,
        comment="Precio de compra al proveedor"
    )
    precio_venta: Mapped[Decimal] = mapped_column(
        Numeric(10, 2),
        nullable=False,
        comment="Precio de venta al cliente"
    )
    lista_precio_publico: Mapped[Decimal | None] = mapped_column(
        Numeric(10, 2),
        nullable=True,
        comment="Lista de precio público sugerido"
    )

    # Control fiscal
    afecto_impuesto: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False,
        comment="Si el producto está afecto a impuestos"
    )
    porcentaje_impuesto: Mapped[Decimal | None] = mapped_column(
        Numeric(5, 2),
        nullable=True,
        comment="Porcentaje de impuesto aplicable"
    )

    # Control de inventario
    almacenable: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False,
        comment="Si el producto se almacena físicamente"
    )
    control_stock: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False,
        comment="Si se controla el stock del producto"
    )
    stock_actual: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False,
        comment="Stock físico total en bodega"
    )
    # WHY: M3 (Presupuesto y Repuestos) separa reserva logica (al vincular un
    #      repuesto a un presupuesto) de la salida fisica real (despacho, M5,
    #      aun no construido). stock_disponible = stock_actual - stock_reservado.
    stock_reservado: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False,
        comment="Reservado logicamente para presupuestos aun no despachados"
    )
    stock_minimo: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
        comment="Stock mínimo antes de reorder"
    )
    stock_maximo: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
        comment="Stock máximo recomendado"
    )
    costo_promedio: Mapped[Decimal | None] = mapped_column(
        Numeric(10, 2),
        nullable=True,
        comment="Costo promedio ponderado"
    )

    # Campos adicionales para taller
    tiempo_instalacion_horas: Mapped[Decimal | None] = mapped_column(
        Numeric(4, 2),
        nullable=True,
        comment="Tiempo estimado de instalación en horas"
    )
    categoria_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("categorias_producto.id", ondelete="RESTRICT"),
        nullable=True,
        comment="Categoría del producto para organización"
    )
    marca_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("marcas_producto.id", ondelete="RESTRICT"),
        nullable=True,
        comment="Marca del producto"
    )
    modelo_compatibilidad: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
        comment="Modelos de vehículos compatibles"
    )

    linea_producto: Mapped["LineaProducto"] = relationship("LineaProducto")
    tipo_producto: Mapped["TipoProducto"] = relationship("TipoProducto")
    unidad_medida: Mapped["UnidadMedida"] = relationship("UnidadMedida")
    categoria: Mapped["CategoriaProducto | None"] = relationship("CategoriaProducto")
    marca: Mapped["MarcaProducto | None"] = relationship("MarcaProducto")

    @property
    def stock_disponible(self) -> int:
        """WHY: Stock realmente disponible para nuevas reservas (M3)."""
        return self.stock_actual - self.stock_reservado

    @property
    def necesita_reabastecimiento(self) -> bool:
        """WHY: Propiedad para alertar cuando el stock está bajo."""
        if not self.control_stock or self.stock_minimo is None:
            return False
        return self.stock_actual <= self.stock_minimo

    def __repr__(self) -> str:
        return f"<Producto(id='{self.id}', descripcion='{self.descripcion[:30]}')>"