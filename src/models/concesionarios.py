"""
src/models/concesionarios.py

WHY: Catálogo de concesionarios (multi-tenancy) — Pit Stop IA puede
     operar más de un concesionario/taller del mismo cliente. Cada
     entidad "cabecera" scoped (Usuario, y en incrementos posteriores
     Cliente/Vehiculo/Empleado/Citas/OrdenTrabajo/Bodega) referencia un
     concesionario; las tablas hijas que cuelgan de esas cabeceras vía FK
     se filtran uniendo con la cabecera, no repitiendo la columna.

     WHY (decisión consciente, ver plan de multi-concesionario): el
     aislamiento se aplica en la capa de servicio (cada método exige
     concesionario_id como parámetro obligatorio, sin default) y no con
     Row-Level Security de Postgres — RLS no es probable en SQLite (dev),
     rompería el flujo de testing de todo el proyecto.

Responsabilidad única: catálogo de concesionarios. NO hace: lógica de
aislamiento entre concesionarios (eso vive en cada servicio que filtra
por concesionario_id).
"""

from __future__ import annotations

from sqlalchemy import String, Text
from sqlalchemy.orm import Mapped, mapped_column

from src.core.database import Base
from src.models.base import SoftDeleteMixin, TimestampMixin, UUIDMixin


class Concesionario(Base, UUIDMixin, TimestampMixin, SoftDeleteMixin):
    """
    WHY: Soft-delete (mismo patrón que Bodega/Proveedor) — nunca
    eliminación física, para no perder el historial de todo lo que
    referencia este concesionario.
    """

    __tablename__ = "concesionarios"

    codigo_concesionario: Mapped[str] = mapped_column(
        String(20),
        unique=True,
        nullable=False,
        comment="Código único del concesionario"
    )
    nombre: Mapped[str] = mapped_column(
        String(150),
        unique=True,
        nullable=False,
        comment="Nombre único del concesionario"
    )
    direccion: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
        comment="Dirección física del concesionario"
    )

    def __repr__(self) -> str:
        return f"<Concesionario(codigo='{self.codigo_concesionario}', nombre='{self.nombre}')>"
