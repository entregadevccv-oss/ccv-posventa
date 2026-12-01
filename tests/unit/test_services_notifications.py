"""
tests/unit/test_services_notifications.py

WHY: Tests de WhatsAppService.send_document (envío de reportes/documentos
por WhatsApp) — mockea httpx.AsyncClient.post para no depender de
credenciales 360dialog reales ni de red (mismo patrón que
test_services_vehiculo_ocr.py). El resto de WhatsAppService (envío de
texto/templates) ya existía antes de esta sesión y no se modificó.
"""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from src.services import notifications as notifications_module
from src.services.notifications import WhatsAppService


def _mock_response(status_code: int, body: dict):
    mock = AsyncMock()
    mock.status_code = status_code
    # WHY: response.json() es sincrono en httpx — AsyncMock por defecto
    # vuelve async cualquier atributo, hay que forzarlo a MagicMock.
    mock.json = MagicMock(return_value=body)
    return mock


def _service_configurado(monkeypatch: pytest.MonkeyPatch) -> WhatsAppService:
    monkeypatch.setattr(notifications_module.settings, "WHATSAPP_API_TOKEN", "token-fake")
    monkeypatch.setattr(notifications_module.settings, "WHATSAPP_PHONE_ID", "phone-fake")
    return WhatsAppService()


@pytest.mark.asyncio
async def test_send_document_sin_configurar_retorna_error(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(notifications_module.settings, "WHATSAPP_API_TOKEN", None)
    monkeypatch.setattr(notifications_module.settings, "WHATSAPP_PHONE_ID", None)
    service = WhatsAppService()

    resultado = await service.send_document("3001234567", b"%PDF-fake", "doc.pdf")

    assert resultado.success is False
    assert "no configurada" in resultado.error


@pytest.mark.asyncio
async def test_send_document_exitoso_sube_media_y_envia_mensaje(monkeypatch: pytest.MonkeyPatch):
    service = _service_configurado(monkeypatch)
    upload_ok = _mock_response(200, {"id": "media-123"})
    mensaje_ok = _mock_response(200, {"messages": [{"id": "wamid-abc"}]})

    with patch("httpx.AsyncClient.post", side_effect=[upload_ok, mensaje_ok]):
        resultado = await service.send_document(
            "3001234567", b"%PDF-fake", "doc.pdf", caption="Constancia de Reparación"
        )

    assert resultado.success is True
    assert resultado.message_id == "wamid-abc"


@pytest.mark.asyncio
async def test_send_document_falla_al_subir_media_no_intenta_enviar_mensaje(monkeypatch: pytest.MonkeyPatch):
    service = _service_configurado(monkeypatch)
    upload_error = _mock_response(400, {"error": {"message": "Archivo inválido"}})

    with patch("httpx.AsyncClient.post", side_effect=[upload_error]) as mock_post:
        resultado = await service.send_document("3001234567", b"%PDF-fake", "doc.pdf")

    assert resultado.success is False
    assert "Archivo inválido" in resultado.error
    mock_post.assert_called_once()  # nunca llegó a intentar /v1/messages


@pytest.mark.asyncio
async def test_send_document_falla_al_enviar_mensaje(monkeypatch: pytest.MonkeyPatch):
    service = _service_configurado(monkeypatch)
    upload_ok = _mock_response(200, {"id": "media-123"})
    mensaje_error = _mock_response(500, {"error": {"message": "Servidor caído"}})

    with patch("httpx.AsyncClient.post", side_effect=[upload_ok, mensaje_error]):
        resultado = await service.send_document("3001234567", b"%PDF-fake", "doc.pdf")

    assert resultado.success is False
    assert "Servidor caído" in resultado.error
