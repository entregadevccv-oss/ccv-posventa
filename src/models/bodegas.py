"""
src/models/bodegas.py

WHY: Catálogo de bodegas/almacenes físicos del taller (Fase 10 CTI v2,
     RN-BOD-001 a 008). Es la base del stock por bodega — ver
     ProductoBodegaStock en src/models/inventario.py — y del Kardex que se
     construye sobre ese mismo módulo en un incremento posterior.

Responsabilidad única: catálogo de bodegas. NO hace: saldo de stock ni
movimientos (ver src/models/inventario.py).
"""

from __future__ import annotations

from sqlalchemy import String, Text
from sqlalchemy.orm import Mapped, mapped_column

from src.core.database import Base
from src.models.base import SoftDeleteMixin, TimestampMixin, UUIDMixin


class Bodega(Base, UUIDMixin, TimestampMixin, SoftDeleteMixin):
    """
    WHY: Bodega/almacén físico donde se guarda stock de repuestos.
         Soft-delete (mismo patrón que Proveedor) — nunca eliminación
         física, para no perder el historial de movimientos asociados
         (RN-BOD: identificación única, estado Activo/Inactivo).
    """

    __tablename__ = "bodegas"

    codigo_bodega: Mapped[str] = mapped_column(
        String(20),
        unique=True,
        nullable=False,
        comment="Código único de la bodega"
    )
    nombre: Mapped[str] = mapped_column(
        String(100),
        unique=True,
        nullable=False,
        comment="Nombre único de la bodega (RN-BOD)"
    )
    direccion: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
        comment="Dirección física de la bodega"
    )
    responsable: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
        comment="Persona responsable de la bodega"
    )

    def __repr__(self) -> str:
        return f"<Bodega(codigo='{self.codigo_bodega}', nombre='{self.nombre}')>"
