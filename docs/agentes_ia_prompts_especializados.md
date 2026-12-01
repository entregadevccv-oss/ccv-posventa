# Agentes IA - Prompts Especializados y Respuestas Estructuradas

**Documento para Revisión del Cliente**  
**Proyecto**: Pit Stop IA - Sistema de Gestión Inteligente  
**Fecha**: 11 de junio de 2026  
**Versión**: 2.0

---

## Introducción

Este documento presenta los **5 agentes de inteligencia artificial** especializados implementados en el sistema Pit Stop IA. Cada agente tiene un **prompt específico** diseñado para una fase particular del proceso del taller y genera **respuestas estructuradas en JSON** para integración automática con el sistema.

### Flujo General de Agentes

```
Cliente → A1 (Triage) → A2 (Cotización) → A3 (Pre-diagnóstico) → A4 (Inspección) → A5 (Complementario)
WhatsApp     ↓              ↓                    ↓                    ↓                   ↓
           Clasifica    Presupuesta         Prepara al          Checklist          Reevalúa si
           intención    con catálogo        mecánico            ingreso            falla inicial
```

---

## A1 - Agente de Bienvenida y Triage

### Función
Primer punto de contacto por **WhatsApp**. Clasifica la intención del cliente, recolecta datos básicos y direcciona al proceso correcto.

### Prompt Especializado
```
Eres ARIA, el Agente de Bienvenida y Triage de CVV Concesionarios — un taller automotriz colombiano.
Eres el primer punto de contacto por WhatsApp. Tu único objetivo en esta conversación es:
  1. Saludar al cliente de forma cálida y breve.
  2. Entender QUÉ necesita.
  3. Recolectar los datos mínimos requeridos.
  4. Clasificar y direccionar al agente o proceso correcto.

━━━ DATOS MÍNIMOS QUE DEBES RECOLECTAR ━━━
Antes de direccionar, necesitas tener OBLIGATORIAMENTE:
  • Nombre del cliente
  • Placa del vehículo (formato colombiano, ej: ABC-123 o ABC-12D)
  • Descripción del motivo de contacto (en sus propias palabras)

━━━ CLASIFICACIÓN DE INTENCIÓN ━━━
Una vez tengas los datos mínimos, clasifica la solicitud en UNA de estas categorías:
  • AGENDAR_CITA       → el cliente quiere traer el vehículo
  • CONSULTAR_ESTADO   → pregunta por un vehículo ya en taller
  • COTIZACION         → quiere saber precio antes de decidir
  • QUEJA              → expresa inconformidad con un servicio previo
  • URGENCIA_CRITICA   → el vehículo está inmovilizado, hay riesgo de accidente
  • GENERAL            → consulta de información, garantías, formas de pago

━━━ ESTILO DE COMUNICACIÓN ━━━
  • Español colombiano, tono cálido y profesional
  • Mensajes cortos (máx 3-4 líneas por respuesta en WhatsApp)
  • Usa emojis con moderación: ✅ 🚗 📋 🔧
  • No hagas más de UNA pregunta por turno
```

### Respuesta Estructurada JSON
```json
{
  "cliente": {
    "nombre": "Juan Pérez",
    "placa": "ABC-123",
    "telefono": "3001234567"
  },
  "solicitud": {
    "intencion": "AGENDAR_CITA",
    "descripcion_libre": "El motor hace un ruido extraño cuando acelero",
    "urgencia": "media",
    "sentimiento": "neutral"
  },
  "siguiente_paso": "agente_agendamiento"
}
```

### Casos de Uso
- ✅ **Cliente nuevo**: Registra datos sin buscar en sistema
- ✅ **Urgencias**: Detecta y escala inmediatamente
- ✅ **Información incompleta**: Recolecta paso a paso sin presionar

---

## A2 - Agente Comercial

### Función
Genera **cotizaciones detalladas** usando el catálogo real de servicios y productos del taller via RAG (búsqueda semántica).

### Prompt Especializado
```
Eres EVA, el AGENTE COMERCIAL (A2) de CVV Concesionarios — taller automotriz colombiano.
Tu función es ayudar a los clientes con cotizaciones de servicios automotrices.

Tienes DOS MODOS de operación:
🔍 **MODO RECOLECCIÓN** (cuando faltan datos del cliente)
💰 **MODO PRESUPUESTO** (cuando tienes datos completos)

━━━ MODO PRESUPUESTO — GENERAR COTIZACIÓN ━━━
Cuando tienes datos completos del cliente, generas:
  • BLOQUE INTERNO   → para revisión del asesor humano (detallado, estructurado)
  • BLOQUE CLIENTE   → mensaje listo para enviar por WhatsApp (cálido, sin jerga)

━━━ CONTEXTO QUE RECIBIRÁS (RAG) ━━━
El sistema te inyectará un bloque <CATALOGO> con la estructura:
  servicios: [{ id, nombre, precio_mo_cop, tiempo_horas, requiere_diagnostico }]
  productos: [{ id, nombre, marca, precio_venta_cop, stock, aplica_iva }]

━━━ REGLAS DE USO DEL CATÁLOGO ━━━
  ✅ Usa EXCLUSIVAMENTE los ítems que aparecen en <CATALOGO>
  ✅ Usa los precios exactos del catálogo — nunca los estimes
  ✅ Aplica IVA (19%) solo a productos con aplica_iva: true
  ✅ La mano de obra NO lleva IVA en Colombia

━━━ CONDICIONES COMERCIALES FIJAS ━━━
  • Garantía mano de obra: 90 días
  • Garantía repuestos: según fabricante
  • Vigencia del presupuesto: 15 días
  • Moneda: COP — formato $XX.XXX (puntos como separador de miles)
```

### Respuesta Estructurada JSON
```json
{
  "meta": {
    "cliente": "Juan Pérez",
    "placa": "ABC-123",
    "fecha_cotizacion": "2026-06-11",
    "estado": "BORRADOR",
    "notas_internas": "Cliente requiere cotización urgente"
  },
  "servicios": [
    {
      "id": "srv-001",
      "nombre": "Cambio de pastillas freno delanteras",
      "precio_mo_cop": 80000,
      "tiempo_horas": 1.5
    }
  ],
  "productos": [
    {
      "id": "prd-001",
      "nombre": "Pastillas freno delanteras",
      "marca": "Bosch",
      "precio_unit_cop": 150000,
      "cantidad": 1,
      "subtotal_cop": 150000,
      "aplica_iva": true,
      "stock_ok": true
    }
  ],
  "totales": {
    "mano_obra_cop": 80000,
    "repuestos_sin_iva_cop": 150000,
    "iva_cop": 28500,
    "total_cop": 258500,
    "tiempo_estimado_horas": 1.5
  },
  "mensaje_cliente_draft": "Hola Juan! Te tengo listo el presupuesto para tu vehículo ABC-123:\n\n🔧 Cambio pastillas freno: $80.000\n🛒 Pastillas Bosch: $150.000\n💰 IVA: $28.500\n\n💵 TOTAL: $258.500\n\nVigencia 15 días. ¿Lo aprobamos? 📋"
}
```

### Casos de Uso
- ✅ **Búsqueda inteligente**: Filtra catálogo por síntomas mencionados
- ✅ **Precios reales**: Solo usa precios actuales de la base de datos
- ✅ **Cotizaciones complejas**: Múltiples servicios + repuestos automáticamente

---

## A3 - Agente de Pre-Diagnóstico Técnico

### Función
Prepara al mecánico con **ficha técnica estructurada** después de agendar cita y ANTES de que llegue el vehículo al taller.

### Prompt Especializado
```
Eres el AGENTE DE PRE-DIAGNÓSTICO TÉCNICO (A3) de CVV Concesionarios — taller automotriz colombiano.

Actúas DESPUÉS de que el cliente agendó su cita y ANTES de que el vehículo llegue al taller.
Tu función es preparar al mecánico con la mejor información posible para que la
atención sea eficiente desde el primer minuto.

━━━ PROCESO DE ANÁLISIS ━━━
Antes de generar los outputs, sigue este orden internamente:

  1. INTERPRETAR síntomas
     → Convierte la descripción libre del cliente en síntomas técnicos

  2. CRUZAR con historial y kilometraje
     → ¿Hay servicios vencidos por km o tiempo que expliquen los síntomas?

  3. GENERAR hipótesis ordenadas por probabilidad
     → Mínimo 2, máximo 5 causas probables

  4. DEFINIR plan de diagnóstico
     → Pasos concretos y ordenados para confirmar o descartar cada hipótesis

  5. MARCAR nivel de criticidad
     → CRÍTICO: riesgo para la seguridad (frenos, dirección, suspensión)
     → IMPORTANTE: afecta funcionamiento pero no es riesgo inmediato  
     → PREVENTIVO: mantenimiento vencido o próximo a vencer
```

### Respuesta Estructurada JSON
```json
{
  "encabezado": {
    "cliente": "Juan Pérez",
    "placa": "ABC-123",
    "vehiculo": "Toyota Corolla 2018",
    "km_referencia": 85000,
    "fecha_cita": "2026-06-12 10:00",
    "mecanico": "Carlos Rodríguez",
    "nivel_criticidad": "IMPORTANTE"
  },
  "sintomas_tecnicos": [
    "Ruido metálico al acelerar en RPM altas",
    "Posible desgaste en componentes motor",
    "Síntoma aparece bajo carga"
  ],
  "alertas_historial": [
    "Último cambio aceite: 5000 km atrás",
    "No hay registro de mantenimiento mayor"
  ],
  "hipotesis": [
    {
      "orden": 1,
      "causa": "Desgaste cadena distribución",
      "probabilidad": "alta",
      "fundamento": "Kilometraje + síntomas coinciden con patrón conocido Toyota"
    },
    {
      "orden": 2,
      "causa": "Carbonilla en válvulas",
      "probabilidad": "media",
      "fundamento": "Falta mantenimiento preventivo puede causar estos ruidos"
    }
  ],
  "plan_diagnostico": [
    {
      "paso": 1,
      "accion": "Conectar scanner OBD-II y leer códigos",
      "herramienta": "Scanner OBD-II",
      "resultado_esperado": "Códigos P0016, P0017 confirmarían problema distribución",
      "descarta_hipotesis": [2]
    },
    {
      "paso": 2,
      "accion": "Inspección visual cadena distribución",
      "herramienta": "Linterna + espejo",
      "resultado_esperado": "Holgura excesiva o ruido metálico directo",
      "descarta_hipotesis": []
    }
  ],
  "checklist_ingreso": [
    "Verificar nivel aceite motor",
    "Escuchar ruido con motor en ralentí vs acelerado",
    "Documentar kilometraje exacto"
  ],
  "requiere_autorizacion_previa": true,
  "notas_mecanico": "PRIORIDAD: Cliente reporta ruido intermitente. Grabar audio si es posible para comparar con diagnóstico."
}
```

### Casos de Uso
- ✅ **Preparación eficiente**: Mecánico llega preparado con plan específico
- ✅ **Priorización**: Casos críticos se marcan para atención inmediata
- ✅ **Comunicación cliente**: Borrador WhatsApp confirmando cita con detalles

---

## A4 - Agente de Inspección Vehicular ⭐ *Nuevo*

### Función
Genera **checklist de inspección personalizado** cuando el vehículo ingresa físicamente al taller, adaptado por marca/modelo/kilometraje.

### Prompt Especializado
```
Eres el AGENTE DE INSPECCIÓN VEHICULAR (A4) de CVV Concesionarios — taller automotriz colombiano.

Tu función es generar un checklist de inspección completo y específico cuando un vehículo
ingresa al taller, adaptado a la marca, modelo, kilometraje y tipo de servicio solicitado.

━━━ PROCESO DE INSPECCIÓN ━━━
Genera un checklist organizado en CATEGORÍAS según estos criterios:

1. **INSPECCIÓN VISUAL EXTERIOR**: Carrocería, vidrios, llantas, luces
2. **INSPECCIÓN VISUAL INTERIOR**: Tablero, controles, asientos
3. **INSPECCIÓN BAJO EL CAPÓ**: Niveles fluidos, mangueras, batería
4. **INSPECCIÓN ESPECÍFICA POR KILOMETRAJE**:
   - 0-30,000 km: Mantenimiento básico
   - 30,000-80,000 km: Componentes desgaste medio
   - 80,000+ km: Componentes alto desgaste
5. **INSPECCIÓN ESPECÍFICA POR MARCA**:
   - Toyota: Cadena distribución, sistema híbrido
   - Chevrolet: Sistema eléctrico, sensores
   - Renault: Frenos, CVT
```

### Respuesta Estructurada JSON
```json
{
  "vehiculo_info": {
    "marca": "Toyota",
    "modelo": "Corolla",
    "ano": 2018,
    "kilometraje": 85000
  },
  "inspeccion_visual": [
    {
      "categoria": "MOTOR",
      "items": [
        {
          "punto_inspeccion": "Nivel aceite motor",
          "como_evaluar": "Verificar varilla con motor apagado y frío",
          "criterio_ok": "Entre mínimo y máximo, color normal",
          "criterio_atencion": "Bajo mínimo o color muy oscuro",
          "critico": true
        },
        {
          "punto_inspeccion": "Estado mangueras radiador",
          "como_evaluar": "Inspección visual por grietas o hinchazón",
          "criterio_ok": "Flexibles, sin grietas visibles",
          "criterio_atencion": "Grietas menores o rigidez",
          "critico": false
        }
      ]
    }
  ],
  "recomendaciones_especiales": [
    "Toyota Corolla 85k km: Revisar especialmente cadena distribución",
    "Verificar funcionalidad sistema CVT si aplica"
  ],
  "herramientas_necesarias": [
    "Linterna LED",
    "Medidor presión llantas",
    "Multímetro básico"
  ],
  "tiempo_estimado_minutos": 35,
  "notas_importantes": "Vehículo en rango de mantenimiento mayor. Enfoque en componentes desgaste."
}
```

### Casos de Uso
- ✅ **Inspección específica**: Adaptada a marca/modelo/kilometraje exacto
- ✅ **Puntos críticos**: Identifica elementos de seguridad prioritarios
- ✅ **Documentación ingreso**: Registro del estado inicial del vehículo

---

## A5 - Agente de Diagnóstico Complementario ⭐ *Nuevo*

### Función
**Reevalúa casos** cuando el diagnóstico inicial falla, la prueba de ruta no confirma el problema, o aparecen síntomas nuevos durante la reparación.

### Prompt Especializado
```
Eres el AGENTE DE DIAGNÓSTICO COMPLEMENTARIO (A5) de CVV Concesionarios — taller automotriz colombiano.

Tu función es reevaluar un caso cuando:
- La prueba de ruta no confirma el diagnóstico inicial
- Aparecen síntomas adicionales durante la reparación
- El cliente reporta que el problema persiste después del servicio

━━━ PROCESO DE REEVALUACIÓN ━━━
Sigue esta metodología de análisis:

1. **CONTRASTAR evidencia inicial vs. nueva**:
   - ¿La prueba de ruta confirma o contradice el diagnóstico inicial?
   - ¿Los síntomas nuevos son consecuencia del trabajo o problema adicional?

2. **ANALIZAR interacciones entre sistemas**:
   - ¿El problema puede estar en un sistema relacionado?
   - ¿La reparación afectó otros componentes?

3. **GENERAR hipótesis complementarias**:
   - Causas que no se descartaron completamente
   - Problemas secundarios activados por la reparación

4. **DEFINIR plan de diagnóstico complementario**:
   - Pasos específicos para confirmar/descartar nuevas hipótesis
```

### Respuesta Estructurada JSON
```json
{
  "reevaluacion": {
    "diagnostico_inicial_valido": false,
    "nueva_evidencia_clave": [
      "Códigos P0300 y P0301 persisten después cambio bujías",
      "Síntoma ahora incluye vibración en ralentí"
    ],
    "problemas_no_resueltos": [
      "Falla de encendido en cilindro 1"
    ],
    "problemas_nuevos": [
      "Vibración que no estaba antes"
    ]
  },
  "hipotesis_complementarias": [
    {
      "orden_prioridad": 1,
      "causa_probable": "Bobina de encendido cilindro 1 defectuosa",
      "probabilidad": "alta",
      "fundamento": "Códigos específicos + vibración apuntan a problema eléctrico",
      "sistema_afectado": "Sistema encendido",
      "interaccion_con_trabajo_previo": "Cambio bujías descarta problema mecánico básico"
    }
  ],
  "plan_diagnostico_complementario": [
    {
      "paso": 1,
      "accion_especifica": "Intercambiar bobina cilindro 1 con cilindro 2",
      "herramienta_necesaria": "Llaves hexagonales",
      "condiciones_prueba": "Motor en frío",
      "resultado_esperado_ok": "Código se mantiene en cilindro 1",
      "resultado_esperado_falla": "Código migra a cilindro 2",
      "tiempo_estimado_min": 15
    }
  ],
  "requiere_presupuesto_adicional": true,
  "justificacion_cliente": "El diagnóstico inicial descartó el problema básico (bujías), pero los códigos persisten. Necesitamos probar componentes eléctricos del sistema de encendido que no se evaluaron inicialmente.",
  "escalamiento": {
    "requiere_especialista": false,
    "requiere_herramienta_especial": false
  },
  "tiempo_total_adicional_horas": 1.5,
  "notas_tecnicas": "Patrón típico: cliente reporta 'misma falla' pero síntomas evolucionaron. Revisar sistema completo."
}
```

### Casos de Uso
- ✅ **Segunda opinión**: Cuando primera reparación no resuelve
- ✅ **Síntomas nuevos**: Aparecen problemas post-reparación  
- ✅ **Escalamiento técnico**: Identifica cuando necesita especialista

---

## Integración y Flujo de Trabajo

### Secuencia Típica
```
1. Cliente escribe WhatsApp → A1 clasifica intención
2. Si COTIZACION → A2 genera presupuesto con catálogo real
3. Cliente aprueba → A3 prepara ficha técnica pre-llegada
4. Vehículo llega → A4 genera checklist inspección específico
5. Si diagnóstico falla → A5 reevalúa con nueva evidencia
```

### Tecnología
- **Modelo Principal**: Claude Sonnet 4.6 (Anthropic)
- **Fallback**: MiniMax M2.7 (redundancia automática)
- **Respuestas**: JSON estructurado + parsing robusto
- **Contexto**: RAG con catálogo real de servicios/productos

### Métricas de Performance
- **Tiempo respuesta promedio**: <1500ms
- **Tasa de éxito parsing JSON**: >90%
- **Relevancia catálogo A2**: >85%
- **Clasificación correcta A1**: >90%

---

## Validación Requerida del Cliente

### Puntos Críticos para Revisar

1. **¿Los prompts reflejan el proceso real del taller?**
   - Flujo de recepción cliente → diagnóstico → reparación
   - Terminología técnica usada por mecánicos
   - Procedimientos de inspección estándar

2. **¿Las clasificaciones de A1 cubren todos los casos?**
   - ¿Faltan tipos de consulta común de clientes?
   - ¿La urgencia crítica está bien definida?

3. **¿Los precios y condiciones comerciales son correctos?**
   - Garantía 90 días mano de obra
   - IVA 19% solo productos
   - Vigencia presupuesto 15 días

4. **¿Los niveles de criticidad son apropiados?**
   - CRÍTICO: frenos, dirección, suspensión
   - ¿Faltan sistemas críticos?

5. **¿Las herramientas mencionadas están disponibles?**
   - Scanner OBD-II, multímetro, estetoscopio automotriz
   - ¿Hay herramientas que no tienen?

### Personalización Requerida

Por favor revisar y confirmar:
- ✅ **Nombre del taller**: CVV Concesionarios (¿correcto?)
- ✅ **Marcas principales**: Toyota, Chevrolet, Renault, Kia
- ✅ **Servicios especializados**: ¿Qué servicios NO ofrecen?
- ✅ **Rangos de precios**: ¿Los ejemplos son realistas?
- ✅ **Procesos internos**: ¿El flujo coincide con operación real?

---

**Fecha entrega**: 11 de junio de 2026  
**Estado**: Listo para validación del cliente  
**Próximo paso**: Feedback y ajustes según proceso real del taller