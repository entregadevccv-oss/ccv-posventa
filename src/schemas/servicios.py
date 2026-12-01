"""
src/schemas/servicios.py

WHY: Schemas de Pydantic para operaciones CRUD de servicios del taller.
     Validación de entrada y formato de salida para APIs de servicios.

Responsabilidad única: validación y serialización de datos de servicios.
NO hace: lógica de negocio, operaciones de base de datos.
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class ServicioBase(BaseModel):
    """Campos base del servicio.

    WHY: codigo_servicio NO vive aqui — se genera automaticamente y de
         forma consecutiva en ServicioService.create_servicio (formato
         SRV-0001, SRV-0002...), el usuario nunca lo escribe. Por eso
         ServicioCreate (que hereda de esta clase) no lo expone, y
         ServicioResponse lo declara aparte, solo de lectura.
    """

    nombre: str = Field(..., min_length=2, max_length=255, description="Nombre del servicio")
    descripcion: str = Field(..., min_length=5, description="Descripción detallada del servicio")
    categoria: str = Field(..., min_length=2, max_length=100, description="Categoría del servicio")
    subcategoria: str | None = Field(None, max_length=100, description="Subcategoría específica")
    precio_mano_obra: Decimal = Field(..., ge=0, description="Precio de mano de obra del servicio")
    precio_por_hora: bool = Field(default=False, description="Si se cobra por hora o precio fijo")
    tiempo_estimado_horas: Decimal = Field(..., gt=0, description="Tiempo estimado en horas")
    tiempo_minimo_horas: Decimal | None = Field(None, gt=0, description="Tiempo mínimo a cobrar")
    nivel_complejidad: str = Field(default="medio", max_length=20, description="Nivel de complejidad (bajo, medio, alto, especializado)")
    especialidad_requerida: str | None = Field(None, max_length=100, description="Especialidad técnica requerida")
    herramientas_especiales: str | None = Field(None, description="Herramientas especiales requeridas")
    activo: bool = Field(default=True, description="Servicio activo y disponible")
    requiere_cita: bool = Field(default=True, description="Si requiere programar cita previa")
    disponible_walk_in: bool = Field(default=False, description="Disponible para clientes sin cita")
    es_mantenimiento_preventivo: bool = Field(default=False, description="Es parte del mantenimiento preventivo")
    intervalo_km: int | None = Field(None, gt=0, description="Intervalo en kilómetros para mantenimiento")
    intervalo_meses: int | None = Field(None, gt=0, description="Intervalo en meses para mantenimiento")
    garantia_dias: int | None = Field(None, gt=0, description="Días de garantía del servicio")
    garantia_km: int | None = Field(None, gt=0, description="Kilómetros de garantía del servicio")

    @field_validator("nivel_complejidad", mode="before")
    @classmethod
    def validate_nivel_complejidad(cls, v: str) -> str:
        """Validar nivel de complejidad."""
        if isinstance(v, str):
            v = v.strip().lower()
            niveles_permitidos = {"bajo", "medio", "alto", "especializado"}
            if v not in niveles_permitidos:
                raise ValueError(f"nivel_complejidad debe ser uno de: {', '.join(niveles_permitidos)}")
        return v


class ServicioCreate(ServicioBase):
    """Schema para crear servicio."""
    pass


class ServicioUpdate(BaseModel):
    """Schema para actualizar servicio (todos los campos opcionales)."""

    nombre: str | None = None
    descripcion: str | None = None
    categoria: str | None = None
    subcategoria: str | None = None
    precio_mano_obra: Decimal | None = Field(None, ge=0)
    precio_por_hora: bool | None = None
    tiempo_estimado_horas: Decimal | None = Field(None, gt=0)
    tiempo_minimo_horas: Decimal | None = Field(None, gt=0)
    nivel_complejidad: str | None = None
    especialidad_requerida: str | None = None
    herramientas_especiales: str | None = None
    activo: bool | None = None
    requiere_cita: bool | None = None
    disponible_walk_in: bool | None = None
    es_mantenimiento_preventivo: bool | None = None
    intervalo_km: int | None = Field(None, gt=0)
    intervalo_meses: int | None = Field(None, gt=0)
    garantia_dias: int | None = Field(None, gt=0)
    garantia_km: int | None = Field(None, gt=0)


class ServicioResponse(ServicioBase):
    """Schema de respuesta con datos completos del servicio."""

    id: str
    codigo_servicio: str
    precio_total_estimado: Decimal
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ServicioListItem(BaseModel):
    """Schema para listado de servicios (campos resumidos)."""

    id: str
    codigo_servicio: str
    nombre: str
    categoria: str
    precio_mano_obra: Decimal
    precio_por_hora: bool
    tiempo_estimado_horas: Decimal
    activo: bool
    es_mantenimiento_preventivo: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
