"""
src/api/ai.py

WHY: Endpoints REST para los 3 agentes de IA del taller.
     — A1 Cliente: interpretar mensajes WhatsApp, estructurar recepción
     — A2 Comercial: cotizar servicios, validar descuentos
     — A3 Diagnóstico: diagnóstico inicial, complementario, inspección vehicular
     Los endpoints de inventario, eficiencia y recomendaciones se migraron a n8n.

Responsabilidad única: endpoints HTTP para servicios de IA.
NO hace: lógica de IA (usa services/), llamadas directas a APIs.
"""

from __future__ import annotations

import json
import logging
import uuid
from typing import Annotated, Any, Dict, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import Response
from sqlalchemy import or_
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.database import get_db
from src.core.security import get_current_user
from src.schemas.ai import (
    # ── Base AIResponse del schema ──
    AIResponse as SchemaAIResponse,
)
from src.schemas.ai import (
    # ── Shared ──
    ClienteInterpretarRequest,
    ClienteInterpretarResponse,
    ClienteRecepcionRequest,
    ClienteRecepcionResponse,
    # ── A2: Comercial ──
    ComercialCotizarRequest,
    ComercialCotizarResponse,
    ComercialDescuentoRequest,
    ComercialDescuentoResponse,
    DiagnosticoComplementarioRequest,
    DiagnosticoComplementarioResponse,
    # ── A3: Diagnóstico (activos) ──
    DiagnosticoRequest,
    DiagnosticoResponse,
    # ── Deprecated (Fase 5 cleanup) ──
    InspeccionVehiculoRequest,
    InspeccionVehiculoResponse,
)
from src.schemas.common import ResponseEnvelope
from src.services.ai_agents import TallerAIAgentService
from src.services.vehiculos import VehiculoService

router = APIRouter()
ai_service = TallerAIAgentService()
logger = logging.getLogger(__name__)


def _to_schema_ai_response(ai_response) -> SchemaAIResponse:
    """WHY: Convertir AIResponse del servicio al schema de API."""
    return SchemaAIResponse(
        success=ai_response.success,
        content=ai_response.content,
        agent_used=ai_response.agent_used,
        processing_time_ms=ai_response.processing_time_ms,
        confidence=ai_response.confidence,
        metadata=ai_response.metadata,
    )


# ═══════════════════════════════════════════════════════════════
# Helpers: parseo robusto de respuestas JSON de IA
# ═══════════════════════════════════════════════════════════════

def _extract_json_from_content(content: str, agent_type: str = "unknown") -> Optional[Dict[str, Any]]:
    """
    WHY: Extraer JSON de respuestas de IA que pueden contener texto adicional.
         Los agentes a veces devuelven explicación + JSON o JSON + comentarios.
         Incluye logging detallado para debugging y métricas.
    """
    if not content:
        logger.warning(f"Agent {agent_type}: Empty content received")
        return None

    content_preview = content[:100].replace('\n', '\\n')
    logger.debug(f"Agent {agent_type}: Attempting to parse content: {content_preview}...")

    import re

    # Estrategia 1: Buscar bloques JSON entre ```json y ```
    json_match = re.search(r'```(?:json)?\s*(\{.*?\})\s*```', content, re.DOTALL)
    if json_match:
        try:
            parsed = json.loads(json_match.group(1))
            logger.info(f"Agent {agent_type}: Successfully parsed JSON from markdown block")
            return parsed
        except json.JSONDecodeError as e:
            logger.warning(f"Agent {agent_type}: Failed to parse JSON from markdown block: {e}")

    # Estrategia 2: Buscar el JSON más grande y bien formado
    json_matches = re.findall(r'(\{(?:[^{}]|{[^}]*})*\})', content, re.DOTALL)
    for i, json_str in enumerate(json_matches):
        try:
            parsed = json.loads(json_str)
            logger.info(f"Agent {agent_type}: Successfully parsed JSON candidate #{i+1}")
            return parsed
        except json.JSONDecodeError:
            continue

    # Estrategia 3: Buscar JSON que puede tener líneas de explicación mezcladas
    # Buscar líneas que empiecen con espacio o que contengan ": "
    json_lines = []
    for line in content.split('\n'):
        line = line.strip()
        if (line.startswith('{') or line.startswith('}') or
            line.startswith('"') or ': ' in line or
            line.startswith('[') or line.startswith(']') or
            line.endswith(',') or line in ('', '}', '{')):
            json_lines.append(line)

    if json_lines:
        try:
            json_candidate = '\n'.join(json_lines)
            parsed = json.loads(json_candidate)
            logger.info(f"Agent {agent_type}: Successfully parsed JSON from filtered lines")
            return parsed
        except json.JSONDecodeError:
            pass

    # Estrategia 4: Intentar parsear todo el contenido como JSON
    try:
        parsed = json.loads(content.strip())
        logger.info(f"Agent {agent_type}: Successfully parsed entire content as JSON")
        return parsed
    except json.JSONDecodeError as e:
        logger.error(f"Agent {agent_type}: All JSON parsing strategies failed. "
                    f"Content length: {len(content)}, Error: {e}")

        # WHY: Log a sample of the content for debugging purposes
        sample = content[:200] if len(content) > 200 else content
        logger.debug(f"Agent {agent_type}: Content sample: {repr(sample)}")

        return None


def _validate_agent_response_schema(data: Dict[str, Any], agent_type: str) -> bool:
    """
    WHY: Validar que la respuesta JSON del agente tenga la estructura esperada.
         Ayuda a detectar casos donde la IA responde JSON válido pero con formato incorrecto.
    """
    if not isinstance(data, dict):
        logger.warning(f"Agent {agent_type}: Response is not a dictionary")
        return False

    # WHY: Definir campos obligatorios por agente
    required_fields = {
        "cliente": ["cliente", "solicitud"],
        "comercial": ["servicios", "productos", "totales"],
        "diagnostico": ["encabezado", "plan_diagnostico"],
        "inspeccion": ["vehiculo_info", "inspeccion_visual"],
        "complementario": ["reevaluacion", "hipotesis_complementarias"]
    }

    agent_required = required_fields.get(agent_type, [])

    missing_fields = []
    for field in agent_required:
        if field not in data:
            missing_fields.append(field)

    if missing_fields:
        logger.warning(f"Agent {agent_type}: Missing required fields: {missing_fields}")
        return False

    # WHY: Validaciones específicas por tipo de agente
    if agent_type == "comercial":
        totales = data.get("totales", {})
        if not isinstance(totales.get("total_cop"), (int, float)):
            logger.warning(f"Agent {agent_type}: Invalid total_cop in totales")
            return False

    elif agent_type == "diagnostico":
        plan = data.get("plan_diagnostico", [])
        if not isinstance(plan, list) or len(plan) == 0:
            logger.warning(f"Agent {agent_type}: Empty or invalid plan_diagnostico")
            return False

    logger.info(f"Agent {agent_type}: Response schema validation passed")
    return True


# WHY: el prompt de A1 instruye al modelo a devolver intencion/sentimiento en
# MAYÚSCULAS (ej. "AGENDAR_CITA") pero ClienteInterpretarResponse solo acepta
# minúsculas (Literal) — sin normalizar acá, cualquier respuesta real del
# modelo rompía la validación Pydantic con un 500. Nunca se detectó porque no
# había tests que ejercitaran esta función contra una respuesta con ese casing.
_INTENCIONES_VALIDAS = {
    "agendar_cita", "reprogramar_cita", "cancelar_cita", "confirmar_cita",
    "consultar_estado", "queja", "cotizacion", "urgencia_critica", "general",
}
_SENTIMIENTOS_VALIDOS = {"positivo", "neutral", "negativo", "critico"}


def _normalizar_enum(valor: Any, permitidos: set[str], default: str) -> str:
    """WHY: normaliza casing/espacios y cae a un default seguro si el modelo
    devuelve un valor fuera del enum esperado (typo, categoría inventada, etc.)."""
    if isinstance(valor, str) and valor.strip().lower() in permitidos:
        return valor.strip().lower()
    return default


def _parse_a1_response(ai_response) -> Dict[str, Any]:
    """
    WHY: Parsear respuesta JSON del Agente A1 (cliente).
         Fallback a valores por defecto si no se puede extraer JSON.
    """
    json_data = _extract_json_from_content(ai_response.content, "cliente")

    if json_data and _validate_agent_response_schema(json_data, "cliente"):
        try:
            # Extraer del JSON estructurado que devuelve A1
            cliente_data = json_data.get("cliente", {})
            solicitud_data = json_data.get("solicitud", {})

            intencion = _normalizar_enum(
                solicitud_data.get("intencion"), _INTENCIONES_VALIDAS, "general"
            )
            sentimiento = _normalizar_enum(
                solicitud_data.get("sentimiento"), _SENTIMIENTOS_VALIDOS, "neutral"
            )

            result = {
                "intencion": intencion,
                "entidades": {
                    "nombre": cliente_data.get("nombre", ""),
                    "placa": cliente_data.get("placa", ""),
                    "telefono": cliente_data.get("telefono", ""),
                    "fecha_deseada": solicitud_data.get("fecha_deseada"),
                    "hora_deseada": solicitud_data.get("hora_deseada"),
                    "servicio_solicitado": solicitud_data.get("servicio_solicitado"),
                },
                "sentimiento": sentimiento,
                "requiere_respuesta_urgente": (
                    solicitud_data.get("urgencia") == "alta" or intencion == "urgencia_critica"
                ),
            }

            logger.info(f"A1 parsing successful: intencion={result['intencion']}, "
                       f"sentimiento={result['sentimiento']}")
            return result

        except Exception as e:
            logger.error(f"Error parsing A1 JSON after validation: {e}, using defaults")

    # Fallback: usar defaults si no se puede parsear
    logger.warning("A1 falling back to default values due to parsing failure")
    return {
        "intencion": "general",
        "entidades": {},
        "sentimiento": "neutral",
        "requiere_respuesta_urgente": False,
    }


def _parse_a2_response(ai_response) -> Dict[str, Any]:
    """
    WHY: Parsear respuesta JSON del Agente A2 (comercial).
         Extraer presupuesto estructurado o usar defaults.
    """
    json_data = _extract_json_from_content(ai_response.content, "comercial")

    if json_data and _validate_agent_response_schema(json_data, "comercial"):
        try:
            totales = json_data.get("totales", {})
            servicios = json_data.get("servicios", [])
            productos = json_data.get("productos", [])

            # Construir líneas del presupuesto
            lineas = []
            for servicio in servicios:
                lineas.append({
                    "tipo": "servicio",
                    "descripcion": servicio.get("nombre", ""),
                    "cantidad": 1,
                    "precio_unitario": servicio.get("precio_mo_cop", 0),
                    "subtotal": servicio.get("precio_mo_cop", 0),
                })

            for producto in productos:
                lineas.append({
                    "tipo": "producto",
                    "descripcion": f"{producto.get('marca', '')} {producto.get('nombre', '')}".strip(),
                    "cantidad": producto.get("cantidad", 1),
                    "precio_unitario": producto.get("precio_unit_cop", 0),
                    "subtotal": producto.get("subtotal_cop", 0),
                })

            result = {
                "lineas": lineas,
                "subtotal": totales.get("mano_obra_cop", 0) + totales.get("repuestos_sin_iva_cop", 0),
                "total": totales.get("total_cop", 0),
                "tiempo_estimado_horas": totales.get("tiempo_estimado_horas", 1.0),
            }

            logger.info(f"A2 parsing successful: {len(lineas)} lineas, total=${result['total']:,.0f}")
            return result

        except Exception as e:
            logger.error(f"Error parsing A2 JSON after validation: {e}, using defaults")

    # Fallback: presupuesto vacío
    logger.warning("A2 falling back to empty quote due to parsing failure")
    return {
        "lineas": [],
        "subtotal": 0.0,
        "total": 0.0,
        "tiempo_estimado_horas": 1.0,
    }


def _parse_a3_response(ai_response) -> Dict[str, Any]:
    """
    WHY: Parsear respuesta JSON del Agente A3 (diagnóstico).
         Extraer ficha técnica estructurada o usar defaults.
    """
    json_data = _extract_json_from_content(ai_response.content, "diagnostico")

    if json_data and _validate_agent_response_schema(json_data, "diagnostico"):
        try:
            plan_diagnostico = json_data.get("plan_diagnostico", [])

            pasos = []
            herramientas = set()

            for paso in plan_diagnostico:
                pasos.append(paso.get("accion", ""))
                if paso.get("herramienta"):
                    herramientas.add(paso.get("herramienta"))

            # Determinar nivel de urgencia por criticidad
            criticidad = json_data.get("encabezado", {}).get("nivel_criticidad", "PREVENTIVO")
            nivel_urgencia = "critico" if criticidad == "CRÍTICO" else "normal"

            result = {
                "pasos_recomendados": pasos or ["Inspección visual", "Diagnóstico con scanner"],
                "herramientas_necesarias": list(herramientas) or ["Scanner OBD-II"],
                "tiempo_estimado_horas": 1.0,
                "nivel_urgencia": nivel_urgencia,
            }

            logger.info(f"A3 parsing successful: {len(pasos)} pasos, criticidad={criticidad}")
            return result

        except Exception as e:
            logger.error(f"Error parsing A3 JSON after validation: {e}, using defaults")

    # Fallback: diagnóstico básico
    logger.warning("A3 falling back to basic diagnosis due to parsing failure")
    return {
        "pasos_recomendados": ["Inspección visual", "Diagnóstico con scanner"],
        "herramientas_necesarias": ["Scanner OBD-II"],
        "tiempo_estimado_horas": 1.0,
        "nivel_urgencia": "normal",
    }


def _parse_a4_response(ai_response) -> Dict[str, Any]:
    """
    WHY: Parsear respuesta JSON del Agente A4 (inspección vehicular).
         Extraer checklist estructurado o usar defaults.
    """
    json_data = _extract_json_from_content(ai_response.content, "inspeccion")

    if json_data and _validate_agent_response_schema(json_data, "inspeccion"):
        try:
            inspeccion_visual = json_data.get("inspeccion_visual", [])

            # Construir checklist plano desde la estructura por categorías
            checklist = []
            for categoria in inspeccion_visual:
                for item in categoria.get("items", []):
                    checklist.append({
                        "categoria": categoria.get("categoria", "GENERAL"),
                        "punto": item.get("punto_inspeccion", ""),
                        "como_evaluar": item.get("como_evaluar", ""),
                        "critico": item.get("critico", False),
                    })

            # Determinar nivel de riesgo basado en items críticos
            items_criticos = sum(1 for item in checklist if item.get("critico", False))
            if items_criticos >= 5:
                nivel_riesgo = "alto"
            elif items_criticos >= 3:
                nivel_riesgo = "medio"
            else:
                nivel_riesgo = "bajo"

            result = {
                "checklist": checklist,
                "nivel_riesgo": nivel_riesgo,
            }

            logger.info(f"A4 parsing successful: {len(checklist)} items, "
                       f"{items_criticos} críticos, riesgo={nivel_riesgo}")
            return result

        except Exception as e:
            logger.error(f"Error parsing A4 JSON after validation: {e}, using defaults")

    # Fallback: checklist básico
    logger.warning("A4 falling back to basic checklist due to parsing failure")
    return {
        "checklist": [
            {"categoria": "EXTERIOR", "punto": "Estado general de carrocería", "como_evaluar": "Inspección visual", "critico": False},
            {"categoria": "MOTOR", "punto": "Niveles de fluidos", "como_evaluar": "Verificación directa", "critico": True},
            {"categoria": "INTERIOR", "punto": "Luces de advertencia en tablero", "como_evaluar": "Encender vehículo", "critico": True},
        ],
        "nivel_riesgo": "medio",
    }


def _extract_search_keywords(text: str) -> list[str]:
    """
    WHY: Extraer keywords relevantes de síntomas/diagnósticos para filtrar catálogo.
         Filtra palabras comunes y mantiene términos técnicos importantes.
    """
    if not text:
        return []

    # WHY: Normalizar texto removiendo caracteres especiales
    import re
    cleaned = re.sub(r'[^\w\s]', ' ', text.lower())
    words = cleaned.split()

    # WHY: Filtrar palabras comunes que no aportan al filtrado
    stop_words = {
        # Palabras comunes españolas
        'el', 'la', 'de', 'en', 'un', 'es', 'se', 'no', 'te', 'lo', 'le', 'da', 'su', 'por', 'son',
        'con', 'para', 'al', 'del', 'los', 'las', 'una', 'como', 'pero', 'sus', 'hay', 'fue',
        # Palabras genéricas del taller
        'auto', 'carro', 'vehiculo', 'vehículo', 'problema', 'falla', 'revisar', 'arreglar',
        'cambiar', 'reparar', 'servicio', 'mantenimiento', 'hace', 'está', 'tiene', 'cuando',
        'muy', 'bien', 'mal', 'poco', 'mucho', 'todo', 'nada', 'algo', 'siempre', 'nunca'
    }

    # WHY: Mantener solo palabras de 3+ caracteres que no sean stop words
    keywords = [
        word for word in words
        if len(word) >= 3 and word not in stop_words
    ]

    # WHY: Priorizar términos técnicos conocidos
    technical_terms = {
        # Sistemas del vehículo
        'motor', 'frenos', 'transmision', 'suspension', 'direccion', 'electrico',
        'aceite', 'refrigerante', 'bateria', 'alternador', 'arranque', 'filtro',
        # Síntomas comunes
        'ruido', 'vibra', 'humo', 'fuga', 'calentamiento', 'dificil', 'arrancar',
        'acelerar', 'frenar', 'vibracion', 'humo', 'goteo', 'caliente',
        # Componentes específicos
        'pastillas', 'discos', 'amortiguadores', 'bujias', 'correa', 'cadena',
        'embrague', 'diferencial', 'caja', 'radiador', 'termostato', 'sensor',
        'bomba', 'compresor', 'ventilador', 'manguera', 'rotulas', 'bujes'
    }

    # WHY: Ordenar keywords poniendo términos técnicos primero
    prioritized = []
    regular = []

    for keyword in keywords[:10]:  # Limitar a 10 keywords máximo
        if keyword in technical_terms:
            prioritized.append(keyword)
        else:
            regular.append(keyword)

    return (prioritized + regular)[:6]  # Máximo 6 keywords finales


def _parse_a5_response(ai_response) -> Dict[str, Any]:
    """
    WHY: Parsear respuesta JSON del Agente A5 (diagnóstico complementario).
         Extraer reevaluación y plan adicional o usar defaults.
    """
    json_data = _extract_json_from_content(ai_response.content, "complementario")

    if json_data and _validate_agent_response_schema(json_data, "complementario"):
        try:
            plan_diagnostico = json_data.get("plan_diagnostico_complementario", [])

            # Construir pasos de verificación desde el plan
            pasos_verificacion = []
            for paso in plan_diagnostico:
                pasos_verificacion.append(
                    f"Paso {paso.get('paso', 0)}: {paso.get('accion_especifica', '')}"
                )

            # Extraer diagnósticos adicionales desde hipótesis
            hipotesis = json_data.get("hipotesis_complementarias", [])
            diagnosticos_adicionales = [
                f"{h.get('causa_probable', '')} (Probabilidad: {h.get('probabilidad', 'media')})"
                for h in hipotesis[:3]  # Top 3 hipótesis
            ]

            result = {
                "diagnosticos_adicionales": diagnosticos_adicionales,
                "pasos_verificacion": pasos_verificacion,
                "requiere_presupuesto_adicional": json_data.get("requiere_presupuesto_adicional", False),
            }

            logger.info(f"A5 parsing successful: {len(diagnosticos_adicionales)} diagnósticos, "
                       f"{len(pasos_verificacion)} pasos, presupuesto_adicional={result['requiere_presupuesto_adicional']}")
            return result

        except Exception as e:
            logger.error(f"Error parsing A5 JSON after validation: {e}, using defaults")

    # Fallback: diagnóstico complementario básico
    logger.warning("A5 falling back to basic complementary diagnosis due to parsing failure")
    return {
        "diagnosticos_adicionales": ["Verificar sistemas relacionados", "Revisar conexiones eléctricas"],
        "pasos_verificacion": ["Repetir diagnóstico con diferentes condiciones", "Consultar manuales técnicos"],
        "requiere_presupuesto_adicional": True,
    }


# ═══════════════════════════════════════════════════════════════
# Helper: cargar información del vehículo desde BD
# ═══════════════════════════════════════════════════════════════

async def _get_vehiculo_info(db: AsyncSession, vehiculo_id: str) -> dict:
    """WHY: Extraer info del vehículo en formato que el agente IA entiende."""
    try:
        vehiculo_uuid = uuid.UUID(vehiculo_id)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="DEBUG: ID de vehículo inválido - cambio aplicado"
        )

    vehiculo = await VehiculoService.get_by_id(db, vehiculo_uuid)

    # WHY: Si el vehículo no existe (cliente nuevo, ID ficticio), devolver datos por defecto
    #      para permitir que el agente IA funcione con información genérica.
    #      Esto evita errores 404 en consultas de diagnóstico iniciales.
    if not vehiculo:
        logger.info(f"DEBUG: Vehículo no encontrado para {vehiculo_id}, devolviendo datos por defecto")
        # Detectar si es un UUID ficticio común o un cliente realmente nuevo
        uuid_ficticio = vehiculo_id == "00000000-0000-0000-0000-000000000000"

        return {
            "marca": "No especificada" if not uuid_ficticio else "Sin registrar",
            "modelo": "No especificado",
            "año": 0,
            "kilometraje": 0,
            "combustible": "No especificado",
            "motor": "No especificado",
            "fecha_ultimo_servicio": None,
            "proximo_servicio_km": None,
            "necesita_servicio": False,
            "cliente_nuevo": True,  # Flag para el agente IA
            "requiere_registro": True,
        }

    return {
        # WHY: un vehículo de registro rápido (Fase 2, WhatsApp) puede no
        # tener marca/línea todavía — no reventar, mostrar "pendiente".
        "marca": vehiculo.marca.nombre if vehiculo.marca else "Pendiente de completar",
        "modelo": vehiculo.linea.nombre if vehiculo.linea else "Pendiente de completar",
        "año": vehiculo.año,
        "kilometraje": vehiculo.kilometraje,
        "combustible": vehiculo.combustible,
        "motor": vehiculo.motor,
        "fecha_ultimo_servicio": str(vehiculo.fecha_ultimo_servicio) if vehiculo.fecha_ultimo_servicio else None,
        "proximo_servicio_km": vehiculo.proximo_servicio_km,
        "necesita_servicio": vehiculo.necesita_servicio,
        "cliente_nuevo": False,
        "requiere_registro": False,
    }


# ═══════════════════════════════════════════════════════════════
# A1 — Agente de Atención al Cliente
# ═══════════════════════════════════════════════════════════════

@router.post("/cliente/interpretar", response_model=ResponseEnvelope[ClienteInterpretarResponse])
async def interpretar_mensaje_cliente(
    request: ClienteInterpretarRequest,
    current_user: Annotated[dict, Depends(get_current_user)],
) -> ResponseEnvelope[ClienteInterpretarResponse]:
    """
    WHY: Interpretar mensaje de WhatsApp/cliente — clasificar intención,
         extraer entidades y detectar sentimiento.
    """
    try:
        ai_response = await ai_service.interpretar_mensaje_cliente(
            mensaje=request.mensaje,
            canal=request.canal,
            historial=request.historial_contexto or None,
        )

        if not ai_response.success:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Servicio de IA no disponible"
            )

        # WHY: Parsear JSON estructurado de la respuesta del agente A1
        parsed_data = _parse_a1_response(ai_response)

        interpretar_response = ClienteInterpretarResponse(
            intencion=parsed_data["intencion"],
            entidades=parsed_data["entidades"],
            sentimiento=parsed_data["sentimiento"],
            requiere_respuesta_urgente=parsed_data["requiere_respuesta_urgente"],
            analisis=_to_schema_ai_response(ai_response),
        )

        return ResponseEnvelope(data=interpretar_response)

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error en interpretación de mensaje: {str(e)}"
        )


@router.post("/cliente/recepcion", response_model=ResponseEnvelope[ClienteRecepcionResponse])
async def recepcion_cliente(
    request: ClienteRecepcionRequest,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)]
) -> ResponseEnvelope[ClienteRecepcionResponse]:
    """
    WHY: Estructurar síntomas desde lenguaje natural del cliente en recepción.
    """
    vehiculo_info = await _get_vehiculo_info(db, request.vehiculo_id)

    try:
        ai_response = await ai_service.recepcion_cliente(
            descripcion=request.descripcion_cliente,
            vehiculo_info=vehiculo_info,
            tipo_visita=request.tipo_visita,
        )

        if not ai_response.success:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Servicio de IA no disponible"
            )

        recepcion_response = ClienteRecepcionResponse(
            sintomas_estructurados=[],
            servicios_sugeridos=[],
            preguntas_adicionales=[],
            nivel_urgencia="normal",
            analisis=_to_schema_ai_response(ai_response),
        )

        return ResponseEnvelope(data=recepcion_response)

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error en recepción con IA: {str(e)}"
        )


# ═══════════════════════════════════════════════════════════════
# A2 — Agente Comercial
# ═══════════════════════════════════════════════════════════════

@router.post("/comercial/cotizar", response_model=ResponseEnvelope[ComercialCotizarResponse])
async def cotizar_servicio_ia(
    request: ComercialCotizarRequest,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[ComercialCotizarResponse]:
    """
    WHY: Generar presupuesto con datos reales del catalogo.
         Busca productos y servicios relevantes en BD y los pasa a la IA.
    """
    try:
        from sqlalchemy import func, select
        from sqlalchemy.orm import joinedload

        from src.models.inventario_catalogos import CategoriaProducto, MarcaProducto, TipoProducto
        from src.models.productos import Producto
        from src.models.servicios import Servicio

        # WHY: Buscar productos y servicios relevantes usando filtros semánticos
        keywords = " ".join(request.diagnosticos).lower() if request.diagnosticos else ""

        # WHY: Extraer keywords importantes para filtrar catálogo
        search_terms = _extract_search_keywords(keywords)

        # Buscar servicios con filtros por keywords
        servicios_q = select(Servicio).where(
            Servicio.deleted_at.is_(None),
            Servicio.activo.is_(True)
        )

        if search_terms:
            # WHY: Buscar en múltiples campos relevantes del servicio
            search_filters = []
            for term in search_terms:
                search_filters.append(
                    func.lower(Servicio.nombre).contains(term.lower()) |
                    func.lower(Servicio.descripcion).contains(term.lower()) |
                    func.lower(Servicio.categoria).contains(term.lower())
                )

            # Combinar filtros con OR (cualquier keyword puede hacer match)
            if search_filters:
                servicios_q = servicios_q.where(or_(*search_filters))

        servicios_q = servicios_q.limit(15)  # Aumentado para mejor cobertura con filtros
        servicios_result = await db.execute(servicios_q)
        servicios_db = servicios_result.scalars().all()

        servicios_context = [
            {"id": str(s.id), "nombre": s.nombre, "descripcion": s.descripcion, "categoria": s.categoria,
             "precio_mano_obra": float(s.precio_mano_obra), "tiempo_horas": float(s.tiempo_estimado_horas),
             "requiere_diagnostico": s.requiere_diagnostico}
            for s in servicios_db[:8]  # Top 8 más relevantes
        ]

        # Buscar productos con filtros por keywords — Linea/Tipo/Marca/Categoria
        # son maestros de Parametrización (FK), se busca sobre el nombre del
        # catálogo relacionado, no una columna de texto en Producto.
        productos_q = (
            select(Producto)
            .options(
                joinedload(Producto.marca), joinedload(Producto.categoria),
                joinedload(Producto.tipo_producto),
            )
            .join(Producto.tipo_producto.of_type(TipoProducto))
            .join(Producto.marca.of_type(MarcaProducto), isouter=True)
            .join(Producto.categoria.of_type(CategoriaProducto), isouter=True)
            .where(Producto.deleted_at.is_(None))
        )

        if search_terms:
            # WHY: Buscar en múltiples campos relevantes del producto
            product_filters = []
            for term in search_terms:
                product_filters.append(
                    func.lower(Producto.descripcion).contains(term.lower()) |
                    func.lower(CategoriaProducto.nombre).contains(term.lower()) |
                    func.lower(TipoProducto.nombre).contains(term.lower()) |
                    func.lower(MarcaProducto.nombre).contains(term.lower())
                )

            if product_filters:
                productos_q = productos_q.where(or_(*product_filters))

        productos_q = productos_q.limit(20)  # Aumentado para mejor cobertura
        productos_result = await db.execute(productos_q)
        productos_db = productos_result.unique().scalars().all()

        productos_context = [
            {"id": str(p.id), "nombre": p.descripcion,
             "marca": p.marca.nombre if p.marca else None,
             "categoria": p.categoria.nombre if p.categoria else None,
             "precio_venta_cop": float(p.precio_venta), "stock": p.stock_actual, "aplica_iva": True}
            for p in productos_db[:10]  # Top 10 más relevantes
        ]

        ai_response = await ai_service.cotizar_servicio(
            orden_id=request.orden_id,
            diagnosticos=request.diagnosticos or [keywords or "Diagnostico general"],
            repuestos=productos_context,
            servicios=servicios_context,
        )

        if not ai_response.success:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Servicio de IA no disponible"
            )

        # WHY: Parsear presupuesto estructurado del agente A2
        parsed_data = _parse_a2_response(ai_response)

        cotizar_response = ComercialCotizarResponse(
            lineas=parsed_data["lineas"],
            subtotal=parsed_data["subtotal"],
            total=parsed_data["total"],
            tiempo_estimado_horas=parsed_data["tiempo_estimado_horas"],
            analisis=_to_schema_ai_response(ai_response),
        )

        return ResponseEnvelope(data=cotizar_response)

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error en cotizacion con IA: {str(e)}"
        )


@router.post("/comercial/descuentos", response_model=ResponseEnvelope[ComercialDescuentoResponse])
async def validar_descuento_ia(
    request: ComercialDescuentoRequest,
    current_user: Annotated[dict, Depends(get_current_user)],
) -> ResponseEnvelope[ComercialDescuentoResponse]:
    """
    WHY: Validar descuento solicitado contra políticas comerciales del taller.
         Hasta 10% automático, 10-20% requiere gerente, >20% rechazado.
    """
    try:
        ai_response = await ai_service.validar_descuento(
            subtotal=request.subtotal,
            descuento_solicitado=request.descuento_solicitado,
            motivo=request.motivo or "",
        )

        if not ai_response.success:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Servicio de IA no disponible"
            )

        # WHY: Reglas base como fallback si la IA no devuelve estructura JSON
        max_permitido = 10.0
        if request.descuento_solicitado <= 10.0:
            aprobado = True
            descuento_final = request.descuento_solicitado
            requiere_gerente = False
        elif request.descuento_solicitado <= 20.0:
            aprobado = True
            descuento_final = request.descuento_solicitado
            requiere_gerente = True
        else:
            aprobado = False
            descuento_final = 10.0
            requiere_gerente = True

        descuento_response = ComercialDescuentoResponse(
            aprobado=aprobado,
            porcentaje_maximo_permitido=max_permitido,
            descuento_final=descuento_final,
            justificacion="Validación según política del taller",
            requiere_autorizacion_gerente=requiere_gerente,
            analisis=_to_schema_ai_response(ai_response),
        )

        return ResponseEnvelope(data=descuento_response)

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error en validación de descuento: {str(e)}"
        )


# ═══════════════════════════════════════════════════════════════
# A3 — Agente de Diagnóstico Técnico
# ═══════════════════════════════════════════════════════════════

@router.post("/diagnostico/consulta", response_model=ResponseEnvelope[DiagnosticoResponse])
async def consulta_diagnostico_sin_vehiculo(
    request: ClienteInterpretarRequest,  # Usar schema más simple
    current_user: Annotated[dict, Depends(get_current_user)],
) -> ResponseEnvelope[DiagnosticoResponse]:
    """
    WHY: Endpoint para consultas de diagnóstico de clientes nuevos sin vehículo registrado.
         Evita error 404 cuando cliente pregunta sobre fallas sin tener vehículo en BD.
    """
    logger.info(f"Consulta diagnóstico sin vehículo: {request.mensaje}")

    # Crear datos de vehículo genérico para el agente IA
    vehiculo_info = {
        "marca": "Sin registrar",
        "modelo": "No especificado",
        "año": 0,
        "kilometraje": 0,
        "combustible": "No especificado",
        "motor": "No especificado",
        "fecha_ultimo_servicio": None,
        "proximo_servicio_km": None,
        "necesita_servicio": False,
        "cliente_nuevo": True,
        "requiere_registro": True,
    }

    try:
        ai_response = await ai_service.interpretar_mensaje_cliente(
            mensaje=request.mensaje,
            canal=request.canal,
        )

        if not ai_response.success:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Servicio de IA no disponible"
            )

        # Respuesta orientada a agendar cita
        pasos_recomendados = [
            "Agendar cita para inspección",
            "Registrar datos del vehículo al ingreso",
            "Diagnóstico presencial en taller"
        ]
        herramientas_necesarias = ["Inspección visual", "Scanner OBD-II"]
        tiempo_estimado = 1.0

        diagnostico_response = DiagnosticoResponse(
            diagnostico=ai_response,
            pasos_recomendados=pasos_recomendados,
            herramientas_necesarias=herramientas_necesarias,
            tiempo_estimado=tiempo_estimado,
            nivel_urgencia="normal"
        )

        logger.info(f"Consulta diagnóstico procesada exitosamente para canal {request.canal}")
        return ResponseEnvelope(data=diagnostico_response)

    except Exception as e:
        logger.error(f"Error en consulta diagnóstico: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error en consulta de diagnóstico: {str(e)}"
        )


@router.post("/diagnostico", response_model=ResponseEnvelope[DiagnosticoResponse])
async def diagnosticar_vehiculo_ia(
    request: DiagnosticoRequest,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)]
) -> ResponseEnvelope[DiagnosticoResponse]:
    """
    WHY: Asistencia de IA para diagnóstico inicial de vehículos.
         Combina síntomas reportados con datos del vehículo.
    """
    logger.info(f"DEBUG: Iniciando diagnostico para vehiculo_id: {request.vehiculo_id}")

    try:
        vehiculo_info = await _get_vehiculo_info(db, request.vehiculo_id)
        logger.info(f"DEBUG: vehiculo_info obtenida: {vehiculo_info}")
    except Exception as e:
        logger.error(f"DEBUG: Error en _get_vehiculo_info: {str(e)}")
        raise

    try:
        # WHY: Crear solicitud A1 ficticia desde los síntomas para el agente A3
        solicitud_a1 = {
            "cliente": {"nombre": "Cliente", "placa": "ABC123", "telefono": ""},
            "solicitud": {
                "descripcion_libre": " | ".join(request.sintomas),
                "intencion": "DIAGNOSTICO",
                "urgencia": request.urgencia,
                "sentimiento": "neutral"
            },
            "siguiente_paso": "agente_diagnostico"
        }

        # WHY: Crear datos de cita ficticios para el agente A3
        cita_info = {
            "fecha": "2024-01-01",
            "hora": "10:00",
            "mecanico_asignado": "Técnico disponible"
        }

        ai_response = await ai_service.diagnosticar_vehiculo(
            solicitud_a1=solicitud_a1,
            vehiculo_info=vehiculo_info,
            cita_info=cita_info,
            historial_casos=None
        )

        if not ai_response.success:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Servicio de IA no disponible"
            )

        # WHY: Parsear respuesta estructurada del agente A3
        parsed_data = _parse_a3_response(ai_response)

        diagnostico_response = DiagnosticoResponse(
            diagnostico=_to_schema_ai_response(ai_response),
            pasos_recomendados=parsed_data["pasos_recomendados"],
            herramientas_necesarias=parsed_data["herramientas_necesarias"],
            tiempo_estimado_horas=parsed_data["tiempo_estimado_horas"],
            nivel_urgencia=parsed_data["nivel_urgencia"]
        )

        return ResponseEnvelope(data=diagnostico_response)

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error en diagnóstico con IA: {str(e)}"
        )


@router.post("/diagnostico/complementario", response_model=ResponseEnvelope[DiagnosticoComplementarioResponse])
async def diagnosticar_complementario_ia(
    request: DiagnosticoComplementarioRequest,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)]
) -> ResponseEnvelope[DiagnosticoComplementarioResponse]:
    """
    WHY: Diagnóstico adicional cuando la prueba de ruta falla o hay nuevos síntomas.
    """
    vehiculo_info = await _get_vehiculo_info(db, request.vehiculo_id)

    try:
        ai_response = await ai_service.diagnosticar_complementario(
            diagnostico_inicial=request.diagnostico_inicial,
            resultado_prueba_ruta=request.resultado_prueba_ruta,
            vehiculo_info=vehiculo_info,
            sintomas_adicionales=request.sintomas_adicionales,
        )

        if not ai_response.success:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Servicio de IA no disponible"
            )

        # WHY: Parsear diagnóstico complementario del agente A5
        parsed_data = _parse_a5_response(ai_response)

        complementario_response = DiagnosticoComplementarioResponse(
            diagnosticos_adicionales=parsed_data["diagnosticos_adicionales"],
            pasos_verificacion=parsed_data["pasos_verificacion"],
            requiere_presupuesto_adicional=parsed_data["requiere_presupuesto_adicional"],
            analisis=_to_schema_ai_response(ai_response),
        )

        return ResponseEnvelope(data=complementario_response)

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error en diagnóstico complementario: {str(e)}"
        )


@router.post("/diagnostico/inspeccion", response_model=ResponseEnvelope[InspeccionVehiculoResponse])
async def inspeccion_vehiculo_ia(
    request: InspeccionVehiculoRequest,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)]
) -> ResponseEnvelope[InspeccionVehiculoResponse]:
    """
    WHY: Generar checklist de inspección vehicular guiado por IA
         al ingreso del vehículo al taller.
    """
    vehiculo_info = await _get_vehiculo_info(db, request.vehiculo_id)

    try:
        ai_response = await ai_service.inspeccion_vehiculo(
            vehiculo_info=vehiculo_info
        )

        if not ai_response.success:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Servicio de IA no disponible"
            )

        # WHY: Parsear checklist estructurado del agente A4
        parsed_data = _parse_a4_response(ai_response)

        inspeccion_response = InspeccionVehiculoResponse(
            checklist=parsed_data["checklist"],
            nivel_riesgo=parsed_data["nivel_riesgo"],
            analisis=_to_schema_ai_response(ai_response),
        )

        return ResponseEnvelope(data=inspeccion_response)

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error en inspección con IA: {str(e)}"
        )


# ═══════════════════════════════════════════════════════════════
# Deprecated — Migrados a n8n (Fase 5 cleanup)
# ═══════════════════════════════════════════════════════════════

@router.post("/recomendar-servicios", include_in_schema=False)
async def recomendar_servicios_deprecated():
    """
    DEPRECATED: Reemplazado por POST /ai/comercial/cotizar (Agente A2).
                Las recomendaciones de servicios ahora las genera el Agente Comercial
                integradas en el presupuesto.
    Sunset: 2026-07-01
    """
    return Response(
        content='{"detail":"Este endpoint fue reemplazado. Usá POST /ai/comercial/cotizar"}',
        media_type="application/json",
        status_code=status.HTTP_410_GONE,
        headers={
            "Deprecation": "true",
            "Sunset": "Tue, 01 Jul 2026 00:00:00 GMT",
            "Link": '</ai/comercial/cotizar>; rel="successor-version"',
        }
    )


@router.post("/optimizar-inventario", include_in_schema=False)
async def optimizar_inventario_deprecated():
    """
    DEPRECATED: Reemplazado por flujo n8n + reglas en ProductoService.
                La optimización de inventario no requiere IA.
    Sunset: 2026-07-01
    """
    return Response(
        content='{"detail":"Este endpoint fue migrado a n8n. La gestión de inventario ahora es automática."}',
        media_type="application/json",
        status_code=status.HTTP_410_GONE,
        headers={
            "Deprecation": "true",
            "Sunset": "Tue, 01 Jul 2026 00:00:00 GMT",
            "Link": '</productos>; rel="successor-version"',
        }
    )


@router.post("/analizar-eficiencia", include_in_schema=False)
async def analizar_eficiencia_deprecated():
    """
    DEPRECATED: Reemplazado por dashboard SQL + flujo n8n de métricas.
                El análisis de eficiencia se obtiene directamente de la BD sin IA.
    Sunset: 2026-07-01
    """
    return Response(
        content='{"detail":"Este endpoint fue migrado a dashboard SQL. Las métricas ahora se consultan directamente."}',
        media_type="application/json",
        status_code=status.HTTP_410_GONE,
        headers={
            "Deprecation": "true",
            "Sunset": "Tue, 01 Jul 2026 00:00:00 GMT",
            "Link": '</ordenes>; rel="successor-version"',
        }
    )
