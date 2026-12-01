"""
src/models/vehiculos.py

WHY: Modelo de vehículos para registro de autos atendidos en el taller.
     Migrado al esquema de Fase 2 (Vehículo) de
     docs/CTI_Implementacion_Escenarios.md: marca/línea/color pasan de
     texto libre a catálogos (Marca/Linea/Color, creación "al vuelo"),
     y vin/motor/combustible pasan a obligatorios.

Responsabilidad única: datos de vehículos de clientes.
NO hace: lógica de servicios, cálculos de mantenimiento.
"""

from __future__ import annotations

import uuid
from datetime import date

from sqlalchemy import Date, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.core.database import Base
from src.models.base import SoftDeleteMixin, TimestampMixin, UUIDMixin

# WHY: slots fijos del registro fotográfico estilo grilla guiada (MercadoLibre)
# — mismo criterio que ZONAS_VEHICULO en src/models/recepcion.py: tupla como
# fuente de verdad, columna String plana (no Enum, ver esa misma nota ahí).
CATEGORIAS_FOTO_VEHICULO = ("frontal", "trasera", "izquierdo", "derecho", "interior", "motor")


class Propietario(Base, UUIDMixin, TimestampMixin):
    """
    WHY (QA Yasmin #38, ago 2026): el propietario de un vehículo NO
    necesariamente es un Cliente registrado — el vehículo puede ingresar a
    nombre de alguien distinto al responsable de pago del presupuesto.
    Entidad independiente con FK opcional a Cliente cuando el propietario sí
    coincide con uno ya registrado; si no, solo se guarda el nombre/razón
    social tomado de la tarjeta de propiedad, sin obligar a crear un Cliente.
    """

    __tablename__ = "propietarios"

    nombre: Mapped[str] = mapped_column(
        String(255), nullable=False,
        comment="Nombre o razón social del propietario (tarjeta de propiedad)"
    )
    cliente_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("clientes.id", ondelete="SET NULL"),
        nullable=True,
        comment="Cliente registrado que coincide con este propietario, si existe"
    )

    cliente: Mapped["Cliente | None"] = relationship("Cliente")

    def __repr__(self) -> str:
        return f"<Propietario(nombre='{self.nombre}')>"


class Vehiculo(Base, UUIDMixin, TimestampMixin, SoftDeleteMixin):
    """
    WHY: Vehículo registrado en el taller con su información técnica.
         Vinculado a un Propietario (QA Yasmin #38 — no necesariamente un
         Cliente registrado) para historial completo.
    """

    __tablename__ = "vehiculos"

    # WHY (QA Yasmin #38): reemplaza al antiguo cliente_id obligatorio — el
    # propietario siempre existe como registro (Propietario), pero solo
    # opcionalmente está vinculado a un Cliente (ver Propietario.cliente_id).
    propietario_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("propietarios.id", ondelete="RESTRICT"),
        nullable=False,
        comment="ID del propietario del vehículo (QA Yasmin #38)"
    )

    # Identificación del vehículo (RN-VEH-001/002/003: tres identificadores únicos independientes)
    patente: Mapped[str] = mapped_column(
        String(20),
        unique=True,
        nullable=False,
        comment="Patente o placa del vehículo (RN-VEH-001, RN-VEH-010)"
    )
    vin: Mapped[str | None] = mapped_column(
        String(17),
        unique=True,
        nullable=True,
        comment="VIN (Vehicle Identification Number) — único (RN-VEH-002). "
                "Nullable: ver datos_completos."
    )
    motor: Mapped[str | None] = mapped_column(
        String(100),
        unique=True,
        nullable=True,
        comment="Número de motor — único (RN-VEH-003). Nullable: ver datos_completos."
    )

    # Catálogos Fase 2 CTI (RN-VEH-005/006/007/008/009: creación al vuelo, línea filtrada por marca)
    marca_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("marcas.id", ondelete="RESTRICT"),
        nullable=True,
        comment="Marca del vehículo. Nullable: ver datos_completos."
    )
    linea_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("lineas.id", ondelete="RESTRICT"),
        nullable=True,
        comment="Línea del vehículo — debe pertenecer a marca_id (RN-VEH-005). "
                "Nullable: ver datos_completos."
    )
    color_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("colores.id", ondelete="RESTRICT"),
        nullable=True,
        comment="Color del vehículo. Nullable: ver datos_completos."
    )

    año: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
        comment="Año modelo (AAAA). Nullable: ver datos_completos."
    )

    # Clasificación — catálogos administrados desde Parametrización
    clase_vehiculo_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("clases_vehiculo.id", ondelete="RESTRICT"),
        nullable=True,
        comment="Clase del vehículo. Nullable: ver datos_completos."
    )
    tipo_carroceria_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("tipos_carroceria.id", ondelete="RESTRICT"),
        nullable=True,
        comment="Tipo de carrocería. Nullable: ver datos_completos."
    )
    combustible_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("combustibles.id", ondelete="RESTRICT"),
        nullable=True,
        comment="Tipo de combustible. Nullable: ver datos_completos."
    )

    # Características técnicas adicionales (fuera de alcance CTI — uso interno del taller)
    # WHY (QA Yasmin #26): se elimina transmision_id — "no es necesario
    # almacenarla" (hallazgo de Yasmin, ago 2026).
    cilindrada: Mapped[str | None] = mapped_column(
        String(20),
        nullable=True,
        comment="Cilindrada del motor"
    )

    # Información de seguimiento (fuera de alcance CTI — mantenimiento del taller)
    kilometraje: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
        comment="Kilometraje actual del vehículo"
    )
    fecha_ultimo_servicio: Mapped[date | None] = mapped_column(
        Date,
        nullable=True,
        comment="Fecha del último servicio realizado"
    )
    proximo_servicio_km: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
        comment="Kilometraje para próximo servicio"
    )

    # Notas y observaciones
    observaciones: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
        comment="Observaciones especiales del vehículo"
    )
    estado: Mapped[str] = mapped_column(
        String(20),
        default="activo",
        nullable=False,
        comment="Estado del vehículo — 'activo' al crear (RN-VEH-004)"
    )

    # WHY (ecosistema CCV): puente de Vehículo — si este auto fue vendido
    # por Ventas (repo hermano gestor_ventasccv) antes de entrar al taller
    # por primera vez, referencia opcional a `ventas.vehiculos.id` (misma
    # base de datos física, schema distinto — ver DEPLOY.md). NO es una
    # fusión de entidades: el Vehiculo de Ventas (auto de inventario, sin
    # dueño ni placa) y este Vehiculo (siempre con dueño y placa) son
    # ciclos de vida incompatibles — ver decisión de arquitectura del
    # ecosistema. Se llena manualmente por ahora; no hay disparador
    # automático todavía (ver TECHNICAL_DEBT.md).
    #
    # WHY sin ForeignKey() de SQLAlchemy: `ventas.vehiculos` no existe en
    # el metadata de ESTE repo (vive en el proceso/repo de
    # gestor_ventasccv) — SQLAlchemy nunca puede resolver ese nombre de
    # tabla (NoReferencedTableError al configurar mappers/create_all,
    # incluso en Postgres real). La restricción de integridad real a nivel
    # de base de datos se crea con DDL crudo en la migración, no aquí.
    origen_venta_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)

    # WHY: Fase 2 (agente WhatsApp) — ver Cliente.datos_completos, mismo
    # patrón: un vehículo creado por registro rápido solo trae la placa.
    datos_completos: Mapped[bool] = mapped_column(
        default=True,
        nullable=False,
        comment="False si el registro se creó vía registro rápido y falta completarlo"
    )

    # Relaciones
    propietario: Mapped["Propietario"] = relationship("Propietario")
    marca: Mapped["Marca | None"] = relationship("Marca")
    linea: Mapped["Linea | None"] = relationship("Linea")
    color: Mapped["Color | None"] = relationship("Color")
    clase_vehiculo: Mapped["ClaseVehiculo | None"] = relationship("ClaseVehiculo")
    tipo_carroceria: Mapped["TipoCarroceria | None"] = relationship("TipoCarroceria")
    combustible: Mapped["Combustible | None"] = relationship("Combustible")
    ordenes_trabajo: Mapped[list["OrdenTrabajo"]] = relationship(
        "OrdenTrabajo",
        back_populates="vehiculo",
        cascade="all, delete-orphan"
    )
    citas: Mapped[list["Cita"]] = relationship(
        "Cita",
        back_populates="vehiculo",
        cascade="all, delete-orphan"
    )
    fotos: Mapped[list["VehiculoFoto"]] = relationship(
        "VehiculoFoto",
        back_populates="vehiculo",
        cascade="all, delete-orphan",
        order_by="VehiculoFoto.categoria",
    )

    @property
    def descripcion_completa(self) -> str:
        """
        WHY: Descripción legible del vehículo para mostrar en UI. Tolerante
        a datos incompletos (registro rápido vía WhatsApp, Fase 2) — sin
        marca/línea/año todavía no revienta, solo muestra lo que hay.
        """
        if not self.marca or not self.linea or not self.año:
            return f"{self.patente} (datos pendientes)"
        return f"{self.marca.nombre} {self.linea.nombre} ({self.año}) - {self.patente}"

    @property
    def necesita_servicio(self) -> bool:
        """WHY: Determinar si necesita servicio basado en kilometraje."""
        if not self.kilometraje or not self.proximo_servicio_km:
            return False
        return self.kilometraje >= self.proximo_servicio_km

    @property
    def esta_completo(self) -> bool:
        """
        WHY: determina si el registro tiene todos los campos que el flujo
        normal de creación exige. Se recalcula en cada actualización (ver
        VehiculoService.update_vehiculo) en vez de dejar datos_completos
        como un flag manual que se puede desincronizar de los datos reales.
        """
        return all([
            self.vin, self.motor, self.marca_id, self.linea_id, self.color_id,
            self.año, self.clase_vehiculo_id, self.tipo_carroceria_id, self.combustible_id,
        ])

    def __repr__(self) -> str:
        return f"<Vehiculo(patente='{self.patente}')>"


class VehiculoFoto(Base, UUIDMixin, TimestampMixin):
    """
    WHY: Registro fotográfico del vehículo al momento de ingreso — grilla de
         slots fijos (CATEGORIAS_FOTO_VEHICULO), estilo MercadoLibre: subir a
         una categoría ya ocupada reemplaza la foto existente (upsert), no la
         acumula. Guarda solo la ruta relativa en disco — el archivo real vive
         en UPLOAD_DIR (dev: local, prod: debería migrar a almacenamiento en
         la nube, ver las notas de desarrollo).
    """

    __tablename__ = "vehiculo_fotos"
    __table_args__ = (
        UniqueConstraint("vehiculo_id", "categoria", name="uq_vehiculo_foto_categoria"),
    )

    vehiculo_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("vehiculos.id", ondelete="CASCADE"),
        nullable=False,
        comment="Vehículo al que pertenece la foto"
    )
    categoria: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        comment="frontal | trasera | izquierdo | derecho | interior | motor"
    )
    ruta_archivo: Mapped[str] = mapped_column(
        String(500),
        nullable=False,
        comment="Ruta relativa dentro de UPLOAD_DIR"
    )

    vehiculo: Mapped["Vehiculo"] = relationship(
        "Vehiculo",
        back_populates="fotos"
    )

    def __repr__(self) -> str:
        return f"<VehiculoFoto(vehiculo_id='{self.vehiculo_id}', categoria='{self.categoria}')>"
