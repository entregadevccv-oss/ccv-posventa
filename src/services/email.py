"""
src/services/email.py

WHY: Envío de reportes (PDF) por correo electrónico. Usa smtplib (stdlib)
     en vez de una librería de terceros — no había ninguna infraestructura
     de email en el proyecto, y un SMTP genérico configurable por .env
     evita atarse a un proveedor específico (ver .env.example).

Responsabilidad única: construir y enviar el correo con el PDF adjunto.
NO hace: generación del PDF (ver services/documentos.py), lógica de negocio.
"""

from __future__ import annotations

import asyncio
import smtplib
from email.message import EmailMessage

from src.core.config import get_settings

settings = get_settings()


class EmailService:
    """WHY: separado de DocumentoService — este servicio solo sabe de SMTP,
    no de qué documento se está enviando."""

    def __init__(self) -> None:
        self.available = bool(settings.SMTP_HOST and settings.SMTP_FROM_EMAIL)

    async def send_pdf(
        self,
        to_email: str,
        subject: str,
        body: str,
        pdf_bytes: bytes,
        filename: str,
    ) -> None:
        """WHY: smtplib es síncrono/bloqueante — se corre en un hilo aparte
        (asyncio.to_thread) para no bloquear el event loop."""
        if not self.available:
            raise ValueError(
                "El envío de correo no está configurado (falta SMTP_HOST/SMTP_FROM_EMAIL en .env)"
            )
        await asyncio.to_thread(self._send_sync, to_email, subject, body, pdf_bytes, filename)

    def _send_sync(
        self, to_email: str, subject: str, body: str, pdf_bytes: bytes, filename: str
    ) -> None:
        msg = EmailMessage()
        msg["From"] = f"{settings.SMTP_FROM_NAME} <{settings.SMTP_FROM_EMAIL}>"
        msg["To"] = to_email
        msg["Subject"] = subject
        msg.set_content(body)
        msg.add_attachment(pdf_bytes, maintype="application", subtype="pdf", filename=filename)

        try:
            with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=30) as server:
                if settings.SMTP_USE_TLS:
                    server.starttls()
                if settings.SMTP_USER:
                    server.login(settings.SMTP_USER, settings.SMTP_PASSWORD or "")
                server.send_message(msg)
        except Exception as e:
            raise ValueError(f"No se pudo enviar el correo: {e}") from e
