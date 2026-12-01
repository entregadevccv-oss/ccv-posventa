"""
src/models/constancia.py

WHY: Modelo del Documento 4 — Constancia de Reparación. Se diligencia al
     entregar el vehículo (estado 'entregada'). La mayoría de sus datos ya
     existen (fechas de ingreso/salida en OrdenTrabajo, operaciones y
     repuestos autorizados/no autorizados vía aprobado_cliente del módulo
     de Cotización) — este modelo solo agrega lo que falta: autorización de
     entrega a un tercero y el checklist de inspecciones periódicas.

Responsabilidad única: datos propios de la constancia de entrega.
NO hace: cambio de estado de la orden, aprobación de líneas (eso ya existe
en CotizacionService/OrdenServicio/OrdenProducto/ManoObraCotizada).
"""

from __future__ import annotations

import uuid

from sqlalchemy import Boolean, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.core.database import Base
from src.models.base import TimestampMixin, UUIDMixin


class ConstanciaReparacion(Base, UUIDMixin, TimestampMixin):
    """
    WHY: un registro por orden (1-a-1) — se reemplaza completo al
    re-diligenciar, mismo criterio que Inventario/Control de Calidad.
    """

    __tablename__ = "constancia_reparacion"

    orden_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("ordenes_trabajo.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
        comment="Orden de trabajo — una constancia por orden"
    )

    # WHY: "LA AUTORIZACION DEBE SER UN DOCUMENTO FIRMADO POR EL PROPIETARIO"
    # (texto del formato físico) — estos campos solo aplican si el vehículo
    # lo retira alguien distinto al cliente titular de la orden.
    persona_autorizada_retiro: Mapped[str | None] = mapped_column(String(150), nullable=True)
    direccion_autorizada_retiro: Mapped[str | None] = mapped_column(String(200), nullable=True)
    telefono_autorizada_retiro: Mapped[str | None] = mapped_column(String(30), nullable=True)

    # WHY: cumplimiento de revisiones periódicas preventivas programadas por
    # el fabricante (None = no aplica/no evaluado, no es lo mismo que False).
    inspeccion_5000: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    inspeccion_10000: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    inspeccion_15000: Mapped[bool | None] = mapped_column(Boolean, nullable=True)

    entrega_repuestos: Mapped[bool | None] = mapped_column(
        Boolean, nullable=True,
        comment="Si se entregaron al cliente las piezas reemplazadas"
    )

    orden: Mapped["OrdenTrabajo"] = relationship("OrdenTrabajo")

    def __repr__(self) -> str:
        return f"<ConstanciaReparacion(orden_id='{self.orden_id}')>"
