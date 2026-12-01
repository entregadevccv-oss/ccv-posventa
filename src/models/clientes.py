"""
src/models/clientes.py

WHY: Modelo de clientes del taller, migrado al esquema de
     docs/CTI_Implementacion_Escenarios.md — Fase 1 (Cliente).
     La clave de negocio pasa de codigo_cliente/documento_identidad
     independientes a (tipo_identificacion_id, numero_identificacion)
     como par único (RN-CLI-002/RN-CLI-009).

Responsabilidad única: datos de clientes/propietarios de vehículos.
NO hace: lógica de negocio, validaciones complejas (ver services/schemas).
"""

from __future__ import annotations

import uuid

from sqlalchemy import ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.core.database import Base
from src.models.base import SoftDeleteMixin, TimestampMixin, UUIDMixin


class Cliente(Base, UUIDMixin, TimestampMixin, SoftDeleteMixin):
    """
    WHY: Cliente del taller propietario de vehículos (Fase 1 — CTI).
         "Activo" (RN-CLI-006) se representa con deleted_at IS NULL,
         consistente con el resto de entidades del sistema.
    """

    __tablename__ = "clientes"

    # Tipo de persona / tipo de identificación (RN-CLI-001)
    tipo_persona_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("tipos_persona.id", ondelete="RESTRICT"),
        nullable=False,
        comment="Natural o Jurídica"
    )
    tipo_identificacion_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("tipos_identificacion.id", ondelete="RESTRICT"),
        nullable=True,
        comment="CC / CE / NIT — debe ser válido para el tipo_persona (RN-CLI-001). "
                "Nullable: registro rápido desde WhatsApp (Fase 2) no lo exige de entrada."
    )

    # Identificación (RN-CLI-002 / RN-CLI-009): clave única de negocio junto con tipo_identificacion_id
    numero_identificacion: Mapped[str | None] = mapped_column(
        String(50),
        nullable=True,
        comment="Número de identificación — único junto con tipo_identificacion_id. "
                "Nullable: ver datos_completos."
    )
    digito_verificacion: Mapped[str | None] = mapped_column(
        String(5),
        nullable=True,
        comment="RN-CLI-010: obligatorio solo si tipo_identificacion es NIT. "
                "CL012: por ahora solo se exige no vacío, sin cálculo módulo-11 (decisión pendiente con negocio)."
    )

    # Datos generales
    razon_social: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        comment="Razón social o nombre completo — NO es único (RN-CLI-004)"
    )
    direccion: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
        comment="Dirección completa del cliente. Nullable: ver datos_completos."
    )

    # WHY (QA Yasmin #3): país obligatorio para Facturación Electrónica (FE)
    # — a diferencia de departamento_id/ciudad_id, este SÍ es NOT NULL desde
    # el inicio (con backfill a Colombia en la migración) porque no depende
    # del flujo de registro rápido de WhatsApp igual que la ubicación local.
    pais_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("paises.id", ondelete="RESTRICT"),
        nullable=False,
        comment="País del cliente — obligatorio para FE (QA Yasmin #3)"
    )

    # Ubicación estructurada (RN-CLI-005)
    departamento_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("departamentos.id", ondelete="RESTRICT"),
        nullable=True,
        comment="Departamento del cliente. Nullable: ver datos_completos."
    )
    ciudad_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("ciudades.id", ondelete="RESTRICT"),
        nullable=True,
        comment="Ciudad del cliente — debe pertenecer a departamento_id (RN-CLI-005). "
                "Nullable: ver datos_completos."
    )

    # Contacto
    # WHY: indicativo de país separado del número — el indicativo carga el
    # contexto de a qué país pertenece; el número en sí acepta longitud
    # variable (QA Yasmin #13b, ver TELEFONO_REGEX en schemas/clientes.py).
    indicativo_telefono: Mapped[str] = mapped_column(
        String(5),
        nullable=False,
        default="+57",
        server_default="+57",
        comment="Indicativo de país del teléfono principal — default Colombia"
    )
    # WHY (QA Yasmin #7, ago 2026): campo único — reemplaza el diseño previo
    # de telefono + telefono_adicional separados. Yasmin: "un solo campo que
    # admite fijo o móvil según lo que tenga el cliente". String(15) porque
    # #13b exige aceptar longitudes distintas a las 10 del celular
    # colombiano (fijos/extranjeros varían) — ver TELEFONO_REGEX en
    # schemas/clientes.py para el rango exacto aceptado.
    telefono: Mapped[str] = mapped_column(
        String(15),
        nullable=False,
        comment="Teléfono de contacto (fijo o móvil) — longitud validada en schema según #13b"
    )
    email: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
        comment="Email del cliente — no es único (RN-CLI-003). Nullable: ver datos_completos."
    )
    nombre_contacto: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
        comment="Persona de contacto — solo aplica si tipo_persona es Jurídica"
    )
    # WHY (QA Yasmin #2): teléfono de la PERSONA de contacto (nombre_contacto),
    # no un segundo número del cliente — concepto distinto al telefono_adicional
    # que existía antes y que #7 eliminó.
    indicativo_contacto_telefono: Mapped[str | None] = mapped_column(
        String(5),
        nullable=True,
        comment="Indicativo de país del teléfono de la persona de contacto"
    )
    contacto_telefono: Mapped[str | None] = mapped_column(
        String(15),
        nullable=True,
        comment="Teléfono de la persona de contacto — solo aplica si tipo_persona es Jurídica"
    )
    # WHY (QA Yasmin #14): número/usuario de WhatsApp — puede ser distinto
    # al teléfono principal, relevante para la integración con el agente
    # ARIA. Mismo formato de dígitos que telefono, sin indicativo propio
    # (WhatsApp Business en Colombia siempre usa el mismo prefijo nacional
    # implícito en la app — si se necesita indicativo propio más adelante,
    # se agrega igual que se hizo con contacto_telefono).
    whatsapp_usuario: Mapped[str | None] = mapped_column(
        String(15),
        nullable=True,
        comment="Número/usuario de WhatsApp del cliente, si es distinto al teléfono principal"
    )
    # WHY (QA Yasmin #18): checkbox "Cliente es Aseguradora" — solo válido
    # si tipo_identificacion es NIT (validado en service, no acá). Decisión
    # confirmada con el usuario: independiente del catálogo Aseguradora
    # (src/models/catalogos.py) — no crea ni vincula automáticamente una
    # fila ahí, son dos conceptos separados por ahora.
    es_aseguradora: Mapped[bool] = mapped_column(
        default=False,
        nullable=False,
        comment="Si el cliente (persona jurídica con NIT) es una aseguradora"
    )

    # WHY: Fase 2 (agente WhatsApp) — distingue un registro completo (flujo
    # normal de la UI) de uno provisional creado con lo mínimo (nombre +
    # celular) al agendar cita por WhatsApp. El asesor completa el resto en
    # recepción; hasta entonces varios campos de arriba pueden ser None.
    datos_completos: Mapped[bool] = mapped_column(
        default=True,
        nullable=False,
        comment="False si el registro se creó vía registro rápido y falta completarlo"
    )

    @property
    def esta_completo(self) -> bool:
        """
        WHY: determina si el registro tiene todos los campos que el flujo
        normal de creación exige. Se recalcula en cada actualización (ver
        ClienteService.update_cliente) en vez de dejar datos_completos como
        un flag manual que se puede desincronizar de los datos reales.
        """
        return all([
            self.tipo_identificacion_id,
            self.numero_identificacion,
            self.direccion,
            self.departamento_id,
            self.ciudad_id,
            self.email,
        ])

    # Relaciones
    tipo_persona: Mapped["TipoPersona"] = relationship("TipoPersona")
    tipo_identificacion: Mapped["TipoIdentificacion | None"] = relationship("TipoIdentificacion")
    pais: Mapped["Pais"] = relationship("Pais")
    departamento: Mapped["Departamento | None"] = relationship("Departamento")
    ciudad: Mapped["Ciudad | None"] = relationship("Ciudad")

    # WHY (QA Yasmin #38, ago 2026): Vehiculo ya no tiene una FK directa a
    # Cliente — pasa por Propietario (ver src/models/vehiculos.py), que solo
    # opcionalmente enlaza a un Cliente. Esta relación queda removida porque
    # ya no hay una FK directa que la respalde.

    __table_args__ = (
        UniqueConstraint(
            "tipo_identificacion_id", "numero_identificacion",
            name="uq_clientes_tipo_identificacion_numero"
        ),
    )

    def __repr__(self) -> str:
        return f"<Cliente(numero_identificacion='{self.numero_identificacion}', razon_social='{self.razon_social}')>"
