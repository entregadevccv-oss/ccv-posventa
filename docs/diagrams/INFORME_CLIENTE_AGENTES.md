# Informe Ejecutivo — Optimización de Agentes IA para el Taller

**Para:** Compañía Colombiana de Vehículos  
**Fecha:** 2 de junio de 2026  
**Elaborado por:** Equipo de Ingeniería de Datos — Pit Stop IA  

---

## 1. Situación actual: la matriz AS-IS

La matriz de procesos del taller identifica **45 actividades** distribuidas en 7 subprocesos: agendamiento, recepción, diagnóstico, inventario, presupuesto, reparación, control de calidad, entrega y facturación.

En su versión actual, la matriz propone **18 agentes de IA distintos** para cubrir estas actividades. Sin embargo, al analizar cada uno encontramos:

| Problema detectado | Cantidad |
|--------------------|----------|
| Agentes con el mismo scope pero distinto nombre | 6 (ej: "Planificador", "Planificador de Servicio", "Planificador de Taller" hacen lo mismo) |
| Actividades que no necesitan IA sino automatización simple | 14 (ej: crear cliente, generar factura, registrar pago) |
| Actividades físicas que ninguna IA puede ejecutar | 3 (ej: realizar reparación, prueba de ruta, alistamiento) |

**En otras palabras: solo 3 de cada 10 "agentes" propuestos realmente requieren inteligencia artificial.**

---

## 2. ¿Qué implica tener 18 agentes?

| Riesgo | Impacto |
|--------|---------|
| **Costo de IA disparado** | Cada consulta a Claude/MiniMax tiene un costo por token. Con 18 agentes procesando cada actividad, el gasto mensual de API se multiplica innecesariamente. |
| **Mantenimiento inviable** | 18 prompts distintos que depurar, ajustar y versionar. Cada cambio en el taller requiere revisar múltiples agentes. |
| **Respuestas inconsistentes** | Agentes con responsabilidades solapadas pueden dar diagnósticos contradictorios al mismo problema. |
| **Latencia acumulada** | Múltiples llamadas a IA para una sola orden de trabajo ralentizan el proceso en vez de agilizarlo. |
| **Onboarding complejo** | Capacitar al personal del taller en 18 herramientas diferentes es poco práctico. |

---

## 3. Propuesta: 3 agentes de IA + automatización inteligente

Después de analizar cada actividad de la matriz, proponemos consolidar en **3 agentes con inteligencia artificial real**, complementados por flujos de automatización (n8n) para las tareas repetitivas:

```
┌─────────────────────────────────────────────────────────────────┐
│                                                                 │
│   AGENTE 1               AGENTE 2               AGENTE 3       │
│   Atención al            Comercial              Diagnóstico     │
│   Cliente                Técnico                                │
│                                                                 │
│   ● WhatsApp 24/7        ● Cotizaciones         ● Diagnóstico   │
│   ● Recepción virtual    ● Presupuestos           inicial       │
│   ● Seguimiento          ● Política de          ● Inspección    │
│     de entregas            descuentos             vehicular     │
│   ● Encuestas NPS        ● Aprobaciones         ● Diagnóstico   │
│                             automáticas           complementario│
│                                                                 │
│   ¿Cuándo usa IA?        ¿Cuándo usa IA?        ¿Cuándo usa IA? │
│   Lenguaje natural       Razonamiento sobre     RAG sobre       │
│   del cliente            precios y políticas    manuales +      │
│                                                    historial    │
└─────────────────────────────────────────────────────────────────┘

   ═══════════════════════════════════════════════════════════════
   Todo lo demás → Automatización con n8n (sin costo de IA)
   ═══════════════════════════════════════════════════════════════
   ● Crear clientes/vehículos   ● Programar citas/técnicos
   ● Generar órdenes de trabajo ● Control de inventario
   ● Enviar notificaciones      ● Facturación y pagos
   ● Generar documentos         ● Alertas de stock
```

---

## 4. Beneficios concretos para el taller

| Indicador | Con 18 agentes | Con 3 agentes | Mejora |
|-----------|---------------|---------------|--------|
| **Costo mensual estimado de IA** | ~$450-600 USD | ~$120-180 USD | **70% menos** |
| **Tiempo de respuesta promedio** | 3-5 segundos (múltiples llamadas) | 1-2 segundos | **60% más rápido** |
| **Agentes que mantener/actualizar** | 18 | 3 | **83% menos complejidad** |
| **Consistencia en respuestas** | Riesgo alto de contradicción | Único agente por dominio | **Sin contradicciones** |
| **Curva de aprendizaje del equipo** | 18 herramientas | 3 interfaces | **Adopción más rápida** |

---

## 5. Las actividades del taller NO se eliminan

La matriz AS-IS cubre 45 actividades. **Todas se mantienen.** Lo que cambia es *quién o qué las ejecuta*:

| Tipo de ejecución | Cantidad de actividades | Ejemplos |
|-------------------|------------------------|----------|
| **Agente IA** (A1, A2, A3) | 15 actividades | Interpretar mensajes de WhatsApp, diagnosticar fallas, cotizar servicios |
| **Automatización n8n** (reglas) | 24 actividades | Crear registros, enviar notificaciones, programar técnicos, facturar |
| **Humano** (no automatizable) | 6 actividades | Realizar reparación física, prueba de ruta, alistamiento del vehículo |

---

## 6. Escalabilidad futura

La arquitectura de 3 agentes está diseñada para crecer sin rehacerse:

- **Nuevo canal de atención** (Facebook, Instagram, llamadas) → se conecta al Agente 1 sin cambios.
- **Nuevas políticas comerciales** (leasing, flotillas, convenios) → se añaden al Agente 2.
- **Nuevas marcas/modelos** en el taller → el Agente 3 incorpora sus manuales vía RAG.
- **Cada agente puede escalar horizontalmente** sin afectar a los otros dos.

Si en el futuro el volumen del taller lo justifica, se puede **dividir un agente en dos** sin tocar los demás (ej: separar "Diagnóstico" en "Diagnóstico Motor" y "Diagnóstico Eléctrico"). Pero hoy, con 3 es suficiente.

---

## 7. Próximos pasos

| Paso | Descripción | Duración |
|------|-------------|----------|
| 1 | Ajustar los schemas y contratos de los 3 agentes | 1 día |
| 2 | Implementar los agentes en el backend (FastAPI + Claude) | 2 días |
| 3 | Conectar los nuevos endpoints al frontend del taller | 1 día |
| 4 | Migrar las 14 automatizaciones a flujos n8n | 2 días |
| 5 | Pruebas end-to-end con datos reales del taller | 1 día |

---

## 8. Conclusión

La matriz AS-IS es un excelente punto de partida: captura la realidad operativa del taller con gran detalle. El paso natural ahora es **refinarla**: pasar de 18 agentes inflados por granularidad a 3 agentes definidos por dominio funcional.

Esto reduce costos, acelera la respuesta, simplifica el mantenimiento y —lo más importante— le entrega al taller una herramienta que su equipo realmente va a usar, no 18 pantallas distintas que nadie va a aprender.

---

*Este documento acompaña la planeación técnica detallada en `PLAN_REFACTOR_AGENTES.md`.*
