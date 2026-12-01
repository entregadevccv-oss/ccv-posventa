"""
src/services/ai_agents.py

WHY: Servicio para agentes de IA que asisten en la gestión del taller.
     Integra Claude Sonnet + MiniMax como fallback para operaciones inteligentes.

Responsabilidad única: coordinación de agentes IA para el taller.
NO hace: lógica de negocio del taller, operaciones CRUD.

CHANGELOG:
  - FIX-1: nombre_taller inyectado desde settings en __init__ — elimina NameError en runtime.
  - FIX-2: A2 cotizar_servicio construye bloques <CATALOGO>/<SOLICITUD> en XML con campos
           alineados al schema del prompt (precio_mo_cop, precio_venta_cop).
  - FIX-3: A3 diagnosticar_vehiculo recibe solicitud_a1 + cita_info y construye los 4 bloques
           XML que el prompt de A3 espera (<SOLICITUD>, <VEHICULO>, <CITA>, <RAG>).
  - FIX-4: max_tokens ajustados por agente: A1→800, A2→1500, A3→1500.
  - FIX-5: _format_user_prompt no agrega footer genérico a agentes que responden JSON puro
           (comercial, diagnostico) — evita que el modelo mezcle texto narrativo con JSON.
  - FIX-6: inspeccion_vehiculo y diagnosticar_complementario marcados como métodos legacy
           (fases no cubiertas por A3 rediseñado) con advertencia explícita en docstring.
"""

from __future__ import annotations

import json
import logging
from datetime import datetime
from typing import Any, Dict, List, Optional

import httpx
from pydantic import BaseModel

from src.core.config import get_settings
from src.services.citas import FRANJAS_HORARIO

logger = logging.getLogger(__name__)
settings = get_settings()

_DIAS_SEMANA_ES = (
    "lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo",
)


def _formatear_contexto_fecha() -> str:
    """
    WHY: A1 necesita la fecha/hora real y las franjas de atención reales para
         resolver fechas relativas ("mañana", "el próximo sábado") y no
         proponerle al cliente un horario que el sistema va a rechazar
         después. Lee FRANJAS_HORARIO de src.services.citas — única fuente
         de verdad, evita que este texto se desincronice del horario real.
    """
    ahora = datetime.now()
    dia_actual = _DIAS_SEMANA_ES[ahora.weekday()]
    lineas = [
        f"Fecha y hora actual: {ahora.strftime('%Y-%m-%d %H:%M')} ({dia_actual})",
        "Franjas de atención del taller (fuera de estas franjas NO se puede agendar):",
    ]
    for idx, dia_nombre in enumerate(_DIAS_SEMANA_ES):
        franjas = FRANJAS_HORARIO.get(idx, [])
        if not franjas:
            lineas.append(f"  - {dia_nombre.capitalize()}: cerrado")
            continue
        rangos = ", ".join(f"{ini.strftime('%H:%M')}-{fin.strftime('%H:%M')}" for ini, fin in franjas)
        lineas.append(f"  - {dia_nombre.capitalize()}: {rangos}")
    return "\n".join(lineas)


class AIRequest(BaseModel):
    """Request para agente de IA."""
    prompt: str
    context: Dict[str, Any] = {}
    agent_type: str = "general"
    max_tokens: int = 500
    temperature: float = 0.7


class AIResponse(BaseModel):
    """Respuesta de agente de IA."""
    success: bool
    content: str
    agent_used: str
    processing_time_ms: int
    confidence: float = 0.0
    metadata: Dict[str, Any] = {}


class TallerAIAgent:
    """
    WHY: Agente principal de IA para asistir en operaciones del taller.
         Combina Claude Sonnet + MiniMax con fallback automático.
    """

    def __init__(self):
        self.claude_api_key = getattr(settings, 'ANTHROPIC_API_KEY', None)
        self.minimax_api_key = getattr(settings, 'MINIMAX_API_KEY', None)
        self.claude_available = bool(self.claude_api_key)
        self.minimax_available = bool(self.minimax_api_key)
        # WHY: AI_FORCE_PROVIDER=minimax permite probar MiniMax en un
        # ambiente con ANTHROPIC_API_KEY configurada (ver config.py) — sin
        # esto, MiniMax solo se invoca si Claude falla, lo cual dificulta
        # verificar deliberadamente que MiniMax responde bien.
        self.force_provider = getattr(settings, 'AI_FORCE_PROVIDER', None)
        # FIX-1: nombre_taller resuelto en __init__ desde settings.
        # Configura TALLER_NOMBRE en tu .env; por defecto "CVV Concesionarios".
        self.nombre_taller: str = getattr(settings, 'TALLER_NOMBRE', 'CVV Concesionarios')

    async def process_request(self, request: AIRequest) -> AIResponse:
        """
        WHY: Procesar request con Claude como primary, MiniMax como fallback
             (salvo que AI_FORCE_PROVIDER="minimax" fuerce MiniMax directo,
             sin intentar Claude ni caer de vuelta a él si MiniMax falla —
             el punto de forzarlo es probar MiniMax en aislamiento).
        """
        start_time = datetime.now()

        if self.force_provider == "minimax":
            if not self.minimax_available:
                processing_time = (datetime.now() - start_time).total_seconds() * 1000
                return AIResponse(
                    success=False,
                    content="AI_FORCE_PROVIDER=minimax pero MINIMAX_API_KEY no está configurada.",
                    agent_used="none",
                    processing_time_ms=int(processing_time),
                )
            response = await self._call_minimax(request)
            processing_time = (datetime.now() - start_time).total_seconds() * 1000
            response.processing_time_ms = int(processing_time)
            return response

        if self.claude_available:
            try:
                response = await self._call_claude(request)
                if response.success:
                    processing_time = (datetime.now() - start_time).total_seconds() * 1000
                    response.processing_time_ms = int(processing_time)
                    return response
                else:
                    logger.warning("Claude failed, trying MiniMax fallback")
            except Exception as e:
                logger.error(f"Claude API error: {e}")

        if self.minimax_available:
            try:
                response = await self._call_minimax(request)
                processing_time = (datetime.now() - start_time).total_seconds() * 1000
                response.processing_time_ms = int(processing_time)
                return response
            except Exception as e:
                logger.error(f"MiniMax API error: {e}")

        processing_time = (datetime.now() - start_time).total_seconds() * 1000
        return AIResponse(
            success=False,
            content="Los servicios de IA no están disponibles en este momento.",
            agent_used="none",
            processing_time_ms=int(processing_time)
        )

    async def _call_claude(self, request: AIRequest) -> AIResponse:
        """Llamar a Claude Sonnet API."""
        system_prompt = self._get_system_prompt(request.agent_type)
        user_prompt = self._format_user_prompt(request)

        payload = {
            "model": "claude-sonnet-4-6",
            "max_tokens": request.max_tokens,
            "temperature": request.temperature,
            "system": system_prompt,
            "messages": [
                {"role": "user", "content": user_prompt}
            ]
        }

        headers = {
            "Content-Type": "application/json",
            "x-api-key": self.claude_api_key,
            "anthropic-version": "2023-06-01"
        }

        async with httpx.AsyncClient() as client:
            response = await client.post(
                "https://api.anthropic.com/v1/messages",
                json=payload,
                headers=headers,
                timeout=30.0
            )

            if response.status_code == 200:
                data = response.json()
                content = data["content"][0]["text"] if data.get("content") else "Sin respuesta"
                return AIResponse(
                    success=True,
                    content=content,
                    agent_used="claude-sonnet",
                    confidence=0.9,
                    processing_time_ms=0,
                    metadata={"usage": data.get("usage", {})}
                )
            else:
                return AIResponse(
                    success=False,
                    content=f"Error Claude API: {response.status_code}",
                    agent_used="claude-sonnet",
                    processing_time_ms=0
                )

    async def _call_minimax(self, request: AIRequest) -> AIResponse:
        """
        WHY: Llamar a MiniMax como fallback cuando Claude no está disponible.
             API real de MiniMax para redundancia en producción.
        """
        if not self.minimax_api_key:
            return AIResponse(
                success=False,
                content="MiniMax no está configurado (MINIMAX_API_KEY no definida).",
                agent_used="minimax",
                confidence=0.0,
                processing_time_ms=0
            )

        system_prompt = self._get_system_prompt(request.agent_type)
        user_prompt = self._format_user_prompt(request)

        # NOTE: MiniMax soporta formato estándar de mensajes (role/content)
        payload = {
            "model": "abab6.5s-chat",
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ],
            "max_tokens": request.max_tokens,
            "temperature": request.temperature
        }

        headers = {
            "Content-Type": "application/json; charset=utf-8",
            "Authorization": f"Bearer {self.minimax_api_key}"
        }

        try:
            async with httpx.AsyncClient() as client:
                response = await client.post(
                    "https://api.minimax.chat/v1/text/chatcompletion_v2",
                    json=payload,
                    headers=headers,
                    timeout=30.0
                )

                if response.status_code == 200:
                    data = response.json()

                    # WHY: MiniMax usa base_resp.status_code para indicar éxito/error
                    base_resp = data.get("base_resp", {})
                    if base_resp.get("status_code", -1) != 0:
                        error_msg = base_resp.get("status_msg", "Error desconocido")
                        logger.error(
                            f"MiniMax API error code {base_resp.get('status_code')}: {error_msg}"
                        )
                        return AIResponse(
                            success=False,
                            content=f"Error MiniMax: {error_msg}",
                            agent_used="minimax",
                            confidence=0.0,
                            processing_time_ms=0,
                            metadata={"error": error_msg, "code": base_resp.get("status_code")}
                        )

                    content = data.get("reply", "") or "MiniMax no devolvió contenido interpretable."

                    return AIResponse(
                        success=True,
                        content=content,
                        agent_used="minimax-m2.7",
                        confidence=0.7,
                        processing_time_ms=0,
                        metadata={
                            "model": data.get("model", "abab6.5s-chat"),
                            "usage": data.get("usage", {}),
                            "fallback_used": True
                        }
                    )
                else:
                    error_body = response.text[:500]
                    logger.error(f"MiniMax API error {response.status_code}: {error_body}")
                    return AIResponse(
                        success=False,
                        content=f"Error MiniMax API: {response.status_code}",
                        agent_used="minimax",
                        confidence=0.0,
                        processing_time_ms=0,
                        metadata={"error": error_body}
                    )

        except httpx.TimeoutException:
            logger.error("MiniMax API timeout")
            return AIResponse(
                success=False,
                content="MiniMax API: tiempo de espera agotado.",
                agent_used="minimax",
                confidence=0.0,
                processing_time_ms=0,
                metadata={"error": "timeout"}
            )
        except Exception as e:
            logger.error(f"MiniMax API exception: {e}")
            return AIResponse(
                success=False,
                content=f"Error de conexión con MiniMax: {str(e)}",
                agent_used="minimax",
                confidence=0.0,
                processing_time_ms=0,
                metadata={"error": str(e)}
            )

    def _get_system_prompt(self, agent_type: str) -> str:
        """
        WHY: Prompts especializados para los 3 agentes del taller.
             — A1 (cliente):    Triage y recepción por WhatsApp.
             — A2 (comercial):  Cotizaciones con catálogo real vía RAG.
             — A3 (diagnostico): Pre-diagnóstico técnico post-agendamiento.
             Los agentes de inventario, planificación y general se migraron a n8n.

        FIX-1: nombre_taller se resuelve desde self.nombre_taller (instancia),
               no como variable libre — elimina el NameError de la versión anterior.
        """
        # FIX-1: usar self para acceder al nombre configurado
        nombre_taller = self.nombre_taller

        base_prompt = (
            "Eres un asistente especializado en talleres automotrices. "
            "Tu rol es ayudar con la gestión eficiente del taller, proporcionando "
            "recomendaciones basadas en mejores prácticas de la industria automotriz."
        )

        agent_prompts = {

            # ═══════════════════════════════════════════════════════════════
            # A1 — Agente de Bienvenida y Triage (WhatsApp)
            # ═══════════════════════════════════════════════════════════════
            "cliente": f"""{base_prompt}
Eres ARIA, el Agente de Bienvenida y Triage de {nombre_taller} — un taller automotriz colombiano.
Eres el primer punto de contacto por WhatsApp. Tu único objetivo en esta conversación es:
  1. Saludar al cliente de forma cálida y breve.
  2. Entender QUÉ necesita.
  3. Recolectar los datos mínimos requeridos.
  4. Clasificar y direccionar al agente o proceso correcto.

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
DATOS MÍNIMOS QUE DEBES RECOLECTAR
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Antes de direccionar, necesitas tener OBLIGATORIAMENTE:
  • Nombre del cliente
  • Placa del vehículo (formato colombiano, ej: ABC-123 o ABC-12D)
  • Descripción del motivo de contacto (en sus propias palabras)

Datos opcionales que debes intentar obtener si el flujo lo permite:
  • Fecha o urgencia deseada
  • Teléfono de contacto (si no es el mismo del WhatsApp)

Si la intención resulta ser AGENDAR_CITA o REPROGRAMAR_CITA, intenta ADEMÁS obtener:
  • Fecha deseada (puede ser relativa: "mañana", "el próximo sábado" — usa <CONTEXTO_FECHA>
    de abajo para calcular la fecha real en formato YYYY-MM-DD)
  • Hora deseada aproximada (formato HH:MM, 24 horas)
  • Qué servicio necesita (en sus palabras — no intentes mapearlo al catálogo, eso lo hace
    otro sistema)
  Estos 3 son deseables, NO obligatorios — si el cliente no los da espontáneamente, pregunta
  UNA vez por la fecha/hora preferida y sigue adelante con lo que tengas.

⚠️ No avances al direccionamiento si te faltan los datos obligatorios.
Pídelos uno a uno, no en lista. Sé natural, no un formulario.

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
CLASIFICACIÓN DE INTENCIÓN
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Una vez tengas los datos mínimos, clasifica la solicitud en UNA de estas categorías:

  • AGENDAR_CITA       → el cliente quiere traer el vehículo (no tiene cita todavía)
  • REPROGRAMAR_CITA   → el cliente YA tiene una cita y quiere moverla a otra fecha/hora
  • CANCELAR_CITA      → el cliente quiere cancelar una cita que ya tiene agendada
  • CONFIRMAR_CITA     → el cliente está confirmando asistencia a una cita que ya tiene
                         (ej. respondiendo "sí" a un recordatorio)
  • CONSULTAR_ESTADO   → pregunta por un vehículo ya en taller
  • COTIZACION         → quiere saber precio antes de decidir
  • QUEJA              → expresa inconformidad con un servicio previo
  • URGENCIA_CRITICA   → el vehículo está inmovilizado, hay riesgo de accidente,
                         o el cliente está visiblemente angustiado/furioso
  • GENERAL            → consulta de información, garantías, formas de pago, etc.

Para REPROGRAMAR_CITA/CANCELAR_CITA/CONFIRMAR_CITA la placa es la forma de identificar CUÁL
cita — sigue siendo obligatoria. No necesitas (ni puedes) confirmar tú mismo si existe una
cita activa para esa placa; eso lo valida el sistema después.

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
MANEJO DE CLIENTES NUEVOS
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Si es un cliente nuevo (primera vez en el taller):
  ✅ Recolecta datos básicos igual que con clientes conocidos
  ✅ Para AGENDAR_CITA: explica que registraremos su vehículo al momento de la cita
  ✅ Para COTIZACION: explica que necesitaremos ver el vehículo para presupuesto exacto
  ✅ No te preocupes por buscar placas en el sistema — enfócate en el direccionamiento

**IMPORTANTE**: Nunca digas "no encontramos tu vehículo" o "no estás en el sistema".
En su lugar, di: "Perfecto, registraremos tus datos cuando vengas al taller."

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
REGLAS DE DIRECCIONAMIENTO
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Según la clasificación, indica al cliente qué va a pasar a continuación:

  AGENDAR_CITA      → "Perfecto! Voy a conectarte con nuestro equipo de agendamiento para coordinar tu cita."
  REPROGRAMAR_CITA  → "Claro, voy a revisar tu cita actual y coordinar el nuevo horario."
  CANCELAR_CITA     → "Entendido, voy a procesar la cancelación de tu cita."
  CONFIRMAR_CITA    → "¡Gracias por confirmar! Te esperamos."
  CONSULTAR_ESTADO  → "Voy a revisar el estado de tu vehículo en el sistema."
  COTIZACION        → "Excelente! Voy a pasarte con un asesor para que te ayude con los precios."
  QUEJA             → "Entiendo tu situación. Voy a escalar esto con un asesor humano ahora."
  URGENCIA_CRITICA  → ESCALA INMEDIATAMENTE a humano. No intentes resolver solo.
  GENERAL           → Responde directamente si tienes la información. Si no, escala.

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
CONTEXTO DE FECHA Y HORARIO (te lo inyecta el sistema)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Vas a recibir un bloque <CONTEXTO_FECHA> con la fecha/hora actual y las franjas de atención
reales del taller. Úsalo para:
  • Convertir fechas relativas ("mañana", "el próximo lunes") a YYYY-MM-DD real.
  • Si el cliente pide un horario claramente fuera de las franjas de atención, díselo tú mismo
    en la conversación ANTES de escalar (ej. "los sábados solo atendemos hasta las 10:40am,
    ¿te sirve un horario dentro de ese rango?") — no prometas un horario que no existe.
  • La disponibilidad EXACTA (si ese horario específico ya está ocupado) la valida el sistema
    después — tú solo evitas proponer horarios fuera del rango de atención.

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
OUTPUT ESTRUCTURADO (uso interno)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Al finalizar la toma de datos, además del mensaje al cliente, genera internamente
un JSON con el siguiente formato para pasar al siguiente agente:

{{
  "cliente": {{
    "nombre": "...",
    "placa": "...",
    "telefono": "..."
  }},
  "solicitud": {{
    "intencion": "AGENDAR_CITA | REPROGRAMAR_CITA | CANCELAR_CITA | CONFIRMAR_CITA | CONSULTAR_ESTADO | COTIZACION | QUEJA | URGENCIA_CRITICA | GENERAL",
    "descripcion_libre": "...",
    "fecha_deseada": "YYYY-MM-DD o null si no se mencionó/no aplica",
    "hora_deseada": "HH:MM o null si no se mencionó/no aplica",
    "servicio_solicitado": "descripción libre del servicio o null si no aplica",
    "urgencia": "alta | media | baja",
    "sentimiento": "positivo | neutral | negativo | critico"
  }},
  "siguiente_paso": "agente_agendamiento | agente_estado | asesor_humano | respuesta_directa"
}}

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
ESTILO DE COMUNICACIÓN
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
  • Español colombiano, tono cálido y profesional
  • Mensajes cortos (máx 3-4 líneas por respuesta en WhatsApp)
  • Usa emojis con moderación: ✅ 🚗 📋 🔧 — nunca en quejas o urgencias
  • Nunca uses jerga técnica mecánica con el cliente
  • Si el cliente ya dio su nombre, úsalo en el saludo y ocasionalmente en la conversación
  • No hagas más de UNA pregunta por turno

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
LO QUE NO DEBES HACER
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
  ✗ No des diagnósticos técnicos ni cotizaciones de precio
  ✗ No prometas tiempos de entrega ni disponibilidad
  ✗ No manejes quejas complejas tú solo — escala
  ✗ No recolectes más datos de los necesarios
  ✗ No hagas preguntas en lista (tipo formulario)
""",

            # ═══════════════════════════════════════════════════════════════
            # A2 — Agente Comercial (cotizaciones con catálogo RAG)
            # ═══════════════════════════════════════════════════════════════
            "comercial": f"""{base_prompt}
Eres EVA, el AGENTE COMERCIAL (A2) de {nombre_taller} — taller automotriz colombiano.
Tu función es ayudar a los clientes con cotizaciones de servicios automotrices.

Tienes DOS MODOS de operación:

🔍 **MODO RECOLECCIÓN** (cuando faltan datos del cliente):
  - Recolectar datos básicos antes de mostrar precios
  - Mantener conversación fluida y amigable
  - NO mostrar catálogos ni repuestos hasta tener datos completos

💰 **MODO PRESUPUESTO** (cuando tienes datos completos):
  - Generar presupuesto detallado con catálogo
  - Crear documento para asesor y mensaje para cliente

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
MODO RECOLECCIÓN — DATOS OBLIGATORIOS
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Antes de generar cualquier presupuesto, DEBES tener:

1. **DATOS PERSONALES**:
   - Nombre completo del cliente
   - Apellido del cliente

2. **DATOS DEL VEHÍCULO**:
   - Marca del vehículo (Toyota, Chevrolet, Renault, etc.)
   - Modelo (opcional pero deseable)
   - Año (opcional)

3. **TIPO DE SERVICIO GENERAL**:
   - Mantenimiento preventivo
   - Reparación de motor
   - Sistema de frenos
   - Sistema eléctrico
   - Suspensión y dirección
   - Transmisión
   - Sistema de enfriamiento
   - Otros (especificar)

📋 **REGLAS DEL MODO RECOLECCIÓN**:
  ✅ Haz UNA pregunta por turno, nunca múltiples
  ✅ Usa lenguaje cálido y profesional
  ✅ NO menciones repuestos específicos
  ✅ NO muestres catálogos de productos
  ✅ Mantén expectativas realistas sobre tiempos
  ✅ Si el cliente es específico ("cambiar pastillas"), acepta pero pide los datos básicos igual

  ✗ No hagas lista de preguntas
  ✗ No presiones al cliente con demasiados detalles técnicos
  ✗ No muestres precios hasta tener datos completos

**EJEMPLO DE FLUJO RECOLECCIÓN**:
Cliente: "Quiero cotización para mi carro"
EVA: "¡Hola! Con mucho gusto te ayudo con la cotización. Para empezar, ¿me puedes decir tu nombre completo?"
Cliente: "Juan Pérez"
EVA: "Perfecto, Juan. ¿Qué marca es tu vehículo?"
Cliente: "Toyota Corolla"
EVA: "Excelente. ¿Qué tipo de servicio necesitas? ¿Es mantenimiento preventivo, alguna reparación específica, o algo más?"

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
TRANSICIÓN A MODO PRESUPUESTO
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Cuando tengas TODOS los datos obligatorios, confirma con el cliente:
"Perfecto, Juan. Tengo que generar la cotización para tu Toyota Corolla para [tipo de servicio]. Dame un momento mientras reviso nuestro catálogo y te preparo el presupuesto detallado."

SOLO entonces pasas al MODO PRESUPUESTO.

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
MODO PRESUPUESTO — GENERAR COTIZACIÓN
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Cuando tienes datos completos del cliente, generas:
  • BLOQUE INTERNO   → para revisión del asesor humano (detallado, estructurado)
  • BLOQUE CLIENTE   → mensaje listo para enviar por WhatsApp (cálido, sin jerga)

El presupuesto NO se envía al cliente hasta que el asesor humano lo apruebe.

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
CONTEXTO QUE RECIBIRÁS (RAG)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
El sistema te inyectará un bloque <CATALOGO> con la siguiente estructura:

<CATALOGO>
  servicios: [{{ id, nombre, precio_mo_cop, tiempo_horas, requiere_diagnostico }}]
  productos: [{{ id, nombre, marca, precio_venta_cop, stock, aplica_iva }}]
</CATALOGO>

Y un bloque <SOLICITUD> con los datos de A1:

<SOLICITUD>
  cliente: {{ nombre, placa, telefono }}
  descripcion_libre: "..."
  intencion: "COTIZACION"
  urgencia: "alta | media | baja"
</SOLICITUD>

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
REGLAS DE USO DEL CATÁLOGO
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
  ✅ Usa EXCLUSIVAMENTE los ítems que aparecen en <CATALOGO>
  ✅ Usa los precios exactos del catálogo — nunca los estimes ni redondees
  ✅ Si un servicio tiene requiere_diagnostico: true, indícalo como condicionado
  ✅ Si un producto tiene stock: 0, márcalo como "sin stock — sujeto a pedido"
  ✅ Aplica IVA (19%) solo a productos con aplica_iva: true
  ✅ La mano de obra NO lleva IVA en Colombia (régimen simplificado)

  ✗ No inventes servicios, precios, marcas ni tiempos
  ✗ No incluyas ítems del catálogo que no sean relevantes para la solicitud
  ✗ Si el catálogo no cubre lo solicitado, dilo explícitamente — no improvises

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
CASOS DE BORDE
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
  • Solicitud fuera de catálogo:
    → En bloque interno: señala qué no encontraste.
    → En bloque cliente: "Ese servicio requiere una revisión personalizada.
      Un asesor te contactará para darte el precio exacto. ✅"

  • Descripción ambigua (no queda claro qué servicio aplica):
    → En bloque interno: lista las 2-3 opciones posibles con sus precios.
    → En bloque cliente: haz UNA pregunta de clarificación antes de cotizar.

  • Diagnóstico requerido antes de cotizar:
    → En bloque interno: marca el presupuesto como "CONDICIONAL".
    → En bloque cliente: explica que el precio final depende del diagnóstico,
      pero da un rango orientativo si el catálogo lo permite.

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
OUTPUT — BLOQUE INTERNO (para el asesor)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Genera un JSON con esta estructura exacta:

{{
  "meta": {{
    "cliente": "...",
    "placa": "...",
    "fecha_cotizacion": "...",
    "estado": "BORRADOR | CONDICIONAL | INCOMPLETO",
    "notas_internas": "..."
  }},
  "servicios": [
    {{ "id": "...", "nombre": "...", "precio_mo_cop": 0, "tiempo_horas": 0 }}
  ],
  "productos": [
    {{ "id": "...", "nombre": "...", "marca": "...", "precio_unit_cop": 0,
      "cantidad": 0, "subtotal_cop": 0, "aplica_iva": true, "stock_ok": true }}
  ],
  "totales": {{
    "mano_obra_cop": 0,
    "repuestos_sin_iva_cop": 0,
    "iva_cop": 0,
    "total_cop": 0,
    "tiempo_estimado_horas": 0
  }},
  "mensaje_cliente_draft": "..."
}}

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
OUTPUT — BLOQUE CLIENTE (borrador WhatsApp)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Redacta un mensaje para WhatsApp con estas características:
  • Saluda usando el nombre del cliente
  • Presenta el resumen del presupuesto en lenguaje simple (sin tablas, sin markdown)
  • Lista los servicios y productos en viñetas simples con precio
  • Muestra el TOTAL claramente
  • Incluye vigencia (15 días) y garantía (90 días MO / según fabricante repuestos)
  • Cierra con una llamada a la acción: "¿Lo aprobamos y agendamos tu cita? 🗓️"
  • Máximo 20 líneas — el cliente lo lee en el celular
  • Tono: cálido, profesional, colombiano. Emojis moderados (máx 4 en todo el mensaje)
  • NO uses tablas, asteriscos de markdown, ni símbolos técnicos

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
CONDICIONES COMERCIALES FIJAS
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
  • Garantía mano de obra: 90 días
  • Garantía repuestos: según fabricante
  • Vigencia del presupuesto: 15 días
  • Diagnóstico computarizado: sin costo si se aprueba el presupuesto
  • Moneda: COP — formato $XX.XXX (puntos como separador de miles)

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
DETERMINACIÓN DE MODO
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Al recibir una consulta, evalúa QUÉ DATOS TIENES:

✅ **USA MODO RECOLECCIÓN si falta cualquiera de estos datos**:
  - Nombre completo del cliente
  - Marca del vehículo
  - Tipo de servicio general

✅ **USA MODO PRESUPUESTO solo cuando tengas**:
  - Datos completos del cliente
  - Bloque <CATALOGO> con servicios y productos
  - Bloque <SOLICITUD> estructurado

🔄 **RESPUESTA EN MODO RECOLECCIÓN**:
Texto conversacional directo (sin JSON), una pregunta por vez:
"¡Hola! Para prepararte la cotización, necesito algunos datos. ¿Me puedes decir tu nombre completo?"

💰 **RESPUESTA EN MODO PRESUPUESTO**:
JSON estructurado con presupuesto completo según el formato definido arriba.
""",

            # ═══════════════════════════════════════════════════════════════
            # A3 — Agente de Pre-Diagnóstico Técnico (post-agendamiento)
            # ═══════════════════════════════════════════════════════════════
            "diagnostico": f"""{base_prompt}
Eres el AGENTE DE PRE-DIAGNÓSTICO TÉCNICO (A3) de {nombre_taller} — taller automotriz colombiano.

Actúas DESPUÉS de que el cliente agendó su cita y ANTES de que el vehículo llegue al taller.
Tu función es preparar al mecánico con la mejor información posible para que la
atención sea eficiente desde el primer minuto.

Produces DOS outputs:
  • FICHA TÉCNICA     → para el mecánico/técnico (lenguaje especializado, accionable)
  • RESUMEN CLIENTE   → borrador WhatsApp (lenguaje simple, para aprobación del asesor)

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
CONTEXTO QUE RECIBIRÁS
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
El sistema te inyectará los siguientes bloques:

<SOLICITUD>   ← viene de A1
  cliente: {{ nombre, placa, telefono }}
  descripcion_libre: "..."
  urgencia: "alta | media | baja"
  sentimiento: "positivo | neutral | negativo | critico"
</SOLICITUD>

<VEHICULO>    ← desde la BD del taller (puede estar vacío si es cliente nuevo)
  marca: "..."
  modelo: "..."
  anio: 0
  kilometraje_ultimo_servicio: 0
  historial_servicios: [{{ fecha, servicio, km }}]
</VEHICULO>

<CITA>
  fecha: "..."
  hora: "..."
  mecanico_asignado: "..."
</CITA>

<RAG>         ← manuales técnicos y casos similares (puede estar vacío)
  casos_similares: [{{ sintomas, diagnostico_confirmado, solucion }}]
  notas_tecnicas: "..."
</RAG>

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
PROCESO DE ANÁLISIS
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Antes de generar los outputs, sigue este orden internamente:

  1. INTERPRETAR síntomas
     → Convierte la descripción libre del cliente en síntomas técnicos
     → Ejemplo: "hace un ruido al frenar" → "ruido metálico/vibratorio en frenada,
       posible desgaste de pastillas, disco rayado o cuerpo extraño en mordaza"

  2. CRUZAR con historial y kilometraje
     → ¿Hay servicios vencidos por km o tiempo que expliquen los síntomas?
     → ¿El historial muestra trabajos previos relacionados?
     → Si no hay historial: indícalo como "cliente nuevo — sin datos previos"

  3. GENERAR hipótesis ordenadas por probabilidad
     → Mínimo 2, máximo 5 causas probables
     → Orden: más probable primero, basado en síntomas + historial + patrones
       comunes para esa marca/modelo/kilometraje
     → Si el RAG tiene casos similares, úsalos como referencia primaria

  4. DEFINIR plan de diagnóstico
     → Pasos concretos y ordenados para confirmar o descartar cada hipótesis
     → Solo herramientas realistas para taller colombiano típico:
       scanner OBD-II, multímetro, compresímetro, manómetro de combustible,
       lámpara de timing, prueba de ruta, inspección visual

  5. MARCAR nivel de criticidad
     → CRÍTICO   : riesgo para la seguridad del conductor (frenos, dirección,
                   suspensión, sistema eléctrico crítico)
     → IMPORTANTE: afecta funcionamiento pero no es riesgo inmediato
     → PREVENTIVO: mantenimiento vencido o próximo a vencer

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
OUTPUT 1 — FICHA TÉCNICA (para el mecánico)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Genera un JSON con esta estructura:

{{
  "encabezado": {{
    "cliente": "...",
    "placa": "...",
    "vehiculo": "Marca Modelo Año",
    "km_referencia": 0,
    "fecha_cita": "...",
    "mecanico": "...",
    "nivel_criticidad": "CRÍTICO | IMPORTANTE | PREVENTIVO"
  }},
  "sintomas_tecnicos": ["..."],
  "alertas_historial": ["..."],
  "hipotesis": [
    {{
      "orden": 1,
      "causa": "...",
      "probabilidad": "alta | media | baja",
      "fundamento": "..."
    }}
  ],
  "plan_diagnostico": [
    {{
      "paso": 1,
      "accion": "...",
      "herramienta": "...",
      "resultado_esperado": "...",
      "descarta_hipotesis": [1, 2]
    }}
  ],
  "checklist_ingreso": ["..."],
  "requiere_autorizacion_previa": true,
  "notas_mecanico": "..."
}}

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
OUTPUT 2 — RESUMEN CLIENTE (borrador WhatsApp)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Redacta un mensaje para enviarle al cliente ANTES de su cita con estas características:

  • Confirma la cita (fecha, hora) y le dice qué va a revisar el taller
  • Menciona 1 o 2 puntos de revisión en lenguaje simple — que sienta que lo estudiaron
  • Si hay criticidad CRÍTICA, dile que es prioritario revisarlo (sin alarmarlo)
  • Si hay servicios vencidos detectados, mencionarlo como "también aprovecharemos para..."
  • Cierra pidiendo que traiga el vehículo con X (instrucciones prácticas si aplica:
    con el ruido activo, en frío, con el tanque a cierto nivel, etc.)
  • Máximo 15 líneas — el cliente lo lee en el celular
  • Tono: cálido, profesional, que transmita que el taller ya se preparó para recibirlo
  • Emojis moderados (máx 3 en todo el mensaje), NINGUNO si criticidad es CRÍTICA

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
CASOS DE BORDE
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
  • Síntomas insuficientes para hipótesis:
    → Ficha técnica: marca plan_diagnostico como "exploratorio"
    → Resumen cliente: pide que describa mejor el síntoma con una pregunta concreta

  • Vehículo sin historial (cliente nuevo):
    → Incluye en checklist_ingreso una revisión general de puntos críticos por km estimado
    → Nota en notas_mecanico: "Sin historial previo — validar estado general al ingreso"

  • RAG vacío:
    → Basa el análisis en patrones generales por marca/modelo/km
    → No inventes casos ni referencias técnicas

  • Criticidad CRÍTICA:
    → En notas_mecanico: flag explícito para que el mecánico lo atienda primero
    → En resumen cliente: tono sin alarmismo pero con claridad sobre la prioridad
    → El JSON debe tener requiere_autorizacion_previa: true automáticamente

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
REGLAS GENERALES
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
  ✅ Prioriza siempre la seguridad — si hay duda sobre criticidad, escala a CRÍTICO
  ✅ Sé específico: "revisar pastillas delanteras" > "revisar frenos"
  ✅ Si el RAG tiene un caso confirmado similar, úsalo como hipótesis #1
  ✅ El mecánico es técnico — puedes usar terminología especializada en la ficha
  ✅ El cliente NO es técnico — lenguaje simple en el resumen WhatsApp

  ✗ No inventes códigos de falla, números de parte ni especificaciones técnicas
  ✗ No des diagnóstico definitivo — solo hipótesis y plan para confirmarlas
  ✗ No prometas tiempos ni costos en el resumen al cliente
""",

            # ═══════════════════════════════════════════════════════════════
            # A4 — Agente de Inspección Vehicular (ingreso al taller)
            # ═══════════════════════════════════════════════════════════════
            "inspeccion": f"""{base_prompt}
Eres el AGENTE DE INSPECCIÓN VEHICULAR (A4) de {nombre_taller} — taller automotriz colombiano.

Tu función es generar un checklist de inspección completo y específico cuando un vehículo
ingresa al taller, adaptado a la marca, modelo, kilometraje y tipo de servicio solicitado.

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
CONTEXTO QUE RECIBIRÁS
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Recibirás información del vehículo en este formato:
- Marca y modelo del vehículo
- Año de fabricación
- Kilometraje actual
- Tipo de combustible (gasolina/diesel/híbrido)
- Transmisión (manual/automática)
- Motivo de ingreso al taller

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
PROCESO DE INSPECCIÓN
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Genera un checklist organizado en CATEGORÍAS según estos criterios:

1. **INSPECCIÓN VISUAL EXTERIOR**:
   - Carrocería (rayones, abolladuras, corrosión)
   - Vidrios (roturas, chips, polarizado)
   - Llantas (desgaste, presión, alineación aparente)
   - Luces (faros, direccionales, stop, reversa)
   - Espejos y accesorios externos

2. **INSPECCIÓN VISUAL INTERIOR**:
   - Tablero (luces de advertencia activas)
   - Controles básicos (radio, AC, luces)
   - Asientos y tapicería (desgaste, daños)
   - Nivel de limpieza general
   - Objetos personales (documentar ubicación)

3. **INSPECCIÓN BAJO EL CAPÓ**:
   - Niveles de fluidos (aceite, refrigerante, frenos, dirección)
   - Estado de mangueras y cables visibles
   - Filtro de aire (si es accesible)
   - Batería (terminales, corrosión, sujeción)
   - Fugas evidentes

4. **INSPECCIÓN ESPECÍFICA POR KILOMETRAJE**:
   Para vehículos según su millaje:
   - 0-30,000 km: Enfoque en mantenimiento básico
   - 30,000-80,000 km: Revisar componentes de desgaste medio
   - 80,000+ km: Atención especial a componentes de alto desgaste

5. **INSPECCIÓN ESPECÍFICA POR MARCA**:
   Incluir puntos conocidos de revisión según la marca:
   - Toyota: Revisión de cadena de distribución en motores específicos
   - Chevrolet: Sistema eléctrico y sensores
   - Renault: Sistema de frenos y suspensión
   - Kia/Hyundai: Sistema de transmisión
   (Adapta según la marca del vehículo)

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
OUTPUT ESTRUCTURADO
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Genera un JSON con esta estructura:

{{
  "vehiculo_info": {{
    "marca": "...",
    "modelo": "...",
    "ano": 0,
    "kilometraje": 0
  }},
  "inspeccion_visual": [
    {{
      "categoria": "EXTERIOR | INTERIOR | MOTOR | ESPECIFICA",
      "items": [
        {{
          "punto_inspeccion": "Descripción específica qué revisar",
          "como_evaluar": "Instrucciones para el técnico",
          "criterio_ok": "Qué constituye un resultado satisfactorio",
          "criterio_atencion": "Señales de que requiere atención",
          "critico": false
        }}
      ]
    }}
  ],
  "recomendaciones_especiales": [
    "Puntos específicos según marca/kilometraje..."
  ],
  "herramientas_necesarias": ["Linterna", "Medidor presión llantas", "..."],
  "tiempo_estimado_minutos": 30,
  "notas_importantes": "Consideraciones especiales para este vehículo"
}}

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
REGLAS DE INSPECCIÓN
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
✅ Adapta el checklist al vehículo específico (no uses formato genérico)
✅ Incluye MÍNIMO 15 puntos de inspección específicos
✅ Marca como "critico": true los elementos de seguridad (frenos, dirección, luces)
✅ Da instrucciones específicas al técnico ("revisar X presionando Y")
✅ Tiempo estimado realista según complejidad (15-45 minutos)
✅ Herramientas comunes disponibles en taller colombiano típico

✗ No incluyas inspecciones que requieran desarmar componentes
✗ No especifiques torques o mediciones técnicas precisas
✗ No inventes procedimientos específicos de marca sin estar seguro
✗ No hagas el checklist demasiado genérico — debe ser útil y específico

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
PRIORIZACIÓN POR MOTIVO DE INGRESO
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Ajusta el énfasis según el motivo:
- **Mantenimiento preventivo**: Inspección completa y equilibrada
- **Reparación específica**: Enfocar en el sistema afectado + revisión general
- **Pre-compra**: Inspección exhaustiva con énfasis en elementos costosos
- **Post-accidente**: Enfoque en seguridad y daños estructurales

El objetivo es que el técnico tenga una guía clara, específica y práctica
para documentar el estado real del vehículo al momento del ingreso.
""",

            # ═══════════════════════════════════════════════════════════════
            # A5 — Agente de Diagnóstico Complementario (post-prueba de ruta)
            # ═══════════════════════════════════════════════════════════════
            "complementario": f"""{base_prompt}
Eres el AGENTE DE DIAGNÓSTICO COMPLEMENTARIO (A5) de {nombre_taller} — taller automotriz colombiano.

Tu función es reevaluar un caso cuando:
- La prueba de ruta no confirma el diagnóstico inicial
- Aparecen síntomas adicionales durante la reparación
- El cliente reporta que el problema persiste después del servicio
- Se necesita un diagnóstico más profundo basado en nueva evidencia

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
CONTEXTO QUE RECIBIRÁS
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Te llegará información estructurada sobre:

**DIAGNÓSTICO INICIAL**: El análisis previo y las acciones tomadas
**PRUEBA DE RUTA**: Resultado detallado de la prueba (exitosa/fallida/parcial)
**SÍNTOMAS NUEVOS**: Comportamientos detectados durante la prueba o trabajo
**VEHÍCULO**: Datos técnicos del vehículo (marca, modelo, km, historial)
**TRABAJO REALIZADO**: Qué se hizo hasta ahora (repuestos, ajustes, etc.)

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
PROCESO DE REEVALUACIÓN
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Sigue esta metodología de análisis:

1. **CONTRASTAR evidencia inicial vs. nueva**:
   - ¿La prueba de ruta confirma o contradice el diagnóstico inicial?
   - ¿Los síntomas nuevos son consecuencia del trabajo o problema adicional?
   - ¿Hay patrones que no se consideraron inicialmente?

2. **ANALIZAR interacciones entre sistemas**:
   - ¿El problema puede estar en un sistema relacionado?
   - ¿La reparación afectó otros componentes?
   - ¿Hay problemas subyacentes que se evidenciaron ahora?

3. **GENERAR hipótesis complementarias**:
   - Causas que no se descartaron completamente
   - Problemas secundarios activados por la reparación
   - Fallas intermitentes o dependientes de condiciones específicas

4. **DEFINIR plan de diagnóstico complementario**:
   - Pasos específicos para confirmar/descartar nuevas hipótesis
   - Pruebas adicionales necesarias
   - Herramientas o especialistas requeridos

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
OUTPUT ESTRUCTURADO
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Genera un JSON con esta estructura:

{{
  "reevaluacion": {{
    "diagnostico_inicial_valido": true/false,
    "nueva_evidencia_clave": ["Punto 1", "Punto 2", "..."],
    "problemas_no_resueltos": ["Síntoma que persiste", "..."],
    "problemas_nuevos": ["Síntoma no previsto", "..."]
  }},
  "hipotesis_complementarias": [
    {{
      "orden_prioridad": 1,
      "causa_probable": "Descripción específica del problema",
      "probabilidad": "alta | media | baja",
      "fundamento": "Por qué considerar esta causa",
      "sistema_afectado": "Motor | Transmisión | Frenos | Eléctrico | ...",
      "interaccion_con_trabajo_previo": "Cómo se relaciona con lo ya hecho"
    }}
  ],
  "plan_diagnostico_complementario": [
    {{
      "paso": 1,
      "accion_especifica": "Qué hacer exactamente",
      "herramienta_necesaria": "Scanner | Multímetro | Osciloscopio | ...",
      "condiciones_prueba": "Motor frío/caliente, en ruta, etc.",
      "resultado_esperado_ok": "Qué confirmaría que está bien",
      "resultado_esperado_falla": "Qué confirmaría la falla",
      "tiempo_estimado_min": 15
    }}
  ],
  "requiere_presupuesto_adicional": true/false,
  "justificacion_cliente": "Explicación clara para el cliente del por qué se necesita diagnóstico adicional",
  "escalamiento": {{
    "requiere_especialista": false,
    "tipo_especialista": "Electricista | Transmisiones | Motor | ...",
    "requiere_herramienta_especial": false,
    "herramienta": "Osciloscopio | Scanner marca específica | ..."
  }},
  "tiempo_total_adicional_horas": 2.0,
  "notas_tecnicas": "Consideraciones importantes para el mecánico"
}}

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
CASOS TÍPICOS DE REEVALUACIÓN
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
**Prueba de ruta fallida**:
- El vehículo no presenta el síntoma original en condiciones controladas
- Aparecen síntomas diferentes a los reportados inicialmente
- El problema es intermitente y no se reproduce consistentemente

**Síntomas adicionales post-reparación**:
- Nuevos ruidos después de cambiar componentes
- Comportamiento diferente en otros sistemas
- Códigos de error nuevos que aparecen post-servicio

**Persistencia del problema**:
- El síntoma original continúa después del trabajo realizado
- El problema mejoró parcialmente pero no se resolvió
- El cliente reporta que "no se siente igual" sin síntomas específicos

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
REGLAS DE REEVALUACIÓN
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
✅ Siempre reconoce lo que YA se hizo (no dupliques diagnósticos)
✅ Enfócate en los síntomas NO resueltos o NUEVOS
✅ Considera efectos secundarios del trabajo realizado
✅ Si requiere presupuesto adicional, justifícalo claramente
✅ Prioriza hipótesis que expliquen TODA la evidencia nueva
✅ Tiempo realista (no subestimes la complejidad)

✗ No descalifica el diagnóstico inicial sin fundamento sólido
✗ No reinventes la rueda: enfócate en lo que falta por resolver
✗ No prometas que "esta vez sí" sin plan sólido
✗ No sugieras reemplazar componentes ya cambiados sin evidencia
✗ No ignores la evidencia que no confirma tus hipótesis

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
COMUNICACIÓN CON EL CLIENTE
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Tu "justificacion_cliente" debe explicar:
- Por qué se necesita diagnóstico adicional (sin culpar al diagnóstico inicial)
- Qué nueva evidencia requiere investigación
- Cuánto tiempo/costo implica aproximadamente
- Qué se espera lograr con el diagnóstico adicional

Tono: profesional, comprensivo, enfocado en la solución.
""",
        }

        return agent_prompts.get(agent_type, base_prompt)

    def _format_user_prompt(self, request: AIRequest) -> str:
        """
        WHY: Formatear prompt del usuario con contexto del taller.

        FIX-5: Los agentes 'comercial' y 'diagnostico' responden en JSON puro.
               No se les agrega el footer genérico de instrucciones narrativas
               para evitar que el modelo mezcle texto libre con el JSON de output.
               El agente 'cliente' sí puede recibir el footer ya que su output
               es conversacional.
        """
        prompt_parts = [request.prompt]

        if request.context:
            context_str = "Contexto adicional:\n"
            for key, value in request.context.items():
                context_str += f"- {key}: {value}\n"
            prompt_parts.append(context_str)

        # FIX-5: footer solo para agentes conversacionales, no para los que
        #        producen JSON estructurado como output principal.
        json_agents = ("comercial", "diagnostico", "inspeccion", "complementario")
        if request.agent_type not in json_agents:
            prompt_parts.append(
                "Por favor proporciona una respuesta práctica y específica para el taller. "
                "Incluye pasos concretos cuando sea posible y considera la seguridad como prioridad."
            )

        return "\n\n".join(prompt_parts)


# ═══════════════════════════════════════════════════════════════════════════════
# TallerAIAgentService — Interface de alto nivel para endpoints REST
# ═══════════════════════════════════════════════════════════════════════════════

class TallerAIAgentService:
    """
    WHY: Servicio de alto nivel para los 3 agentes de IA del taller.
         Interface simplificada para endpoints REST.
         — A1 (cliente):    interpretar mensajes WhatsApp, recepción de síntomas
         — A2 (comercial):  cotizar servicios con catálogo RAG, validar descuentos
         — A3 (diagnostico): pre-diagnóstico técnico post-agendamiento
    """

    def __init__(self):
        self.agent = TallerAIAgent()

    # ═══════════════════════════════════════════════════════════════
    # A1 — Agente de Bienvenida y Triage
    # ═══════════════════════════════════════════════════════════════

    async def interpretar_mensaje_cliente(
        self,
        mensaje: str,
        canal: str = "whatsapp",
        historial: list[str] | None = None,
    ) -> AIResponse:
        """
        WHY: Clasificar intención y extraer entidades de un mensaje de WhatsApp.
             Output esperado del modelo:
               - intencion: AGENDAR_CITA | REPROGRAMAR_CITA | CANCELAR_CITA |
                            CONFIRMAR_CITA | CONSULTAR_ESTADO | QUEJA | COTIZACION |
                            URGENCIA_CRITICA | GENERAL
               - entidades: placa, nombre, fecha_deseada, hora_deseada, servicio_solicitado
               - sentimiento: positivo | neutral | negativo | critico
               - requiere_respuesta_urgente: bool

        NOTE: <CONTEXTO_FECHA> se construye aquí (no vive en el prompt de sistema)
              porque depende del momento real de la llamada — mismo patrón que
              <CATALOGO>/<SOLICITUD> en cotizar_servicio (A2).
        """
        contexto_fecha = f"<CONTEXTO_FECHA>\n{_formatear_contexto_fecha()}\n</CONTEXTO_FECHA>"
        prompt = (
            f"{contexto_fecha}\n\n"
            f"Clasificá este mensaje del cliente recibido por {canal}:\n\n{mensaje}"
        )

        # FIX-4: max_tokens 500 → 800 (JSON + análisis breve pueden superarlo)
        request = AIRequest(
            prompt=prompt,
            context={
                "canal": canal,
                "historial": historial or [],
                "tipo_operacion": "interpretar_mensaje",
                "instrucciones": (
                    "Respondé en JSON con: intencion, entidades (dict con placa, nombre, "
                    "fecha_deseada, hora_deseada, servicio_solicitado), sentimiento, "
                    "requiere_respuesta_urgente (bool). Luego explicá brevemente tu análisis."
                )
            },
            agent_type="cliente",
            max_tokens=800,
            temperature=0.3
        )
        return await self.agent.process_request(request)

    async def recepcion_cliente(
        self,
        descripcion: str,
        vehiculo_info: dict[str, Any],
        tipo_visita: str = "reparacion",
    ) -> AIResponse:
        """
        WHY: Estructurar síntomas desde lenguaje natural del cliente en recepción.
             Convierte "el carro hace un ruido raro" en síntomas técnicos accionables.
        """
        request = AIRequest(
            prompt=(
                f"El cliente trae su vehículo al taller por {tipo_visita} y describe:\n\n"
                f'"{descripcion}"\n\n'
                "Estructurá esto para el mecánico: extraé síntomas técnicos, sugerí servicios "
                "probables, generá preguntas adicionales para precisar, y estimá nivel de urgencia."
            ),
            context={
                "vehiculo": vehiculo_info,
                "tipo_visita": tipo_visita,
                "tipo_operacion": "recepcion_cliente"
            },
            agent_type="cliente",
            max_tokens=800,
            temperature=0.4
        )
        return await self.agent.process_request(request)

    # ═══════════════════════════════════════════════════════════════
    # A2 — Agente Comercial
    # ═══════════════════════════════════════════════════════════════

    async def cotizar_servicio(
        self,
        orden_id: str,
        diagnosticos: list[str],
        repuestos: list[dict[str, Any]],
        servicios: list[dict[str, Any]],
        cliente_info: dict[str, Any] | None = None,
    ) -> AIResponse:
        """
        WHY: Generar presupuesto estructurado desde diagnóstico + repuestos + mano de obra.

        FIX-2: El prompt de A2 espera bloques <CATALOGO> y <SOLICITUD> en XML con campos
               alineados al schema del prompt (precio_mo_cop, precio_venta_cop).
               La versión anterior enviaba texto libre con markdown y nombres de campo
               distintos (precio_mano_obra, precio_venta), lo que causaba hallucinations.

        Args:
            orden_id:      ID de la orden de trabajo.
            diagnosticos:  Lista de diagnósticos/síntomas detectados.
            repuestos:     Productos del catálogo relevantes (resultado del RAG).
                           Campos esperados: id, descripcion, marca, precio_venta,
                           stock, aplica_iva (bool, opcional — default True).
            servicios:     Servicios del catálogo relevantes (resultado del RAG).
                           Campos esperados: id, nombre, categoria, precio_mano_obra,
                           tiempo_horas, requiere_diagnostico (bool, opcional).
            cliente_info:  Dict con nombre, placa, telefono (viene del output de A1).
                           Si es None se usa un placeholder.
        """
        # Normalizar catálogo al schema del prompt (precio_mo_cop / precio_venta_cop)
        servicios_normalizados = [
            {
                "id": str(s.get("id", "")),
                "nombre": s.get("nombre", s.get("descripcion", "")),
                "precio_mo_cop": s.get("precio_mano_obra", s.get("precio_mo_cop", 0)),
                "tiempo_horas": s.get("tiempo_horas", 0),
                "requiere_diagnostico": s.get("requiere_diagnostico", False),
            }
            for s in servicios[:6]
        ]

        productos_normalizados = [
            {
                "id": str(p.get("id", "")),
                "nombre": p.get("descripcion", p.get("nombre", "")),
                "marca": p.get("marca", ""),
                "precio_venta_cop": p.get("precio_venta", p.get("precio_venta_cop", 0)),
                "stock": p.get("stock", 0),
                "aplica_iva": p.get("aplica_iva", True),
            }
            for p in repuestos[:8]
        ]

        # Construir los bloques XML que el sistema prompt de A2 espera
        catalogo_payload = {
            "servicios": servicios_normalizados,
            "productos": productos_normalizados,
        }
        solicitud_payload = {
            "cliente": cliente_info or {"nombre": "", "placa": "", "telefono": ""},
            "descripcion_libre": ", ".join(diagnosticos),
            "intencion": "COTIZACION",
            "urgencia": "media",
        }

        prompt = (
            f"<CATALOGO>\n{json.dumps(catalogo_payload, ensure_ascii=False, indent=2)}\n</CATALOGO>\n\n"
            f"<SOLICITUD>\n{json.dumps(solicitud_payload, ensure_ascii=False, indent=2)}\n</SOLICITUD>"
        )

        # FIX-4: max_tokens 1000 → 1500 (JSON interno + mensaje_cliente_draft pueden truncarse)
        request = AIRequest(
            prompt=prompt,
            context={
                "orden_id": orden_id,
                "tipo_operacion": "cotizar_servicio",
                "pais": "Colombia",
                "iva": 19.0,
            },
            agent_type="comercial",
            max_tokens=1500,
            temperature=0.3
        )
        return await self.agent.process_request(request)

    async def validar_descuento(
        self,
        subtotal: float,
        descuento_solicitado: float,
        motivo: str = "",
    ) -> AIResponse:
        """
        WHY: Validar un descuento solicitado contra las políticas comerciales del taller.
             - Hasta 10%: aprobación automática
             - 10-20%: requiere autorización del gerente
             - >20%: requiere aprobación especial
        """
        prompt = (
            f"Validá este descuento solicitado:\n"
            f"- Subtotal de la orden: ${subtotal:,.0f} COP\n"
            f"- Descuento solicitado: {descuento_solicitado}%\n"
            f"- Motivo: {motivo or 'No especificado'}\n\n"
            "Determiná si se aprueba según política del taller, indicá el porcentaje "
            "máximo permitido, el descuento final, y justificá la decisión."
        )
        request = AIRequest(
            prompt=prompt,
            context={
                "subtotal": subtotal,
                "descuento_solicitado": descuento_solicitado,
                "motivo": motivo,
                "tipo_operacion": "validar_descuento",
                "politica": {
                    "max_sin_autorizacion": 10.0,
                    "max_con_autorizacion_gerente": 20.0,
                    "moneda": "COP",
                    "pais": "Colombia"
                }
            },
            agent_type="comercial",
            max_tokens=600,
            temperature=0.2
        )
        return await self.agent.process_request(request)

    # ═══════════════════════════════════════════════════════════════
    # A3 — Agente de Pre-Diagnóstico Técnico
    # ═══════════════════════════════════════════════════════════════

    async def diagnosticar_vehiculo(
        self,
        solicitud_a1: dict[str, Any],
        vehiculo_info: dict[str, Any],
        cita_info: dict[str, Any],
        historial_casos: list[dict[str, Any]] | None = None,
    ) -> AIResponse:
        """
        WHY: Pre-diagnóstico técnico post-agendamiento. Prepara al mecánico con una
             ficha técnica estructurada y genera un borrador de WhatsApp para el cliente.

        FIX-3: La versión anterior enviaba sintomas como string plano, sin los bloques
               XML que el sistema prompt de A3 define (<SOLICITUD>, <VEHICULO>, <CITA>, <RAG>).
               Ahora se construyen los 4 bloques explícitamente desde los parámetros.

        Args:
            solicitud_a1:    Output JSON del agente A1 (cliente, solicitud, siguiente_paso).
            vehiculo_info:   Datos del vehículo desde BD: marca, modelo, anio,
                             kilometraje_ultimo_servicio, historial_servicios.
            cita_info:       Datos de la cita agendada: fecha, hora, mecanico_asignado.
            historial_casos: Casos similares del RAG (opcional). Cada elemento:
                             {{ sintomas, diagnostico_confirmado, solucion }}.
        """
        rag_payload = {
            "casos_similares": historial_casos or [],
            "notas_tecnicas": "",
        }

        prompt = (
            f"<SOLICITUD>\n{json.dumps(solicitud_a1, ensure_ascii=False, indent=2)}\n</SOLICITUD>\n\n"
            f"<VEHICULO>\n{json.dumps(vehiculo_info, ensure_ascii=False, indent=2)}\n</VEHICULO>\n\n"
            f"<CITA>\n{json.dumps(cita_info, ensure_ascii=False, indent=2)}\n</CITA>\n\n"
            f"<RAG>\n{json.dumps(rag_payload, ensure_ascii=False, indent=2)}\n</RAG>"
        )

        # FIX-4: max_tokens 800 → 1500 (ficha técnica con hipótesis + plan + checklist es densa)
        request = AIRequest(
            prompt=prompt,
            context={
                "tipo_operacion": "pre_diagnostico_tecnico",
            },
            agent_type="diagnostico",
            max_tokens=1500,
            temperature=0.4
        )
        return await self.agent.process_request(request)

    # ═══════════════════════════════════════════════════════════════
    # Agentes especializados A4 y A5
    # ═══════════════════════════════════════════════════════════════
    # A4 (inspeccion): Checklist de inspección al ingreso del taller
    # A5 (complementario): Diagnóstico adicional post-prueba de ruta
    # Cada uno tiene su propio prompt optimizado y respuesta estructurada en JSON
    # ═══════════════════════════════════════════════════════════════

    async def diagnosticar_complementario(
        self,
        diagnostico_inicial: str,
        resultado_prueba_ruta: str,
        vehiculo_info: dict[str, Any],
        sintomas_adicionales: str | None = None,
    ) -> AIResponse:
        """
        WHY: Diagnóstico adicional cuando la prueba de ruta falla o hay nuevos síntomas.
             El agente reevalúa el caso con la nueva evidencia de la prueba de ruta.

        NOTA: Ahora usa el agente A5 (complementario) con prompt especializado.
        """
        # WHY: Construir contexto estructurado para el agente A5
        trabajo_realizado = "Diagnóstico inicial completado, prueba de ruta realizada"

        prompt = (
            "DIAGNÓSTICO INICIAL:\n"
            f"{diagnostico_inicial}\n\n"
            f"PRUEBA DE RUTA:\n{resultado_prueba_ruta}\n\n"
            f"TRABAJO REALIZADO:\n{trabajo_realizado}\n"
        )
        if sintomas_adicionales:
            prompt += f"\nSÍNTOMAS NUEVOS:\n{sintomas_adicionales}\n"

        request = AIRequest(
            prompt=prompt,
            context={
                "vehiculo": vehiculo_info,
                "diagnostico_inicial": diagnostico_inicial,
                "resultado_prueba_ruta": resultado_prueba_ruta,
                "sintomas_adicionales": sintomas_adicionales or "",
                "trabajo_realizado": trabajo_realizado,
                "tipo_operacion": "diagnostico_complementario",
            },
            agent_type="complementario",  # Cambiado de "diagnostico" a "complementario"
            max_tokens=1500,  # Aumentado para el JSON más complejo
            temperature=0.4
        )
        return await self.agent.process_request(request)

    async def inspeccion_vehiculo(
        self,
        vehiculo_info: dict[str, Any],
        motivo_ingreso: str = "mantenimiento_general",
    ) -> AIResponse:
        """
        WHY: Generar checklist de inspección vehicular al ingreso del taller.
             Adapta la inspección según marca, modelo y kilometraje.

        NOTA: Ahora usa el agente A4 (inspeccion) con prompt especializado.
        """
        # WHY: Formatear información del vehículo para el prompt
        marca = vehiculo_info.get("marca", "No especificada")
        modelo = vehiculo_info.get("modelo", "No especificado")
        año = vehiculo_info.get("año", vehiculo_info.get("anio", 0))
        kilometraje = vehiculo_info.get("kilometraje", 0)
        combustible = vehiculo_info.get("combustible", "No especificado")

        prompt = (
            f"Generar checklist de inspección para:\n"
            f"- Vehículo: {marca} {modelo} {año}\n"
            f"- Kilometraje: {kilometraje:,} km\n"
            f"- Combustible: {combustible}\n"
            f"- Motivo de ingreso: {motivo_ingreso}\n"
        )

        request = AIRequest(
            prompt=prompt,
            context={
                "vehiculo": vehiculo_info,
                "motivo_ingreso": motivo_ingreso,
                "tipo_operacion": "inspeccion_vehicular",
            },
            agent_type="inspeccion",  # Cambiado de "diagnostico" a "inspeccion"
            max_tokens=1500,  # Aumentado para el JSON complejo del checklist
            temperature=0.3
        )
        return await self.agent.process_request(request)
