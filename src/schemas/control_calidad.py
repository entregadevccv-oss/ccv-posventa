"""
src/schemas/control_calidad.py

WHY: Schemas Pydantic del Documento 6 — Control de Calidad en Reparación.

Responsabilidad única: validación y serialización del checklist de control
de calidad. NO hace: lógica de negocio (ver services/control_calidad.py).
"""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from src.models.control_calidad import GRUPOS_CONTROL_CALIDAD, ITEMS_CONTROL_CALIDAD, RESULTADOS_CONTROL_CALIDAD

# WHY: labels en español para el PDF y el frontend — mismo criterio que
# LABEL_ACCESORIO en schemas/recepcion.py, un solo lugar para no
# desincronizar entre backend/frontend/PDF.
LABEL_GRUPO_CONTROL_CALIDAD = {
    "instrumentos": "Instrumentos",
    "luces": "Luces",
    "puertas": "Puertas",
    "prueba_ruta": "Prueba de ruta",
}

LABEL_ITEM_CONTROL_CALIDAD = {
    # instrumentos
    "facilidad_encendido": "Facilidad encendido vehículo",
    "velocimetro": "Velocímetro",
    "tacometro": "Tacómetro",
    "testigo_motor": "Testigo motor",
    "nivel_combustible": "Nivel combustible",
    "otros_testigos": "Otros testigos",
    "reloj": "Reloj",
    "ventilacion_calefaccion": "Ventilación / calefacción",
    "aire_acondicionado": "Aire acondicionado",
    "pito": "Pito",
    "plumillas_delanteras": "Plumillas delanteras",
    "plumillas_traseras": "Plumillas traseras",
    "espejos_retrovisores": "Espejos retrovisores",
    "alarma": "Alarma",
    # luces
    "internas": "Internas",
    "luces_altas": "Luces altas",
    "luces_medias": "Luces medias",
    "freno": "Freno",
    "reversa": "Reversa",
    "cocuyos": "Cocuyos",
    "direccionales": "Direccionales",
    "placa": "Placa",
    "antiniebla": "Antiniebla",
    "guantera_luz_techo_baul": "Guantera, luz techo, baúl",
    # puertas
    "puertas_capot_baul": "Puertas, capot, baúl",
    "cerraduras": "Cerraduras",
    "llaves": "Llaves",
    "debajo_capot": "Debajo de capot",
    "nivel_aceite_motor": "Nivel de aceite motor",
    "nivel_frenos": "Nivel de frenos",
    "nivel_refrigerante": "Nivel refrigerante",
    "nivel_hidraulico": "Nivel hidráulico",
    "bateria": "Batería",
    "tanque_limpiabrisas": "Tanque limpiabrisas",
    "correas_tension": "Correas (tensión)",
    "caja_mecanica": "Caja mecánica",
    "bajo_carroceria": "Bajo carrocería",
    "guardapolvos_direccion": "Guardapolvos dirección",
    "guardapolvos_rotulas": "Guardapolvos rótulas",
    "guardapolvos_ejes": "Guardapolvos ejes",
    "pastillas_freno": "Pastillas freno",
    "sistema_escape": "Sistema escape",
    "amortiguadores": "Amortiguadores",
    "presion_llantas": "Presión de llantas",
    "presion_llanta_repuesto": "Presión (inc. repuesto)",
    "desgaste_ruedas": "Desgaste ruedas",
    "presentacion_general": "Presentación general",
    "limpieza_interior": "Limpieza interior",
    "limpieza_exterior": "Limpieza exterior",
    # prueba_ruta
    "cambios_marcha_vehiculo_parado": "Cambios marcha adelante/atrás (vehículo parado)",
    "cambios_marcha_vehiculo_movimiento": "Cambios marcha adelante/atrás (vehículo en movimiento)",
    "rendimiento_poder_aceleracion": "Rendimiento / poder de aceleración",
    "temperatura_motor": "Temperatura motor",
    "funcionamiento_en_caliente": "Funcionamiento en caliente",
    "funcionamiento_velocidad_estable": "Funcionamiento a velocidad estable",
    "estabilidad_linea_recta": "Estabilidad en línea recta",
    "estabilidad_aceleracion": "Estabilidad en aceleración",
    "estabilidad_desaceleracion": "Estabilidad en desaceleración",
    "estabilidad_retroceso": "Estabilidad en retroceso",
    "comportamiento_pedal_freno": "Comportamiento pedal de freno",
    "comportamiento_freno_parqueo": "Comportamiento freno de parqueo",
    "especificacion_ruidos": "Especificación de ruidos",
}


class ControlCalidadItemInput(BaseModel):
    grupo: str = Field(..., description=f"Uno de: {', '.join(GRUPOS_CONTROL_CALIDAD)}")
    item: str = Field(..., description="Clave canónica del ítem — ver ITEMS_CONTROL_CALIDAD")
    resultado: str | None = Field(None, description=f"Uno de: {', '.join(RESULTADOS_CONTROL_CALIDAD)}")

    @field_validator("grupo")
    @classmethod
    def validar_grupo(cls, v: str) -> str:
        if v not in GRUPOS_CONTROL_CALIDAD:
            raise ValueError(f"grupo debe ser uno de: {', '.join(GRUPOS_CONTROL_CALIDAD)}")
        return v

    @field_validator("resultado")
    @classmethod
    def validar_resultado(cls, v: str | None) -> str | None:
        if v is not None and v not in RESULTADOS_CONTROL_CALIDAD:
            raise ValueError(f"resultado debe ser uno de: {', '.join(RESULTADOS_CONTROL_CALIDAD)}")
        return v

    @model_validator(mode="after")
    def validar_item_pertenece_al_grupo(self) -> ControlCalidadItemInput:
        """WHY: el item debe pertenecer al grupo indicado — un 'velocimetro'
        no puede reportarse bajo el grupo 'luces', por ejemplo."""
        validos = ITEMS_CONTROL_CALIDAD.get(self.grupo, ())
        if self.item not in validos:
            raise ValueError(f"'{self.item}' no es un ítem válido del grupo '{self.grupo}'")
        return self


class ControlCalidadCreate(BaseModel):
    """Schema para registrar/reemplazar el control de calidad de una orden."""

    numero_incidentes_reportados: int | None = Field(None, ge=0)
    numero_incidentes_resueltos: int | None = Field(None, ge=0)
    requiere_retrabajo: bool | None = None
    trabajos_pendientes_inmediato: str | None = None
    trabajos_pendientes_de_ser_posible: str | None = None
    trabajos_pendientes_a_prever: str | None = None
    items: list[ControlCalidadItemInput] = Field(
        default_factory=list,
        description="Checklist completo — reemplaza la lista completa en cada registro",
    )


class ControlCalidadItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    grupo: str
    item: str
    resultado: str | None


class ControlCalidadResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    orden_id: uuid.UUID
    numero_incidentes_reportados: int | None
    numero_incidentes_resueltos: int | None
    requiere_retrabajo: bool | None
    trabajos_pendientes_inmediato: str | None
    trabajos_pendientes_de_ser_posible: str | None
    trabajos_pendientes_a_prever: str | None
    items: list[ControlCalidadItemResponse]
    created_at: datetime
