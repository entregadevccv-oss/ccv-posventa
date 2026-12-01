"""
tests/unit/test_ai_agents_citas.py

WHY: Tests de la extensión del agente A1 (cliente) para gestión de citas —
     Fase 2 / Etapa B del agente de WhatsApp. No llama a la API real de
     Claude — mockea httpx.AsyncClient.post, mismo patrón que
     test_services_vehiculo_ocr.py.
"""

from __future__ import annotations

import json
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from src.api.ai import _normalizar_enum, _parse_a1_response
from src.services.ai_agents import TallerAIAgentService, _formatear_contexto_fecha


def _mock_claude_response(texto: str):
    mock = AsyncMock()
    mock.status_code = 200
    # WHY: response.json() es sincrono en httpx — AsyncMock por defecto
    # vuelve async cualquier atributo, hay que forzarlo a MagicMock.
    mock.json = MagicMock(return_value={"content": [{"text": texto}]})
    return mock


def _servicio_con_claude_activo() -> TallerAIAgentService:
    """WHY: evita depender de ANTHROPIC_API_KEY real/settings cacheados —
    fuerza el flag directamente en la instancia del agente."""
    service = TallerAIAgentService()
    service.agent.claude_api_key = "sk-fake"
    service.agent.claude_available = True
    return service


def _respuesta_a1(intencion: str, **solicitud_overrides) -> str:
    solicitud = {
        "intencion": intencion,
        "descripcion_libre": "El cliente escribió por WhatsApp",
        "fecha_deseada": None,
        "hora_deseada": None,
        "servicio_solicitado": None,
        "urgencia": "media",
        "sentimiento": "neutral",
        **solicitud_overrides,
    }
    payload = {
        "cliente": {"nombre": "Juan Pérez", "placa": "ABC123", "telefono": "3001234567"},
        "solicitud": solicitud,
        "siguiente_paso": "agente_agendamiento",
    }
    return f"Mensaje al cliente.\n\n{json.dumps(payload, ensure_ascii=False)}"


# ── _formatear_contexto_fecha ────────────────────────────────────────────

def test_formatear_contexto_fecha_incluye_las_7_franjas():
    texto = _formatear_contexto_fecha()
    for dia in ("Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"):
        assert dia in texto
    assert "Domingo: cerrado" in texto
    assert "08:10-10:40" in texto


# ── _normalizar_enum ──────────────────────────────────────────────────────

def test_normalizar_enum_case_insensitive():
    permitidos = {"agendar_cita", "cancelar_cita"}
    assert _normalizar_enum("AGENDAR_CITA", permitidos, "general") == "agendar_cita"
    assert _normalizar_enum("Cancelar_Cita", permitidos, "general") == "cancelar_cita"


def test_normalizar_enum_valor_invalido_cae_a_default():
    permitidos = {"agendar_cita"}
    assert _normalizar_enum("algo_inventado", permitidos, "general") == "general"
    assert _normalizar_enum(None, permitidos, "general") == "general"


# ── _parse_a1_response: los 4 intents de citas ───────────────────────────

@pytest.mark.asyncio
async def test_parse_a1_agendar_cita_extrae_fecha_hora_servicio():
    service = _servicio_con_claude_activo()
    respuesta = _respuesta_a1(
        "AGENDAR_CITA",
        fecha_deseada="2026-07-13", hora_deseada="09:00", servicio_solicitado="cambio de aceite",
    )
    with patch("httpx.AsyncClient.post", return_value=_mock_claude_response(respuesta)):
        ai_response = await service.interpretar_mensaje_cliente("Quiero agendar cita mañana 9am")

    parsed = _parse_a1_response(ai_response)
    assert parsed["intencion"] == "agendar_cita"
    assert parsed["entidades"]["fecha_deseada"] == "2026-07-13"
    assert parsed["entidades"]["hora_deseada"] == "09:00"
    assert parsed["entidades"]["servicio_solicitado"] == "cambio de aceite"
    assert parsed["entidades"]["placa"] == "ABC123"


@pytest.mark.asyncio
async def test_parse_a1_reprogramar_cita():
    service = _servicio_con_claude_activo()
    respuesta = _respuesta_a1("REPROGRAMAR_CITA", fecha_deseada="2026-07-14", hora_deseada="14:00")
    with patch("httpx.AsyncClient.post", return_value=_mock_claude_response(respuesta)):
        ai_response = await service.interpretar_mensaje_cliente("Necesito mover mi cita")

    parsed = _parse_a1_response(ai_response)
    assert parsed["intencion"] == "reprogramar_cita"
    assert parsed["entidades"]["fecha_deseada"] == "2026-07-14"


@pytest.mark.asyncio
async def test_parse_a1_cancelar_cita():
    service = _servicio_con_claude_activo()
    respuesta = _respuesta_a1("CANCELAR_CITA")
    with patch("httpx.AsyncClient.post", return_value=_mock_claude_response(respuesta)):
        ai_response = await service.interpretar_mensaje_cliente("Cancela mi cita por favor")

    parsed = _parse_a1_response(ai_response)
    assert parsed["intencion"] == "cancelar_cita"


@pytest.mark.asyncio
async def test_parse_a1_confirmar_cita():
    service = _servicio_con_claude_activo()
    respuesta = _respuesta_a1("CONFIRMAR_CITA")
    with patch("httpx.AsyncClient.post", return_value=_mock_claude_response(respuesta)):
        ai_response = await service.interpretar_mensaje_cliente("Sí, confirmo mi cita")

    parsed = _parse_a1_response(ai_response)
    assert parsed["intencion"] == "confirmar_cita"


@pytest.mark.asyncio
async def test_parse_a1_urgencia_critica_marca_respuesta_urgente():
    service = _servicio_con_claude_activo()
    respuesta = _respuesta_a1("URGENCIA_CRITICA", urgencia="alta")
    with patch("httpx.AsyncClient.post", return_value=_mock_claude_response(respuesta)):
        ai_response = await service.interpretar_mensaje_cliente("Mi carro se varó en la autopista")

    parsed = _parse_a1_response(ai_response)
    assert parsed["intencion"] == "urgencia_critica"
    assert parsed["requiere_respuesta_urgente"] is True


@pytest.mark.asyncio
async def test_parse_a1_intencion_desconocida_cae_a_general():
    """WHY: regresión del bug real — antes, una intención en MAYÚSCULAS (tal
    como el prompt le pide al modelo que responda) rompía la validación
    Pydantic de ClienteInterpretarResponse.intencion en vez de normalizarse."""
    service = _servicio_con_claude_activo()
    respuesta = _respuesta_a1("ALGO_QUE_EL_MODELO_INVENTÓ")
    with patch("httpx.AsyncClient.post", return_value=_mock_claude_response(respuesta)):
        ai_response = await service.interpretar_mensaje_cliente("mensaje ambiguo")

    parsed = _parse_a1_response(ai_response)
    assert parsed["intencion"] == "general"


@pytest.mark.asyncio
async def test_parse_a1_json_no_parseable_usa_defaults():
    service = _servicio_con_claude_activo()
    with patch("httpx.AsyncClient.post", return_value=_mock_claude_response("esto no es json")):
        ai_response = await service.interpretar_mensaje_cliente("hola")

    parsed = _parse_a1_response(ai_response)
    assert parsed["intencion"] == "general"
    assert parsed["entidades"] == {}
    assert parsed["requiere_respuesta_urgente"] is False
