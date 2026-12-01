"""
src/models/servicios.py

WHY: Modelo de servicios que ofrece el taller (cambio aceite, alineación, etc.).
     Diferente de productos - estos son servicios de mano de obra.

Responsabilidad única: catálogo de servicios del taller.
NO hace: programación de servicios, cálculos de tiempo.
"""

from __future__ import annotations

from decimal import Decimal

from sqlalchemy import Boolean, Integer, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from src.core.database import Base
from src.models.base import TimestampMixin, UUIDMixin, SoftDeleteMixin


class Servicio(Base, UUIDMixin, TimestampMixin, SoftDeleteMixin):
    """
    WHY: Servicio de mano de obra que ofrece el taller.
         Separado de productos para manejar pricing y tiempo por separado.
    """

    __tablename__ = "servicios"

    # Información básica
    codigo_servicio: Mapped[str] = mapped_column(
        String(20),
        unique=True,
        nullable=False,
        comment="Código único del servicio"
    )
    nombre: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        comment="Nombre del servicio"
    )
    descripcion: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        comment="Descripción detallada del servicio"
    )

    # Categorización
    categoria: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        comment="Categoría del servicio (mantenimiento, reparación, diagnóstico, etc.)"
    )
    subcategoria: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True,
        comment="Subcategoría específica del servicio"
    )

    # Pricing
    precio_mano_obra: Mapped[Decimal] = mapped_column(
        Numeric(10, 2),
        nullable=False,
        comment="Precio de mano de obra del servicio"
    )
    precio_por_hora: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False,
        comment="Si se cobra por hora o precio fijo"
    )

    # Tiempo y capacidad
    tiempo_estimado_horas: Mapped[Decimal] = mapped_column(
        Numeric(4, 2),
        nullable=False,
        comment="Tiempo estimado del servicio en horas"
    )
    tiempo_minimo_horas: Mapped[Decimal | None] = mapped_column(
        Numeric(4, 2),
        nullable=True,
        comment="Tiempo mínimo a cobrar"
    )

    # Requerimientos técnicos
    nivel_complejidad: Mapped[str] = mapped_column(
        String(20),
        default="medio",
        nullable=False,
        comment="Nivel de complejidad (bajo, medio, alto, especializado)"
    )
    especialidad_requerida: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True,
        comment="Especialidad técnica requerida"
    )
    herramientas_especiales: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
        comment="Herramientas especiales requeridas"
    )

    # Control de disponibilidad
    activo: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False,
        comment="Servicio activo y disponible"
    )
    requiere_cita: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False,
        comment="Si requiere programar cita previa"
    )
    disponible_walk_in: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False,
        comment="Disponible para clientes sin cita"
    )

    # Intervalos de mantenimiento
    es_mantenimiento_preventivo: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False,
        comment="Es parte del mantenimiento preventivo"
    )
    intervalo_km: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
        comment="Intervalo en kilómetros para mantenimiento"
    )
    intervalo_meses: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
        comment="Intervalo en meses para mantenimiento"
    )

    # Garantía
    garantia_dias: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
        comment="Días de garantía del servicio"
    )
    garantia_km: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
        comment="Kilómetros de garantía del servicio"
    )

    @property
    def precio_total_estimado(self) -> Decimal:
        """WHY: Calcular precio estimado considerando si es por hora."""
        if self.precio_por_hora:
            return self.precio_mano_obra * self.tiempo_estimado_horas
        return self.precio_mano_obra

    def __repr__(self) -> str:
        return f"<Servicio(codigo='{self.codigo_servicio}', nombre='{self.nombre}')>"