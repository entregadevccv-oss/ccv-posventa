"""
src/models/proveedores.py

WHY: Modelo de proveedores basado en tablasmin.txt del cliente.
     Proveedores de repuestos y servicios para el taller.

Responsabilidad única: datos de proveedores del taller.
NO hace: lógica de compras, gestión de inventario.
"""

from __future__ import annotations

from sqlalchemy import String, Text
from sqlalchemy.orm import Mapped, mapped_column

from src.core.database import Base
from src.models.base import TimestampMixin, UUIDMixin, SoftDeleteMixin


class Proveedor(Base, UUIDMixin, TimestampMixin, SoftDeleteMixin):
    """
    WHY: Proveedor de repuestos y servicios para el taller.
         Basado en campos mínimos requeridos en tablasmin.txt.
    """

    __tablename__ = "proveedores"

    # Código único del proveedor (requerido por tablasmin.txt)
    codigo_proveedor: Mapped[str] = mapped_column(
        String(20),
        unique=True,
        nullable=False,
        comment="Código único del proveedor"
    )

    # Identificación tributaria (R.U.T / R.U.C / N.I.T)
    identificacion_tributaria: Mapped[str | None] = mapped_column(
        String(50),
        nullable=True,
        comment="RUT, RUC o NIT según país"
    )

    # Documento de identidad (C.I / D.N.I / C.C)
    documento_identidad: Mapped[str | None] = mapped_column(
        String(50),
        nullable=True,
        comment="Cédula, DNI o documento de identidad"
    )

    # Razón social
    razon_social: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        comment="Razón social del proveedor"
    )

    # Datos de contacto
    direccion: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
        comment="Dirección completa del proveedor"
    )
    ubicacion: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True,
        comment="Distrito, comuna o ciudad"
    )
    telefono: Mapped[str | None] = mapped_column(
        String(20),
        nullable=True,
        comment="Teléfono principal"
    )
    fax: Mapped[str | None] = mapped_column(
        String(20),
        nullable=True,
        comment="Número de fax"
    )
    contacto: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
        comment="Persona de contacto"
    )

    # Tipo de proveedor (requerido por tablasmin.txt)
    tipo_proveedor: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        comment="Tipo de proveedor (repuestos, servicios, ambos)"
    )

    # Campos adicionales para taller
    email: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
        comment="Email del proveedor"
    )
    sitio_web: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
        comment="Sitio web del proveedor"
    )
    condiciones_pago: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
        comment="Condiciones de pago acordadas"
    )
    calificacion: Mapped[int | None] = mapped_column(
        nullable=True,
        comment="Calificación del proveedor (1-5)"
    )
    notas: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
        comment="Notas adicionales sobre el proveedor"
    )

    def __repr__(self) -> str:
        return f"<Proveedor(codigo='{self.codigo_proveedor}', nombre='{self.razon_social}')>"