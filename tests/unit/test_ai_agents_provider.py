"""
tests/unit/test_ai_agents_provider.py

WHY: Tests de AI_FORCE_PROVIDER (src/services/ai_agents.py) — permite forzar
     MiniMax explícitamente aunque ANTHROPIC_API_KEY esté configurada, para
     poder probarlo en aislamiento sin depender del fallback automático
     (que solo se dispara si Claude falla).
"""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from src.services.ai_agents import AIRequest, TallerAIAgent


def _mock_minimax_response(reply: str = "Respuesta de MiniMax"):
    mock = AsyncMock()
    mock.status_code = 200
    mock.json = MagicMock(return_value={
        "base_resp": {"status_code": 0, "status_msg": "ok"},
        "reply": reply,
        "model": "abab6.5s-chat",
    })
    return mock


def _mock_claude_response(texto: str = "Respuesta de Claude"):
    mock = AsyncMock()
    mock.status_code = 200
    mock.json = MagicMock(return_value={"content": [{"text": texto}]})
    return mock


def _agente(claude_disponible: bool, minimax_disponible: bool, force_provider: str | None) -> TallerAIAgent:
    agente = TallerAIAgent()
    agente.claude_api_key = "sk-fake" if claude_disponible else None
    agente.claude_available = claude_disponible
    agente.minimax_api_key = "mm-fake" if minimax_disponible else None
    agente.minimax_available = minimax_disponible
    agente.force_provider = force_provider
    return agente


@pytest.mark.asyncio
async def test_force_provider_minimax_ignora_claude_aunque_este_disponible():
    agente = _agente(claude_disponible=True, minimax_disponible=True, force_provider="minimax")

    with patch("httpx.AsyncClient.post", return_value=_mock_minimax_response("hola desde minimax")) as mock_post:
        respuesta = await agente.process_request(AIRequest(prompt="probar", agent_type="general"))

    assert respuesta.success is True
    assert respuesta.agent_used == "minimax-m2.7"
    assert "minimax" in respuesta.content.lower()
    # WHY: no debe haber intentado llamar a Claude en absoluto
    llamada_url = mock_post.call_args.args[0] if mock_post.call_args.args else mock_post.call_args.kwargs.get("url")
    assert "minimax" in llamada_url


@pytest.mark.asyncio
async def test_force_provider_minimax_sin_key_no_cae_a_claude():
    """WHY: forzar MiniMax es para probarlo en aislamiento — si no está
    configurada, debe fallar explícitamente en vez de usar Claude en su lugar
    (eso invalidaría la prueba: parecería que "funcionó" pero fue Claude)."""
    agente = _agente(claude_disponible=True, minimax_disponible=False, force_provider="minimax")

    with patch("httpx.AsyncClient.post") as mock_post:
        respuesta = await agente.process_request(AIRequest(prompt="probar", agent_type="general"))

    assert respuesta.success is False
    assert "MINIMAX_API_KEY" in respuesta.content
    mock_post.assert_not_called()


@pytest.mark.asyncio
async def test_sin_force_provider_usa_claude_primero_por_defecto():
    agente = _agente(claude_disponible=True, minimax_disponible=True, force_provider=None)

    with patch("httpx.AsyncClient.post", return_value=_mock_claude_response("hola desde claude")):
        respuesta = await agente.process_request(AIRequest(prompt="probar", agent_type="general"))

    assert respuesta.success is True
    assert respuesta.agent_used == "claude-sonnet"


@pytest.mark.asyncio
async def test_force_provider_claude_se_comporta_como_default():
    agente = _agente(claude_disponible=True, minimax_disponible=True, force_provider="claude")

    with patch("httpx.AsyncClient.post", return_value=_mock_claude_response("hola desde claude")):
        respuesta = await agente.process_request(AIRequest(prompt="probar", agent_type="general"))

    assert respuesta.success is True
    assert respuesta.agent_used == "claude-sonnet"
