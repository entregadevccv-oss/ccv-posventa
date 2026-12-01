"""
src/models/inventario_catalogos.py

WHY: Maestros de inventario administrados desde el módulo de Parametrización
     (Línea, Tipo, Marca, Categoría, Unidad de Medida). Nombres distintos de
     Marca/Linea en src/models/catalogos.py porque esos son catálogos de
     VEHÍCULOS — mismo criterio que VehiculoModelo en el módulo de Paquetes
     para no chocar con Vehiculo.

Responsabilidad única: catálogos de referencia para Producto (inventario).
NO hace: lógica de negocio (ver services/inventario_catalogos.py), CRUD de
Producto en sí.
"""

from __future__ import annotations

from sqlalchemy import Boolean, String
from sqlalchemy.orm import Mapped, mapped_column

from src.core.database import Base
from src.models.base import TimestampMixin, UUIDMixin

# WHY: "eliminar" un maestro en uso rompería los productos que lo referencian
# (FK) — se desactiva en vez de borrar. activo=False lo saca de los
# desplegables de creación pero no de los productos que ya lo usan.


class MarcaProducto(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "marcas_producto"

    nombre: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    activo: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    def __repr__(self) -> str:
        return f"<MarcaProducto(nombre='{self.nombre}')>"


class LineaProducto(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "lineas_producto"

    nombre: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    activo: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    def __repr__(self) -> str:
        return f"<LineaProducto(nombre='{self.nombre}')>"


class TipoProducto(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "tipos_producto"

    nombre: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    activo: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    def __repr__(self) -> str:
        return f"<TipoProducto(nombre='{self.nombre}')>"


class CategoriaProducto(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "categorias_producto"

    nombre: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    activo: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    def __repr__(self) -> str:
        return f"<CategoriaProducto(nombre='{self.nombre}')>"


class UnidadMedida(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "unidades_medida"

    nombre: Mapped[str] = mapped_column(String(20), unique=True, nullable=False)
    activo: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    def __repr__(self) -> str:
        return f"<UnidadMedida(nombre='{self.nombre}')>"
