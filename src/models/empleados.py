"""
src/models/empleados.py

WHY: Modelo de empleados/técnicos del taller separado de usuarios.
     Un empleado puede o no tener usuario en el sistema.

Responsabilidad única: datos de empleados del taller.
NO hace: autenticación, cálculos de nómina.
"""

from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal

from sqlalchemy import Boolean, Date, ForeignKey, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.core.database import Base
from src.models.base import TimestampMixin, UUIDMixin, SoftDeleteMixin


class Seniority(Base, UUIDMixin, TimestampMixin):
    """
    WHY: catálogo parametrizable de niveles de experiencia — reemplaza el
         texto libre `Empleado.nivel_experiencia` (que se conserva sin tocar
         por compatibilidad) permitiendo asociar un % de comisión configurable
         por nivel desde el módulo de Parametrización.
    """

    __tablename__ = "seniority"

    nombre: Mapped[str] = mapped_column(
        String(50),
        unique=True,
        nullable=False,
        comment="Nombre del nivel de seniority (ej. junior, senior, master)"
    )
    porcentaje_comision: Mapped[Decimal] = mapped_column(
        Numeric(5, 2),
        nullable=False,
        default=0,
        comment="% de comisión asociado a este nivel de seniority"
    )
    activo: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False,
        comment="Nivel disponible para asignar a empleados"
    )

    def __repr__(self) -> str:
        return f"<Seniority(nombre='{self.nombre}', comision={self.porcentaje_comision})>"


class Empleado(Base, UUIDMixin, TimestampMixin, SoftDeleteMixin):
    """
    WHY: Empleado o técnico del taller con especialidades y datos laborales.
         Separado de usuario para permitir empleados sin acceso al sistema.
    """

    __tablename__ = "empleados"

    # Relación opcional con usuario
    usuario_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("usuarios.id", ondelete="SET NULL"),
        nullable=True,
        unique=True,
        comment="Usuario del sistema asociado (opcional)"
    )

    # Datos personales
    codigo_empleado: Mapped[str] = mapped_column(
        String(20),
        unique=True,
        nullable=False,
        comment="Código único del empleado"
    )
    cedula: Mapped[str] = mapped_column(
        String(50),
        unique=True,
        nullable=False,
        comment="Documento de identidad"
    )
    nombre_completo: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        comment="Nombre completo del empleado"
    )
    telefono: Mapped[str | None] = mapped_column(
        String(20),
        nullable=True,
        comment="Teléfono del empleado"
    )
    email: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
        comment="Email del empleado"
    )
    direccion: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
        comment="Dirección del empleado"
    )

    # Datos laborales
    cargo: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        comment="Cargo del empleado (técnico, mecánico, jefe taller, etc.)"
    )
    especialidades: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
        comment="Especialidades del empleado (motor, frenos, transmisión, etc.)"
    )
    tipo_tecnico: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        server_default="interno",
        default="interno",
        comment="interno | externo — RN-AST-003/004/005/006 (auditoría CTI v2)"
    )
    nivel_experiencia: Mapped[str | None] = mapped_column(
        String(20),
        nullable=True,
        comment="Nivel de experiencia (junior, senior, master) — legado, ver seniority_id"
    )
    seniority_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("seniority.id", ondelete="SET NULL"),
        nullable=True,
        comment="Nivel de seniority parametrizado (define % de comisión)"
    )
    fecha_ingreso: Mapped[date] = mapped_column(
        Date,
        nullable=False,
        comment="Fecha de ingreso al taller"
    )
    salario_base: Mapped[Decimal | None] = mapped_column(
        Numeric(10, 2),
        nullable=True,
        comment="Salario base mensual"
    )

    # Control de estado
    activo: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False,
        comment="Empleado activo en el taller"
    )
    puede_recibir_ordenes: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False,
        comment="Puede recibir órdenes de trabajo asignadas"
    )

    # Certificaciones y licencias
    certificaciones: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
        comment="Certificaciones técnicas del empleado"
    )
    licencia_conducir: Mapped[str | None] = mapped_column(
        String(50),
        nullable=True,
        comment="Número de licencia de conducir"
    )

    # Relaciones
    usuario: Mapped["Usuario | None"] = relationship(
        "Usuario",
        backref="empleado"
    )
    # WHY: lazy="joined" — se necesita el nombre/comisión de seniority en cada
    # respuesta de empleado; con JOIN automático se evita tocar cada query del
    # servicio para agregar selectinload (ver feedback_selectinload_refresh_staleness).
    seniority: Mapped["Seniority | None"] = relationship("Seniority", lazy="joined")
    ordenes_asignadas: Mapped[list["OrdenTrabajo"]] = relationship(
        "OrdenTrabajo",
        back_populates="tecnico_asignado",
        foreign_keys="OrdenTrabajo.tecnico_id"
    )

    @property
    def años_experiencia(self) -> int:
        """WHY: Calcular años de experiencia desde fecha de ingreso."""
        from datetime import date
        return (date.today() - self.fecha_ingreso).days // 365

    def __repr__(self) -> str:
        return f"<Empleado(codigo='{self.codigo_empleado}', nombre='{self.nombre_completo}')>"