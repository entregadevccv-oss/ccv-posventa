"""
tests/unit/test_services_email.py

WHY: Tests de EmailService — mockea smtplib.SMTP para no depender de un
servidor SMTP real ni de red en la suite de tests.
"""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest

from src.services import email as email_module
from src.services.email import EmailService


def _settings_configurados(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(email_module.settings, "SMTP_HOST", "smtp.test.com")
    monkeypatch.setattr(email_module.settings, "SMTP_PORT", 587)
    monkeypatch.setattr(email_module.settings, "SMTP_USER", "usuario@test.com")
    monkeypatch.setattr(email_module.settings, "SMTP_PASSWORD", "clave-secreta")
    monkeypatch.setattr(email_module.settings, "SMTP_FROM_EMAIL", "noreply@test.com")
    monkeypatch.setattr(email_module.settings, "SMTP_FROM_NAME", "Pit Stop IA Test")
    monkeypatch.setattr(email_module.settings, "SMTP_USE_TLS", True)


@pytest.mark.asyncio
async def test_send_pdf_sin_smtp_configurado_rechaza(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(email_module.settings, "SMTP_HOST", None)
    monkeypatch.setattr(email_module.settings, "SMTP_FROM_EMAIL", None)
    service = EmailService()

    with pytest.raises(ValueError, match="no está configurado"):
        await service.send_pdf("cliente@test.com", "Asunto", "Cuerpo", b"%PDF-fake", "doc.pdf")


@pytest.mark.asyncio
async def test_send_pdf_exitoso_llama_smtp_con_adjunto(monkeypatch: pytest.MonkeyPatch):
    _settings_configurados(monkeypatch)
    service = EmailService()

    mock_server = MagicMock()
    mock_smtp_cm = MagicMock()
    mock_smtp_cm.__enter__ = MagicMock(return_value=mock_server)
    mock_smtp_cm.__exit__ = MagicMock(return_value=False)

    with patch("smtplib.SMTP", return_value=mock_smtp_cm) as mock_smtp_class:
        await service.send_pdf("cliente@test.com", "Asunto de prueba", "Cuerpo de prueba", b"%PDF-fake", "doc.pdf")

    mock_smtp_class.assert_called_once_with("smtp.test.com", 587, timeout=30)
    mock_server.starttls.assert_called_once()
    mock_server.login.assert_called_once_with("usuario@test.com", "clave-secreta")
    assert mock_server.send_message.call_count == 1
    mensaje_enviado = mock_server.send_message.call_args[0][0]
    assert mensaje_enviado["To"] == "cliente@test.com"
    assert mensaje_enviado["Subject"] == "Asunto de prueba"
    assert mensaje_enviado.get_content_type() == "multipart/mixed"


@pytest.mark.asyncio
async def test_send_pdf_error_smtp_se_relanza_como_value_error(monkeypatch: pytest.MonkeyPatch):
    _settings_configurados(monkeypatch)
    service = EmailService()

    with patch("smtplib.SMTP", side_effect=OSError("Connection refused")):
        with pytest.raises(ValueError, match="No se pudo enviar el correo"):
            await service.send_pdf("cliente@test.com", "Asunto", "Cuerpo", b"%PDF-fake", "doc.pdf")
