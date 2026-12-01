"""
src/models/cotizacion.py

WHY: Módulo de cotización — presentación del presupuesto (mano de obra +
     repuestos ya digitados en la orden vía M3) al cliente para aprobación
     por línea individual, vía un link de acceso sin login (magic link).

Responsabilidad única: token de acceso público a una cotización.
NO hace: cálculo de precios, digitación de presupuesto (eso ya existe en
OrdenTrabajoService/ManoObraCotizada/OrdenProducto — este módulo reutiliza
esas entidades, no las duplica).
"""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.core.database import Base
from src.models.base import TimestampMixin, UUIDMixin


class TokenAccesoCliente(Base, UUIDMixin, TimestampMixin):
    """
    WHY: Link mágico para que el cliente vea y confirme su cotización sin
         crear cuenta ni iniciar sesión (Documento 04 — Aprobación Cliente).
         `token` es un secreto separado del `id` interno (PK) a propósito —
         si el id se llega a loguear/exponer en otro contexto, no filtra el
         secreto real de acceso.
    """

    __tablename__ = "tokens_acceso_cliente"

    token: Mapped[str] = mapped_column(
        String(64),
        unique=True,
        nullable=False,
        index=True,
        comment="Secreto de acceso — generado con secrets.token_urlsafe, no es el id"
    )
    orden_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("ordenes_trabajo.id", ondelete="CASCADE"),
        nullable=False,
        comment="Orden de trabajo (cotización) a la que da acceso este token"
    )
    fecha_expiracion: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        comment="Después de esta fecha el token deja de ser válido"
    )
    fecha_confirmacion: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="Cuándo el cliente envió sus aprobaciones — None si aún no respondió"
    )

    orden: Mapped["OrdenTrabajo"] = relationship("OrdenTrabajo")

    @property
    def esta_vigente(self) -> bool:
        """WHY: el token es de un solo uso — expira por fecha O al confirmarse."""
        from datetime import timezone
        ahora = datetime.now(timezone.utc)
        expiracion = self.fecha_expiracion.replace(tzinfo=timezone.utc) if self.fecha_expiracion.tzinfo is None else self.fecha_expiracion
        return self.fecha_confirmacion is None and ahora < expiracion

    def __repr__(self) -> str:
        return f"<TokenAccesoCliente(orden_id='{self.orden_id}', vigente={self.esta_vigente})>"
