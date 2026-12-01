# Informe de Pruebas y Validaciones — Fase 3 (Recepción del Vehículo), CTI

**Fecha**: 2026-07-06
**Alcance**: `docs/CTI_Implementacion_Escenarios.md`, sección 4 (Fase 3 — Recepción) + variante siniestro/aseguradora (escenarios `REC-001..003`)
**Método**: pytest en vivo contra SQLite en memoria, mismo esquema SQLAlchemy que producción (misma migración `b3fc5c7fbb6b_cti_fase3_recepcion_terceros_aseguradora`, mismos modelos).

---

## 1. Resumen ejecutivo

| Métrica | Valor |
|---|---|
| Escenarios Gherkin de recepción documentados | 9 (REC001-REC009) |
| Escenarios con test automatizado | 9 |
| Decisiones de arquitectura resueltas antes de codificar | 2 (máquina de estados oficial; fusión siniestro/aseguradora) |
| Tests totales del archivo | 27 (incluye máquina de estados, autorización y siniestro/aseguradora) |
| Resultado última corrida | **27/27 PASS** |
| Regresión en el resto del proyecto | 97/98 PASS (1 falla preexistente, no relacionada) |

Archivo de tests: `tests/unit/test_services_ordenes.py`.

---

## 2. Matriz de trazabilidad (escenario → test → resultado)

### Recepción del vehículo — creación de Orden de Servicio

| ID | Descripción | Test | RN cubierta | Resultado |
|---|---|---|---|---|
| REC001 | Happy path — recepción completa con síntomas y operaciones solicitadas | `test_rec001_recepcion_completa_sintomas_y_operaciones` | — | ✅ PASS |
| REC002 | Solo operaciones solicitadas, sin síntomas | `test_rec002_solo_operaciones_sin_sintomas` | RN-REC-013 | ✅ PASS |
| REC003 | Solo síntomas, sin operaciones solicitadas | `test_rec003_solo_sintomas_sin_operaciones` | RN-REC-013 | ✅ PASS |
| REC004 | Múltiples síntomas y múltiples operaciones en la misma recepción | `test_rec004_multiples_sintomas_y_operaciones` | — | ✅ PASS |
| REC005 | Vehículo sin lectura de odómetro → exige motivo de excepción | `test_rec005_sin_lectura_odometro_exige_motivo_excepcion` | RN-REC-015/016 | ✅ PASS |
| REC006 | Síntomas y operaciones vacíos → rechazado | `test_rec006_sin_sintomas_ni_operaciones_rechazado` | RN-REC-013 | ✅ PASS |
| REC007 | Información obligatoria incompleta (SOAT/tecnomecánica/asesor, etc.) → rechazado | `test_rec007_informacion_obligatoria_incompleta_rechazado` | — | ✅ PASS |
| REC008 | Vehículo con OS activa → rechaza nueva recepción | `test_rec008_vehiculo_con_os_activa_rechaza_nueva_recepcion` | RN-REC-017 | ✅ PASS |
| REC009 | Consultar recepción/orden por número de OS | `test_rec009_consultar_recepcion_por_numero_os` | — | ✅ PASS |

### Variante siniestro/aseguradora (`REC-001..003`, con guion, sección aparte del documento)

| ID | Descripción | Test | RN cubierta | Resultado |
|---|---|---|---|---|
| REC-001/002 | Ingreso por siniestro con aseguradora y terceros asociados | `test_siniestro_con_aseguradora_y_terceros` | — | ✅ PASS |
| REC-003 | `aseguradora_id` enviado con `tipo_ingreso='normal'` → rechazado | `test_aseguradora_en_ingreso_normal_rechazado` | — | ✅ PASS |

### Máquina de estados oficial (sección 6 del documento, sin ID de escenario propio pero exigida por REC009 y por el flujo completo)

| Cobertura | Test | Resultado |
|---|---|---|
| Transición válida `abierta → en_diagnostico` | `test_transicion_abierta_a_en_diagnostico` | ✅ PASS |
| Transición inválida rechazada | `test_transicion_invalida_raises` | ✅ PASS |
| Transición a `cancelada` (terminal desde `abierta`) | `test_transicion_a_cancelada` | ✅ PASS |
| Flujo `rechazada → cerrada` | `test_flujo_rechazado_hasta_cerrada` | ✅ PASS |
| Flujo completo `abierta → ... → cerrada` | `test_flujo_completo_hasta_cerrada` | ✅ PASS |
| `pendiente_repuestos` bloquea trabajo y `en_reparacion` lo libera | `test_pendiente_repuestos_bloquea_y_libera_trabajo` | ✅ PASS |
| Estado terminal no transiciona | `test_estado_terminal_no_transiciona` | ✅ PASS |
| Cambiar estado con observaciones | `test_cambiar_estado_con_observaciones` | ✅ PASS |
| Autorización (`pendiente_aprobacion → aprobada`) | `test_autorizar_orden` | ✅ PASS |

### CRUD / validaciones genéricas ya existentes, reverificadas tras la migración

| Cobertura | Test | Resultado |
|---|---|---|
| Crear, obtener por id, por número, listar, obtener activas | `test_create_orden`, `test_get_by_id`, `test_get_by_numero`, `test_list_ordenes`, `test_get_ordenes_activas` | ✅ PASS |
| Orden inexistente | `test_orden_not_found` | ✅ PASS |
| Cliente inexistente en creación → rechaza | `test_invalid_cliente_raises` | ✅ PASS |

---

## 3. Dónde vive cada validación (capas)

- **Pydantic (`src/schemas/ordenes_trabajo.py`)** — RN-REC-013 (`model_validator`: síntomas y operaciones no pueden estar ambos vacíos), RN-REC-015/016 (`kilometraje_ingreso` XOR `motivo_excepcion_km`), consistencia `tipo_ingreso`/`aseguradora_id`/`terceros` (REC-003), campos obligatorios de recepción (REC007).
- **Servicio (`src/services/ordenes_trabajo.py::create_orden`)** — RN-REC-017 (máx. 1 OS activa por vehículo, REC008), existencia de `cliente_id`/`vehiculo_id`/`asesor_posventa_id`/`aseguradora_id`, creación de filas `SintomaSolicitud` (discriminador `tipo_registro`) y `Tercero`/`VehiculoTerceroRelacion`.
- **Servicio (`cambiar_estado`, `TRANSICIONES_VALIDAS`)** — máquina de estados oficial CTI sección 6, hooks de fecha (`fecha_inicio`, `fecha_completada`, `fecha_entrega`) y `bloqueo_trabajo` ligado a `pendiente_repuestos`.
- **Catálogos (`src/services/catalogos.py`)** — `Aseguradora`/`TipoRelacion` son catálogos administrados (solo lectura vía API), no se crean al vuelo.

---

## 4. Limitaciones conocidas (decisiones documentadas, no defectos)

1. **Reconciliación de máquina de estados**: la migración M2 (sesión anterior, basada en `docs/Requerimientos/`) había dejado un flujo (`recepcion→...→facturada`) que **no coincidía** con la tabla oficial de la sección 6 de este mismo documento CTI. Se migró de nuevo, con aprobación explícita del usuario, a la oficial documentada en la sección 2 de este informe. Ver `project_cti_fase3_recepcion.md`.
2. **Siniestro/aseguradora**: el documento describe esta variante en una sección aparte (`REC-001..003`, con guion) que inicialmente podía leerse como alternativa u obsoleta frente a los escenarios `REC001-REC009` (sin guion). El usuario confirmó que es un caso real vigente y se fusionó en el mismo modelo de Recepción (`OrdenTrabajo.tipo_ingreso`, `aseguradora_id`, `Tercero`, `TipoRelacion`), en vez de un flujo paralelo.
3. **Alcance mínimo de `Tercero`/`TipoRelacion`**: se implementó el mínimo viable pedido por el documento (nombre, identificación, tipo de relación fijo: conductor/asegurado/tercero_afectado) sin campos adicionales no mencionados en los escenarios.
4. **Todos los escenarios de Fase 3 son verificables en backend** — a diferencia de Fase 1 (CL025/CL026) y Fase 2 (VEH003/VEH021), no se identificaron escenarios de Fase 3 que sean puramente de interacción de UI sin lógica de servidor asociada.
5. **Fase 4 (Inspección y Asignación) permanece bloqueada** hasta confirmación explícita del usuario — el documento deja abierta la ambigüedad de si el estado post-inspección se llama "Asignada" (escenarios INS) o "En Diagnóstico" (tabla oficial); la migración de esta fase ya usa `en_diagnostico` como nombre de estado, lo cual reconcilia de hecho la ambigüedad, pero esto debe validarse explícitamente antes de dar Fase 4 por resuelta.

---

## 5. Regresión

Se corrió la suite completa del proyecto (`pytest tests/unit -q`) tras los cambios de Fase 3: **97/98 passed**. La única falla (`test_settings_default_values`) es preexistente — contaminación de la variable de entorno `ENV` entre tests — no relacionada con Recepción ni con este trabajo. Se verificó además `npx tsc --noEmit -p .` en `frontend/` sin errores.

---

## 6. Cambios de arquitectura relevantes para este informe

- **Máquina de estados de `OrdenTrabajo`** migrada (segunda vez en el proyecto) a la oficial de CTI: `abierta → en_diagnostico → pendiente_aprobacion → (aprobada | rechazada) → en_reparacion → (pendiente_repuestos | control_calidad) → lista_entrega → entregada → cerrada`, con `cancelada` terminal alcanzable desde `abierta`. Afectó `schemas/ordenes_trabajo.py`, `services/ordenes_trabajo.py`, `tests/unit/test_services_ordenes.py`, `scripts/seed_data.py`, `frontend/src/pages/Ordenes.tsx` y `Dashboard.tsx`.
- **`OrdenServicio` (CTI) = `OrdenTrabajo` (ya existía)**: no se creó entidad paralela; se extendió con `asesor_posventa_id`, `motivo_excepcion_km`, `fecha_vencimiento_soat`, `fecha_vencimiento_tecnomecanica`, `fecha_matricula`, `tipo_ingreso`, `aseguradora_id`.
- **`SintomaSolicitud` (ya existía desde M1)** reutilizada para síntomas y operaciones solicitadas vía campo discriminador `tipo_registro`, en vez de crear una tabla nueva casi idéntica.
- **Entidades nuevas**: `Aseguradora` (catálogo administrado), `Tercero`, `TipoRelacion` (catálogo fijo), `VehiculoTerceroRelacion`.
- Migración `alembic/versions/b3fc5c7fbb6b_cti_fase3_recepcion_terceros_aseguradora.py` — ver memoria de proyecto `project_cti_fase3_recepcion.md` para el detalle completo de la reconciliación.
- Bug expuesto y corregido de paso: `VehiculoService.delete_vehiculo` seguía verificando estados obsoletos (`"vehiculo_listo"`/`"facturada"` de la migración M2) al chequear órdenes activas; ahora usa `"cerrada"`/`"cancelada"`.
