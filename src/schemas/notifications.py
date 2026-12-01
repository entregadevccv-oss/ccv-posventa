"""
src/schemas/notifications.py

WHY: Schemas de Pydantic para sistema de notificaciones del taller.
     Validación para WhatsApp, n8n webhooks y notificaciones automáticas.

Responsabilidad única: validación de datos de notificaciones.
NO hace: envío de notificaciones, lógica de webhooks.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator


class WhatsAppMessageRequest(BaseModel):
    """Request para envío de mensaje WhatsApp."""

    phone_number: str = Field(..., description="Número de teléfono del destinatario")
    message: str = Field(..., min_length=1, max_length=4096, description="Contenido del mensaje")
    message_type: str = Field(default="text", description="Tipo de mensaje")

    @field_validator('phone_number')
    @classmethod
    def validate_phone_number(cls, v: str) -> str:
        """Validar formato de número de teléfono."""
        # Limpiar número
        phone = "".join(filter(str.isdigit, v))
        if len(phone) < 10:
            raise ValueError("Número de teléfono debe tener al menos 10 dígitos")
        return phone

    model_config = ConfigDict(json_schema_extra={
        "example": {
            "phone_number": "+573001234567",
            "message": "Hola, tu vehículo está listo para retiro.",
            "message_type": "text"
        }
    })


class NotificationResponse(BaseModel):
    """Respuesta de envío de notificación."""

    success: bool = Field(..., description="Si la notificación fue enviada")
    message_id: str | None = Field(None, description="ID del mensaje enviado")
    error: str | None = Field(None, description="Mensaje de error si falla")
    provider: str = Field(..., description="Proveedor utilizado")
    timestamp: datetime = Field(..., description="Timestamp del envío")

    model_config = ConfigDict(json_schema_extra={
        "example": {
            "success": True,
            "message_id": "wamid.ABC123...",
            "error": None,
            "provider": "whatsapp-360dialog",
            "timestamp": "2026-06-01T20:35:00Z"
        }
    })


class CitaNotificationRequest(BaseModel):
    """Request para notificación de cita."""

    cita_id: str = Field(..., description="ID de la cita")
    tipo_notificacion: str = Field(..., description="Tipo: confirmacion, recordatorio, cancelacion")

    @field_validator('tipo_notificacion')
    @classmethod
    def validate_tipo(cls, v: str) -> str:
        tipos_validos = ["confirmacion", "recordatorio", "cancelacion", "reprogramacion"]
        if v not in tipos_validos:
            raise ValueError(f"Tipo debe ser uno de: {', '.join(tipos_validos)}")
        return v

    model_config = ConfigDict(json_schema_extra={
        "example": {
            "cita_id": "550e8400-e29b-41d4-a716-446655440000",
            "tipo_notificacion": "recordatorio"
        }
    })


class OrdenNotificationRequest(BaseModel):
    """Request para notificación de orden de trabajo."""

    orden_id: str = Field(..., description="ID de la orden de trabajo")
    tipo_notificacion: str = Field(..., description="Tipo de notificación")

    @field_validator('tipo_notificacion')
    @classmethod
    def validate_tipo(cls, v: str) -> str:
        tipos_validos = ["iniciada", "en_proceso", "completada", "entregada", "pendiente_pago"]
        if v not in tipos_validos:
            raise ValueError(f"Tipo debe ser uno de: {', '.join(tipos_validos)}")
        return v

    model_config = ConfigDict(json_schema_extra={
        "example": {
            "orden_id": "550e8400-e29b-41d4-a716-446655440000",
            "tipo_notificacion": "completada"
        }
    })


class WebhookRequest(BaseModel):
    """Request para webhook genérico."""

    event_type: str = Field(..., description="Tipo de evento")
    data: Dict[str, Any] = Field(..., description="Datos del evento")
    target_url: str | None = Field(None, description="URL específica si es diferente a la configurada")

    model_config = ConfigDict(json_schema_extra={
        "example": {
            "event_type": "orden_completada",
            "data": {
                "orden_id": "123",
                "cliente_id": "456",
                "total": 150.00
            },
            "target_url": None
        }
    })


class BulkNotificationRequest(BaseModel):
    """Request para envío masivo de notificaciones."""

    destinatarios: List[str] = Field(..., description="Lista de números de teléfono")
    mensaje: str = Field(..., min_length=1, max_length=4096, description="Mensaje a enviar")
    tipo_campana: str = Field(..., description="Tipo de campaña")

    @field_validator('destinatarios')
    @classmethod
    def validate_destinatarios(cls, v: list[str]) -> list[str]:
        if len(v) == 0:
            raise ValueError("Debe haber al menos un destinatario")
        if len(v) > 100:
            raise ValueError("Máximo 100 destinatarios por lote")
        return v

    @field_validator('tipo_campana')
    @classmethod
    def validate_tipo_campana(cls, v: str) -> str:
        tipos_validos = ["promocional", "informativo", "recordatorio", "emergencia"]
        if v not in tipos_validos:
            raise ValueError(f"Tipo debe ser uno de: {', '.join(tipos_validos)}")
        return v

    model_config = ConfigDict(json_schema_extra={
        "example": {
            "destinatarios": ["+573001234567", "+573001234568"],
            "mensaje": "Recordatorio: Tenemos promociones en cambios de aceite este mes.",
            "tipo_campana": "promocional"
        }
    })


class NotificationTemplate(BaseModel):
    """Template de notificación reutilizable."""

    nombre: str = Field(..., description="Nombre identificativo del template")
    contenido: str = Field(..., description="Contenido con variables {variable}")
    variables: List[str] = Field(..., description="Lista de variables disponibles")
    tipo: str = Field(..., description="Tipo de template")

    @field_validator('tipo')
    @classmethod
    def validate_tipo(cls, v: str) -> str:
        tipos_validos = ["cita", "orden", "recordatorio", "promocional", "general"]
        if v not in tipos_validos:
            raise ValueError(f"Tipo debe ser uno de: {', '.join(tipos_validos)}")
        return v

    model_config = ConfigDict(json_schema_extra={
        "example": {
            "nombre": "recordatorio_cita",
            "contenido": "Hola {cliente_nombre}, recordatorio de tu cita {fecha} para tu {vehiculo}",
            "variables": ["cliente_nombre", "fecha", "vehiculo"],
            "tipo": "recordatorio"
        }
    })


class TemplateMessageRequest(BaseModel):
    """Request para envío con template."""

    phone_number: str = Field(..., description="Número de teléfono")
    template_nombre: str = Field(..., description="Nombre del template")
    variables: Dict[str, str] = Field(..., description="Valores para las variables")

    model_config = ConfigDict(json_schema_extra={
        "example": {
            "phone_number": "+573001234567",
            "template_nombre": "recordatorio_cita",
            "variables": {
                "cliente_nombre": "Juan Pérez",
                "fecha": "15 de junio a las 2:00 PM",
                "vehiculo": "Toyota Corolla"
            }
        }
    })


class NotificationHistory(BaseModel):
    """Historial de notificación enviada."""

    id: str
    destinatario: str
    contenido: str
    tipo: str
    estado: str
    fecha_envio: datetime
    proveedor: str
    message_id: str | None = None
    error: str | None = None

    model_config = ConfigDict(json_schema_extra={
        "example": {
            "id": "550e8400-e29b-41d4-a716-446655440000",
            "destinatario": "+573001234567",
            "contenido": "Tu vehículo está listo",
            "tipo": "orden_completada",
            "estado": "enviado",
            "fecha_envio": "2026-06-01T20:35:00Z",
            "proveedor": "whatsapp-360dialog",
            "message_id": "wamid.ABC123",
            "error": None
        }
    })


class NotificationSettings(BaseModel):
    """Configuración de notificaciones del taller."""

    whatsapp_enabled: bool = Field(default=True, description="WhatsApp habilitado")
    n8n_enabled: bool = Field(default=True, description="n8n habilitado")
    auto_confirmacion_citas: bool = Field(default=True, description="Auto confirmación de citas")
    auto_recordatorios: bool = Field(default=True, description="Recordatorios automáticos")
    auto_orden_completada: bool = Field(default=True, description="Notificar órdenes completadas")
    horario_notificaciones_inicio: str = Field(default="08:00", description="Hora inicio")
    horario_notificaciones_fin: str = Field(default="20:00", description="Hora fin")

    model_config = ConfigDict(json_schema_extra={
        "example": {
            "whatsapp_enabled": True,
            "n8n_enabled": True,
            "auto_confirmacion_citas": True,
            "auto_recordatorios": True,
            "auto_orden_completada": True,
            "horario_notificaciones_inicio": "08:00",
            "horario_notificaciones_fin": "20:00"
        }
    })


class NotificationStats(BaseModel):
    """Estadísticas de notificaciones."""

    total_enviadas: int
    total_exitosas: int
    total_fallidas: int
    tasa_exito: float
    por_tipo: Dict[str, int]
    por_proveedor: Dict[str, int]
    periodo: str

    model_config = ConfigDict(json_schema_extra={
        "example": {
            "total_enviadas": 150,
            "total_exitosas": 142,
            "total_fallidas": 8,
            "tasa_exito": 94.7,
            "por_tipo": {
                "recordatorio": 50,
                "orden_completada": 80,
                "confirmacion": 20
            },
            "por_proveedor": {
                "whatsapp-360dialog": 150
            },
            "periodo": "últimos_30_dias"
        }
    })