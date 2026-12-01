"""
src/schemas/ai.py

WHY: Schemas de Pydantic para operaciones de IA del taller.
     Validación de entrada y formato de salida para APIs de IA.

Responsabilidad única: validación y serialización de requests/responses de IA.
NO hace: lógica de IA, llamadas a APIs externas.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field


# ═══════════════════════════════════════════════════════════════
# A1 — Agente de Atención al Cliente
# ═══════════════════════════════════════════════════════════════


class ClienteInterpretarRequest(BaseModel):
    """WHY: Interpretar mensaje entrante de WhatsApp/cliente — clasificar intención y extraer entidades."""

    mensaje: str = Field(..., min_length=3, description="Texto del mensaje del cliente")
    canal: Literal["whatsapp", "web", "presencial"] = Field(
        default="whatsapp", description="Canal de origen del mensaje"
    )
    cliente_id: str | None = Field(None, description="ID del cliente si está identificado")
    historial_contexto: list[str] = Field(
        default_factory=list, description="Últimos mensajes del hilo para contexto"
    )

    model_config = ConfigDict(json_schema_extra={
        "example": {
            "mensaje": "Hola, necesito agendar una cita para revisión de frenos de mi carro",
            "canal": "whatsapp",
            "cliente_id": "550e8400-e29b-41d4-a716-446655440001",
            "historial_contexto": ["Buenos días, ¿en qué le podemos ayudar?"]
        }
    })


class ClienteInterpretarResponse(BaseModel):
    """WHY: Estructura clasificada del mensaje del cliente con intención, entidades y sentimiento."""

    intencion: Literal[
        "agendar_cita",
        "reprogramar_cita",
        "cancelar_cita",
        "confirmar_cita",
        "consultar_estado",
        "queja",
        "cotizacion",
        "urgencia_critica",
        "general",
    ] = Field(..., description="Intención clasificada del mensaje")
    entidades: dict[str, Any] = Field(
        default_factory=dict,
        description=(
            "Entidades extraídas: placa, nombre, fecha_deseada (YYYY-MM-DD), "
            "hora_deseada (HH:MM), servicio_solicitado"
        ),
    )
    sentimiento: Literal["positivo", "neutral", "negativo", "critico"] = Field(
        ..., description="Sentimiento detectado en el mensaje"
    )
    requiere_respuesta_urgente: bool = Field(
        default=False, description="Si el mensaje requiere atención inmediata"
    )
    analisis: "AIResponse"


class ClienteRecepcionRequest(BaseModel):
    """WHY: Capturar y estructurar los síntomas/necesidades descritas por el cliente en recepción."""

    descripcion_cliente: str = Field(..., min_length=10, description="Descripción textual del cliente")
    vehiculo_id: str = Field(..., description="ID del vehículo asociado")
    tipo_visita: Literal["mantenimiento", "reparacion", "revision", "urgencia"] = Field(
        default="reparacion", description="Tipo de visita al taller"
    )

    model_config = ConfigDict(json_schema_extra={
        "example": {
            "descripcion_cliente": "El carro hace un ruido raro cuando freno y a veces tiembla el volante",
            "vehiculo_id": "550e8400-e29b-41d4-a716-446655440000",
            "tipo_visita": "reparacion"
        }
    })


class ClienteRecepcionResponse(BaseModel):
    """WHY: Síntomas y necesidades estructuradas desde el lenguaje natural del cliente."""

    sintomas_estructurados: list[str] = Field(
        ..., description="Síntomas técnicos extraídos de la descripción del cliente"
    )
    servicios_sugeridos: list[str] = Field(
        default_factory=list, description="Servicios que probablemente se requieren"
    )
    preguntas_adicionales: list[str] = Field(
        default_factory=list, description="Preguntas sugeridas para precisar el diagnóstico"
    )
    nivel_urgencia: Literal["bajo", "normal", "alto", "critico"] = Field(
        ..., description="Nivel de urgencia estimado"
    )
    analisis: "AIResponse"


# ═══════════════════════════════════════════════════════════════
# A2 — Agente Comercial
# ═══════════════════════════════════════════════════════════════


class CotizacionLinea(BaseModel):
    """WHY: Línea de detalle en un presupuesto/cotización."""

    concepto: str = Field(..., description="Nombre del concepto")
    tipo: Literal["repuesto", "mano_obra", "servicio", "diagnostico"] = Field(
        ..., description="Tipo de concepto"
    )
    cantidad: float = Field(default=1.0, ge=0, description="Cantidad")
    precio_unitario: float = Field(..., ge=0, description="Precio unitario")
    subtotal: float = Field(..., ge=0, description="Subtotal de la línea")
    nota: str = Field(default="", description="Nota adicional")


class ComercialCotizarRequest(BaseModel):
    """WHY: Solicitar generación de presupuesto desde diagnóstico y lista de repuestos/servicios."""

    orden_id: str = Field(..., description="ID de la orden de trabajo")
    diagnosticos: list[str] = Field(..., description="Lista de diagnósticos realizados")
    repuestos_ids: list[str] = Field(default_factory=list, description="IDs de repuestos requeridos")
    servicios_ids: list[str] = Field(default_factory=list, description="IDs de servicios requeridos")

    model_config = ConfigDict(json_schema_extra={
        "example": {
            "orden_id": "660e8400-e29b-41d4-a716-446655440000",
            "diagnosticos": ["Desgaste de pastillas de freno delanteras", "Disco de freno con ligera deformación"],
            "repuestos_ids": ["770e8400-0001", "770e8400-0002"],
            "servicios_ids": ["880e8400-0001"]
        }
    })


class ComercialCotizarResponse(BaseModel):
    """WHY: Presupuesto estructurado listo para enviar al cliente."""

    lineas: list[CotizacionLinea] = Field(..., description="Líneas de detalle del presupuesto")
    subtotal: float = Field(..., ge=0, description="Subtotal antes de descuentos")
    descuento_aplicado: float = Field(default=0.0, ge=0, description="Descuento aplicado")
    total: float = Field(..., ge=0, description="Total final del presupuesto")
    tiempo_estimado_horas: float = Field(..., ge=0, description="Tiempo estimado de trabajo")
    fecha_probable_entrega: str | None = Field(None, description="Fecha probable de entrega")
    condiciones: list[str] = Field(
        default_factory=list, description="Condiciones comerciales y notas importantes"
    )
    analisis: "AIResponse"


class ComercialDescuentoRequest(BaseModel):
    """WHY: Validar aplicación de descuento contra políticas comerciales del taller."""

    orden_id: str = Field(..., description="ID de la orden de trabajo")
    subtotal: float = Field(..., ge=0, description="Subtotal de la orden")
    descuento_solicitado: float = Field(..., ge=0, description="Porcentaje de descuento solicitado (0-100)")
    motivo: str | None = Field(None, description="Motivo del descuento")

    model_config = ConfigDict(json_schema_extra={
        "example": {
            "orden_id": "660e8400-e29b-41d4-a716-446655440000",
            "subtotal": 450000.0,
            "descuento_solicitado": 15.0,
            "motivo": "Cliente recurrente, tercera visita en el mes"
        }
    })


class ComercialDescuentoResponse(BaseModel):
    """WHY: Resultado de validación de descuento con justificación."""

    aprobado: bool = Field(..., description="Si el descuento fue aprobado")
    porcentaje_maximo_permitido: float = Field(
        ..., description="Porcentaje máximo permitido según política"
    )
    descuento_final: float = Field(..., ge=0, description="Descuento final aplicado")
    justificacion: str = Field(..., description="Justificación de la decisión")
    requiere_autorizacion_gerente: bool = Field(
        default=False, description="Si requiere autorización adicional del gerente"
    )
    analisis: "AIResponse"


# ═══════════════════════════════════════════════════════════════
# A3 — Agente de Diagnóstico Técnico
# ═══════════════════════════════════════════════════════════════


class DiagnosticoComplementarioRequest(BaseModel):
    """WHY: Diagnóstico adicional cuando la prueba de ruta falla o se detectan nuevos síntomas."""

    orden_id: str = Field(..., description="ID de la orden de trabajo")
    diagnostico_inicial: str = Field(..., description="Resumen del diagnóstico inicial")
    resultado_prueba_ruta: str = Field(..., description="Resultado de la prueba de ruta")
    sintomas_adicionales: str | None = Field(None, description="Nuevos síntomas detectados")
    vehiculo_id: str = Field(..., description="ID del vehículo")

    model_config = ConfigDict(json_schema_extra={
        "example": {
            "orden_id": "660e8400-e29b-41d4-a716-446655440000",
            "diagnostico_inicial": "Cambio de pastillas de freno delanteras realizado",
            "resultado_prueba_ruta": "Persiste vibración al frenar a más de 60 km/h",
            "sintomas_adicionales": "Ligero tironeo hacia la derecha al frenar",
            "vehiculo_id": "550e8400-e29b-41d4-a716-446655440000"
        }
    })


class DiagnosticoComplementarioResponse(BaseModel):
    """WHY: Diagnósticos adicionales y pasos de verificación sugeridos por IA."""

    diagnosticos_adicionales: list[str] = Field(
        ..., description="Nuevos diagnósticos sugeridos"
    )
    pasos_verificacion: list[str] = Field(
        ..., description="Pasos concretos de verificación para el técnico"
    )
    requiere_presupuesto_adicional: bool = Field(
        ..., description="Si se necesita generar un presupuesto complementario"
    )
    analisis: "AIResponse"


class InspeccionVehiculoRequest(BaseModel):
    """WHY: Guiar la inspección visual y funcional del vehículo al ingreso al taller."""

    vehiculo_id: str = Field(..., description="ID del vehículo a inspeccionar")
    orden_id: str | None = Field(None, description="ID de la orden si ya existe")

    model_config = ConfigDict(json_schema_extra={
        "example": {
            "vehiculo_id": "550e8400-e29b-41d4-a716-446655440000",
            "orden_id": "660e8400-e29b-41d4-a716-446655440000"
        }
    })


class InspeccionVehiculoResponse(BaseModel):
    """WHY: Checklist de inspección vehicular generado por IA con hallazgos y recomendaciones."""

    checklist: list[dict[str, Any]] = Field(
        ..., description="Items de inspección con estado (ok/observacion/falla)"
    )
    hallazgos: list[str] = Field(
        default_factory=list, description="Hallazgos relevantes encontrados"
    )
    nivel_riesgo: Literal["bajo", "medio", "alto", "critico"] = Field(
        ..., description="Nivel de riesgo general del vehículo"
    )
    requiere_autorizacion_cliente: bool = Field(
        default=False, description="Si alguno de los hallazgos requiere aprobación del cliente"
    )
    analisis: "AIResponse"


# ═══════════════════════════════════════════════════════════════
# Schemas originales A3 — Diagnóstico
# ═══════════════════════════════════════════════════════════════


class DiagnosticoRequest(BaseModel):
    """Request para diagnóstico de vehículo con IA."""

    vehiculo_id: str = Field(..., description="ID del vehículo")
    sintomas: str = Field(..., min_length=10, description="Descripción de síntomas reportados")
    contexto_adicional: str | None = Field(None, description="Contexto adicional del problema")
    urgencia: str = Field(default="normal", description="Nivel de urgencia: bajo, normal, alto, critico")

    model_config = ConfigDict(json_schema_extra={
        "example": {
            "vehiculo_id": "550e8400-e29b-41d4-a716-446655440000",
            "sintomas": "El motor hace un ruido extraño al acelerar y vibra en ralentí",
            "contexto_adicional": "Comenzó después del último cambio de aceite",
            "urgencia": "alto"
        }
    })


class ServicioRecommendationRequest(BaseModel):
    """
    DEPRECATED: Fase 5 — Reemplazado por ComercialCotizarRequest (A2).
                Las recomendaciones de servicios ahora las genera el Agente Comercial,
                no un agente de planificación separado.
    """

    vehiculo_id: str = Field(..., description="ID del vehículo")
    incluir_historial: bool = Field(default=True, description="Incluir historial de servicios")
    tipo_mantenimiento: str = Field(
        default="preventivo",
        description="Tipo: preventivo, correctivo, completo"
    )

    model_config = ConfigDict(json_schema_extra={
        "example": {
            "vehiculo_id": "550e8400-e29b-41d4-a716-446655440000",
            "incluir_historial": True,
            "tipo_mantenimiento": "preventivo"
        }
    })


class InventarioOptimizationRequest(BaseModel):
    """
    DEPRECATED: Fase 5 — Reemplazado por flujo n8n + reglas en ProductoService.
                La optimización de inventario no requiere IA, se gestiona con
                alertas automáticas de stock mínimo y forecasting determinista.
    """

    categoria: str | None = Field(None, description="Categoría específica a analizar")
    periodo_analisis_dias: int = Field(default=30, ge=7, le=365, description="Período de análisis en días")
    incluir_tendencias: bool = Field(default=True, description="Incluir análisis de tendencias")

    model_config = ConfigDict(json_schema_extra={
        "example": {
            "categoria": "Lubricantes",
            "periodo_analisis_dias": 60,
            "incluir_tendencias": True
        }
    })


class EficienciaAnalysisRequest(BaseModel):
    """
    DEPRECATED: Fase 5 — Reemplazado por dashboard SQL + flujo n8n de métricas.
                El análisis de eficiencia se obtiene directamente de la BD sin IA.
    """

    periodo_dias: int = Field(default=30, ge=7, le=365, description="Período de análisis")
    incluir_metricas_empleados: bool = Field(default=True, description="Incluir métricas de empleados")
    incluir_metricas_financieras: bool = Field(default=False, description="Incluir métricas financieras")

    model_config = ConfigDict(json_schema_extra={
        "example": {
            "periodo_dias": 30,
            "incluir_metricas_empleados": True,
            "incluir_metricas_financieras": False
        }
    })


class AIResponse(BaseModel):
    """Respuesta estándar de IA."""

    success: bool = Field(..., description="Si la operación fue exitosa")
    content: str = Field(..., description="Contenido de la respuesta de IA")
    agent_used: str = Field(..., description="Agente de IA utilizado")
    processing_time_ms: int = Field(..., description="Tiempo de procesamiento en ms")
    confidence: float = Field(default=0.0, ge=0.0, le=1.0, description="Nivel de confianza")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Metadatos adicionales")
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc), description="Timestamp de respuesta")

    model_config = ConfigDict(json_schema_extra={
        "example": {
            "success": True,
            "content": "Basándome en los síntomas descritos, recomiendo verificar...",
            "agent_used": "claude-sonnet",
            "processing_time_ms": 1250,
            "confidence": 0.85,
            "metadata": {"tokens_used": 150},
            "timestamp": "2026-06-01T20:30:00Z"
        }
    })


class DiagnosticoResponse(BaseModel):
    """Respuesta específica para diagnóstico."""

    diagnostico: AIResponse
    pasos_recomendados: List[str] = Field(..., description="Pasos de diagnóstico sugeridos")
    herramientas_necesarias: List[str] = Field(default_factory=list, description="Herramientas necesarias")
    tiempo_estimado_horas: float | None = Field(None, description="Tiempo estimado de diagnóstico")
    nivel_urgencia: str = Field(..., description="Nivel de urgencia evaluado por IA")

    model_config = ConfigDict(json_schema_extra={
        "example": {
            "diagnostico": {
                "success": True,
                "content": "Los síntomas sugieren un problema en el motor...",
                "agent_used": "claude-sonnet",
                "processing_time_ms": 1200,
                "confidence": 0.8
            },
            "pasos_recomendados": [
                "Verificar nivel y calidad del aceite de motor",
                "Realizar prueba de compresión de cilindros",
                "Inspeccionar filtro de aire"
            ],
            "herramientas_necesarias": ["Medidor de compresión", "OBD-II Scanner"],
            "tiempo_estimado_horas": 1.5,
            "nivel_urgencia": "alto"
        }
    })


class ServicioRecommendation(BaseModel):
    """Recomendación de servicio individual."""

    servicio_tipo: str = Field(..., description="Tipo de servicio recomendado")
    descripcion: str = Field(..., description="Descripción del servicio")
    prioridad: str = Field(..., description="Prioridad: baja, media, alta, critica")
    razon: str = Field(..., description="Razón de la recomendación")
    tiempo_estimado_horas: float | None = Field(None, description="Tiempo estimado")
    costo_estimado: float | None = Field(None, description="Costo estimado")

    model_config = ConfigDict(json_schema_extra={
        "example": {
            "servicio_tipo": "Cambio de aceite",
            "descripcion": "Cambio de aceite y filtro según especificaciones del fabricante",
            "prioridad": "alta",
            "razon": "Han pasado 6 meses desde el último cambio",
            "tiempo_estimado_horas": 0.5,
            "costo_estimado": 75.00
        }
    })


class ServicioRecommendationResponse(BaseModel):
    """
    DEPRECATED: Fase 5 — Reemplazado por ComercialCotizarResponse (A2).
                Las recomendaciones ahora se integran en el presupuesto comercial.
    """

    analisis: AIResponse
    recomendaciones: List[ServicioRecommendation] = Field(..., description="Lista de servicios recomendados")
    proximo_servicio_km: int | None = Field(None, description="Próximo servicio por kilometraje")
    alertas: List[str] = Field(default_factory=list, description="Alertas importantes")

    model_config = ConfigDict(json_schema_extra={
        "example": {
            "analisis": {
                "success": True,
                "content": "Basándome en el historial del vehículo...",
                "agent_used": "claude-sonnet",
                "processing_time_ms": 1500,
                "confidence": 0.9
            },
            "recomendaciones": [
                {
                    "servicio_tipo": "Cambio de aceite",
                    "descripcion": "Mantenimiento preventivo requerido",
                    "prioridad": "alta",
                    "razon": "Intervalos de mantenimiento",
                    "tiempo_estimado_horas": 0.5,
                    "costo_estimado": 75.00
                }
            ],
            "proximo_servicio_km": 85000,
            "alertas": ["Revisar frenos en próxima visita"]
        }
    })


class InventarioRecommendation(BaseModel):
    """Recomendación de inventario."""

    producto_id: str = Field(..., description="ID del producto")
    producto_descripcion: str = Field(..., description="Descripción del producto")
    accion_recomendada: str = Field(..., description="Acción: reabastecer, reducir, mantener")
    cantidad_sugerida: int = Field(..., description="Cantidad sugerida")
    razon: str = Field(..., description="Razón de la recomendación")
    prioridad: str = Field(..., description="Prioridad de la acción")

    model_config = ConfigDict(json_schema_extra={
        "example": {
            "producto_id": "dd7638f0-8d59-44f8-94c0-0cedae2f64b9",
            "producto_descripcion": "Aceite motor sintético 5W-30",
            "accion_recomendada": "reabastecer",
            "cantidad_sugerida": 25,
            "razon": "Stock actual bajo y alta demanda en últimas 4 semanas",
            "prioridad": "alta"
        }
    })


class InventarioOptimizationResponse(BaseModel):
    """
    DEPRECATED: Fase 5 — Reemplazado por flujo n8n + reglas en ProductoService.
    """

    analisis: AIResponse
    recomendaciones: List[InventarioRecommendation] = Field(..., description="Recomendaciones de inventario")
    resumen_ejecutivo: str = Field(..., description="Resumen ejecutivo del análisis")
    metricas_clave: Dict[str, Any] = Field(default_factory=dict, description="Métricas clave identificadas")

    model_config = ConfigDict(json_schema_extra={
        "example": {
            "analisis": {
                "success": True,
                "content": "Análisis de inventario completado...",
                "agent_used": "claude-sonnet",
                "processing_time_ms": 2000,
                "confidence": 0.85
            },
            "recomendaciones": [],
            "resumen_ejecutivo": "Se identificaron 5 productos críticos que requieren reabastecimiento",
            "metricas_clave": {
                "productos_bajo_stock": 5,
                "valor_inventario_total": 15000,
                "rotacion_promedio_dias": 45
            }
        }
    })


class EficienciaMetrica(BaseModel):
    """Métrica de eficiencia individual."""

    nombre_metrica: str = Field(..., description="Nombre de la métrica")
    valor_actual: float = Field(..., description="Valor actual")
    valor_objetivo: float | None = Field(None, description="Valor objetivo")
    tendencia: str = Field(..., description="Tendencia: mejorando, estable, empeorando")
    recomendacion: str = Field(..., description="Recomendación para mejorar")

    model_config = ConfigDict(json_schema_extra={
        "example": {
            "nombre_metrica": "Tiempo promedio por servicio",
            "valor_actual": 2.5,
            "valor_objetivo": 2.0,
            "tendencia": "empeorando",
            "recomendacion": "Revisar asignación de técnicos especializados"
        }
    })


class EficienciaAnalysisResponse(BaseModel):
    """
    DEPRECATED: Fase 5 — Reemplazado por dashboard SQL + flujo n8n de métricas.
    """

    analisis: AIResponse
    metricas: List[EficienciaMetrica] = Field(..., description="Métricas de eficiencia analizadas")
    recomendaciones_generales: List[str] = Field(..., description="Recomendaciones generales")
    puntos_fuertes: List[str] = Field(..., description="Puntos fuertes identificados")
    areas_mejora: List[str] = Field(..., description="Áreas de mejora prioritarias")
    score_eficiencia: float = Field(..., ge=0.0, le=10.0, description="Score general de eficiencia")

    model_config = ConfigDict(json_schema_extra={
        "example": {
            "analisis": {
                "success": True,
                "content": "Análisis de eficiencia completado...",
                "agent_used": "claude-sonnet",
                "processing_time_ms": 2500,
                "confidence": 0.9
            },
            "metricas": [],
            "recomendaciones_generales": [
                "Implementar sistema de citas más eficiente",
                "Capacitar técnicos en diagnóstico rápido"
            ],
            "puntos_fuertes": ["Buen control de inventario", "Alta satisfacción del cliente"],
            "areas_mejora": ["Tiempo de espera", "Eficiencia en diagnósticos"],
            "score_eficiencia": 7.2
        }
    })