"""
src/models/recepcion.py

WHY: Modelos del Módulo 1 — Recepción y Registro.
     SintomaSolicitud e InventarioRecepcion son entidades independientes
     vinculadas a la Llave ID (OrdenTrabajo) para mantener el historial
     transaccional separado del encabezado de la orden.

Responsabilidad única: datos de recepción física del vehículo.
NO hace: diagnóstico, presupuesto, lógica de flujo de estados.
"""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.core.database import Base
from src.models.base import TimestampMixin, UUIDMixin

# WHY: las 5 vistas del diagrama de daños del formato físico (Documento
# 1.4 — Inventario). No hay diagrama visual (silueta del vehículo) — se
# captura la misma información como lista por zona (ver InventarioDano).
ZONAS_VEHICULO = ("izquierda", "superior", "derecha", "trasera", "frontal")

# WHY: códigos de daño tal como aparecen en el formato físico real.
CODIGOS_DANO = ("R", "S", "C", "M", "D", "P")  # Rayado/Sumido/Corroído/Manchado/Descolorido/Partido

# WHY: slots fijos de fotos de contexto general — no se reusan los ángulos de
# ZONAS_VEHICULO porque esas 5 zonas ya cubren frontal/trasera/izq/der/superior
# vía InventarioZona (diagrama de daños), a solo 2 secciones de distancia en
# el mismo formulario.
CATEGORIAS_FOTO_GENERAL = ("interior", "asientos", "motor", "detalles", "kilometraje")


class SintomaSolicitud(Base, UUIDMixin, TimestampMixin):
    """
    WHY: Registro estructurado de síntomas y solicitudes reportados por el cliente
         al momento del ingreso (Documento 1.3 — Llave ID).
         Separado del motivo_ingreso (string libre) para permitir múltiples
         síntomas con seguimiento individual por estado.
    """

    __tablename__ = "sintomas_solicitudes"

    # Llave ID a la que pertenece
    orden_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("ordenes_trabajo.id", ondelete="CASCADE"),
        nullable=False,
        comment="Orden de trabajo (Llave ID) a la que pertenece este síntoma"
    )

    # Descripción del síntoma o solicitud
    descripcion_problema: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        comment="Síntoma o solicitud tal como lo reporta el cliente"
    )

    # WHY: Fase 3 (Recepción) CTI distingue "síntomas" reportados informalmente
    #      de "operaciones solicitadas" explícitamente por el cliente (RN-REC-014).
    #      Se reutiliza esta misma tabla con un discriminador en vez de duplicar
    #      estructura casi idéntica (categoria/estado/notas_tecnico aplican igual).
    tipo_registro: Mapped[str] = mapped_column(
        String(30),
        default="sintoma",
        nullable=False,
        comment="sintoma | operacion_solicitada"
    )

    # WHY: Fase 4 (Inspección) CTI exige que los registros de recepción sean
    #      append-only (RN-INS-002): no se pueden modificar ni eliminar, solo
    #      agregar nuevos con origen='inspeccion'. Discriminador ortogonal a
    #      tipo_registro (que distingue síntoma vs operación solicitada).
    origen: Mapped[str] = mapped_column(
        String(20),
        default="recepcion",
        nullable=False,
        comment="recepcion | inspeccion — RN-INS-002/003/004"
    )

    # Prioridad / categoría para el jefe de taller
    categoria: Mapped[str | None] = mapped_column(
        String(50),
        nullable=True,
        comment="Categoría: mecanica, electrica, latoneria, mantenimiento, otro"
    )

    # Seguimiento del síntoma
    # WHY: El técnico puede marcar síntomas como verificados o descartados
    #      sin eliminar el registro original del cliente.
    estado: Mapped[str] = mapped_column(
        String(20),
        default="reportado",
        nullable=False,
        comment="Estado: reportado, verificado, descartado"
    )
    notas_tecnico: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
        comment="Notas del técnico sobre este síntoma específico"
    )

    # Relación inversa
    orden: Mapped["OrdenTrabajo"] = relationship(
        "OrdenTrabajo",
        back_populates="sintomas"
    )

    def __repr__(self) -> str:
        return f"<SintomaSolicitud(orden_id='{self.orden_id}', estado='{self.estado}')>"


class InventarioRecepcion(Base, UUIDMixin, TimestampMixin):
    """
    WHY: Estado físico del vehículo al momento de ingresar al taller
         (Documento 1.4 — Inventario de Vehículo Llave ID).
         Protege al taller de reclamos posteriores por daños preexistentes.
         Un solo inventario por orden (relación 1-a-1).
    """

    __tablename__ = "inventario_recepcion"

    # Llave ID asociada
    orden_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("ordenes_trabajo.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
        comment="Orden de trabajo (Llave ID) — un inventario por orden"
    )

    # Nivel de combustible
    nivel_combustible: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
        comment="Nivel de combustible en porcentaje (0-100)"
    )

    # Estado externo del vehículo
    rayones: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
        comment="Descripción de rayones existentes al ingresar"
    )
    abolladuras: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
        comment="Descripción de abolladuras existentes al ingresar"
    )
    vidrios: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
        comment="Estado de vidrios (rajados, opacos, etc.)"
    )
    llantas: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
        comment="Estado de llantas al ingreso"
    )

    # Accesorios presentes (texto libre, legado — ver checklist estructurado abajo)
    accesorios: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
        comment="Lista de accesorios presentes: radio, gato, llanta de repuesto, etc. (legado, texto libre)"
    )

    # WHY: checklist SI/NO exacto del formato físico (Documento 1.4). Se
    # agrega junto al campo de texto libre `accesorios` de arriba (legado,
    # no se elimina) en vez de reemplazarlo — no rompe datos ya guardados.
    # None = no diligenciado todavía, no es lo mismo que False (marcado NO).
    encendedor: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    cenicero: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    radio: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    parlantes: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    documentos: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    copas: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    espejos: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    gato: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    herramientas: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    tapetes: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    extintor: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    llanta_repuesto: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    manuales: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    llavero_llaves: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    tapacombustible: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    exploradoras: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    reloj: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    botiquin: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    llave_pernos: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    plumillas: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    triangulos: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    antena: Mapped[bool | None] = mapped_column(Boolean, nullable=True)

    porcentaje_desgaste_llantas: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
        comment="% de desgaste de llantas reportado en el inventario (0-100)"
    )

    # Observaciones generales
    observaciones_generales: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
        comment="Observaciones adicionales del estado físico al recibir"
    )

    # Quién hizo el inventario
    recibido_por: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True,
        comment="Nombre del asesor que realizó el inventario de recepción"
    )

    # WHY: un solo video por inventario — no necesita tabla hija (a diferencia
    # de las fotos, que sí admiten varias por zona/generales).
    video_ruta: Mapped[str | None] = mapped_column(
        String(500),
        nullable=True,
        comment="Ruta relativa (bajo UPLOAD_DIR) del video de recepción (máx. 100MB)"
    )

    # WHY: auditoría CTI v2 (RN-INV-001/005/008) — sin esto no había forma de
    # saber si el inventario "obligatorio" ya se completó, así que el gate
    # hacia inspección (OrdenTrabajo.requiere_inventario_ingreso) no tenía
    # nada que verificar. finalizar_inventario() exige firma de asesor Y
    # cliente antes de poner finalizado=True (RN-INV-005).
    finalizado: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False,
        comment="RN-INV-001/008: True solo cuando asesor y cliente ya firmaron"
    )
    fecha_finalizacion: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="Cuándo se finalizó el inventario (queda inmutable tras esto, mismo criterio que PruebaRuta)"
    )

    # Relación inversa
    orden: Mapped["OrdenTrabajo"] = relationship(
        "OrdenTrabajo",
        back_populates="inventario_recepcion"
    )
    danos: Mapped[list["InventarioDano"]] = relationship(
        "InventarioDano",
        back_populates="inventario",
        cascade="all, delete-orphan",
    )
    zonas: Mapped[list["InventarioZona"]] = relationship(
        "InventarioZona",
        back_populates="inventario",
        cascade="all, delete-orphan",
    )
    fotos_generales: Mapped[list["InventarioFotoGeneral"]] = relationship(
        "InventarioFotoGeneral",
        back_populates="inventario",
        cascade="all, delete-orphan",
    )

    @property
    def video_url(self) -> str | None:
        """WHY: /uploads es un prefijo de montaje fijo (ver src/main.py), no
        depende de settings en runtime — se puede calcular aquí sin duplicar
        lógica de servicio, igual de simple que VehiculoFotoService.construir_url."""
        return f"/uploads/{self.video_ruta}" if self.video_ruta else None

    def __repr__(self) -> str:
        return f"<InventarioRecepcion(orden_id='{self.orden_id}')>"


class InventarioDano(Base, UUIDMixin, TimestampMixin):
    """
    WHY: equivalente digital del diagrama de daños por zona del formato
    físico (5 vistas: izquierda/superior/derecha/trasera/frontal, con
    códigos R/S/C/M/D/P marcados a mano sobre una silueta del vehículo).
    No hay silueta interactiva — se captura la misma información como una
    lista de entradas (zona + código + descripción libre), varias por zona.
    """

    __tablename__ = "inventario_danos"

    inventario_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("inventario_recepcion.id", ondelete="CASCADE"),
        nullable=False,
        comment="Inventario de recepción al que pertenece este daño"
    )
    zona: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        comment="izquierda | superior | derecha | trasera | frontal"
    )
    codigo: Mapped[str] = mapped_column(
        String(1),
        nullable=False,
        comment="R=Rayado S=Sumido C=Corroído M=Manchado D=Descolorido P=Partido"
    )
    descripcion: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
        comment="Detalle libre de qué/dónde exactamente (opcional)"
    )

    inventario: Mapped["InventarioRecepcion"] = relationship(
        "InventarioRecepcion",
        back_populates="danos",
    )

    def __repr__(self) -> str:
        return f"<InventarioDano(zona='{self.zona}', codigo='{self.codigo}')>"


class InventarioZona(Base, UUIDMixin, TimestampMixin):
    """
    WHY: registro de que la zona fue revisada al recibir el vehículo,
    independiente de si hay daño (eso vive en InventarioDano, 0+ entradas por
    zona) — sostiene las fotos del ángulo. RecepcionService.registrar_inventario
    garantiza (get-or-create idempotente) que las 5 ZONAS_VEHICULO existan
    siempre: nunca se borran ni se recrean, así el sistema garantiza que jamás
    exista un inventario con menos de 5 zonas registradas y no se pierden
    fotos ya subidas en un re-guardado del formulario.
    """

    __tablename__ = "inventario_zonas"
    __table_args__ = (UniqueConstraint("inventario_id", "zona", name="uq_inventario_zona"),)

    inventario_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("inventario_recepcion.id", ondelete="CASCADE"),
        nullable=False,
        comment="Inventario de recepción al que pertenece esta zona"
    )
    zona: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        comment="izquierda | superior | derecha | trasera | frontal"
    )

    inventario: Mapped["InventarioRecepcion"] = relationship(
        "InventarioRecepcion",
        back_populates="zonas",
    )
    fotos: Mapped[list["InventarioZonaFoto"]] = relationship(
        "InventarioZonaFoto",
        back_populates="zona_rel",
        cascade="all, delete-orphan",
        order_by="InventarioZonaFoto.created_at",
    )

    def __repr__(self) -> str:
        return f"<InventarioZona(zona='{self.zona}')>"


class InventarioZonaFoto(Base, UUIDMixin, TimestampMixin):
    """WHY: hasta 2 fotos por zona del diagrama de daños — mismo patrón de
    almacenamiento en disco que VehiculoFoto (src/models/vehiculos.py)."""

    __tablename__ = "inventario_zona_fotos"

    inventario_zona_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("inventario_zonas.id", ondelete="CASCADE"),
        nullable=False,
        comment="Zona a la que pertenece esta foto"
    )
    ruta_archivo: Mapped[str] = mapped_column(
        String(500),
        nullable=False,
        comment="Ruta relativa (bajo UPLOAD_DIR) del archivo de foto"
    )

    zona_rel: Mapped["InventarioZona"] = relationship(
        "InventarioZona",
        back_populates="fotos",
    )

    @property
    def url(self) -> str:
        return f"/uploads/{self.ruta_archivo}"

    def __repr__(self) -> str:
        return f"<InventarioZonaFoto(inventario_zona_id='{self.inventario_zona_id}')>"


class InventarioFotoGeneral(Base, UUIDMixin, TimestampMixin):
    """WHY: 5 slots fijos de fotos de contexto general del vehículo
    (CATEGORIAS_FOTO_GENERAL, no atadas a una zona del diagrama de daños) —
    subir a una categoría ya ocupada reemplaza la foto existente (upsert)."""

    __tablename__ = "inventario_fotos_generales"
    __table_args__ = (
        UniqueConstraint("inventario_id", "categoria", name="uq_inventario_foto_general_categoria"),
    )

    inventario_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("inventario_recepcion.id", ondelete="CASCADE"),
        nullable=False,
        comment="Inventario de recepción al que pertenece esta foto"
    )
    categoria: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        comment="interior | asientos | motor | detalles | kilometraje"
    )
    ruta_archivo: Mapped[str] = mapped_column(
        String(500),
        nullable=False,
        comment="Ruta relativa (bajo UPLOAD_DIR) del archivo de foto"
    )

    inventario: Mapped["InventarioRecepcion"] = relationship(
        "InventarioRecepcion",
        back_populates="fotos_generales",
    )

    @property
    def url(self) -> str:
        return f"/uploads/{self.ruta_archivo}"

    def __repr__(self) -> str:
        return f"<InventarioFotoGeneral(inventario_id='{self.inventario_id}', categoria='{self.categoria}')>"
