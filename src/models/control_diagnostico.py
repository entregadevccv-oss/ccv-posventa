"""
src/models/control_diagnostico.py

WHY: Control del Diagnóstico — SLA (Fase 5.4 CTI v2, RN-CDG-001 a 016).
     Primer módulo del sistema que controla tiempos: arranca cuando la
     orden pasa a 'en_diagnostico' (ver
     OrdenTrabajoService.cambiar_estado), permite hasta 2 prórrogas de 15
     minutos cada una, y solo el Jefe de Taller puede confirmar que el
     diagnóstico terminó — eso detiene el control y habilita agregar
     conceptos al presupuesto (RN-CDG-016, ver services/diagnostico.py y
     services/ordenes_trabajo.py).

     WHY (alcance incremental, decisión consciente del usuario): "vencido"
     y "prórrogas agotadas" se exponen como campos calculados on-demand
     (ver services/control_diagnostico.py::calcular_estado) — no hay un
     scheduler en este backend que dispare notificaciones proactivas al
     vencer el tiempo (RN-CDG-003/008). El insumo mismo señala que esto
     requiere un job/cola aparte (n8n, Celery, etc.); construirlo sin
     necesidad probada todavía es una dependencia de infraestructura que
     no se justifica hoy.

Responsabilidad única: control de tiempo del diagnóstico y su historial
de prórrogas/reasignaciones. NO hace: digitación de presupuesto (ver
services/diagnostico.py, services/ordenes_trabajo.py), notificaciones
(ver services/notifications.py).
"""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.core.database import Base
from src.models.base import TimestampMixin, UUIDMixin


class ControlDiagnosticoSLA(Base, UUIDMixin, TimestampMixin):
    """WHY: una única fila por orden (1-a-1) — RN-CDG-001, nace al pasar a 'en_diagnostico'."""

    __tablename__ = "control_diagnostico_sla"

    orden_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("ordenes_trabajo.id", ondelete="CASCADE"), nullable=False, unique=True,
    )
    fecha_inicio: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False,
        comment="RN-CDG-002: desde acá se cuenta 1 hora máximo"
    )
    prorrogas_autorizadas: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0,
        comment="RN-CDG-004/005: 0, 1 o 2 — máximo 2 prórrogas de 15 min cada una"
    )
    confirmado: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False,
        comment="RN-CDG-009: True cuando el Jefe de Taller confirma el diagnóstico — detiene el control"
    )
    fecha_confirmacion: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    confirmado_por_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("empleados.id", ondelete="SET NULL"), nullable=True,
    )

    orden: Mapped["OrdenTrabajo"] = relationship("OrdenTrabajo")
    confirmado_por: Mapped["Empleado | None"] = relationship("Empleado", foreign_keys=[confirmado_por_id])
    prorrogas: Mapped[list["ProrrogaDiagnostico"]] = relationship(
        "ProrrogaDiagnostico", back_populates="control",
        cascade="all, delete-orphan", order_by="ProrrogaDiagnostico.created_at",
    )

    def __repr__(self) -> str:
        return f"<ControlDiagnosticoSLA(orden_id='{self.orden_id}', confirmado={self.confirmado})>"


class ProrrogaDiagnostico(Base, UUIDMixin, TimestampMixin):
    """WHY: traza append-only de cada prórroga — RN-CDG-006/011, quién y cuándo la autorizó."""

    __tablename__ = "prorrogas_diagnostico"

    control_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("control_diagnostico_sla.id", ondelete="CASCADE"), nullable=False,
    )
    numero: Mapped[int] = mapped_column(Integer, nullable=False, comment="1 o 2 (RN-CDG-004/005)")
    duracion_minutos: Mapped[int] = mapped_column(Integer, nullable=False, default=15)
    autorizada_por_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("empleados.id", ondelete="RESTRICT"), nullable=False,
    )

    control: Mapped["ControlDiagnosticoSLA"] = relationship("ControlDiagnosticoSLA", back_populates="prorrogas")
    autorizada_por: Mapped["Empleado"] = relationship("Empleado")

    def __repr__(self) -> str:
        return f"<ProrrogaDiagnostico(numero={self.numero})>"


class ReasignacionTecnico(Base, UUIDMixin, TimestampMixin):
    """WHY: traza append-only de cada reasignación de técnico durante el diagnóstico — RN-CDG-014/015."""

    __tablename__ = "reasignaciones_tecnico"

    orden_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("ordenes_trabajo.id", ondelete="CASCADE"), nullable=False,
    )
    tecnico_anterior_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("empleados.id", ondelete="SET NULL"), nullable=True,
    )
    tecnico_nuevo_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("empleados.id", ondelete="RESTRICT"), nullable=False,
    )
    motivo: Mapped[str | None] = mapped_column(Text, nullable=True)

    orden: Mapped["OrdenTrabajo"] = relationship("OrdenTrabajo")
    tecnico_anterior: Mapped["Empleado | None"] = relationship("Empleado", foreign_keys=[tecnico_anterior_id])
    tecnico_nuevo: Mapped["Empleado"] = relationship("Empleado", foreign_keys=[tecnico_nuevo_id])

    def __repr__(self) -> str:
        return f"<ReasignacionTecnico(orden_id='{self.orden_id}')>"
