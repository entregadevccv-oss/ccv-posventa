# Informe de Pruebas y Validaciones — Fase 4 (Inspección y Asignación), CTI

**Fecha**: 2026-07-06
**Alcance**: `docs/CTI_Implementacion_Escenarios.md`, sección 5 (Fase 4 — Inspección y Asignación de Orden de Servicio)
**Método**: pytest en vivo contra SQLite en memoria, mismo esquema SQLAlchemy que producción (misma migración `d7cb65ca464a_cti_fase4_inspeccion_origen_sintoma`, mismos modelos).

---

## 1. Resumen ejecutivo

| Métrica | Valor |
|---|---|
| Escenarios Gherkin documentados | 12 (11 únicos, INS011=INS012 duplicado en el insumo) |
| Escenarios con test automatizado | 11 |
| Tests totales del archivo | 19 (incluye INS001-INS011 + asignación existente de M2) |
| Resultado última corrida | **19/19 PASS** |
| Regresión en el resto del proyecto | 109/110 PASS (1 falla preexistente, no relacionada) |
| Bug de diseño encontrado y cerrado en esta fase | 1 (atajo que saltaba la inspección — ver sección 6) |

Archivo de tests: `tests/unit/test_services_diagnostico.py` (síntomas de inspección también cubiertos vía `RecepcionService`, mismo archivo).

---

## 2. Matriz de trazabilidad (escenario → test → resultado)

| ID | Descripción | Test | RN cubierta | Resultado |
|---|---|---|---|---|
| INS001 | Happy Path — inspección completa + asignación de técnico | `test_ins001_inspeccion_completa_asigna_tecnico` | RN-INS-005/006/007/008 | ✅ PASS |
| INS002 | Alterno — sin requerir prueba de ruta inicial | `test_ins002_sin_requerir_prueba_de_ruta` | RN-INS-005 | ✅ PASS |
| INS003 | Alterno — sin síntomas adicionales, conserva los de recepción | `test_ins003_sin_sintomas_adicionales_conserva_los_de_recepcion` | RN-INS-002 | ✅ PASS |
| INS004 | Alterno — agrega síntoma de inspección sin tocar los de recepción | `test_ins004_agrega_sintoma_de_inspeccion_sin_tocar_recepcion` | RN-INS-003/004 | ✅ PASS |
| INS005 | Alterno — registrar observaciones de inspección | `test_ins005_registrar_observaciones_de_inspeccion` | RN-INS-006 | ✅ PASS |
| INS006 | Validación — OS no está en "Abierta" → rechaza inspección | `test_ins006_orden_no_esta_abierta_rechaza_inspeccion` | RN-INS-001 | ✅ PASS |
| INS007 | Validación — intento de modificar síntoma de recepción → rechazado | `test_ins007_modificar_sintoma_de_recepcion_rechazado` | RN-INS-002 | ✅ PASS |
| INS008 | Validación — intento de eliminar síntoma de recepción → rechazado | `test_ins008_eliminar_sintoma_de_recepcion_no_disponible` | RN-INS-002 | ✅ PASS |
| INS009 | Validación — intento de modificar operación de recepción → rechazado | `test_ins009_modificar_operacion_de_recepcion_rechazado` | RN-INS-002 | ✅ PASS |
| INS010 | Validación — intento de eliminar operación de recepción → rechazado | `test_ins010_eliminar_operacion_de_recepcion_no_disponible` | RN-INS-002 | ✅ PASS |
| INS011/012 | Validación — sin técnico responsable → no permite finalizar (duplicado, una sola implementación) | `test_ins011_sin_tecnico_no_permite_finalizar` | RN-INS-007 | ✅ PASS |

### Regla adicional sin escenario Gherkin propio, cubierta igualmente

| Regla | Descripción | Test | Resultado |
|---|---|---|---|
| RN-INS-007 (atajo bloqueado) | El endpoint genérico de cambio de estado no puede saltar `abierta → en_diagnostico` sin técnico asignado | `test_transicion_a_en_diagnostico_sin_tecnico_rechaza` (en `test_services_ordenes.py`) | ✅ PASS |
| Existencia de técnico/jefe de taller | `tecnico_id`/`jefe_taller_id` deben referenciar un `Empleado` existente | `test_asignar_tecnico_inexistente_raises` | ✅ PASS |
| Orden inexistente | `asignar_tecnico` sobre una orden que no existe devuelve `None` | `test_asignar_tecnico_orden_inexistente` | ✅ PASS |

---

## 3. Dónde vive cada validación (capas)

- **Pydantic (`src/schemas/diagnostico.py::AsignacionTecnicoRequest`)** — RN-INS-005 (`requiere_prueba_ruta` sin default, obligatorio) y RN-INS-007 (`tecnico_id` requerido) — INS002/INS011.
- **Pydantic (`src/schemas/recepcion.py::SintomaSolicitudUpdate`, `extra="forbid"`)** — RN-INS-002: cualquier intento de enviar `descripcion_problema`/`tipo_registro`/`origen` en un PATCH es rechazado con 422 — INS007/INS009.
- **Servicio (`src/services/diagnostico.py::asignar_tecnico`)** — RN-INS-001 (solo en `abierta`), existencia de técnico/jefe de taller, RN-INS-008 (transición a `en_diagnostico` vía `OrdenTrabajoService.cambiar_estado`) — INS001/INS005/INS006.
- **Servicio (`src/services/ordenes_trabajo.py::cambiar_estado`)** — guardrail RN-INS-007 a nivel de máquina de estados: rechaza `en_diagnostico` sin `tecnico_id`, cerrando el atajo que hubiera permitido saltarse toda la inspección desde el endpoint genérico de cambio de estado.
- **Servicio (`src/services/recepcion.py::agregar_sintoma`)** — persiste `origen`/`tipo_registro` tal como vienen del schema, sin lógica adicional (la fuente de verdad de a qué corresponde cada registro es el caller) — INS003/INS004.
- **Modelo (`src/models/recepcion.py::SintomaSolicitud.origen`)** — columna nueva, discriminador ortogonal a `tipo_registro` (que ya distinguía síntoma vs. operación solicitada desde Fase 3).

---

## 4. Limitaciones conocidas (decisiones documentadas, no defectos)

1. **INS008/INS010 (eliminar síntoma/operación de recepción → rechazado)**: no existe, ni existió nunca, un endpoint DELETE para `SintomaSolicitud` de ningún origen. La regla se satisface por ausencia de la operación, no por un rechazo activo en tiempo de ejecución — se documenta así en vez de simular una llamada DELETE inexistente.
2. **Reasignación de técnico**: confirmado con el usuario que, siguiendo el escenario INS006 al pie de la letra, una orden que ya salió de `abierta` no puede volver a pasar por `/asignar` — no hay mecanismo de reasignación de técnico en ningún documento CTI vigente. Si el taller necesita reasignar (ej. técnico ausente), es un caso operacional real no cubierto aún, a resolver en una fase futura no especificada.
3. **Observaciones de inspección**: se reutilizó la columna `observaciones_tecnico` (ya existente, usada también por `cambiar_estado` en otras transiciones) en vez de crear una columna dedicada — las observaciones de distintas etapas del flujo quedan concatenadas cronológicamente en el mismo campo, sin distinguir en cuál transición se registraron. Aceptable para el alcance actual; si se requiere trazabilidad por etapa, se resolvería en una fase posterior.

---

## 5. Regresión

Se corrió la suite completa del proyecto (`pytest tests/unit -q`) tras los cambios de Fase 4: **109/110 passed**. La única falla (`test_settings_default_values`) es preexistente — contaminación de la variable de entorno `ENV` entre tests — no relacionada con Inspección ni con este trabajo. Se verificó además `npx tsc --noEmit -p .` en `frontend/` sin errores.

---

## 6. Cambios de arquitectura relevantes para este informe

- **No se creó el endpoint `PATCH /ordenes-servicio/{id}/inspeccion`** que sugiere literalmente el documento CTI. Se extendió el `PUT /ordenes/{orden_id}/asignar` que M2 ya había construido, agregando las validaciones de Fase 4 (RN-INS-001/005/006/007/008) — mismo patrón de reconciliación usado en Cliente/Vehículo/OrdenServicio en fases anteriores.
- **Bug de diseño encontrado y cerrado**: el endpoint genérico `POST /ordenes/{id}/estado` permitía transicionar `abierta → en_diagnostico` directamente, sin pasar por `/asignar` — esto anulaba por completo las validaciones de Fase 4 (una orden podía llegar a diagnóstico sin técnico asignado ni prueba de ruta declarada). Se cerró en `OrdenTrabajoService.cambiar_estado` con un guardrail: rechaza la transición a `en_diagnostico` si `orden.tecnico_id is None`.
- **`SintomaSolicitud` (reutilizada desde M1/Fase 3)** ganó la columna `origen` (`recepcion` | `inspeccion`) para soportar el append-only de RN-INS-002/003/004, sin crear tablas ni endpoints nuevos — se reutilizó `POST /ordenes/{id}/sintomas` con un campo adicional opcional.
- Migración `alembic/versions/d7cb65ca464a_cti_fase4_inspeccion_origen_sintoma.py` — ver memoria de proyecto `project_cti_fase4_inspeccion.md` para el detalle completo de la reconciliación.
