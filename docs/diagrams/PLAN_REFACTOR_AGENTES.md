# Plan de Refactorización: 18 → 3 Agentes IA

> **Decisión:** Opción A — 3 agentes IA reales + motores de reglas + n8n workflows  
> **Archivo principal:** `src/services/ai_agents.py`  
> **Inicio:** 2026-06-02

---

## 1. Mapeo AS-IS → TO-BE

```
┌──────────────────────────────────────────────────────────────────┐
│                        AS-IS (4 agent types)                     │
│                                                                  │
│  diagnostico     → A3 (se potencia, no se elimina)               │
│  inventario      → ❌ n8n workflow + ProductoService rules        │
│  planificacion   → ❌ n8n workflow + motor de reglas              │
│  general         → ❌ se elimina                                  │
│                                                                  │
│                        TO-BE (3 agent types)                     │
│                                                                  │
│  A1 │ cliente     → NUEVO: WhatsApp, recepción, seguimiento, NPS │
│  A2 │ comercial   → NUEVO: cotizaciones, descuentos, pricing     │
│  A3 │ diagnostico → EXISTENTE mejorado: RAG, inspección, QC      │
└──────────────────────────────────────────────────────────────────┘
```

### Endpoints que cambian

| Endpoint actual | Acción | Endpoint nuevo |
|-----------------|--------|----------------|
| `POST /ai/diagnostico` | **Potenciar** — RAG + inspección | = mismo path |
| `POST /ai/recomendar-servicios` | **Eliminar** → n8n rules engine | `POST /ai/comercial/cotizar` |
| `POST /ai/optimizar-inventario` | **Eliminar** → n8n workflow | `GET /productos` + n8n alerta |
| `POST /ai/analizar-eficiencia` | **Eliminar** → n8n dashboard SQL | — |
| — | **Nuevo** | `POST /ai/cliente/interpretar` |
| — | **Nuevo** | `POST /ai/cliente/recepcion` |
| — | **Nuevo** | `POST /ai/comercial/descuentos` |
| — | **Nuevo** | `POST /ai/diagnostico/complementario` |

---

## 2. Plan por fases

---

### Fase 1: Schemas — Definir contratos de los 3 agentes
**Archivo:** `src/schemas/ai.py`  
**Tiempo estimado:** 30 min  
**Dependencias:** ninguna

#### Crear schemas para A1 — Cliente

```python
# ── Agente A1: Atención al Cliente ──────────────────────────────

class ClienteInterpretarRequest(BaseModel):
    """Interpretar mensaje de WhatsApp/cliente (clasificación de intención + entidades)."""
    mensaje: str = Field(..., min_length=3)
    canal: Literal["whatsapp", "web", "presencial"] = "whatsapp"
    cliente_id: str | None = None
    historial_contexto: list[str] = Field(default_factory=list)

class ClienteRecepcionRequest(BaseModel):
    """Capturar y estructurar los síntomas/necesidades descritas por el cliente."""
    descripcion_cliente: str = Field(..., min_length=10)
    vehiculo_id: str
    tipo_visita: Literal["mantenimiento", "reparacion", "revision", "urgencia"] = "reparacion"

class ClienteInterpretarResponse(BaseModel):
    """Estructura clasificada del mensaje del cliente."""
    intencion: str  # agendar_cita, consultar_estado, queja, cotizacion, general
    entidades: dict[str, Any]  # placa, fecha, servicio, etc.
    sentimiento: Literal["positivo", "neutral", "negativo"]
    requiere_respuesta_urgente: bool
    analisis: AIResponse

class ClienteRecepcionResponse(BaseModel):
    """Síntomas y necesidades estructuradas desde lenguaje natural del cliente."""
    sintomas_estructurados: list[str]
    servicios_sugeridos: list[str]
    preguntas_adicionales: list[str]
    nivel_urgencia: Literal["bajo", "normal", "alto", "critico"]
    analisis: AIResponse
```

#### Crear schemas para A2 — Comercial

```python
# ── Agente A2: Comercial ─────────────────────────────────────────

class ComercialCotizarRequest(BaseModel):
    """Generar presupuesto desde diagnóstico y repuestos."""
    orden_id: str
    diagnosticos: list[str]
    repuestos_ids: list[str] = Field(default_factory=list)
    servicios_ids: list[str] = Field(default_factory=list)

class ComercialDescuentoRequest(BaseModel):
    """Validar aplicación de descuentos según política comercial."""
    orden_id: str
    subtotal: float
    descuento_solicitado: float
    motivo: str | None = None

class CotizacionLinea(BaseModel):
    concepto: str
    tipo: Literal["repuesto", "mano_obra", "servicio", "diagnostico"]
    cantidad: float = 1.0
    precio_unitario: float
    subtotal: float
    nota: str = ""

class ComercialCotizarResponse(BaseModel):
    """Presupuesto estructurado listo para enviar al cliente."""
    lineas: list[CotizacionLinea]
    subtotal: float
    descuento_aplicado: float = 0.0
    total: float
    tiempo_estimado_horas: float
    fecha_probable_entrega: str | None
    condiciones: list[str] = Field(default_factory=list)
    analisis: AIResponse

class ComercialDescuentoResponse(BaseModel):
    """Resultado de validación de descuento."""
    aprobado: bool
    porcentaje_maximo_permitido: float
    descuento_final: float
    justificacion: str
    analisis: AIResponse
```

#### Mejorar schemas existentes para A3 — Diagnóstico

```python
# ── Agente A3: Diagnóstico ───────────────────────────────────────

# DiagnosticoRequest — mantener como está, añadir:
#   - manuales_referencia: list[str] = []   (IDs de manuales RAG)
#   - incluir_historial_similar: bool = True

# NUEVO: DiagnosticoComplementarioRequest
class DiagnosticoComplementarioRequest(BaseModel):
    """Diagnóstico adicional cuando la prueba de ruta falla."""
    orden_id: str
    diagnostico_inicial: str
    resultado_prueba_ruta: str
    sintomas_adicionales: str | None = None

class DiagnosticoComplementarioResponse(BaseModel):
    diagnosticos_adicionales: list[str]
    pasos_verificacion: list[str]
    requiere_presupuesto_adicional: bool
    analisis: AIResponse
```

#### Marcar como deprecated (no eliminar aún — Phase 5 cleanup)

Agregar docstring `DEPRECATED: Phase 5` en:
- `ServicioRecommendationRequest`
- `ServicioRecommendationResponse`
- `InventarioOptimizationRequest`
- `InventarioOptimizationResponse`
- `EficienciaAnalysisRequest`
- `EficienciaAnalysisResponse`

---

### Fase 2: Refactorizar `TallerAIAgent` — Eliminar 3 agent types, crear 2
**Archivo:** `src/services/ai_agents.py`  
**Tiempo estimado:** 1.5 horas  
**Dependencias:** Fase 1

#### 2.1 Actualizar `_get_system_prompt` — eliminar 3, añadir 2

```
Eliminar:
  - "inventario"   (línea 202)
  - "planificacion" (línea 210)
  - "general"       (línea 218)

Añadir:
  - "cliente"    → prompt para A1
  - "comercial"  → prompt para A2

Mantener y mejorar:
  - "diagnostico" → añadir contexto RAG
```

#### 2.2 System prompts nuevos

```python
"cliente": """
Eres un agente de atención al cliente para un taller automotriz colombiano.
Tu rol es:

1. INTERPRETAR mensajes de WhatsApp/clientes
   - Clasificá la intención: agendar_cita | consultar_estado | queja | cotizacion | general
   - Extraé entidades: placa, fecha deseada, tipo de servicio, nombre
   - Detectá urgencia y sentimiento del cliente

2. RECIBIR al cliente
   - Convertí descripciones informales del cliente ("el carro hace un ruido raro")
     en síntomas técnicos estructurados
   - Sugerí servicios que probablemente se necesitan
   - Generá preguntas adicionales para precisar el diagnóstico

3. COMUNICAR estado
   - Redactá mensajes de seguimiento (aprobación de presupuesto, estado de reparación,
     programación de entrega)
   - Adaptá el tono según el canal (WhatsApp: cálido y conciso)

4. ANALIZAR feedback
   - Detectá patrones en quejas/elogios
   - Calculá sentimiento y NPS implícito

REGLAS:
- El cliente NO es técnico. Evitá jerga mecánica en WhatsApp.
- Siempre confirmá entendimiento antes de proceder.
- Si detectás enojo/urgencia, escalá a humano con resumen de la situación.
""",
"comercial": """
Eres un agente comercial para un taller automotriz colombiano.
Tu rol es:

1. COTIZAR servicios
   - Recibís diagnóstico técnico + lista de repuestos + mano de obra requerida
   - Generás un presupuesto estructurado con precios, tiempos y condiciones
   - Verificás precios contra el catálogo actual de la BD
   - Estimás fecha probable de entrega basada en carga actual del taller

2. GESTIONAR descuentos
   - Validás descuentos solicitados contra políticas del taller
   - La política estándar: máx 10% sin autorización, máx 20% con autorización
   - Justificás aprobación o rechazo del descuento

3. SEGUIMIENTO de aprobaciones
   - Redactás mensajes de seguimiento para clientes que no han aprobado
   - Sugerís periodicidad de recordatorios (24h, 48h, 72h)

REGLAS:
- Los precios son firmes. No inventés precios: usá los del catálogo en el contexto.
- Los descuentos > 20% requieren autorización del gerente.
- Siempre incluí IVA (19% en Colombia) cuando aplique.
- Marcá claramente qué es diagnóstico (si tiene costo) y qué es reparación.
"""
```

#### 2.3 Eliminar métodos del servicio `TallerAIAgentService`

Eliminar estos 3 métodos completos:
- `recomendar_servicios()` (línea 273)
- `optimizar_inventario()` (línea 297)
- `analizar_eficiencia_taller()` (línea 321)

Mantener y mejorar:
- `diagnosticar_vehiculo()` — añadir parámetros RAG

#### 2.4 Añadir nuevos métodos al `TallerAIAgentService`

```python
# ── A1: Cliente ──────────────────────────────────────────────────
async def interpretar_mensaje_cliente(
    self, mensaje: str, canal: str = "whatsapp",
    historial: list[str] | None = None
) -> AIResponse: ...

async def recepcion_cliente(
    self, descripcion: str, vehiculo_info: dict
) -> AIResponse: ...

# ── A2: Comercial ────────────────────────────────────────────────
async def cotizar_servicio(
    self, orden_id: str, diagnosticos: list[str],
    repuestos: list[dict], servicios: list[dict]
) -> AIResponse: ...

async def validar_descuento(
    self, subtotal: float, descuento_solicitado: float, motivo: str
) -> AIResponse: ...

# ── A3: Diagnóstico (mejorado) ──────────────────────────────────
async def diagnosticar_complementario(
    self, diagnostico_inicial: str, resultado_prueba_ruta: str,
    vehiculo_info: dict, sintomas_adicionales: str | None = None
) -> AIResponse: ...
```

---

### Fase 3: Actualizar endpoints API
**Archivo:** `src/api/ai.py`  
**Tiempo estimado:** 1 hora  
**Dependencias:** Fase 2

#### 3.1 Mantener y mejorar

- `POST /ai/diagnostico` → mismo path, mejorar lógica para incluir RAG si hay manuales

#### 3.2 Marcar como deprecated (mantener funcionando, añadir warning header)

- `POST /ai/recomendar-servicios` → `Deprecation: sunset 2026-07-01` header
- `POST /ai/optimizar-inventario` → `Deprecation: sunset 2026-07-01` header  
- `POST /ai/analizar-eficiencia` → `Deprecation: sunset 2026-07-01` header

#### 3.3 Nuevos endpoints

```python
# ── A1: Atención al Cliente ─────────────────────────────────────

@router.post("/cliente/interpretar")
async def interpretar_mensaje(...):
    """Clasificar intención de mensaje WhatsApp/cliente."""

@router.post("/cliente/recepcion")
async def recepcion_cliente(...):
    """Estructurar síntomas desde lenguaje natural del cliente."""

# ── A2: Comercial ────────────────────────────────────────────────

@router.post("/comercial/cotizar")
async def cotizar_servicio_ia(...):
    """Generar presupuesto desde diagnóstico + repuestos + mano de obra."""

@router.post("/comercial/descuentos")
async def validar_descuento_ia(...):
    """Validar descuento contra políticas comerciales."""

# ── A3: Diagnóstico ──────────────────────────────────────────────

@router.post("/diagnostico/complementario")
async def diagnosticar_complementario_ia(...):
    """Diagnóstico adicional cuando prueba de ruta falla."""

@router.post("/diagnostico/inspeccion")
async def inspeccion_vehiculo_ia(...):
    """Checklist de inspección vehicular guiado por IA."""
```

#### 3.4 Actualizar imports en `src/api/ai.py`

```python
# Reemplazar imports de schemas deprecated por nuevos
from src.schemas.ai import (
    # ── A3: Diagnóstico (mantenidos) ──
    DiagnosticoRequest,
    DiagnosticoResponse,
    DiagnosticoComplementarioRequest,
    DiagnosticoComplementarioResponse,
    # ── A1: Cliente (nuevos) ──
    ClienteInterpretarRequest,
    ClienteInterpretarResponse,
    ClienteRecepcionRequest,
    ClienteRecepcionResponse,
    # ── A2: Comercial (nuevos) ──
    ComercialCotizarRequest,
    ComercialCotizarResponse,
    ComercialDescuentoRequest,
    ComercialDescuentoResponse,
    # ── Deprecated (mantener import hasta Phase 5) ──
    ServicioRecommendationRequest,
    ServicioRecommendationResponse,
    InventarioOptimizationRequest,
    InventarioOptimizationResponse,
    EficienciaAnalysisRequest,
    EficienciaAnalysisResponse,
)
```

---

### Fase 4: Actualizar frontend `AsistenteIA.tsx`
**Archivo:** `frontend/src/pages/AsistenteIA.tsx`  
**Tiempo estimado:** 1 hora  
**Dependencias:** Fase 3

#### 4.1 Cambios necesarios

El frontend actual solo usa 2/4 endpoints (eficiencia e inventario). Debe evolucionar a usar los 3 agentes:

```
Estado actual:
  - eficienciaMutation  → POST /ai/analizar-eficiencia (deprecated)
  - inventarioMutation  → POST /ai/optimizar-inventario (deprecated)

Estado objetivo:
  - clienteMutation     → POST /ai/cliente/interpretar
  - comercialMutation   → POST /ai/comercial/cotizar
  - diagnosticoMutation → POST /ai/diagnostico
```

#### 4.2 Actualizar sugerencias (tarjetas iniciales)

```tsx
const SUGERENCIAS = [
  'El cliente dice: "mi carro vibra cuando freno"',
  'Cotiza cambio de pastillas de freno para Toyota Hilux 2022',
  'Diagnostica: motor pierde potencia en subida',
  'Cliente pregunta por el estado de su vehículo placa ABC-123',
]
```

#### 4.3 Router de intenciones en `handleSend`

```tsx
const handleSend = () => {
  if (!input.trim() || isLoading) return
  const texto = input.trim()

  // Clasificar intención por keywords (cliente-side, el server también clasifica)
  if (texto.match(/cliente dice|whatsapp|mensaje del cliente|pregunta por|consulta/i)) {
    clienteMutation.mutate({ mensaje: texto, canal: 'whatsapp' })
  } else if (texto.match(/cotiza|presupuesto|cuánto cuesta|precio|costo|descuento/i)) {
    comercialMutation.mutate(...)
  } else {
    diagnosticoMutation.mutate(...)
  }
}
```

---

### Fase 5: Cleanup — Eliminar código deprecated
**Archivos:** `src/schemas/ai.py`, `src/api/ai.py`  
**Tiempo estimado:** 20 min  
**Dependencias:** Fase 4 completada y verificada

- Eliminar `ServicioRecommendationRequest/Response`
- Eliminar `InventarioOptimizationRequest/Response`
- Eliminar `EficienciaAnalysisRequest/Response`
- Eliminar endpoints deprecated en `ai.py`
- Eliminar imports no usados

---

### Fase 6: Tests
**Archivos:** `tests/test_ai_agents.py`, `tests/test_ai_api.py`  
**Tiempo estimado:** 1 hora  
**Dependencias:** Fase 3

#### 6.1 Tests de servicio (`test_ai_agents.py`)

```python
class TestAgenteDiagnostico:
    async def test_diagnosticar_vehiculo_con_sintomas(self): ...
    async def test_diagnosticar_complementario_prueba_ruta_fallida(self): ...
    async def test_diagnostico_sin_ia_disponible_retorna_error_503(self): ...

class TestAgenteCliente:
    async def test_interpretar_mensaje_whatsapp_agendar_cita(self): ...
    async def test_interpretar_mensaje_queja_detecta_sentimiento_negativo(self): ...
    async def test_recepcion_cliente_estructura_sintomas(self): ...
    async def test_recepcion_descripcion_ambigua_pide_aclaracion(self): ...

class TestAgenteComercial:
    async def test_cotizar_servicio_con_diagnostico_y_repuestos(self): ...
    async def test_validar_descuento_dentro_de_politica(self): ...
    async def test_validar_descuento_excede_maximo_rechaza(self): ...
```

#### 6.2 Tests de API (`test_ai_api.py`)

```python
class TestAIEndpointsNuevos:
    async def test_post_cliente_interpretar_200(self): ...
    async def test_post_cliente_recepcion_200(self): ...
    async def test_post_comercial_cotizar_200(self): ...
    async def test_post_comercial_descuentos_200(self): ...
    async def test_post_diagnostico_complementario_200(self): ...
```

#### 6.3 Comando de verificación

```bash
pytest tests/ -v -k "ai" --cov=src/services/ai_agents --cov=src/api/ai --cov-report=term-missing
```

---

## 3. Archivos impactados (checklist)

| # | Archivo | Fase | Tipo de cambio |
|---|---------|------|----------------|
| 1 | `src/schemas/ai.py` | 1, 5 | Añadir schemas A1/A2/A3 complementario + deprecar 3 schemas viejos |
| 2 | `src/services/ai_agents.py` | 2 | Eliminar 3 agent types + 3 métodos, crear 2 agent types + 5 métodos, mejorar diagnóstico |
| 3 | `src/api/ai.py` | 3, 5 | Eliminar 3 endpoints, crear 6 endpoints, deprecar 3 |
| 4 | `frontend/src/pages/AsistenteIA.tsx` | 4 | Usar nuevos endpoints, 3 mutations en vez de 2 |
| 5 | `tests/test_ai_agents.py` | 6 | Tests unitarios de servicio |
| 6 | `tests/test_ai_api.py` | 6 | Tests de integración de API |
| 7 | `src/api/webhooks.py` | (futuro) | Nuevos flujos n8n — fuera del scope de esta refactorización |
| 8 | `src/services/productos.py` | (futuro) | Motor de reglas de inventario — fuera del scope |

**Archivos NO modificados:**
- `src/models/` — sin cambios
- `src/core/` — sin cambios
- `src/schemas/common.py` — sin cambios
- `docker-compose.yml` — sin cambios

---

## 4. Verificación por fase

| Fase | Qué verificar | Comando |
|------|--------------|---------|
| 1 | Schemas compilan sin error | `python -c "from src.schemas.ai import ClienteInterpretarRequest, ClienteInterpretarResponse, ComercialCotizarRequest, ComercialCotizarResponse, DiagnosticoComplementarioRequest; print('OK')"` |
| 2 | Servicio compila, MiniMax fallback simulado funciona | `python -c "from src.services.ai_agents import TallerAIAgentService; print('OK')"` |
| 3 | API arranca, nuevos endpoints responden 200/503 | `pytest tests/test_ai_api.py -v -k "cliente or comercial or diagnostico_complementario"` |
| 4 | Frontend compila, renderiza sugerencias nuevas | `cd frontend && npm run build` |
| 5 | Schemas viejos no se importan | `grep -r "ServicioRecommendationRequest\|InventarioOptimization\|EficienciaAnalysis" src/` → sin resultados |
| 6 | Todos los tests pasan | `pytest tests/ -v --cov=src --cov-report=term-missing` |

---

## 5. Plan de reversión

Si algo falla en Fase 4-5:

```bash
git checkout src/schemas/ai.py
git checkout src/services/ai_agents.py
git checkout src/api/ai.py
git checkout frontend/src/pages/AsistenteIA.tsx
```

Cada fase es atómica y commiteable por separado.

---

## 6. Orden de ejecución

```
Fase 1 ──► Fase 2 ──► Fase 3 ──► Fase 4 ──► Fase 5
  │          │          │          │          │
  └──────────┴──────────┴──────────┴──────────┘
                                              │
                                         Fase 6 (paralela con 3-4)
```

**Commits sugeridos:**
1. `feat(ai): añadir schemas para agentes cliente, comercial y diagnostico complementario`
2. `refactor(ai): migrar ai_agents.py a 3 agentes (A1 cliente, A2 comercial, A3 diagnostico)`
3. `feat(api): nuevos endpoints /ai/cliente/*, /ai/comercial/*, /ai/diagnostico/complementario`
4. `feat(frontend): AsistenteIA usa nuevos agentes de cliente, comercial y diagnostico`
5. `chore(ai): eliminar schemas y endpoints deprecated`
6. `test(ai): tests unitarios y de integracion para los 3 agentes`
