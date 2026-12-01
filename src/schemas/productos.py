"""
src/schemas/productos.py

WHY: Schemas de Pydantic para operaciones CRUD de productos/inventario.
     Validación de entrada y formato de salida para APIs de productos.

Responsabilidad única: validación y serialización de datos de productos.
NO hace: lógica de negocio, operaciones de base de datos.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class ProductoBase(BaseModel):
    """Campos base del producto. Línea/Tipo/Unidad de Medida/Categoría/Marca
    son maestros administrados desde Parametrización (ver
    src/models/inventario_catalogos.py) — se referencian por id, no texto
    libre."""

    linea_producto_id: uuid.UUID = Field(..., description="Línea de producto")
    tipo_producto_id: uuid.UUID = Field(..., description="Tipo específico")
    descripcion: str = Field(..., min_length=2, description="Descripción detallada")
    codigo_proveedor: str | None = Field(None, max_length=50, description="Código del proveedor")
    unidad_medida_id: uuid.UUID = Field(..., description="Unidad de medida")
    precio_compra: Decimal | None = Field(None, ge=0, description="Precio de compra")
    precio_venta: Decimal = Field(..., ge=0, description="Precio de venta")
    lista_precio_publico: Decimal | None = Field(None, ge=0, description="Precio público")
    afecto_impuesto: bool = Field(default=True, description="Si está afecto a impuestos")
    porcentaje_impuesto: Decimal | None = Field(None, ge=0, le=100, description="% impuesto")
    almacenable: bool = Field(default=True, description="Si se almacena físicamente")
    control_stock: bool = Field(default=True, description="Si se controla stock")
    stock_actual: int = Field(default=0, ge=0, description="Stock actual")
    stock_minimo: int | None = Field(None, ge=0, description="Stock mínimo")
    stock_maximo: int | None = Field(None, ge=0, description="Stock máximo")
    costo_promedio: Decimal | None = Field(None, ge=0, description="Costo promedio")
    tiempo_instalacion_horas: Decimal | None = Field(None, ge=0, description="Tiempo instalación")
    categoria_id: uuid.UUID | None = Field(None, description="Categoría")
    marca_id: uuid.UUID | None = Field(None, description="Marca")
    modelo_compatibilidad: str | None = Field(None, description="Modelos compatibles")


class ProductoCreate(ProductoBase):
    """Schema para crear producto."""
    pass


class ProductoUpdate(BaseModel):
    """
    Schema para actualizar producto (campos opcionales).

    WHY: costo_promedio NO está aquí a propósito (RN-REP) — el costo lo
    administra el sistema automáticamente (promedio ponderado desde
    entradas de stock, ver ProductoService.update_stock), nunca se edita a
    mano vía este endpoint genérico.
    """

    linea_producto_id: uuid.UUID | None = None
    tipo_producto_id: uuid.UUID | None = None
    descripcion: str | None = None
    codigo_proveedor: str | None = None
    unidad_medida_id: uuid.UUID | None = None
    precio_compra: Decimal | None = None
    precio_venta: Decimal | None = None
    lista_precio_publico: Decimal | None = None
    afecto_impuesto: bool | None = None
    porcentaje_impuesto: Decimal | None = None
    almacenable: bool | None = None
    control_stock: bool | None = None
    stock_actual: int | None = None
    stock_minimo: int | None = None
    stock_maximo: int | None = None
    tiempo_instalacion_horas: Decimal | None = None
    categoria_id: uuid.UUID | None = None
    marca_id: uuid.UUID | None = None
    modelo_compatibilidad: str | None = None


class ProductoResponse(BaseModel):
    """
    WHY: a diferencia de ProductoBase (que recibe *_id en creación/edición),
    la respuesta expone el NOMBRE de cada maestro (más útil para mostrar en
    UI) además del id — se arma explícitamente en api/productos.py leyendo
    las relaciones (`producto.marca.nombre`), no vía from_attributes directo
    (los nombres de campo ya no coinciden 1 a 1 con las columnas del modelo).
    """

    id: str
    linea_producto_id: uuid.UUID
    linea_producto: str
    tipo_producto_id: uuid.UUID
    tipo_producto: str
    descripcion: str
    codigo_proveedor: str | None
    unidad_medida_id: uuid.UUID
    unidad_medida: str
    precio_compra: Decimal | None
    precio_venta: Decimal
    lista_precio_publico: Decimal | None
    afecto_impuesto: bool
    porcentaje_impuesto: Decimal | None
    almacenable: bool
    control_stock: bool
    stock_actual: int
    stock_minimo: int | None
    stock_maximo: int | None
    costo_promedio: Decimal | None
    tiempo_instalacion_horas: Decimal | None
    categoria_id: uuid.UUID | None
    categoria: str | None
    marca_id: uuid.UUID | None
    marca: str | None
    modelo_compatibilidad: str | None
    created_at: datetime
    updated_at: datetime
    necesita_reabastecimiento: bool = Field(..., description="Si necesita reabastecimiento")
    stock_reservado: int = Field(default=0, description="Reservado logicamente para presupuestos (M3)")
    stock_disponible: int = Field(..., description="stock_actual - stock_reservado (M3)")

    model_config = ConfigDict(from_attributes=True)


class ProductoListItem(BaseModel):
    """Schema para listado de productos (campos resumidos)."""

    id: str
    tipo_producto: str
    descripcion: str
    unidad_medida: str
    precio_venta: Decimal
    stock_actual: int
    stock_reservado: int = 0
    stock_disponible: int
    necesita_reabastecimiento: bool
    categoria: str | None
    marca: str | None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ProductoBusqueda(BaseModel):
    """Schema para búsqueda de productos."""

    q: str = Field(..., min_length=2, description="Término de búsqueda")
    campo: str = Field(
        default="descripcion",
        description="Campo a buscar: descripcion, tipo_producto, marca, categoria, codigo_proveedor"
    )
    categoria: str | None = Field(None, description="Filtrar por categoría")
    solo_con_stock: bool = Field(default=False, description="Solo productos con stock > 0")

    @field_validator('campo')
    @classmethod
    def validate_campo(cls, v: str) -> str:
        """Validar campo de búsqueda."""
        campos_permitidos = {"descripcion", "tipo_producto", "marca", "categoria", "codigo_proveedor", "all"}
        if v not in campos_permitidos:
            raise ValueError(f"Campo debe ser uno de: {', '.join(campos_permitidos)}")
        return v


class ProductoStock(BaseModel):
    """Schema para actualizar stock de producto."""

    cantidad: int = Field(..., description="Nueva cantidad de stock")
    tipo_movimiento: str = Field(..., description="Tipo: entrada, salida, ajuste")
    motivo: str | None = Field(None, description="Motivo del movimiento")
    costo_unitario: Decimal | None = Field(None, ge=0, description="Costo unitario si es entrada")

    @field_validator('tipo_movimiento')
    @classmethod
    def validate_tipo_movimiento(cls, v: str) -> str:
        """Validar tipos de movimiento."""
        tipos_validos = {"entrada", "salida", "ajuste"}
        if v.lower() not in tipos_validos:
            raise ValueError(f"Tipo debe ser uno de: {', '.join(tipos_validos)}")
        return v.lower()


class ProductoAlerta(BaseModel):
    """Schema para alertas de inventario."""

    id: str
    descripcion: str
    stock_actual: int
    stock_minimo: int
    diferencia: int
    dias_sin_movimiento: int | None

    model_config = ConfigDict(from_attributes=True)