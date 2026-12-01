"""
src/schemas/recepcion.py

WHY: Schemas Pydantic para el Módulo 1 — Recepción y Registro.
     Validan entrada y formatean salida de SintomaSolicitud e InventarioRecepcion.

Responsabilidad única: validación y serialización de datos de recepción.
NO hace: lógica de negocio, operaciones de base de datos.
"""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

# ── Síntoma / Solicitud ────────────────────────────────────────────────────

CATEGORIAS_VALIDAS = ("mecanica", "electrica", "latoneria", "mantenimiento", "otro")
ESTADOS_SINTOMA = ("reportado", "verificado", "descartado")
TIPOS_REGISTRO_VALIDOS = ("sintoma", "operacion_solicitada")
ORIGENES_VALIDOS = ("recepcion", "inspeccion")

# WHY: nombres de campo del checklist SI/NO de accesorios — mismo orden que
# el formato físico (Documento 1.4). Un solo lugar para iterarlos en el
# template del PDF/tests, en vez de repetir la lista de 22 strings.
CAMPOS_ACCESORIO = (
    "encendedor", "cenicero", "radio", "parlantes", "documentos", "copas", "espejos",
    "gato", "herramientas", "tapetes", "extintor", "llanta_repuesto", "manuales",
    "llavero_llaves", "tapacombustible", "exploradoras", "reloj", "botiquin",
    "llave_pernos", "plumillas", "triangulos", "antena",
)
LABEL_ACCESORIO = {
    "encendedor": "Encendedor", "cenicero": "Cenicero", "radio": "Radio", "parlantes": "Parlantes",
    "documentos": "Documentos", "copas": "Copas", "espejos": "Espejos", "gato": "Gato",
    "herramientas": "Herramientas", "tapetes": "Tapetes", "extintor": "Extintor",
    "llanta_repuesto": "Llanta de repuesto", "manuales": "Manuales", "llavero_llaves": "Llavero / llaves",
    "tapacombustible": "Tapa combustible", "exploradoras": "Exploradoras", "reloj": "Reloj",
    "botiquin": "Botiquín", "llave_pernos": "Llave de pernos", "plumillas": "Plumillas",
    "triangulos": "Triángulos", "antena": "Antena",
}


class SintomaSolicitudCreate(BaseModel):
    """Schema para registrar un síntoma o solicitud (recepción o inspección)."""

    descripcion_problema: str = Field(
        ...,
        min_length=5,
        description="Síntoma o solicitud reportado por el cliente o el técnico"
    )
    categoria: str | None = Field(
        None,
        description=f"Categoría: {', '.join(CATEGORIAS_VALIDAS)}"
    )
    tipo_registro: str = Field(
        default="sintoma",
        description=f"Tipo: {', '.join(TIPOS_REGISTRO_VALIDOS)}"
    )
    origen: str = Field(
        default="recepcion",
        description=(
            f"Origen: {', '.join(ORIGENES_VALIDOS)} — RN-INS-002/003/004: los de "
            "origen 'recepcion' son append-only, no se pueden modificar ni eliminar"
        )
    )

    # WHY (QA Yasmin #48, ago 2026): mismo fix que SintomaOperacionItem en
    # schemas/ordenes_trabajo.py — este es el segundo punto de entrada
    # (agregar síntoma/operación DESPUÉS de creada la orden).
    @field_validator('descripcion_problema', mode='before')
    @classmethod
    def uppercase_descripcion_problema(cls, v: str) -> str:
        if isinstance(v, str):
            return v.upper()
        return v

    @field_validator('categoria', mode='before')
    @classmethod
    def validate_categoria(cls, v: str | None) -> str | None:
        if v is None:
            return v
        v = v.strip().lower()
        if v not in CATEGORIAS_VALIDAS:
            raise ValueError(f"categoria debe ser una de: {', '.join(CATEGORIAS_VALIDAS)}")
        return v

    @field_validator('tipo_registro', mode='before')
    @classmethod
    def validate_tipo_registro(cls, v: str) -> str:
        v = v.strip().lower()
        if v not in TIPOS_REGISTRO_VALIDOS:
            raise ValueError(f"tipo_registro debe ser uno de: {', '.join(TIPOS_REGISTRO_VALIDOS)}")
        return v

    @field_validator('origen', mode='before')
    @classmethod
    def validate_origen(cls, v: str) -> str:
        v = v.strip().lower()
        if v not in ORIGENES_VALIDOS:
            raise ValueError(f"origen debe ser uno de: {', '.join(ORIGENES_VALIDOS)}")
        return v


class SintomaSolicitudUpdate(BaseModel):
    """
    WHY: Schema para que el técnico actualice el estado de un síntoma.
         RN-INS-002: no expone descripcion_problema/tipo_registro/origen —
         esos campos son append-only y nunca editables tras la creación,
         para cualquier origen. extra='forbid' rechaza explícitamente
         cualquier intento de colar un campo de contenido (INS007/INS009).
    """

    model_config = ConfigDict(extra="forbid")

    estado: str | None = Field(None, description=f"Estado: {', '.join(ESTADOS_SINTOMA)}")
    notas_tecnico: str | None = Field(None, description="Notas del técnico sobre este síntoma")

    @field_validator('estado', mode='before')
    @classmethod
    def validate_estado(cls, v: str | None) -> str | None:
        if v is None:
            return v
        v = v.strip().lower()
        if v not in ESTADOS_SINTOMA:
            raise ValueError(f"estado debe ser uno de: {', '.join(ESTADOS_SINTOMA)}")
        return v


class SintomaSolicitudResponse(BaseModel):
    """Schema de respuesta para síntoma."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    orden_id: uuid.UUID
    descripcion_problema: str
    categoria: str | None
    tipo_registro: str
    origen: str
    estado: str
    notas_tecnico: str | None
    created_at: datetime


# ── Inventario de Recepción ────────────────────────────────────────────────

ZONAS_VEHICULO = ("izquierda", "superior", "derecha", "trasera", "frontal")
CODIGOS_DANO = ("R", "S", "C", "M", "D", "P")
CATEGORIAS_FOTO_GENERAL = ("interior", "asientos", "motor", "detalles", "kilometraje")

# WHY: RN pedida por el usuario — 2 fotos por zona del diagrama de daños,
# grilla de slots de contexto general (CATEGORIAS_FOTO_GENERAL), mismas
# extensiones que ya se usan para fotos de vehículo (src/schemas/vehiculo_fotos.py).
MAX_FOTOS_POR_ZONA = 2
MAX_FOTOS_GENERALES = len(CATEGORIAS_FOTO_GENERAL)  # WHY: derivado, nunca se desincroniza
EXTENSIONES_FOTO_PERMITIDAS = (".jpg", ".jpeg", ".png", ".webp")
EXTENSIONES_VIDEO_PERMITIDAS = (".mp4", ".mov", ".webm")


class InventarioDanoCreate(BaseModel):
    """
    WHY: una entrada del diagrama de daños por zona — equivalente digital de
    una marca hecha a mano sobre la silueta del vehículo en el formato físico.
    """

    zona: str = Field(..., description=f"Uno de: {', '.join(ZONAS_VEHICULO)}")
    codigo: str = Field(..., description=f"Uno de: {', '.join(CODIGOS_DANO)}")
    descripcion: str | None = Field(None, description="Detalle libre de qué/dónde (opcional)")

    @field_validator("zona")
    @classmethod
    def validar_zona(cls, v: str) -> str:
        if v not in ZONAS_VEHICULO:
            raise ValueError(f"zona debe ser una de: {', '.join(ZONAS_VEHICULO)}")
        return v

    @field_validator("codigo")
    @classmethod
    def validar_codigo(cls, v: str) -> str:
        if v not in CODIGOS_DANO:
            raise ValueError(f"codigo debe ser uno de: {', '.join(CODIGOS_DANO)}")
        return v


class InventarioDanoResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    zona: str
    codigo: str
    descripcion: str | None


class InventarioRecepcionCreate(BaseModel):
    """Schema para registrar el estado físico del vehículo al ingresar."""

    nivel_combustible: int | None = Field(
        None,
        ge=0,
        le=100,
        description="Nivel de combustible en porcentaje (0-100)"
    )
    rayones: str | None = Field(None, description="Descripción de rayones preexistentes")
    abolladuras: str | None = Field(None, description="Descripción de abolladuras preexistentes")
    vidrios: str | None = Field(None, description="Estado de vidrios")
    llantas: str | None = Field(None, description="Estado de llantas")
    accesorios: str | None = Field(None, description="Accesorios presentes en el vehículo (texto libre, legado)")
    porcentaje_desgaste_llantas: int | None = Field(None, ge=0, le=100)
    observaciones_generales: str | None = Field(None, description="Observaciones generales al recibir")
    recibido_por: str | None = Field(None, max_length=100, description="Nombre del asesor que recibió")
    danos: list[InventarioDanoCreate] = Field(
        default_factory=list,
        description="Diagrama de daños por zona — reemplaza la lista completa en cada registro",
    )

    # WHY: checklist SI/NO — 22 campos individuales (mismo estilo explícito
    # que el resto del proyecto, ver CAMPOS_ACCESORIO más arriba).
    encendedor: bool | None = None
    cenicero: bool | None = None
    radio: bool | None = None
    parlantes: bool | None = None
    documentos: bool | None = None
    copas: bool | None = None
    espejos: bool | None = None
    gato: bool | None = None
    herramientas: bool | None = None
    tapetes: bool | None = None
    extintor: bool | None = None
    llanta_repuesto: bool | None = None
    manuales: bool | None = None
    llavero_llaves: bool | None = None
    tapacombustible: bool | None = None
    exploradoras: bool | None = None
    reloj: bool | None = None
    botiquin: bool | None = None
    llave_pernos: bool | None = None
    plumillas: bool | None = None
    triangulos: bool | None = None
    antena: bool | None = None


class InventarioZonaFotoResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    url: str
    created_at: datetime


class InventarioZonaResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    zona: str
    fotos: list[InventarioZonaFotoResponse]


class InventarioFotoGeneralResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    categoria: str
    url: str
    created_at: datetime


class InventarioRecepcionResponse(BaseModel):
    """Schema de respuesta para inventario de recepción."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    orden_id: uuid.UUID
    nivel_combustible: int | None
    rayones: str | None
    abolladuras: str | None
    vidrios: str | None
    llantas: str | None
    accesorios: str | None
    porcentaje_desgaste_llantas: int | None
    observaciones_generales: str | None
    recibido_por: str | None
    danos: list[InventarioDanoResponse]
    encendedor: bool | None
    cenicero: bool | None
    radio: bool | None
    parlantes: bool | None
    documentos: bool | None
    copas: bool | None
    espejos: bool | None
    gato: bool | None
    herramientas: bool | None
    tapetes: bool | None
    extintor: bool | None
    llanta_repuesto: bool | None
    manuales: bool | None
    llavero_llaves: bool | None
    tapacombustible: bool | None
    exploradoras: bool | None
    reloj: bool | None
    botiquin: bool | None
    llave_pernos: bool | None
    plumillas: bool | None
    triangulos: bool | None
    antena: bool | None
    zonas: list[InventarioZonaResponse] = []
    fotos_generales: list[InventarioFotoGeneralResponse] = []
    video_url: str | None = None
    finalizado: bool
    fecha_finalizacion: datetime | None
    created_at: datetime
