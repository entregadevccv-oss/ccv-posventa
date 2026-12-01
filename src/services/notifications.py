"""
src/services/notifications.py

WHY: Servicio para notificaciones del taller via WhatsApp y otros canales.
     Integra con 360dialog API y n8n para automatización.

Responsabilidad única: envío de notificaciones y webhooks.
NO hace: lógica de negocio del taller, gestión de datos.
"""

from __future__ import annotations

import asyncio
import json
import logging
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import httpx
from pydantic import BaseModel, Field

from src.core.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()


class WhatsAppMessage(BaseModel):
    """Mensaje de WhatsApp a enviar."""

    phone_number: str
    message: str
    message_type: str = "text"
    template_name: str | None = None
    template_params: List[str] = []


class N8NWebhook(BaseModel):
    """Webhook para n8n."""

    event_type: str
    data: Dict[str, Any]
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class NotificationResponse(BaseModel):
    """Respuesta de envío de notificación."""

    success: bool
    message_id: str | None = None
    error: str | None = None
    provider: str
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class WhatsAppService:
    """
    WHY: Servicio para envío de mensajes via WhatsApp usando 360dialog API.
         API oficial de Meta para LATAM.
    """

    def __init__(self):
        self.api_token = settings.WHATSAPP_API_TOKEN
        self.phone_id = settings.WHATSAPP_PHONE_ID
        self.base_url = "https://waba.360dialog.io"
        self.available = bool(self.api_token and self.phone_id)

    async def send_message(self, message: WhatsAppMessage) -> NotificationResponse:
        """Enviar mensaje de WhatsApp."""

        if not self.available:
            return NotificationResponse(
                success=False,
                error="WhatsApp API no configurada",
                provider="whatsapp-360dialog"
            )

        try:
            # WHY: Formatear número de teléfono para API
            phone = self._format_phone_number(message.phone_number)

            if message.template_name:
                # Mensaje con template
                payload = {
                    "messaging_product": "whatsapp",
                    "to": phone,
                    "type": "template",
                    "template": {
                        "name": message.template_name,
                        "language": {"code": "es"},
                        "components": []
                    }
                }

                if message.template_params:
                    payload["template"]["components"] = [{
                        "type": "body",
                        "parameters": [{"type": "text", "text": param} for param in message.template_params]
                    }]
            else:
                # Mensaje de texto simple
                payload = {
                    "messaging_product": "whatsapp",
                    "to": phone,
                    "type": "text",
                    "text": {"body": message.message}
                }

            headers = {
                "Authorization": f"Bearer {self.api_token}",
                "Content-Type": "application/json"
            }

            async with httpx.AsyncClient() as client:
                response = await client.post(
                    f"{self.base_url}/v1/messages",
                    json=payload,
                    headers=headers,
                    timeout=30.0
                )

                if response.status_code == 200:
                    data = response.json()
                    return NotificationResponse(
                        success=True,
                        message_id=data.get("messages", [{}])[0].get("id"),
                        provider="whatsapp-360dialog"
                    )
                else:
                    error_data = response.json()
                    return NotificationResponse(
                        success=False,
                        error=f"Error API: {error_data.get('error', {}).get('message', 'Unknown error')}",
                        provider="whatsapp-360dialog"
                    )

        except Exception as e:
            logger.error(f"WhatsApp send error: {e}")
            return NotificationResponse(
                success=False,
                error=str(e),
                provider="whatsapp-360dialog"
            )

    async def send_document(
        self,
        phone_number: str,
        pdf_bytes: bytes,
        filename: str,
        caption: str | None = None,
    ) -> NotificationResponse:
        """
        WHY: 360dialog (como la API de WhatsApp Business) no acepta el
        archivo directo en el mensaje — primero hay que subirlo a /v1/media
        para obtener un media_id, y recién con ese id se puede enviar un
        mensaje type="document". Si falla la subida, no se intenta el envío.
        """
        if not self.available:
            return NotificationResponse(
                success=False,
                error="WhatsApp API no configurada",
                provider="whatsapp-360dialog"
            )

        try:
            phone = self._format_phone_number(phone_number)
            headers = {"Authorization": f"Bearer {self.api_token}"}

            async with httpx.AsyncClient() as client:
                upload_response = await client.post(
                    f"{self.base_url}/v1/media",
                    headers=headers,
                    data={"messaging_product": "whatsapp"},
                    files={"file": (filename, pdf_bytes, "application/pdf")},
                    timeout=30.0,
                )

                if upload_response.status_code != 200:
                    error_data = upload_response.json()
                    return NotificationResponse(
                        success=False,
                        error=f"Error subiendo documento: {error_data.get('error', {}).get('message', 'Unknown error')}",
                        provider="whatsapp-360dialog"
                    )

                media_id = upload_response.json()["id"]

                document_payload: dict = {"id": media_id, "filename": filename}
                if caption:
                    document_payload["caption"] = caption

                message_response = await client.post(
                    f"{self.base_url}/v1/messages",
                    json={
                        "messaging_product": "whatsapp",
                        "to": phone,
                        "type": "document",
                        "document": document_payload,
                    },
                    headers={**headers, "Content-Type": "application/json"},
                    timeout=30.0,
                )

                if message_response.status_code == 200:
                    data = message_response.json()
                    return NotificationResponse(
                        success=True,
                        message_id=data.get("messages", [{}])[0].get("id"),
                        provider="whatsapp-360dialog"
                    )
                else:
                    error_data = message_response.json()
                    return NotificationResponse(
                        success=False,
                        error=f"Error API: {error_data.get('error', {}).get('message', 'Unknown error')}",
                        provider="whatsapp-360dialog"
                    )

        except Exception as e:
            logger.error(f"WhatsApp send_document error: {e}")
            return NotificationResponse(
                success=False,
                error=str(e),
                provider="whatsapp-360dialog"
            )

    def _format_phone_number(self, phone: str) -> str:
        """
        WHY: Formatear número de teléfono para API de WhatsApp.
             Debe incluir código de país sin el signo +.
        """
        # Limpiar número
        phone = "".join(filter(str.isdigit, phone))

        # Si no tiene código de país, asumir Colombia (57)
        if len(phone) == 10 and not phone.startswith("57"):
            phone = "57" + phone
        elif len(phone) == 13 and phone.startswith("57"):
            # Ya tiene código de país
            pass
        elif phone.startswith("1") and len(phone) == 11:
            # Número de US/Canada
            pass

        return phone


class N8NService:
    """
    WHY: Servicio para integración con n8n para automatización de procesos.
         Orquestación de workflows del taller desde Hostinger.
    """

    def __init__(self):
        self.webhook_url = settings.N8N_WEBHOOK_URL
        self.api_key = settings.N8N_API_KEY
        self.available = bool(self.webhook_url)

    async def trigger_webhook(self, webhook: N8NWebhook) -> bool:
        """Disparar webhook de n8n."""

        if not self.available:
            logger.warning("n8n webhook no configurado")
            return False

        try:
            payload = {
                "event": webhook.event_type,
                "data": webhook.data,
                "timestamp": webhook.timestamp.isoformat(),
                "source": "pit_stop_ia"
            }

            headers = {
                "Content-Type": "application/json"
            }

            if self.api_key:
                headers["Authorization"] = f"Bearer {self.api_key}"

            async with httpx.AsyncClient() as client:
                response = await client.post(
                    self.webhook_url,
                    json=payload,
                    headers=headers,
                    timeout=30.0
                )

                if response.status_code in [200, 201, 202]:
                    logger.info(f"n8n webhook triggered: {webhook.event_type}")
                    return True
                else:
                    logger.error(f"n8n webhook error: {response.status_code}")
                    return False

        except Exception as e:
            logger.error(f"n8n webhook error: {e}")
            return False


class TallerNotificationService:
    """
    WHY: Servicio principal de notificaciones del taller.
         Combina WhatsApp, n8n y otros canales según el contexto.
    """

    def __init__(self):
        self.whatsapp = WhatsAppService()
        self.n8n = N8NService()

    async def notify_cita_confirmada(
        self,
        cliente_info: Dict[str, Any],
        cita_info: Dict[str, Any]
    ) -> List[NotificationResponse]:
        """Notificar confirmación de cita."""

        responses = []

        # WhatsApp al cliente
        if cliente_info.get("telefono"):
            mensaje = f"""🔧 *Cita Confirmada - Pit Stop IA*

Hola {cliente_info['nombre']},

Tu cita ha sido confirmada:
📅 Fecha: {cita_info['fecha']}
🕐 Hora: {cita_info['hora']}
🚗 Vehículo: {cita_info['vehiculo']}
🔧 Servicio: {cita_info['servicio']}

Nos vemos pronto. ¡Gracias por confiar en nosotros!"""

            whatsapp_msg = WhatsAppMessage(
                phone_number=cliente_info["telefono"],
                message=mensaje
            )

            response = await self.whatsapp.send_message(whatsapp_msg)
            responses.append(response)

        # Webhook n8n para automatización interna
        webhook = N8NWebhook(
            event_type="cita_confirmada",
            data={
                "cliente_id": cliente_info.get("id"),
                "cita_id": cita_info.get("id"),
                "fecha": cita_info.get("fecha"),
                "servicio": cita_info.get("servicio")
            }
        )

        await self.n8n.trigger_webhook(webhook)

        return responses

    async def notify_orden_completada(
        self,
        cliente_info: Dict[str, Any],
        orden_info: Dict[str, Any]
    ) -> List[NotificationResponse]:
        """Notificar orden de trabajo completada."""

        responses = []

        # WhatsApp al cliente
        if cliente_info.get("telefono"):
            mensaje = f"""✅ *Servicio Completado - Pit Stop IA*

Hola {cliente_info['nombre']},

¡Tu {orden_info['vehiculo']} está listo!

📋 Orden: #{orden_info['numero']}
🔧 Servicios: {orden_info['servicios']}
💰 Total: ${orden_info['total']}

Puedes pasar a retirar tu vehículo.
Horario: 8:00 AM - 6:00 PM"""

            whatsapp_msg = WhatsAppMessage(
                phone_number=cliente_info["telefono"],
                message=mensaje
            )

            response = await self.whatsapp.send_message(whatsapp_msg)
            responses.append(response)

        # Webhook n8n
        webhook = N8NWebhook(
            event_type="orden_completada",
            data={
                "cliente_id": cliente_info.get("id"),
                "orden_id": orden_info.get("id"),
                "total": orden_info.get("total"),
                "vehiculo": orden_info.get("vehiculo")
            }
        )

        await self.n8n.trigger_webhook(webhook)

        return responses

    async def notify_recordatorio_cita(
        self,
        cliente_info: Dict[str, Any],
        cita_info: Dict[str, Any]
    ) -> List[NotificationResponse]:
        """Enviar recordatorio de cita."""

        responses = []

        # WhatsApp recordatorio
        if cliente_info.get("telefono"):
            mensaje = f"""⏰ *Recordatorio de Cita - Pit Stop IA*

Hola {cliente_info['nombre']},

Te recordamos tu cita de mañana:
📅 Fecha: {cita_info['fecha']}
🕐 Hora: {cita_info['hora']}
🚗 Vehículo: {cita_info['vehiculo']}

Si necesitas reagendar, contáctanos.
¡Te esperamos!"""

            whatsapp_msg = WhatsAppMessage(
                phone_number=cliente_info["telefono"],
                message=mensaje
            )

            response = await self.whatsapp.send_message(whatsapp_msg)
            responses.append(response)

        # Webhook n8n para tracking
        webhook = N8NWebhook(
            event_type="recordatorio_enviado",
            data={
                "cliente_id": cliente_info.get("id"),
                "cita_id": cita_info.get("id"),
                "tipo": "recordatorio_24h"
            }
        )

        await self.n8n.trigger_webhook(webhook)

        return responses

    async def notify_vehiculo_listo(
        self,
        cliente_info: Dict[str, Any],
        vehiculo_info: Dict[str, Any]
    ) -> List[NotificationResponse]:
        """Notificar que vehículo está listo para retiro."""

        responses = []

        # WhatsApp al cliente
        if cliente_info.get("telefono"):
            mensaje = f"""🚗 *Vehículo Listo - Pit Stop IA*

{cliente_info['nombre']}, tu {vehiculo_info['descripcion']} está listo para retiro.

📍 Ubicación: [Dirección del Taller]
🕐 Horario: 8:00 AM - 6:00 PM
💳 Métodos de pago: Efectivo, Tarjeta, Transferencia

¡Gracias por elegirnos!"""

            whatsapp_msg = WhatsAppMessage(
                phone_number=cliente_info["telefono"],
                message=mensaje
            )

            response = await self.whatsapp.send_message(whatsapp_msg)
            responses.append(response)

        return responses

    async def notify_stock_bajo(
        self,
        productos_bajo_stock: List[Dict[str, Any]]
    ) -> bool:
        """Notificar productos con stock bajo a administración."""

        # Webhook n8n para alertas internas
        webhook = N8NWebhook(
            event_type="alerta_stock_bajo",
            data={
                "productos": productos_bajo_stock,
                "total_productos": len(productos_bajo_stock),
                "criticidad": "alta" if len(productos_bajo_stock) > 10 else "media"
            }
        )

        return await self.n8n.trigger_webhook(webhook)

    async def send_custom_notification(
        self,
        phone_number: str,
        message: str,
        notification_type: str = "general"
    ) -> NotificationResponse:
        """Enviar notificación personalizada."""

        whatsapp_msg = WhatsAppMessage(
            phone_number=phone_number,
            message=message
        )

        response = await self.whatsapp.send_message(whatsapp_msg)

        # Registrar en n8n para analytics
        webhook = N8NWebhook(
            event_type="notificacion_personalizada",
            data={
                "tipo": notification_type,
                "destinatario": phone_number,
                "exitosa": response.success
            }
        )

        await self.n8n.trigger_webhook(webhook)

        return response