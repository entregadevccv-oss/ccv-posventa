"""
src/models/base.py

WHY: Mixins reutilizables para todos los modelos del proyecto.
      Evita duplicar columnas de timestamp, UUID, y soft-delete en cada modelo.
      Si un modelo no necesita estos campos, simplemente no hereda el mixin.

Responsabilidad única: proveer columnas y métodos comunes a modelos.
NO hace: definir modelos de dominio, lógica de negocio.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import Boolean, DateTime, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column


class TimestampMixin:
    """
    WHY: created_at y updated_at en todo modelo facilitan auditoría y debugging.
         updated_at se actualiza automáticamente con server_default + onupdate.
    """

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )


class UUIDMixin:
    """
    WHY: UUID como PK evita enumeración de recursos y es portable entre entornos.
         server_default genera el UUID en la BD para consistencia.
    """

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=func.gen_random_uuid(),
        default=uuid.uuid4,
    )


class SoftDeleteMixin:
    """
    WHY: Soft delete permite recuperar datos eliminados por error.
         En queries normales filtrar `deleted_at IS NULL`.
    """

    deleted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        default=None,
    )

    @property
    def is_deleted(self) -> bool:
        return self.deleted_at is not None
