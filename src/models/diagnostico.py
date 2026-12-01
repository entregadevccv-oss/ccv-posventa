"""
src/models/diagnostico.py

WHY: Modelos del Módulo 2 — Diagnóstico Físico y Costeo de Taller.
     CatalogoTempario es el catálogo maestro de operaciones de mano de obra
     (tiempos y valores estándar). ManoObraCotizada es la mano de obra que
     el jefe de taller costea para una Llave ID concreta, opcionalmente
     basada en una operación del tempario pero siempre editable.

Responsabilidad única: catálogo de tempario y mano de obra costeada por orden.
NO hace: presupuesto consolidado (repuestos), aprobación del cliente.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.core.database import Base
from src.models.base import SoftDeleteMixin, TimestampMixin, UUIDMixin


class CatalogoTempario(Base, UUIDMixin, TimestampMixin, SoftDeleteMixin):
    """
    WHY: Catálogo maestro de operaciones de mano de obra ("Tempario") que el
         jefe de taller consulta para sugerir valor y tiempo de una operación,
         en vez de digitarlos a mano cada vez.
    """

    __tablename__ = "catalogo_tempario"

    codigo_operacion: Mapped[str] = mapped_column(
        String(20),
        unique=True,
        nullable=False,
        comment="Código único de la operación en el tempario"
    )
    nombre_operacion: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        comment="Nombre de la operación de mano de obra"
    )
    categoria: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True,
        comment="Categoría de la operación (mecanica, electrica, latoneria, etc.)"
    )
    valor_estandar: Mapped[Decimal] = mapped_column(
        Numeric(10, 2),
        nullable=False,
        comment="Valor estándar sugerido de la operación"
    )
    tiempo_estandar_horas: Mapped[Decimal | None] = mapped_column(
        Numeric(4, 2),
        nullable=True,
        comment="Tiempo estándar sugerido en horas"
    )
    activo: Mapped[bool] = mapped_column(
        default=True,
        nullable=False,
        comment="Operación activa y disponible para cotizar"
    )

    def __repr__(self) -> str:
        return f"<CatalogoTempario(codigo='{self.codigo_operacion}', nombre='{self.nombre_operacion}')>"


class ManoObraCotizada(Base, UUIDMixin, TimestampMixin):
    """
    WHY: Mano de obra costeada por el jefe de taller para una Llave ID.
         Puede originarse de una operación del tempario (valor_sugerido) o ser
         una operación libre; en ambos casos valor_final_aplicado es el que
         el jefe de taller decide aplicar y puede sobrescribir el sugerido.
    """

    __tablename__ = "mano_obra_cotizada"

    orden_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("ordenes_trabajo.id", ondelete="CASCADE"),
        nullable=False,
        comment="Orden de trabajo (Llave ID) a la que pertenece esta mano de obra"
    )
    operacion_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("catalogo_tempario.id", ondelete="SET NULL"),
        nullable=True,
        comment="Operación del tempario usada como referencia (opcional)"
    )

    descripcion: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
        comment="Descripción libre de la operación cuando no viene del tempario"
    )
    valor_sugerido: Mapped[Decimal | None] = mapped_column(
        Numeric(10, 2),
        nullable=True,
        comment="Valor sugerido por el tempario al momento de cotizar"
    )
    valor_final_aplicado: Mapped[Decimal] = mapped_column(
        Numeric(10, 2),
        nullable=False,
        comment="Valor final que el jefe de taller decide aplicar (editable)"
    )
    tiempo_horas: Mapped[Decimal | None] = mapped_column(
        Numeric(4, 2),
        nullable=True,
        comment="Tiempo en horas asociado a esta mano de obra"
    )
    cotizado_por: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True,
        comment="Nombre del jefe de taller que realizó el costeo"
    )
    # WHY: aprobación por línea individual (módulo de cotización) — None
    # significa "el cliente todavía no respondió esta línea", no lo mismo
    # que False (rechazada explícitamente). Ver src/services/cotizacion.py.
    aprobado_cliente: Mapped[bool | None] = mapped_column(
        nullable=True,
        default=None,
        comment="None=pendiente, True=aprobado, False=rechazado por el cliente"
    )
    # WHY (auditoría CTI v2, RN-PREV): ronda de cotización en la que se creó
    # o reincorporó esta línea — ver OrdenTrabajo.version_cotizacion.
    version: Mapped[int] = mapped_column(
        Integer, default=1, nullable=False,
        comment="Ronda de cotización (OrdenTrabajo.version_cotizacion) de esta línea"
    )
    # WHY (auditoría CTI v2, RN-PLA-009 — Fase 9, alcance incremental):
    # técnico (interno o externo, ver Empleado.tipo_tecnico/especialidades)
    # que ejecutará esta línea. Solo se asigna sobre líneas ya aprobadas por
    # el cliente — ver PlanificacionService.asignar_ejecutor_mano_obra.
    ejecutor_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("empleados.id", ondelete="SET NULL"),
        nullable=True,
        comment="RN-PLA-009: técnico responsable de ejecutar esta línea aprobada"
    )

    orden: Mapped["OrdenTrabajo"] = relationship(
        "OrdenTrabajo",
        back_populates="mano_obra_cotizada"
    )
    operacion: Mapped["CatalogoTempario | None"] = relationship("CatalogoTempario")
    ejecutor: Mapped["Empleado | None"] = relationship("Empleado", foreign_keys=[ejecutor_id])

    def __repr__(self) -> str:
        return f"<ManoObraCotizada(orden_id='{self.orden_id}', valor_final_aplicado={self.valor_final_aplicado})>"


class PruebaRuta(Base, UUIDMixin, TimestampMixin):
    """
    WHY: Documento 5 (Prueba de Ruta) — control de ingreso/salida del
    vehículo para la prueba de ruta de diagnóstico. Distinto del checklist
    "prueba de ruta" que aparece DENTRO de Control de Calidad (Documento 6,
    otro formato) — este es el control de la prueba inicial en sí.
    Una orden puede tener varias (ej. si hay que repetirla), no es 1-a-1.
    """

    __tablename__ = "pruebas_ruta"

    orden_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("ordenes_trabajo.id", ondelete="CASCADE"),
        nullable=False,
        comment="Orden de trabajo (Llave ID) a la que pertenece esta prueba"
    )
    # WHY (auditoría CTI v2): distingue esta prueba (Fase 5 — diagnóstico) de
    # la Prueba de Ruta Final (Fase 11 — post-reparación, RN-PRF, aún no
    # implementada) que reutilizará este mismo modelo — sin esto ambas
    # quedarían mezcladas sin forma de diferenciarlas en reportes/PDFs.
    tipo: Mapped[str] = mapped_column(
        String(10), nullable=False, server_default="inicial",
        comment="inicial (Fase 5, diagnóstico) | final (Fase 11, post-reparación)"
    )
    # WHY: RN-PRI-009 — una vez finalizada es un documento legal, inmutable
    # (mismo criterio que InventarioRecepcion.finalizado).
    finalizada: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False,
        comment="RN-PRI-009: True tras finalizar_prueba_ruta() — inmutable desde entonces"
    )
    fecha_hora_inicial: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True, comment="Inicio de la prueba de ruta"
    )
    fecha_hora_final: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True, comment="Fin de la prueba de ruta"
    )
    km_inicial: Mapped[int | None] = mapped_column(Integer, nullable=True)
    km_final: Mapped[int | None] = mapped_column(Integer, nullable=True)
    combustible_inicial: Mapped[int | None] = mapped_column(
        Integer, nullable=True, comment="% de combustible al iniciar (0-100)"
    )
    combustible_final: Mapped[int | None] = mapped_column(
        Integer, nullable=True, comment="% de combustible al finalizar (0-100)"
    )
    realizado_por: Mapped[str | None] = mapped_column(
        String(100), nullable=True, comment="Nombre de quien realizó la prueba"
    )
    terreno: Mapped[str | None] = mapped_column(
        String(100), nullable=True, comment="Tipo de terreno recorrido (urbano, carretera, etc.)"
    )
    en_presencia_cliente: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    nombre_acompanante: Mapped[str | None] = mapped_column(String(150), nullable=True)
    observaciones: Mapped[str | None] = mapped_column(
        Text, nullable=True, comment="Observaciones técnicas de la prueba (texto libre, varias líneas)"
    )
    # WHY (Fase 11 CTI v2, RN-PRF): solo aplica a tipo='final' — resultado
    # binario que decide si la orden pasa a 'control_calidad' (aprobada) o
    # permanece 'en_reparacion' (no_aprobada). None en tipo='inicial', que
    # no tiene resultado (solo diagnóstico).
    resultado: Mapped[str | None] = mapped_column(
        String(15), nullable=True,
        comment="aprobada | no_aprobada — RN-PRF, solo tipo='final'"
    )

    orden: Mapped["OrdenTrabajo"] = relationship(
        "OrdenTrabajo",
        back_populates="pruebas_ruta"
    )

    def __repr__(self) -> str:
        return f"<PruebaRuta(orden_id='{self.orden_id}')>"
