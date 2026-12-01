"""
src/models/citas.py

WHY: Modelo de citas para programar servicios en el taller.
     Gestiona la agenda y disponibilidad de técnicos.

Responsabilidad única: programación de citas del taller.
NO hace: lógica de facturación, ejecución de servicios.
"""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.core.database import Base
from src.models.base import TimestampMixin, UUIDMixin, SoftDeleteMixin


class Cita(Base, UUIDMixin, TimestampMixin, SoftDeleteMixin):
    """
    WHY: Cita programada para servicio de vehículo.
         Vincula cliente, vehículo, servicio y técnico en fecha específica.
    """

    __tablename__ = "citas"

    # Relaciones principales
    cliente_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("clientes.id", ondelete="CASCADE"),
        nullable=False,
        comment="Cliente que solicita la cita"
    )
    vehiculo_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("vehiculos.id", ondelete="CASCADE"),
        nullable=False,
        comment="Vehículo para el servicio"
    )
    servicio_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("servicios.id", ondelete="CASCADE"),
        nullable=False,
        comment="Servicio solicitado"
    )
    tecnico_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("empleados.id", ondelete="SET NULL"),
        nullable=True,
        comment="Técnico asignado (opcional hasta confirmar)"
    )

    # Programación
    fecha_hora: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        comment="Fecha y hora programada de la cita"
    )
    duracion_estimada_horas: Mapped[float] = mapped_column(
        nullable=False,
        comment="Duración estimada en horas"
    )

    # Estado de la cita
    estado: Mapped[str] = mapped_column(
        String(20),
        default="agendada",
        nullable=False,
        comment="Estado: agendada, confirmada, en_proceso, completada, cancelada, no_show, reprogramada"
    )

    # Información adicional
    motivo_consulta: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
        comment="Motivo o síntomas reportados por el cliente"
    )
    notas_especiales: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
        comment="Notas especiales para la cita"
    )

    # Confirmación
    confirmada_cliente: Mapped[bool] = mapped_column(
        default=False,
        nullable=False,
        comment="Cliente confirmó asistencia"
    )
    fecha_confirmacion: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="Cuándo se confirmó la cita"
    )

    # Recordatorios
    recordatorio_enviado: Mapped[bool] = mapped_column(
        default=False,
        nullable=False,
        comment="Se envió recordatorio al cliente"
    )
    fecha_recordatorio: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="Cuándo se envió el recordatorio"
    )

    # Cancelación
    motivo_cancelacion: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
        comment="Motivo de cancelación si aplica"
    )
    cancelada_por: Mapped[str | None] = mapped_column(
        String(20),
        nullable=True,
        comment="Quién canceló: cliente, taller, sistema"
    )

    # Relaciones
    cliente: Mapped["Cliente"] = relationship("Cliente")
    vehiculo: Mapped["Vehiculo"] = relationship(
        "Vehiculo",
        back_populates="citas"
    )
    servicio: Mapped["Servicio"] = relationship("Servicio")
    tecnico: Mapped["Empleado | None"] = relationship(
        "Empleado",
        foreign_keys=[tecnico_id]
    )

    @property
    def fecha_fin_estimada(self) -> datetime:
        """WHY: Calcular cuándo terminaría la cita."""
        from datetime import timedelta
        return self.fecha_hora + timedelta(hours=self.duracion_estimada_horas)

    # WHY: estados "activos" — ocupan un slot en el calendario y admiten
    # cancelar/reprogramar. 'reprogramada' se incluye porque el mismo
    # registro sigue vigente, solo con fecha_hora actualizada (decisión
    # confirmada: reprogramar muta el mismo registro, no crea uno nuevo).
    ESTADOS_ACTIVOS = ("agendada", "confirmada", "reprogramada")

    @property
    def puede_cancelar(self) -> bool:
        """WHY: Determinar si la cita puede cancelarse."""
        return self.estado in self.ESTADOS_ACTIVOS

    @property
    def esta_vencida(self) -> bool:
        """WHY: Determinar si la cita ya pasó."""
        from datetime import datetime, timezone
        # NOTE: SQLite no almacena timezone, comparar como naive
        ahora = datetime.now(timezone.utc).replace(tzinfo=None)
        fecha = self.fecha_hora.replace(tzinfo=None) if self.fecha_hora.tzinfo else self.fecha_hora
        return fecha < ahora and self.estado in self.ESTADOS_ACTIVOS

    def __repr__(self) -> str:
        return f"<Cita(fecha='{self.fecha_hora}', estado='{self.estado}')>"