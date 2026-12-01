"""
src/services/vehiculo_ocr.py

WHY: Extrae datos del vehículo desde una foto de la tarjeta de propiedad
     usando Claude Vision (pedido explícito del usuario). Separado de
     services/ai_agents.py a propósito: ese módulo orquesta los 5 agentes
     de texto A1-A5 con sus propios prompts ya afinados — mezclar una
     llamada con contenido de imagen ahí arriesgaba romper ese flujo.
     El resultado SIEMPRE se devuelve para revisión humana, nunca se
     guarda automáticamente (ver api/vehiculo_ocr.py).

Responsabilidad única: llamar a Claude Vision y parsear la respuesta.
NO hace: validar contra el catálogo de marcas/líneas ni guardar nada.
"""

from __future__ import annotations

import base64
import json
import logging
import re

import httpx

from src.core.config import get_settings
from src.schemas.vehiculo_ocr import TarjetaPropiedadExtraida

logger = logging.getLogger(__name__)
settings = get_settings()

MEDIA_TYPES_PERMITIDOS = {"image/jpeg", "image/png", "image/webp"}

# WHY: clase_vehiculo/tipo_carroceria/combustible pasaron a catálogos
# administrados desde Parametrización (ya no hay una lista fija validada en
# schemas/vehiculos.py) — estos ejemplos solo sesgan la extracción de texto
# libre de Claude Vision; el resultado sigue siendo texto que el frontend
# intenta calzar contra el catálogo real, nunca se valida aquí.
_EJEMPLOS_CLASE_VEHICULO = {"automovil", "camioneta", "motocicleta", "camion", "bus"}
_EJEMPLOS_TIPO_CARROCERIA = {"sedan", "hatchback", "suv", "pickup", "furgon", "coupe"}
_EJEMPLOS_COMBUSTIBLE = {"gasolina", "diesel", "hibrido", "electrico", "gas", "otro"}


def detectar_media_type(contenido: bytes) -> str | None:
    """
    WHY: el Content-Type que manda el navegador no es confiable — algunas
    cámaras de celular (sobre todo Android) suben la foto con Content-Type
    vacío, lo que antes rechazaba fotos válidas con 400. Se detecta el
    formato real por los primeros bytes del archivo (firma/magic number),
    ignorando lo que haya dicho el navegador.
    """
    if contenido.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if contenido.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if contenido[:4] == b"RIFF" and contenido[8:12] == b"WEBP":
        return "image/webp"
    return None

_SYSTEM_PROMPT = f"""Eres un asistente que lee tarjetas de propiedad de vehículos
colombianas a partir de una foto y extrae los datos en JSON estricto.

Responde ÚNICAMENTE con un objeto JSON (sin texto adicional, sin markdown) con
estas claves — usa null si un dato no es legible o no aparece en la foto:

{{
  "placa": string|null,
  "vin": string|null (número de chasis),
  "motor": string|null (número de motor),
  "marca": string|null,
  "linea": string|null (línea o modelo),
  "color": string|null,
  "anio": number|null (año modelo),
  "clase_vehiculo": string|null (preferiblemente uno de: {', '.join(sorted(_EJEMPLOS_CLASE_VEHICULO))}),
  "tipo_carroceria": string|null (preferiblemente uno de: {', '.join(sorted(_EJEMPLOS_TIPO_CARROCERIA))}),
  "combustible": string|null (preferiblemente uno de: {', '.join(sorted(_EJEMPLOS_COMBUSTIBLE))}),
  "cilindrada": string|null,
  "fecha_matricula": string|null (formato AAAA-MM-DD si es legible),
  "campos_no_detectados": string[] (nombres de los campos de arriba que no pudiste leer con confianza)
}}

No inventes valores. Si no estás seguro de un campo, ponlo en null y agrégalo
a campos_no_detectados."""


def _extraer_json(texto: str) -> str:
    """
    WHY: pese a la instrucción de responder SOLO JSON, Claude a veces
    envuelve la respuesta en fences ```json ... ``` y/o agrega una nota
    aclaratoria antes o después (ej. cuando la foto no es una tarjeta de
    propiedad) — se extrae el bloque {...} más externo para tolerarlo.
    """
    fence = re.search(r"```(?:json)?\s*(\{.*\})\s*```", texto, re.DOTALL)
    if fence:
        return fence.group(1)
    inicio, fin = texto.find("{"), texto.rfind("}")
    if inicio != -1 and fin > inicio:
        return texto[inicio : fin + 1]
    return texto


async def extraer_datos_tarjeta_propiedad(
    imagen_bytes: bytes, media_type: str
) -> TarjetaPropiedadExtraida:
    """
    WHY: El usuario sube/toma la foto en el formulario de registro; esto
         devuelve un borrador para precargar el formulario — el asesor
         siempre revisa y confirma antes de guardar el vehículo.
    """
    api_key = settings.ANTHROPIC_API_KEY
    if not api_key:
        raise ValueError(
            "La extracción por IA no está disponible — falta configurar ANTHROPIC_API_KEY"
        )
    if media_type not in MEDIA_TYPES_PERMITIDOS:
        raise ValueError(f"Formato de imagen no soportado: {media_type}")

    imagen_b64 = base64.b64encode(imagen_bytes).decode("ascii")

    payload = {
        "model": "claude-sonnet-4-6",
        "max_tokens": 1000,
        "temperature": 0,
        "system": _SYSTEM_PROMPT,
        "messages": [
            {
                "role": "user",
                "content": [
                    {
                        "type": "image",
                        "source": {"type": "base64", "media_type": media_type, "data": imagen_b64},
                    },
                    {"type": "text", "text": "Extrae los datos de esta tarjeta de propiedad."},
                ],
            }
        ],
    }
    headers = {
        "Content-Type": "application/json",
        "x-api-key": api_key,
        "anthropic-version": "2023-06-01",
    }

    async with httpx.AsyncClient() as client:
        response = await client.post(
            "https://api.anthropic.com/v1/messages", json=payload, headers=headers, timeout=45.0
        )

    if response.status_code != 200:
        logger.error("Claude Vision error %s: %s", response.status_code, response.text)
        raise ValueError(f"Error del servicio de IA ({response.status_code})")

    data = response.json()
    texto = data["content"][0]["text"] if data.get("content") else "{}"
    try:
        extraido = json.loads(texto)
    except json.JSONDecodeError:
        try:
            extraido = json.loads(_extraer_json(texto))
        except json.JSONDecodeError:
            logger.error("Claude Vision devolvió JSON inválido: %s", texto)
            raise ValueError("No se pudo interpretar la respuesta de la IA — intente con otra foto")

    return TarjetaPropiedadExtraida.model_validate(extraido)
