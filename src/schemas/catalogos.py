"""
src/schemas/catalogos.py

WHY: Schemas para los catálogos transversales de Fase 1 (Cliente) y Fase 2
     (Vehículo): TipoPersona, TipoIdentificacion, Departamento, Ciudad,
     Marca, Linea, Color.

Responsabilidad única: serialización de catálogos. NO hace: lógica de negocio.
"""

from __future__ import annotations

import uuid

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class TipoPersonaResponse(BaseModel):
    id: uuid.UUID
    codigo: str
    nombre: str

    model_config = ConfigDict(from_attributes=True)


class TipoIdentificacionResponse(BaseModel):
    id: uuid.UUID
    codigo: str
    nombre: str

    model_config = ConfigDict(from_attributes=True)


class PaisResponse(BaseModel):
    id: uuid.UUID
    nombre: str
    codigo_iso: str | None = None
    activo: bool

    model_config = ConfigDict(from_attributes=True)


class PaisCreate(BaseModel):
    """WHY (QA Yasmin #3): catálogo administrado desde Parametrización,
    mismo patrón que Departamento — no se crea "al vuelo"."""

    nombre: str = Field(..., min_length=1, max_length=100)
    codigo_iso: str | None = Field(None, max_length=3)


class PaisUpdate(BaseModel):
    nombre: str | None = Field(None, min_length=1, max_length=100)
    codigo_iso: str | None = Field(None, max_length=3)
    activo: bool | None = None


class DepartamentoResponse(BaseModel):
    id: uuid.UUID
    nombre: str
    codigo_dane: str | None = None
    activo: bool

    model_config = ConfigDict(from_attributes=True)


class DepartamentoCreate(BaseModel):
    """WHY: catálogo administrado desde Parametrización (pedido explícito,
    ago 2026) — no se crea "al vuelo" como Marca/Línea/Color."""

    nombre: str = Field(..., min_length=1, max_length=100)
    # WHY: opcional hasta el import masivo desde DAVIPOLA_municipios.xlsx
    # (fase separada) — mientras tanto se puede cargar a mano.
    codigo_dane: str | None = Field(None, max_length=2)


class DepartamentoUpdate(BaseModel):
    nombre: str | None = Field(None, min_length=1, max_length=100)
    codigo_dane: str | None = Field(None, max_length=2)
    activo: bool | None = None


class CiudadResponse(BaseModel):
    id: uuid.UUID
    nombre: str
    codigo_dane: str | None = None
    departamento_id: uuid.UUID
    activo: bool

    model_config = ConfigDict(from_attributes=True)


class CiudadCreate(BaseModel):
    """WHY: administrado desde Parametrización — ciudad siempre atada a un
    departamento, igual que Perito bajo Aseguradora."""

    nombre: str = Field(..., min_length=1, max_length=100)
    departamento_id: uuid.UUID
    codigo_dane: str | None = Field(None, max_length=5)


class CiudadUpdate(BaseModel):
    nombre: str | None = Field(None, min_length=1, max_length=100)
    codigo_dane: str | None = Field(None, max_length=5)
    activo: bool | None = None


# ── Fase 2 (Vehículo): Marca / Línea / Color ────────────────────────────────

class ImportadorResponse(BaseModel):
    id: uuid.UUID
    nombre: str
    activo: bool

    model_config = ConfigDict(from_attributes=True)


class ImportadorCreate(BaseModel):
    """WHY (QA Yasmin #20): catálogo administrado desde Parametrización — no se crea "al vuelo"."""

    nombre: str = Field(..., min_length=1, max_length=150)


class ImportadorUpdate(BaseModel):
    nombre: str | None = Field(None, min_length=1, max_length=150)
    activo: bool | None = None


class MarcaResponse(BaseModel):
    id: uuid.UUID
    nombre: str
    es_propia: bool
    logo_url: str | None
    importador_id: uuid.UUID | None

    model_config = ConfigDict(from_attributes=True)


class MarcaCreate(BaseModel):
    """WHY: RN-VEH-006/007 — creación 'al vuelo', el servicio reutiliza si ya existe (VEH019/VEH020)."""

    nombre: str = Field(..., min_length=1, max_length=100)


class MarcaUpdate(BaseModel):
    """WHY: multimarcas — solo admin puede marcar una marca como "propia" (habilita
    subir logo y que aparezca en los 7 formatos PDF). No se expone `nombre` acá:
    renombrar una marca ya creada no es parte de este pedido. importador_id
    (QA Yasmin #20) se asigna desde acá también — la marca sigue creándose
    "al vuelo" sin importador, se asocia después desde Parametrización."""

    es_propia: bool | None = None
    importador_id: uuid.UUID | None = None


class LineaResponse(BaseModel):
    id: uuid.UUID
    nombre: str
    marca_id: uuid.UUID

    model_config = ConfigDict(from_attributes=True)


class LineaCreate(BaseModel):
    """WHY: RN-VEH-005/006/007 — línea siempre atada a una marca; creación 'al vuelo'."""

    nombre: str = Field(..., min_length=1, max_length=100)
    marca_id: uuid.UUID


class ColorResponse(BaseModel):
    id: uuid.UUID
    nombre: str

    model_config = ConfigDict(from_attributes=True)


class ColorCreate(BaseModel):
    """WHY: RN-VEH-008/009 — creación 'al vuelo', el servicio reutiliza si ya existe."""

    nombre: str = Field(..., min_length=1, max_length=50)


# ── Fase 3 (Recepción): Aseguradora / TipoRelacion ──────────────────────────
# WHY: catálogos administrados — NO se crean "al vuelo" como Marca/Linea/Color.

class AseguradoraResponse(BaseModel):
    id: uuid.UUID
    nombre: str
    nit: str | None
    tiene_convenio: bool
    activo: bool

    model_config = ConfigDict(from_attributes=True)


class AseguradoraCreate(BaseModel):
    """WHY: catálogo administrado desde Parametrización — no se crea "al vuelo"."""

    nombre: str = Field(..., min_length=1, max_length=150)
    nit: str | None = Field(None, max_length=50)
    tiene_convenio: bool = False


class AseguradoraUpdate(BaseModel):
    nombre: str | None = Field(None, min_length=1, max_length=150)
    nit: str | None = Field(None, max_length=50)
    tiene_convenio: bool | None = None
    activo: bool | None = None


class TipoRelacionResponse(BaseModel):
    id: uuid.UUID
    codigo: str
    nombre: str

    model_config = ConfigDict(from_attributes=True)


# ── Peritos — administrados desde Parametrización, anidados bajo Aseguradora ─

class PeritoResponse(BaseModel):
    id: uuid.UUID
    nombre: str
    email: str
    telefono: str
    aseguradora_id: uuid.UUID
    activo: bool

    model_config = ConfigDict(from_attributes=True)


class PeritoCreate(BaseModel):
    """WHY: aseguradora_id viene de la URL (recurso anidado), no del body."""

    nombre: str = Field(..., min_length=1, max_length=150)
    email: EmailStr = Field(..., description="Correo de contacto del perito")
    telefono: str = Field(..., min_length=3, max_length=30)


class PeritoUpdate(BaseModel):
    nombre: str | None = Field(None, min_length=1, max_length=150)
    email: EmailStr | None = None
    telefono: str | None = Field(None, min_length=3, max_length=30)
    activo: bool | None = None
