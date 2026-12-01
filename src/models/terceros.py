"""
src/models/terceros.py

WHY: Modelo de "Tercero" — Fase 3 (Recepción) de
     docs/CTI_Implementacion_Escenarios.md. Un Tercero es una persona
     relacionada con el vehículo que no es necesariamente el Cliente
     propietario (ej. el conductor al momento de un siniestro, o el
     asegurado). Solo aplica cuando la recepción es por siniestro
     (OrdenTrabajo.tipo_ingreso == "siniestro").

Responsabilidad única: datos de terceros y su relación con un vehículo.
NO hace: lógica de negocio, validaciones de la orden de trabajo.
"""

from __future__ import annotations

import uuid

from sqlalchemy import ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.core.database import Base
from src.models.base import TimestampMixin, UUIDMixin


class Tercero(Base, UUIDMixin, TimestampMixin):
    """WHY: Persona relacionada con un vehículo en un ingreso por siniestro."""

    __tablename__ = "terceros"

    nombre: Mapped[str] = mapped_column(
        String(255), nullable=False,
        comment="Nombre completo del tercero"
    )
    documento_identidad: Mapped[str | None] = mapped_column(
        String(50), nullable=True,
        comment="Documento de identidad del tercero (opcional)"
    )
    telefono: Mapped[str | None] = mapped_column(
        String(20), nullable=True,
        comment="Teléfono de contacto del tercero (opcional)"
    )

    def __repr__(self) -> str:
        return f"<Tercero(nombre='{self.nombre}')>"


class TipoRelacion(Base, UUIDMixin, TimestampMixin):
    """
    WHY: Catálogo fijo del tipo de relación de un Tercero con el vehículo
         (conductor, asegurado, tercero afectado). NO se crea "al vuelo".
    """

    __tablename__ = "tipos_relacion"

    codigo: Mapped[str] = mapped_column(
        String(30), unique=True, nullable=False,
        comment="Código estable: conductor | asegurado | tercero_afectado"
    )
    nombre: Mapped[str] = mapped_column(
        String(100), nullable=False,
        comment="Nombre visible del tipo de relación"
    )

    def __repr__(self) -> str:
        return f"<TipoRelacion(codigo='{self.codigo}')>"


class VehiculoTerceroRelacion(Base, UUIDMixin, TimestampMixin):
    """WHY: Asocia un Tercero a un Vehículo con un tipo de relación específico."""

    __tablename__ = "vehiculo_tercero_relacion"

    vehiculo_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("vehiculos.id", ondelete="CASCADE"),
        nullable=False,
        comment="Vehículo relacionado"
    )
    tercero_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("terceros.id", ondelete="CASCADE"),
        nullable=False,
        comment="Tercero relacionado"
    )
    tipo_relacion_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("tipos_relacion.id", ondelete="RESTRICT"),
        nullable=False,
        comment="Tipo de relación del tercero con el vehículo"
    )

    vehiculo: Mapped["Vehiculo"] = relationship("Vehiculo")
    tercero: Mapped["Tercero"] = relationship("Tercero")
    tipo_relacion: Mapped["TipoRelacion"] = relationship("TipoRelacion")

    def __repr__(self) -> str:
        return f"<VehiculoTerceroRelacion(vehiculo_id='{self.vehiculo_id}', tercero_id='{self.tercero_id}')>"
