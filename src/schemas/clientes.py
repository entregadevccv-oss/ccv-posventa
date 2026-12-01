"""
src/schemas/clientes.py

WHY: Schemas de Pydantic para operaciones CRUD de clientes — Fase 1 (Cliente)
     de docs/CTI_Implementacion_Escenarios.md.

Responsabilidad única: validación de forma (formato, presencia) de datos de
cliente. NO hace: reglas de negocio que requieren consultar catálogos en BD
(RN-CLI-001, RN-CLI-005, RN-CLI-010/CL012) — esas viven en services/clientes.py
porque necesitan resolver FKs contra la base de datos.
"""

from __future__ import annotations

import re
import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from src.core.dian import validar_direccion_dian

# WHY (QA Yasmin #13b, ago 2026): antes exigía exactamente 10 dígitos
# (celular colombiano). Yasmin: "el teléfono debe aceptar longitudes y
# numeraciones distintas a 3XX (por teléfonos fijos o extranjeros)" — se
# relaja a un rango amplio (7-15 dígitos, tope superior el máximo E.164
# para el número nacional) en vez de una tabla de longitudes por país, que
# sería un catálogo aparte no pedido explícitamente. Sigue rechazando
# basura evidente (muy corto/muy largo) y letras.
TELEFONO_REGEX = re.compile(r"^\d{7,15}$")
INDICATIVO_REGEX = re.compile(r"^\+\d{1,4}$")


def _validar_telefono(v: str) -> str:
    if isinstance(v, str):
        v = v.strip().replace(" ", "").replace("-", "")
    if not TELEFONO_REGEX.match(v):
        raise ValueError(
            "El teléfono debe tener entre 7 y 15 dígitos numéricos, sin letras (ej. 3001234567)"
        )
    return v


def _validar_telefono_opcional(v: str | None) -> str | None:
    if v is None or v == "":
        return None
    return _validar_telefono(v)


def _validar_indicativo(v: str) -> str:
    if isinstance(v, str):
        v = v.strip()
    if not INDICATIVO_REGEX.match(v):
        raise ValueError("El indicativo de país debe tener el formato +NN (ej. +57)")
    return v


def _validar_indicativo_opcional(v: str | None) -> str | None:
    if v is None or v == "":
        return None
    return _validar_indicativo(v)


class ClienteBase(BaseModel):
    """Campos base del cliente (Fase 1 — CTI)."""

    tipo_persona_id: uuid.UUID = Field(..., description="Natural o Jurídica (RN-CLI-001)")
    tipo_identificacion_id: uuid.UUID = Field(
        ..., description="CC / CE / NIT — validado contra tipo_persona_id en el servicio"
    )
    numero_identificacion: str = Field(
        ..., min_length=1, max_length=50, description="Único junto con tipo_identificacion_id"
    )
    # WHY: se acepta lo que mande el cliente, pero para NIT el servicio lo
    # RECALCULA server-side con el algoritmo módulo-11 de la DIAN (ver
    # src/core/dian.py) e ignora este valor — fuente de verdad única.
    digito_verificacion: str | None = Field(
        None, max_length=5,
        description="Se recalcula server-side si tipo_identificacion es NIT — lo que se envíe acá se ignora en ese caso"
    )
    razon_social: str = Field(..., min_length=2, max_length=255, description="Razón social o nombre completo")
    direccion: str = Field(..., min_length=1, description="Dirección completa — nomenclatura DIAN (ej. CL 26 # 68-35)")
    pais_id: uuid.UUID = Field(..., description="País del cliente — obligatorio para FE (QA Yasmin #3)")
    departamento_id: uuid.UUID = Field(..., description="Departamento del cliente")
    ciudad_id: uuid.UUID = Field(..., description="Ciudad — debe pertenecer a departamento_id (RN-CLI-005)")
    indicativo_telefono: str = Field(default="+57", description="Indicativo de país del teléfono principal")
    telefono: str = Field(..., description="Teléfono de contacto — único campo, admite fijo o móvil (QA Yasmin #7)")
    email: EmailStr = Field(..., description="Email del cliente (no es único, RN-CLI-003)")
    nombre_contacto: str | None = Field(
        None, max_length=255, description="Persona de contacto — solo aplica a Jurídica"
    )
    # WHY (QA Yasmin #2): teléfono de la persona de contacto (nombre_contacto),
    # no un segundo número del cliente.
    indicativo_contacto_telefono: str | None = Field(None, description="Indicativo de país del teléfono de contacto")
    contacto_telefono: str | None = Field(None, description="Teléfono de la persona de contacto")
    # WHY (QA Yasmin #14): relevante para la integración con el agente ARIA.
    whatsapp_usuario: str | None = Field(None, description="Número/usuario de WhatsApp, si es distinto al teléfono principal")
    # WHY (QA Yasmin #18): solo válido si tipo_identificacion es NIT —
    # validado en el servicio (necesita resolver el catálogo tipo_identificacion).
    es_aseguradora: bool = Field(default=False, description="Cliente jurídico con NIT que es una aseguradora")

    @field_validator("numero_identificacion", mode="before")
    @classmethod
    def validate_numero_identificacion(cls, v: str) -> str:
        """Normalizar número de identificación (sin guiones/puntos/espacios)."""
        if isinstance(v, str):
            return v.strip().replace("-", "").replace(".", "").replace(" ", "")
        return v

    @field_validator("digito_verificacion", mode="before")
    @classmethod
    def validate_digito_verificacion(cls, v: str | None) -> str | None:
        if v is None:
            return v
        v = v.strip()
        return v or None

    # WHY: mayúsculas obligatorias en todo texto libre (pedido explícito del
    # usuario, "en todo el entorno") — se normaliza acá para que quede
    # garantizado sin importar el canal de entrada (UI, WhatsApp, API
    # directa), no solo lo que haga el frontend en pantalla.
    @field_validator("razon_social", "direccion", "nombre_contacto", mode="before")
    @classmethod
    def uppercase_texto_libre(cls, v: str | None) -> str | None:
        if isinstance(v, str):
            return v.upper()
        return v

    @field_validator("direccion")
    @classmethod
    def validate_direccion(cls, v: str) -> str:
        if not validar_direccion_dian(v):
            raise ValueError(
                "La dirección debe seguir la nomenclatura urbana nacional, ej: CL 26 # 68-35"
            )
        return v

    @field_validator("telefono", mode="before")
    @classmethod
    def validate_telefono(cls, v: str) -> str:
        return _validar_telefono(v)

    @field_validator("contacto_telefono", "whatsapp_usuario", mode="before")
    @classmethod
    def validate_telefonos_opcionales(cls, v: str | None) -> str | None:
        return _validar_telefono_opcional(v)

    @field_validator("indicativo_telefono", mode="before")
    @classmethod
    def validate_indicativo_telefono(cls, v: str) -> str:
        return _validar_indicativo(v)

    @field_validator("indicativo_contacto_telefono", mode="before")
    @classmethod
    def validate_indicativo_contacto_telefono(cls, v: str | None) -> str | None:
        return _validar_indicativo_opcional(v)


class ClienteCreate(ClienteBase):
    """Schema para crear cliente."""
    pass


class ClienteUpdate(BaseModel):
    """Schema para actualizar cliente (todos los campos opcionales, CL024)."""

    tipo_persona_id: uuid.UUID | None = None
    tipo_identificacion_id: uuid.UUID | None = None
    numero_identificacion: str | None = None
    digito_verificacion: str | None = None
    razon_social: str | None = None
    direccion: str | None = None
    pais_id: uuid.UUID | None = None
    departamento_id: uuid.UUID | None = None
    ciudad_id: uuid.UUID | None = None
    indicativo_telefono: str | None = None
    telefono: str | None = None
    email: EmailStr | None = None
    nombre_contacto: str | None = None
    indicativo_contacto_telefono: str | None = None
    contacto_telefono: str | None = None
    whatsapp_usuario: str | None = None
    es_aseguradora: bool | None = None

    @field_validator("numero_identificacion", mode="before")
    @classmethod
    def validate_numero_identificacion(cls, v: str | None) -> str | None:
        if v is None:
            return v
        return v.strip().replace("-", "").replace(".", "").replace(" ", "")

    @field_validator("razon_social", "direccion", "nombre_contacto", mode="before")
    @classmethod
    def uppercase_texto_libre(cls, v: str | None) -> str | None:
        if isinstance(v, str):
            return v.upper()
        return v

    @field_validator("direccion")
    @classmethod
    def validate_direccion(cls, v: str | None) -> str | None:
        if v is None:
            return v
        if not validar_direccion_dian(v):
            raise ValueError(
                "La dirección debe seguir la nomenclatura urbana nacional, ej: CL 26 # 68-35"
            )
        return v

    @field_validator("telefono", mode="before")
    @classmethod
    def validate_telefono(cls, v: str | None) -> str | None:
        return _validar_telefono_opcional(v)

    @field_validator("contacto_telefono", "whatsapp_usuario", mode="before")
    @classmethod
    def validate_telefonos_opcionales(cls, v: str | None) -> str | None:
        return _validar_telefono_opcional(v)

    @field_validator("indicativo_telefono", mode="before")
    @classmethod
    def validate_indicativo_telefono(cls, v: str | None) -> str | None:
        return _validar_indicativo_opcional(v)

    @field_validator("indicativo_contacto_telefono", mode="before")
    @classmethod
    def validate_indicativo_contacto_telefono(cls, v: str | None) -> str | None:
        return _validar_indicativo_opcional(v)


class ClienteResponse(BaseModel):
    """
    Schema de respuesta con datos del cliente.

    WHY: NO hereda de ClienteBase — varios campos son nullable en BD desde
    Fase 2 (registro rápido vía WhatsApp, ver Cliente.datos_completos en el
    modelo), pero ClienteBase los exige (`Field(...)`) para forzar que el
    flujo normal de creación desde la UI siga pidiéndolos todos. Heredar
    aquí habría hecho que ClienteCreate también los aceptara vacíos.
    """

    id: uuid.UUID
    tipo_persona_id: uuid.UUID
    tipo_identificacion_id: uuid.UUID | None
    numero_identificacion: str | None
    digito_verificacion: str | None
    razon_social: str
    direccion: str | None
    pais_id: uuid.UUID
    departamento_id: uuid.UUID | None
    ciudad_id: uuid.UUID | None
    indicativo_telefono: str
    telefono: str
    email: str | None
    nombre_contacto: str | None
    indicativo_contacto_telefono: str | None
    contacto_telefono: str | None
    whatsapp_usuario: str | None
    es_aseguradora: bool
    datos_completos: bool
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ClienteListItem(BaseModel):
    """Schema para listado de clientes (campos resumidos)."""

    id: uuid.UUID
    numero_identificacion: str | None
    razon_social: str
    telefono: str
    email: str | None
    datos_completos: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ClienteRegistroRapido(BaseModel):
    """
    WHY: Fase 2 — registro mínimo de un cliente nuevo que agenda cita por
    WhatsApp. Solo nombre + celular; el resto queda pendiente
    (datos_completos=False) hasta que el asesor lo complete en recepción.
    """

    razon_social: str = Field(..., min_length=2, max_length=255, description="Nombre del cliente")
    telefono: str = Field(..., description="Teléfono de contacto (mismo número de WhatsApp)")

    @field_validator("razon_social", mode="before")
    @classmethod
    def uppercase_razon_social(cls, v: str) -> str:
        if isinstance(v, str):
            return v.upper()
        return v

    @field_validator("telefono", mode="before")
    @classmethod
    def validate_telefono(cls, v: str) -> str:
        return _validar_telefono(v)
