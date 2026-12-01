"""
src/schemas/vehiculo_ocr.py

WHY: Schema de salida de la extracción de datos de la foto de la tarjeta
     de propiedad (Claude Vision). Todos los campos son opcionales — el
     OCR puede no leer todo con confianza; el usuario SIEMPRE revisa y
     confirma en el formulario antes de guardar (nunca se auto-guarda).

Responsabilidad única: forma de los datos extraídos.
NO hace: la extracción en sí (ver services/vehiculo_ocr.py).
"""

from __future__ import annotations

from pydantic import BaseModel, Field


class TarjetaPropiedadExtraida(BaseModel):
    placa: str | None = None
    vin: str | None = Field(None, description="Número de chasis/VIN")
    motor: str | None = None
    marca: str | None = None
    linea: str | None = Field(None, description="Línea o modelo del vehículo")
    color: str | None = None
    anio: int | None = Field(None, description="Año modelo")
    clase_vehiculo: str | None = Field(
        None, description="automovil | camioneta | motocicleta | camion | bus"
    )
    tipo_carroceria: str | None = Field(
        None, description="sedan | hatchback | suv | pickup | furgon | coupe"
    )
    combustible: str | None = Field(None, description="gasolina | diesel | hibrido | electrico | gas")
    cilindrada: str | None = None
    fecha_matricula: str | None = Field(None, description="Fecha de matrícula, formato AAAA-MM-DD si es legible")
    campos_no_detectados: list[str] = Field(
        default_factory=list, description="Campos que el modelo no pudo leer con confianza"
    )
