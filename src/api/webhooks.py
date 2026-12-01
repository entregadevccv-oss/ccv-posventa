"""
src/api/webhooks.py

WHY: Endpoints de webhooks para recibir datos desde n8n y otros sistemas.
     Permite automatización bidireccional con sistemas externos.

Responsabilidad única: recepción de webhooks HTTP.
NO hace: procesamiento de lógica compleja (delega a services/).
"""

from __future__ import annotations

import hmac
import hashlib
import logging
from datetime import datetime, timezone
from typing import Annotated, Any, Dict

from fastapi import APIRouter, Depends, HTTPException, Header, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.database import get_db
from src.core.config import get_settings
from src.models.clientes import Cliente
from src.models.productos import Producto
from src.models.vehiculos import Vehiculo
from src.schemas.common import ResponseEnvelope

router = APIRouter()
logger = logging.getLogger(__name__)
settings = get_settings()


async def verify_webhook_signature(
    request: Request,
    signature: Annotated[str | None, Header(alias="X-Webhook-Signature")] = None
) -> bool:
    """
    WHY: Verificar autenticidad de webhooks usando HMAC.
         Protege contra webhooks maliciosos o no autorizados.
    """

    if not settings.N8N_API_KEY or not signature:
        # En desarrollo, permitir webhooks sin firma
        if settings.ENV == "dev":
            logger.warning("Webhook recibido sin verificación de firma (modo desarrollo)")
            return True
        return False

    try:
        body = await request.body()
        expected_signature = hmac.new(
            settings.N8N_API_KEY.encode(),
            body,
            hashlib.sha256
        ).hexdigest()

        return hmac.compare_digest(signature, f"sha256={expected_signature}")

    except Exception as e:
        logger.error(f"Error verificando firma de webhook: {e}")
        return False


@router.post("/n8n/cita-creada", response_model=ResponseEnvelope[dict])
async def webhook_cita_creada(
    request: Request,
    payload: Dict[str, Any],
    db: Annotated[AsyncSession, Depends(get_db)],
    signature_valid: Annotated[bool, Depends(verify_webhook_signature)]
) -> ResponseEnvelope[dict]:
    """
    WHY: Webhook para procesar citas creadas desde n8n.
         Automatiza flujo cuando se programa cita externamente.
    """

    if not signature_valid:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Webhook signature inválida"
        )

    try:
        logger.info(f"Cita creada via n8n: {payload}")

        from src.schemas.citas import CitaCreate
        from src.services.citas import CitaService

        cita_data = CitaCreate(
            cliente_id=payload["cliente_id"],
            vehiculo_id=payload["vehiculo_id"],
            servicio_id=payload["servicio_id"],
            fecha_hora=payload["fecha_hora"],
            duracion_estimada_horas=payload["duracion_estimada_horas"],
            motivo_consulta=payload.get("motivo_consulta"),
        )

        cita = await CitaService.create_cita(db, cita_data)

        response_data = {
            "message": "Cita procesada exitosamente",
            "cita_id": str(cita.id),
            "evento": "cita_creada_desde_n8n"
        }

        return ResponseEnvelope(data=response_data)

    except ValueError as e:
        logger.warning(f"Datos invalidos en webhook cita creada: {e}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except Exception as e:
        logger.error(f"Error procesando webhook cita creada: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Error procesando webhook"
        )


@router.post("/n8n/recordatorio-programado", response_model=ResponseEnvelope[dict])
async def webhook_recordatorio_programado(
    request: Request,
    payload: Dict[str, Any],
    signature_valid: Annotated[bool, Depends(verify_webhook_signature)]
) -> ResponseEnvelope[dict]:
    """
    WHY: Webhook para recordatorios automáticos programados desde n8n.
         n8n maneja los timers y dispara recordatorios en momento correcto.
    """

    if not signature_valid:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Webhook signature inválida"
        )

    try:
        logger.info(f"Recordatorio programado desde n8n: {payload}")

        # Obtener información del recordatorio
        cita_id = payload.get("cita_id")
        cliente_telefono = payload.get("cliente_telefono")
        mensaje = payload.get("mensaje")

        if not all([cita_id, cliente_telefono, mensaje]):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Datos incompletos para recordatorio"
            )

        # Enviar recordatorio via WhatsApp
        from src.services.notifications import TallerNotificationService

        notification_service = TallerNotificationService()
        response = await notification_service.send_custom_notification(
            phone_number=cliente_telefono,
            message=mensaje,
            notification_type="recordatorio_automatico"
        )

        return ResponseEnvelope(data={
            "message": "Recordatorio enviado",
            "cita_id": cita_id,
            "enviado": response.success,
            "message_id": response.message_id
        })

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error procesando recordatorio: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Error enviando recordatorio"
        )


@router.post("/n8n/alerta-inventario", response_model=ResponseEnvelope[dict])
async def webhook_alerta_inventario(
    request: Request,
    payload: Dict[str, Any],
    db: Annotated[AsyncSession, Depends(get_db)],
    signature_valid: Annotated[bool, Depends(verify_webhook_signature)]
) -> ResponseEnvelope[dict]:
    """
    WHY: Webhook para alertas de inventario desde n8n.
         n8n monitorea stock y dispara alertas cuando sea necesario.
    """

    if not signature_valid:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Webhook signature inválida"
        )

    try:
        logger.info(f"Alerta de inventario desde n8n: {payload}")

        alert_type = payload.get("alert_type")
        productos = payload.get("productos", [])

        productos_status = []
        for producto_info in productos:
            producto_id = producto_info.get("producto_id")
            if not producto_id:
                continue

            query = select(Producto).where(
                Producto.id == producto_id,
                Producto.deleted_at.is_(None),
            )
            result = await db.execute(query)
            producto = result.scalar_one_or_none()

            if producto:
                productos_status.append({
                    "producto_id": str(producto.id),
                    "descripcion": producto.descripcion,
                    "stock_actual": producto.stock_actual,
                    "stock_minimo": producto.stock_minimo,
                    "necesita_reabastecimiento": producto.necesita_reabastecimiento,
                })
            else:
                productos_status.append({
                    "producto_id": producto_id,
                    "error": "Producto no encontrado",
                })

        response_data = {
            "message": f"Alerta de inventario procesada: {alert_type}",
            "productos_afectados": len(productos_status),
            "alert_type": alert_type,
            "productos": productos_status,
        }

        return ResponseEnvelope(data=response_data)

    except Exception as e:
        logger.error(f"Error procesando alerta de inventario: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Error procesando alerta"
        )


@router.post("/n8n/orden-actualizada", response_model=ResponseEnvelope[dict])
async def webhook_orden_actualizada(
    request: Request,
    payload: Dict[str, Any],
    db: Annotated[AsyncSession, Depends(get_db)],
    signature_valid: Annotated[bool, Depends(verify_webhook_signature)]
) -> ResponseEnvelope[dict]:
    """
    WHY: Webhook para actualizaciones de órdenes desde n8n.
         Permite que sistemas externos actualicen el estado de órdenes.
    """

    if not signature_valid:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Webhook signature inválida"
        )

    try:
        logger.info(f"Orden actualizada desde n8n: {payload}")

        import uuid as _uuid
        from src.services.ordenes_trabajo import OrdenTrabajoService

        orden_id = payload.get("orden_id")
        nuevo_estado = payload.get("estado")
        notificar_cliente = payload.get("notificar_cliente", True)
        observaciones = payload.get("observaciones")

        if not orden_id or not nuevo_estado:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="orden_id y estado son requeridos"
            )

        orden_uuid = _uuid.UUID(orden_id)
        orden = await OrdenTrabajoService.cambiar_estado(
            db, orden_uuid, nuevo_estado, observaciones
        )

        if not orden:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Orden {orden_id} no encontrada"
            )

        if notificar_cliente and orden.cliente and orden.cliente.telefono:
            from src.services.notifications import TallerNotificationService

            notification_service = TallerNotificationService()
            mensaje = f"Tu orden #{orden.numero_orden} ha sido actualizada: {nuevo_estado}"

            await notification_service.send_custom_notification(
                phone_number=orden.cliente.telefono,
                message=mensaje,
                notification_type="orden_actualizada"
            )

        return ResponseEnvelope(data={
            "message": "Orden actualizada exitosamente",
            "orden_id": orden_id,
            "estado": nuevo_estado
        })

    except ValueError as e:
        logger.warning(f"Transicion de estado invalida: {e}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error actualizando orden: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Error actualizando orden"
        )


@router.post("/whatsapp/incoming", response_model=ResponseEnvelope[dict])
async def webhook_whatsapp_incoming(
    request: Request,
    payload: Dict[str, Any],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[dict]:
    """
    WHY: Webhook para mensajes entrantes de WhatsApp.
         Procesa respuestas de clientes y automatiza flujos.
    """

    try:
        logger.info(f"Mensaje WhatsApp entrante: {payload}")

        messages = payload.get("entry", [{}])[0].get("changes", [{}])[0].get("value", {}).get("messages", [])

        processed = []
        for message in messages:
            phone_number = message.get("from")
            message_body = message.get("text", {}).get("body", "")
            message_type = message.get("type")

            logger.info(f"Mensaje de {phone_number}: {message_body}")

            body_lower = message_body.lower()
            respuesta = None

            if body_lower in ["hola", "hi", "hello"]:
                respuesta = "¡Hola! Somos Pit Stop IA. ¿En qué podemos ayudarte? Podés consultar el estado de tu vehículo, agendar una cita o solicitar una cotización."
                processed.append({
                    "phone": phone_number,
                    "action": "greeting_replied",
                    "message": message_body,
                })
            elif "estado" in body_lower:
                query = select(Cliente).where(
                    Cliente.telefono == phone_number,
                    Cliente.deleted_at.is_(None),
                )
                result = await db.execute(query)
                cliente = result.scalar_one_or_none()

                if cliente:
                    respuesta = f"Hola {cliente.razon_social}, para consultar el estado de tu vehículo necesitamos tu número de placa. ¿Nos la compartís?"
                    processed.append({
                        "phone": phone_number,
                        "action": "status_replied",
                        "cliente_id": str(cliente.id),
                        "message": message_body,
                    })
                else:
                    respuesta = "Para consultar el estado de tu vehículo, primero necesitamos registrarte. ¿Nos compartís tu nombre y placa?"
                    processed.append({
                        "phone": phone_number,
                        "action": "cliente_not_found_replied",
                        "message": message_body,
                    })
            elif "cita" in body_lower or "agendar" in body_lower:
                respuesta = "Para agendar una cita, contanos qué servicio necesitás y qué día te queda mejor. Te confirmamos disponibilidad."
                processed.append({
                    "phone": phone_number,
                    "action": "cita_replied",
                    "message": message_body,
                })
            else:
                respuesta = "Gracias por tu mensaje. Un asesor lo revisará y te responderá pronto. Si es urgente, llamanos al taller."
                processed.append({
                    "phone": phone_number,
                    "action": "fallback_replied",
                    "message": message_body,
                })

            # WHY: Enviar respuesta automática via WhatsApp si está configurado
            if respuesta and phone_number:
                from src.services.notifications import TallerNotificationService
                notification_service = TallerNotificationService()
                try:
                    await notification_service.send_custom_notification(
                        phone_number=phone_number,
                        message=respuesta,
                        notification_type="whatsapp_auto_respuesta"
                    )
                except Exception as e:
                    logger.warning(f"No se pudo enviar auto-respuesta a {phone_number}: {e}")

        return ResponseEnvelope(data={
            "message": "Mensaje procesado",
            "messages_count": len(messages),
            "processed": processed,
        })

    except Exception as e:
        logger.error(f"Error procesando mensaje WhatsApp entrante: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Error procesando mensaje"
        )


@router.post("/generic", response_model=ResponseEnvelope[dict])
async def webhook_generic(
    request: Request,
    payload: Dict[str, Any],
    event_type: str,
    signature_valid: Annotated[bool, Depends(verify_webhook_signature)]
) -> ResponseEnvelope[dict]:
    """
    WHY: Webhook genérico para eventos no específicos.
         Permite flexibilidad para nuevos tipos de automatización.
    """

    if not signature_valid:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Webhook signature inválida"
        )

    try:
        logger.info(f"Webhook genérico - {event_type}: {payload}")

        # TODO: Procesar según el tipo de evento
        # TODO: Disparar acciones correspondientes

        return ResponseEnvelope(data={
            "message": "Webhook procesado",
            "event_type": event_type,
            "processed_at": datetime.now(timezone.utc).isoformat()
        })

    except Exception as e:
        logger.error(f"Error procesando webhook genérico: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Error procesando webhook"
        )


@router.get("/health", response_model=ResponseEnvelope[dict])
async def webhooks_health():
    """Health check de sistema de webhooks."""

    return ResponseEnvelope(data={
        "status": "healthy",
        "endpoints_available": [
            "/webhooks/n8n/cita-creada",
            "/webhooks/n8n/recordatorio-programado",
            "/webhooks/n8n/alerta-inventario",
            "/webhooks/n8n/orden-actualizada",
            "/webhooks/whatsapp/incoming",
            "/webhooks/generic"
        ],
        "authentication": "HMAC-SHA256",
        "timestamp": datetime.now(timezone.utc).isoformat()
    })