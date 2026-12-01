"""
src/models/catalogos.py

WHY: Catálogos transversales requeridos por Fase 1 (Cliente) y Fase 2
     (Vehículo) de docs/CTI_Implementacion_Escenarios.md — TipoPersona,
     TipoIdentificacion (N:M con TipoPersona, RN-CLI-001), Departamento,
     Ciudad, y Marca/Linea/Color (creación "al vuelo", RN-VEH-006 a 009).

Responsabilidad única: catálogos de referencia reutilizables por Cliente y Vehículo.
NO hace: lógica de negocio, validaciones de formularios.
"""

from __future__ import annotations

import uuid

from sqlalchemy import Column, ForeignKey, String, Table, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.core.database import Base
from src.models.base import TimestampMixin, UUIDMixin

# WHY: Códigos estables usados por la lógica de negocio (RN-CLI-001, CL009/CL010),
#      para no depender de comparar nombres en español con mayúsculas/tildes.
TIPO_PERSONA_NATURAL = "natural"
TIPO_PERSONA_JURIDICA = "juridica"

TIPO_IDENTIFICACION_NIT = "NIT"


# WHY: Tabla de asociación N:M — qué tipos de identificación aplican a qué
#      tipo de persona (RN-CLI-001: Jurídica -> solo NIT).
tipo_identificacion_tipo_persona = Table(
    "tipo_identificacion_tipo_persona",
    Base.metadata,
    Column(
        "tipo_identificacion_id",
        UUID(as_uuid=True),
        ForeignKey("tipos_identificacion.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    Column(
        "tipo_persona_id",
        UUID(as_uuid=True),
        ForeignKey("tipos_persona.id", ondelete="CASCADE"),
        primary_key=True,
    ),
)


class TipoPersona(Base, UUIDMixin, TimestampMixin):
    """WHY: Catálogo Natural / Jurídica — determina qué identificaciones aplican."""

    __tablename__ = "tipos_persona"

    codigo: Mapped[str] = mapped_column(
        String(20), unique=True, nullable=False,
        comment="Código estable: natural | juridica"
    )
    nombre: Mapped[str] = mapped_column(
        String(50), nullable=False,
        comment="Nombre visible: Persona Natural | Persona Jurídica"
    )

    tipos_identificacion: Mapped[list["TipoIdentificacion"]] = relationship(
        "TipoIdentificacion",
        secondary=tipo_identificacion_tipo_persona,
        back_populates="tipos_persona",
    )

    def __repr__(self) -> str:
        return f"<TipoPersona(codigo='{self.codigo}')>"


class TipoIdentificacion(Base, UUIDMixin, TimestampMixin):
    """WHY: Catálogo CC/CE/NIT — vinculado a TipoPersona vía tabla N:M (RN-CLI-001)."""

    __tablename__ = "tipos_identificacion"

    codigo: Mapped[str] = mapped_column(
        String(10), unique=True, nullable=False,
        comment="Código estable: CC | CE | NIT"
    )
    nombre: Mapped[str] = mapped_column(
        String(100), nullable=False,
        comment="Nombre visible: Cédula de Ciudadanía | Cédula de Extranjería | NIT"
    )

    tipos_persona: Mapped[list["TipoPersona"]] = relationship(
        "TipoPersona",
        secondary=tipo_identificacion_tipo_persona,
        back_populates="tipos_identificacion",
    )

    def __repr__(self) -> str:
        return f"<TipoIdentificacion(codigo='{self.codigo}')>"


class Pais(Base, UUIDMixin, TimestampMixin):
    """
    WHY (QA Yasmin #3, ago 2026): catálogo de países — obligatorio en
    Cliente para Facturación Electrónica (FE). Administrado desde
    Parametrización, mismo patrón que Departamento/Ciudad.
    """

    __tablename__ = "paises"

    nombre: Mapped[str] = mapped_column(
        String(100), unique=True, nullable=False,
        comment="Nombre del país"
    )
    codigo_iso: Mapped[str | None] = mapped_column(
        String(3), nullable=True,
        comment="Código ISO 3166-1 alpha-2/alpha-3 (opcional, para integraciones FE)"
    )
    activo: Mapped[bool] = mapped_column(
        default=True, nullable=False,
        comment="Soft-delete — administrado desde Parametrización"
    )

    def __repr__(self) -> str:
        return f"<Pais(nombre='{self.nombre}')>"


class Departamento(Base, UUIDMixin, TimestampMixin):
    """
    WHY: Catálogo de departamentos — filtra ciudades disponibles (RN-CLI-005).
         Administrado desde Parametrización (pedido explícito, ago 2026),
         igual que Aseguradora/Perito — no se crea "al vuelo" como Marca/Línea.
    """

    __tablename__ = "departamentos"

    nombre: Mapped[str] = mapped_column(
        String(100), unique=True, nullable=False,
        comment="Nombre del departamento"
    )
    # WHY: código DANE del departamento — nullable y sin unique todavía
    # porque el catálogo no tiene datos precargados (pendiente el import
    # masivo desde DAVIPOLA_municipios.xlsx, fase separada). Se agrega
    # unique cuando lleguen los datos reales y se confirme que no hay
    # colisiones en lo ya cargado manualmente.
    codigo_dane: Mapped[str | None] = mapped_column(
        String(2), nullable=True,
        comment="Código DANE del departamento (2 dígitos)"
    )
    activo: Mapped[bool] = mapped_column(
        default=True, nullable=False,
        comment="Soft-delete — administrado desde Parametrización"
    )

    ciudades: Mapped[list["Ciudad"]] = relationship(
        "Ciudad",
        back_populates="departamento",
    )

    def __repr__(self) -> str:
        return f"<Departamento(nombre='{self.nombre}')>"


class Ciudad(Base, UUIDMixin, TimestampMixin):
    """
    WHY: Catálogo de ciudades, filtrado dinámicamente por departamento
         seleccionado (RN-CLI-005 / CL019). Administrado desde
         Parametrización (pedido explícito, ago 2026).
    """

    __tablename__ = "ciudades"

    nombre: Mapped[str] = mapped_column(
        String(100), nullable=False,
        comment="Nombre de la ciudad"
    )
    # WHY: mismo criterio que Departamento.codigo_dane — nullable/sin
    # unique hasta el import masivo desde DAVIPOLA_municipios.xlsx.
    codigo_dane: Mapped[str | None] = mapped_column(
        String(5), nullable=True,
        comment="Código DANE del municipio (5 dígitos: 2 de depto + 3 propios)"
    )
    departamento_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("departamentos.id", ondelete="CASCADE"),
        nullable=False,
        comment="Departamento al que pertenece la ciudad"
    )
    activo: Mapped[bool] = mapped_column(
        default=True, nullable=False,
        comment="Soft-delete — administrado desde Parametrización"
    )

    departamento: Mapped["Departamento"] = relationship(
        "Departamento",
        back_populates="ciudades",
    )

    __table_args__ = (
        UniqueConstraint("departamento_id", "nombre", name="uq_ciudades_departamento_nombre"),
    )

    def __repr__(self) -> str:
        return f"<Ciudad(nombre='{self.nombre}', departamento_id='{self.departamento_id}')>"


class Importador(Base, UUIDMixin, TimestampMixin):
    """
    WHY (QA Yasmin #20, ago 2026): catálogo nuevo — una Marca de vehículo
    debe poder asociarse a un Importador. Administrado desde Parametrización,
    igual que Departamento/Aseguradora — no se crea "al vuelo" como Marca.
    """

    __tablename__ = "importadores"

    nombre: Mapped[str] = mapped_column(
        String(150), unique=True, nullable=False,
        comment="Nombre del importador"
    )
    activo: Mapped[bool] = mapped_column(
        default=True, nullable=False,
        comment="Soft-delete — administrado desde Parametrización"
    )

    def __repr__(self) -> str:
        return f"<Importador(nombre='{self.nombre}')>"


class Marca(Base, UUIDMixin, TimestampMixin):
    """
    WHY: Catálogo de marcas de vehículos — creado "al vuelo" durante el
         registro (RN-VEH-006/007), con deduplicación case-insensitive.
    """

    __tablename__ = "marcas"

    nombre: Mapped[str] = mapped_column(
        String(100), unique=True, nullable=False,
        comment="Nombre de la marca (ej. Toyota, Mazda)"
    )
    es_propia: Mapped[bool] = mapped_column(
        default=False, nullable=False,
        comment="Marca oficial que la empresa representa — habilita logo propio en los 7 formatos PDF (multimarcas)"
    )
    logo_ruta: Mapped[str | None] = mapped_column(
        String(500), nullable=True,
        comment="Ruta relativa dentro de UPLOAD_DIR al logo de la marca (mismo patrón que ConfiguracionDocumentos.logo_ruta); solo tiene efecto si es_propia=True"
    )
    # WHY (QA Yasmin #20): nullable — la marca sigue creándose "al vuelo"
    # desde el formulario de Vehículo (RN-VEH-006/007) sin exigir elegir un
    # importador en ese momento; el importador se asocia después desde
    # Parametrización, igual que "es_propia"/logo.
    importador_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("importadores.id", ondelete="SET NULL"),
        nullable=True,
        comment="Importador asociado a la marca (QA Yasmin #20)"
    )

    lineas: Mapped[list["Linea"]] = relationship(
        "Linea",
        back_populates="marca",
    )
    importador: Mapped["Importador | None"] = relationship("Importador")

    def __repr__(self) -> str:
        return f"<Marca(nombre='{self.nombre}')>"


class Linea(Base, UUIDMixin, TimestampMixin):
    """
    WHY: Catálogo de líneas/modelos, filtrado dinámicamente por marca
         (RN-VEH-005 / VEH009) y creado "al vuelo" (RN-VEH-006/007).
    """

    __tablename__ = "lineas"

    nombre: Mapped[str] = mapped_column(
        String(100), nullable=False,
        comment="Nombre de la línea (ej. Corolla, 3, Tracker)"
    )
    marca_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("marcas.id", ondelete="CASCADE"),
        nullable=False,
        comment="Marca a la que pertenece la línea"
    )

    marca: Mapped["Marca"] = relationship(
        "Marca",
        back_populates="lineas",
    )

    __table_args__ = (
        UniqueConstraint("marca_id", "nombre", name="uq_lineas_marca_nombre"),
    )

    def __repr__(self) -> str:
        return f"<Linea(nombre='{self.nombre}', marca_id='{self.marca_id}')>"


class Color(Base, UUIDMixin, TimestampMixin):
    """
    WHY: Catálogo de colores de vehículos — creado "al vuelo" durante el
         registro (RN-VEH-008/009), con deduplicación case-insensitive.
    """

    __tablename__ = "colores"

    nombre: Mapped[str] = mapped_column(
        String(50), unique=True, nullable=False,
        comment="Nombre del color (ej. Blanco, Gris)"
    )

    def __repr__(self) -> str:
        return f"<Color(nombre='{self.nombre}')>"


class ClaseVehiculo(Base, UUIDMixin, TimestampMixin):
    """
    WHY: Catálogo administrado desde Parametrización — antes era una lista
         fija validada en schemas/vehiculos.py (automovil, camioneta, ...).
    """

    __tablename__ = "clases_vehiculo"

    nombre: Mapped[str] = mapped_column(
        String(50), unique=True, nullable=False,
        comment="Clase de vehículo (ej. Automóvil, Camioneta)"
    )
    activo: Mapped[bool] = mapped_column(
        default=True, nullable=False,
        comment="Soft-delete — administrado desde Parametrización"
    )

    def __repr__(self) -> str:
        return f"<ClaseVehiculo(nombre='{self.nombre}')>"


class TipoCarroceria(Base, UUIDMixin, TimestampMixin):
    """WHY: Catálogo administrado desde Parametrización — antes lista fija (sedan, suv, ...)."""

    __tablename__ = "tipos_carroceria"

    nombre: Mapped[str] = mapped_column(
        String(50), unique=True, nullable=False,
        comment="Tipo de carrocería (ej. Sedán, SUV)"
    )
    activo: Mapped[bool] = mapped_column(
        default=True, nullable=False,
        comment="Soft-delete — administrado desde Parametrización"
    )

    def __repr__(self) -> str:
        return f"<TipoCarroceria(nombre='{self.nombre}')>"


class Combustible(Base, UUIDMixin, TimestampMixin):
    """WHY: Catálogo administrado desde Parametrización — antes lista fija (gasolina, diesel, ...)."""

    __tablename__ = "combustibles"

    nombre: Mapped[str] = mapped_column(
        String(50), unique=True, nullable=False,
        comment="Tipo de combustible (ej. Gasolina, Diésel)"
    )
    activo: Mapped[bool] = mapped_column(
        default=True, nullable=False,
        comment="Soft-delete — administrado desde Parametrización"
    )

    def __repr__(self) -> str:
        return f"<Combustible(nombre='{self.nombre}')>"


class Aseguradora(Base, UUIDMixin, TimestampMixin):
    """
    WHY: Catálogo de aseguradoras — Fase 3 (Recepción). Se asocia a una orden
         cuando el ingreso es por aseguradora (tipo_ingreso='aseguradora').
         NO se crea "al vuelo" como Marca/Linea/Color — es catálogo de
         referencia administrado desde Parametrización (convenio con el taller).
    """

    __tablename__ = "aseguradoras"

    nombre: Mapped[str] = mapped_column(
        String(150), unique=True, nullable=False,
        comment="Nombre de la aseguradora"
    )
    nit: Mapped[str | None] = mapped_column(
        String(50), nullable=True,
        comment="NIT de la aseguradora (opcional)"
    )
    tiene_convenio: Mapped[bool] = mapped_column(
        default=False, nullable=False,
        comment="Si el taller tiene convenio vigente con esta aseguradora"
    )
    activo: Mapped[bool] = mapped_column(
        default=True, nullable=False,
        comment="Soft-delete — administrado desde Parametrización"
    )

    peritos: Mapped[list["Perito"]] = relationship(
        "Perito",
        back_populates="aseguradora",
    )

    def __repr__(self) -> str:
        return f"<Aseguradora(nombre='{self.nombre}')>"


class Perito(Base, UUIDMixin, TimestampMixin):
    """
    WHY: Cada aseguradora puede tener uno o varios peritos que gestionan los
         siniestros — catálogo administrado desde Parametrización, anidado
         bajo su aseguradora (no se crea "al vuelo").
    """

    __tablename__ = "peritos"

    nombre: Mapped[str] = mapped_column(
        String(150), nullable=False,
        comment="Nombre completo del perito"
    )
    email: Mapped[str] = mapped_column(
        String(150), nullable=False,
        comment="Correo de contacto del perito"
    )
    telefono: Mapped[str] = mapped_column(
        String(30), nullable=False,
        comment="Número de contacto del perito"
    )
    aseguradora_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("aseguradoras.id", ondelete="CASCADE"),
        nullable=False,
        comment="Aseguradora a la que pertenece este perito"
    )
    activo: Mapped[bool] = mapped_column(
        default=True, nullable=False,
        comment="Soft-delete — administrado desde Parametrización"
    )

    aseguradora: Mapped["Aseguradora"] = relationship(
        "Aseguradora",
        back_populates="peritos",
    )

    def __repr__(self) -> str:
        return f"<Perito(nombre='{self.nombre}', aseguradora_id='{self.aseguradora_id}')>"
