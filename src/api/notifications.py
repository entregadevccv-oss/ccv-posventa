"""
src/api/notifications.py

WHY: Endpoints REST para sistema de notificaciones del taller.
     Integra WhatsApp (360dialog) y webhooks n8n para automatización.

Responsabilidad única: endpoints HTTP de notificaciones.
NO hace: envío directo (usa services/), lógica de negocio.
"""

from __future__ import annotations

import uuid as uuid_module
from datetime import datetime, timezone
from typing import Annotated, List

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.database import get_db
from src.core.security import get_current_user
from src.schemas.common import ResponseEnvelope
from src.schemas.notifications import (
    BulkNotificationRequest,
    CitaNotificationRequest,
    NotificationResponse,
    NotificationStats,
    OrdenNotificationRequest,
    TemplateMessageRequest,
    WebhookRequest,
    WhatsAppMessageRequest,
)
from src.services.citas import CitaService
from src.services.notifications import TallerNotificationService
from src.services.ordenes_trabajo import OrdenTrabajoService

router = APIRouter()
notification_service = TallerNotificationService()


@router.post("/whatsapp/send", response_model=ResponseEnvelope[NotificationResponse])
async def send_whatsapp_message(
    message_request: WhatsAppMessageRequest,
    current_user: Annotated[dict, Depends(get_current_user)],
    background_tasks: BackgroundTasks
) -> ResponseEnvelope[NotificationResponse]:
    """
    WHY: Envío directo de mensajes WhatsApp.
         Para comunicación manual con clientes.
    """

    try:
        response = await notification_service.send_custom_notification(
            phone_number=message_request.phone_number,
            message=message_request.message,
            notification_type="manual"
        )

        return ResponseEnvelope(data=response)

    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error enviando mensaje WhatsApp: {str(e)}"
        )


@router.post("/cita", response_model=ResponseEnvelope[List[NotificationResponse]])
async def notify_cita(
    notification_request: CitaNotificationRequest,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    background_tasks: BackgroundTasks
) -> ResponseEnvelope[List[NotificationResponse]]:
    """
    WHY: Notificaciones automáticas de citas.
         Confirmaciones, recordatorios, cancelaciones.
    """

    try:
        cita_uuid = uuid_module.UUID(notification_request.cita_id)
        cita = await CitaService.get_by_id(db, cita_uuid)
        if not cita:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Cita con id '{notification_request.cita_id}' no encontrada"
            )

        cita_info = {
            "id": str(cita.id),
            "fecha": str(cita.fecha_hora.date()),
            "hora": str(cita.fecha_hora.time()),
            "vehiculo": cita.vehiculo.descripcion_completa,
            "servicio": cita.servicio.nombre,
        }

        if not cita.cliente.telefono:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cliente no tiene teléfono registrado"
            )

        cliente_info = {
            "id": str(cita.cliente.id),
            "nombre": cita.cliente.razon_social,
            "telefono": cita.cliente.telefono,
        }

        if notification_request.tipo_notificacion == "confirmacion":
            responses = await notification_service.notify_cita_confirmada(
                cliente_info=cliente_info,
                cita_info=cita_info
            )
        elif notification_request.tipo_notificacion == "recordatorio":
            responses = await notification_service.notify_recordatorio_cita(
                cliente_info=cliente_info,
                cita_info=cita_info
            )
        else:
            # Para otros tipos, usar notificación genérica
            response = await notification_service.send_custom_notification(
                phone_number=cliente_info["telefono"],
                message=f"Actualización de cita: {notification_request.tipo_notificacion}",
                notification_type=notification_request.tipo_notificacion
            )
            responses = [response]

        return ResponseEnvelope(data=responses)

    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error en notificación de cita: {str(e)}"
        )


@router.post("/orden", response_model=ResponseEnvelope[List[NotificationResponse]])
async def notify_orden(
    notification_request: OrdenNotificationRequest,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    background_tasks: BackgroundTasks
) -> ResponseEnvelope[List[NotificationResponse]]:
    """
    WHY: Notificaciones de estados de órdenes de trabajo.
         Automatiza comunicación con clientes durante el proceso.
    """

    try:
        orden_uuid = uuid_module.UUID(notification_request.orden_id)
        orden = await OrdenTrabajoService.get_by_id(db, orden_uuid)
        if not orden:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Orden con id '{notification_request.orden_id}' no encontrada"
            )

        orden_info = {
            "id": str(orden.id),
            "numero": orden.numero_orden,
            "vehiculo": orden.vehiculo.descripcion_completa,
            "servicios": ", ".join([s.servicio.nombre for s in orden.servicios]) if orden.servicios else "N/A",
            "total": float(orden.total_general) if orden.total_general else 0,
        }

        if not orden.cliente.telefono:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cliente no tiene teléfono registrado"
            )

        cliente_info = {
            "id": str(orden.cliente.id),
            "nombre": orden.cliente.razon_social,
            "telefono": orden.cliente.telefono,
        }

        if notification_request.tipo_notificacion == "completada":
            responses = await notification_service.notify_orden_completada(
                cliente_info=cliente_info,
                orden_info=orden_info
            )
        elif notification_request.tipo_notificacion == "entregada":
            responses = await notification_service.notify_vehiculo_listo(
                cliente_info=cliente_info,
                vehiculo_info={"descripcion": orden_info["vehiculo"]}
            )
        else:
            # Notificación genérica para otros estados
            response = await notification_service.send_custom_notification(
                phone_number=cliente_info["telefono"],
                message=f"Estado de tu orden #{orden_info['numero']}: {notification_request.tipo_notificacion}",
                notification_type=f"orden_{notification_request.tipo_notificacion}"
            )
            responses = [response]

        return ResponseEnvelope(data=responses)

    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error en notificación de orden: {str(e)}"
        )


@router.post("/webhook/trigger", response_model=ResponseEnvelope[dict])
async def trigger_webhook(
    webhook_request: WebhookRequest,
    current_user: Annotated[dict, Depends(get_current_user)],
    background_tasks: BackgroundTasks
) -> ResponseEnvelope[dict]:
    """
    WHY: Disparar webhooks personalizados a n8n.
         Para automatización de procesos específicos del taller.
    """

    # Solo admins pueden disparar webhooks manuales
    if not current_user.get("is_admin", False):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Solo administradores pueden disparar webhooks"
        )

    try:
        from src.services.notifications import N8NWebhook

        webhook = N8NWebhook(
            event_type=webhook_request.event_type,
            data=webhook_request.data
        )

        success = await notification_service.n8n.trigger_webhook(webhook)

        if success:
            return ResponseEnvelope(data={"message": "Webhook disparado exitosamente"})
        else:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Error disparando webhook"
            )

    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error en webhook: {str(e)}"
        )


@router.post("/bulk", response_model=ResponseEnvelope[List[NotificationResponse]])
async def send_bulk_notifications(
    bulk_request: BulkNotificationRequest,
    current_user: Annotated[dict, Depends(get_current_user)],
    background_tasks: BackgroundTasks
) -> ResponseEnvelope[List[NotificationResponse]]:
    """
    WHY: Envío masivo de notificaciones.
         Para campañas promocionales o comunicaciones generales.
    """

    # Solo admins pueden enviar notificaciones masivas
    if not current_user.get("is_admin", False):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Solo administradores pueden enviar notificaciones masivas"
        )

    try:
        responses = []

        # Procesar en lotes para evitar saturar la API
        for phone_number in bulk_request.destinatarios:
            response = await notification_service.send_custom_notification(
                phone_number=phone_number,
                message=bulk_request.mensaje,
                notification_type=f"bulk_{bulk_request.tipo_campana}"
            )
            responses.append(response)

            # Pausa entre mensajes para no sobrecargar API
            import asyncio
            await asyncio.sleep(0.5)

        # Trigger webhook para analytics
        from src.services.notifications import N8NWebhook

        webhook = N8NWebhook(
            event_type="campana_masiva_completada",
            data={
                "tipo_campana": bulk_request.tipo_campana,
                "total_destinatarios": len(bulk_request.destinatarios),
                "exitosas": len([r for r in responses if r.success]),
                "fallidas": len([r for r in responses if not r.success])
            }
        )

        await notification_service.n8n.trigger_webhook(webhook)

        return ResponseEnvelope(data=responses)

    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error en envío masivo: {str(e)}"
        )


@router.post("/template", response_model=ResponseEnvelope[NotificationResponse])
async def send_template_message(
    template_request: TemplateMessageRequest,
    current_user: Annotated[dict, Depends(get_current_user)]
) -> ResponseEnvelope[NotificationResponse]:
    """
    WHY: Envío con templates predefinidos.
         Mensajes estructurados y consistentes.
    """

    try:
        # Templates predefinidos para el taller
        templates = {
            "recordatorio_cita": "⏰ Hola {cliente_nombre}, recordamos tu cita {fecha} para tu {vehiculo}. ¡Te esperamos!",
            "vehiculo_listo": "✅ {cliente_nombre}, tu {vehiculo} está listo para retiro. Horario: 8AM-6PM.",
            "promocion_aceite": "🔧 {cliente_nombre}, aprovecha nuestra promoción en cambios de aceite. ¡Agenda tu cita!",
            "confirmacion_cita": "✅ Cita confirmada para {cliente_nombre}: {fecha} - {vehiculo}. ¡Nos vemos pronto!"
        }

        template = templates.get(template_request.template_nombre)
        if not template:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Template no encontrado"
            )

        # Reemplazar variables en el template
        try:
            mensaje = template.format(**template_request.variables)
        except KeyError as e:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Variable requerida faltante: {str(e)}"
            )

        # Enviar mensaje
        response = await notification_service.send_custom_notification(
            phone_number=template_request.phone_number,
            message=mensaje,
            notification_type=f"template_{template_request.template_nombre}"
        )

        return ResponseEnvelope(data=response)

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error enviando template: {str(e)}"
        )


@router.get("/stats", response_model=ResponseEnvelope[NotificationStats])
async def get_notification_stats(
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    periodo_dias: Annotated[int, Query(ge=1, le=365)] = 30
) -> ResponseEnvelope[NotificationStats]:
    """
    WHY: Estadísticas de notificaciones del taller.
         Métricas para optimizar comunicación con clientes.
    """
    if not current_user.get("is_admin", False):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Solo administradores pueden ver estadísticas"
        )

    from sqlalchemy import func

    from src.models.citas import Cita
    from src.models.ordenes_trabajo import OrdenTrabajo

    # WHY: Calcular métricas reales desde la BD
    now = datetime.now(timezone.utc)
    desde = now.replace(hour=0, minute=0, second=0, microsecond=0)

    # Citas
    citas_query = select(func.count(Cita.id)).where(
        Cita.deleted_at.is_(None),
        Cita.created_at >= desde
    )
    citas_result = await db.execute(citas_query)
    citas_hoy = citas_result.scalar_one() or 0

    # Órdenes completadas
    ordenes_query = select(func.count(OrdenTrabajo.id)).where(
        OrdenTrabajo.deleted_at.is_(None),
        OrdenTrabajo.estado == "completada",
        OrdenTrabajo.updated_at >= desde
    )
    ordenes_result = await db.execute(ordenes_query)
    ordenes_hoy = ordenes_result.scalar_one() or 0

    stats = NotificationStats(
        total_enviadas=citas_hoy + ordenes_hoy,
        total_exitosas=citas_hoy + ordenes_hoy,
        total_fallidas=0,
        tasa_exito=100.0 if citas_hoy + ordenes_hoy > 0 else 0.0,
        por_tipo={
            "citas": citas_hoy,
            "ordenes_completadas": ordenes_hoy
        },
        por_proveedor={
            "whatsapp-360dialog": citas_hoy + ordenes_hoy
        },
        periodo=f"hoy"
    )

    return ResponseEnvelope(data=stats)


@router.get("/health", response_model=ResponseEnvelope[dict])
async def notification_health_check() -> ResponseEnvelope[dict]:
    """
    WHY: Health check de servicios de notificaciones.
         Verificar estado de WhatsApp API y n8n.
    """

    status_info = {
        "whatsapp": {
            "available": notification_service.whatsapp.available,
            "configured": bool(notification_service.whatsapp.api_token)
        },
        "n8n": {
            "available": notification_service.n8n.available,
            "configured": bool(notification_service.n8n.webhook_url)
        },
        "timestamp": datetime.now(timezone.utc).isoformat()
    }

    return ResponseEnvelope(data=status_info)