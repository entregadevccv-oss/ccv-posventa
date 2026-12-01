# Informe de Pruebas y Validaciones — Fase 2 (Vehículo), CTI

**Fecha**: 2026-07-06
**Alcance**: `docs/CTI_Implementacion_Escenarios.md`, sección 3 (Fase 2 — Vehículo)
**Método**: pytest en vivo contra SQLite en memoria, mismo esquema SQLAlchemy que producción (misma migración `5eb7165175fb_cti_fase2_vehiculo_catalogos`, mismos modelos).

---

## 1. Resumen ejecutivo

| Métrica | Valor |
|---|---|
| Escenarios Gherkin documentados | 21 (19 + 1 + 1) |
| Escenarios con test automatizado | 19 |
| Escenarios de UI (sin test backend, verificados por diseño) | 2 (VEH003, VEH021) |
| Tests totales del archivo | 27 (incluye reglas RN-VEH-005 y de actualización sin escenario Gherkin propio) |
| Resultado última corrida | **27/27 PASS** |
| Regresión en el resto del proyecto | 84/85 PASS (1 falla preexistente, no relacionada) |

Archivo de tests: `tests/unit/test_services_vehiculos.py`.

---

## 2. Matriz de trazabilidad (escenario → test → resultado)

### Registrar Vehículo Nuevo

| ID | Descripción | Test | RN cubierta | Resultado |
|---|---|---|---|---|
| VEH001 | Happy path — creación completa | `test_veh001_registrar_vehiculo_completo` | RN-VEH-004 | ✅ PASS |
| VEH002 | Placa ya existente → carga y permite actualizar sin duplicar | `test_veh002_placa_existente_carga_sin_duplicar` | RN-VEH-010 | ✅ PASS |
| VEH003 | Cancelar registro (con confirmación) | *(frontend: `ConfirmDescartar` en `Vehiculos.tsx`)* | — | ⚠️ no aplica test backend |
| VEH006 | Placa obligatoria | `test_veh006_placa_obligatoria` | — | ✅ PASS |
| VEH007 | Marca obligatoria | `test_veh007_marca_obligatoria` | — | ✅ PASS |
| VEH008 | Línea obligatoria | `test_veh008_linea_obligatoria` | — | ✅ PASS |
| VEH009 | Líneas filtradas por marca | `test_veh009_lineas_filtradas_por_marca` | RN-VEH-005 | ✅ PASS |
| VEH010 | Año modelo obligatorio | `test_veh010_anio_obligatorio` | — | ✅ PASS |
| VEH011 | Color obligatorio | `test_veh011_color_obligatorio` | — | ✅ PASS |
| VEH012 | Clase de vehículo obligatoria | `test_veh012_clase_vehiculo_obligatoria` | — | ✅ PASS |
| VEH013 | Tipo de carrocería obligatorio | `test_veh013_tipo_carroceria_obligatorio` | — | ✅ PASS |
| VEH014 | Combustible obligatorio | `test_veh014_combustible_obligatorio` | — | ✅ PASS |
| VEH015 | VIN obligatorio | `test_veh015_vin_obligatorio` | — | ✅ PASS |
| VEH016 | Número de motor obligatorio | `test_veh016_motor_obligatorio` | — | ✅ PASS |
| VEH017 | VIN duplicado → rechaza | `test_veh017_vin_duplicado_rechaza` | RN-VEH-002 | ✅ PASS |
| VEH018 | Motor duplicado → rechaza | `test_veh018_motor_duplicado_rechaza` | RN-VEH-003 | ✅ PASS |
| VEH019 | Crear marca/línea/color nuevos al vuelo | `test_veh019_crear_marca_linea_color_al_vuelo` | RN-VEH-006/007 | ✅ PASS |
| VEH020 | Reutiliza marca/línea/color ya existente | `test_veh020_reutiliza_marca_linea_color_existente` | RN-VEH-007/008/009 | ✅ PASS |
| VEH021 | Cambiar marca tras elegir línea → limpia línea | *(frontend: `handleMarcaChange` en `Vehiculos.tsx`)* | — | ⚠️ no aplica test backend |

### Consultar / Actualizar

| ID | Descripción | Test | RN cubierta | Resultado |
|---|---|---|---|---|
| VEH004 | Happy path — consulta por placa | `test_veh004_consultar_por_placa` | RN-VEH-010 | ✅ PASS |
| VEH005 | Happy path — actualización conservando identificador | `test_veh005_actualizar_conservando_placa` | — | ✅ PASS |

### Reglas sin escenario Gherkin propio, cubiertas igualmente

| Regla | Descripción | Test | Resultado |
|---|---|---|---|
| RN-VEH-001/002/003 | Placa, VIN y motor son 3 identificadores independientes | `test_veh001...`, `test_veh017...`, `test_veh018...` | ✅ PASS |
| RN-VEH-005 (negativo) | Línea que no pertenece a la marca indicada → rechaza | `test_linea_no_pertenece_a_marca_rechaza` | ✅ PASS |
| VIN duplicado al actualizar | Actualizar VIN a uno ya usado por otro vehículo → rechaza | `test_actualizar_vin_duplicado_rechaza` | ✅ PASS |
| Cliente inexistente | Crear vehículo con cliente_id inexistente → rechaza | `test_invalid_cliente_raises` | ✅ PASS |
| CRUD/búsqueda genérico | Listar por cliente, buscar por patente/VIN, soft-delete | `test_list_vehiculos_by_cliente`, `test_search_by_patente`, `test_search_by_vin`, `test_delete_vehiculo`, `test_delete_nonexistent_returns_false` | ✅ PASS |

---

## 3. Dónde vive cada validación (capas)

- **Pydantic (`src/schemas/vehiculos.py`)** — validación de forma: campos requeridos, longitud exacta de VIN (17), listas fijas para `clase_vehiculo`/`tipo_carroceria`/`combustible`/`transmision`/`estado`. Cubre VEH006-VEH016.
- **Servicio (`src/services/vehiculos.py::_validar_reglas_negocio`)** — RN-VEH-005 (línea pertenece a marca), necesita resolver catálogos contra la BD.
- **Servicio (`create_vehiculo`)** — RN-VEH-010 (VEH002, upsert por placa sin duplicar), RN-VEH-002/003 (VEH017/018, VIN y motor únicos solo para vehículo genuinamente nuevo).
- **Catálogos (`src/services/catalogos.py::get_or_create_marca/linea/color`)** — RN-VEH-006/007/008/009 (VEH019/VEH020), deduplicación case-insensitive + trim.

---

## 4. Limitaciones conocidas (decisiones documentadas, no defectos)

1. **VEH005**: se confirmó con el usuario que VIN y motor quedan **editables libremente** tras el registro (no bloqueados), revalidando unicidad si cambian — decisión explícita, distinta a la recomendación inicial de bloquearlos por trazabilidad histórica.
2. **VEH003/VEH021**: interacciones de UI (confirmar cancelación, limpiar línea al cambiar marca) sin lógica de servidor que probar; verificadas por revisión de código, no por test automatizado.
3. **clase_vehiculo / tipo_carroceria**: el documento CTI no enumera sus valores válidos (a diferencia de marca/línea/color, que sí tienen creación al vuelo explícita) — se usaron listas fijas típicas de taller automotriz (`automovil,camioneta,motocicleta,camion,bus` / `sedan,hatchback,suv,pickup,furgon,coupe`), ampliables si negocio define su propia lista.

---

## 5. Regresión

Se corrió la suite completa del proyecto (`pytest tests/unit -q`) tras los cambios de Fase 2: **84/85 passed**. La única falla (`test_settings_default_values`) es preexistente — contaminación de la variable de entorno `ENV` entre tests — no relacionada con Vehículo ni con este trabajo.

---

## 6. Cambios de arquitectura relevantes para este informe

- El modelo `Vehiculo` existente (usado desde M1) se migró completo al esquema CTI: `marca`/`modelo`/`color` (texto libre) pasaron a `marca_id`/`linea_id`/`color_id` (FK a catálogos nuevos `Marca`/`Linea`/`Color`), y `vin`/`motor`/`combustible` pasaron a obligatorios — ver migración `alembic/versions/5eb7165175fb_cti_fase2_vehiculo_catalogos.py` y memoria de proyecto `project_cti_fase2_vehiculo.md`.
- `POST /vehiculos` es idempotente para la placa: responde `200` con el registro existente (VEH002) o `201` si es nuevo, igual patrón que Cliente (Fase 1).
- Catálogos `Marca`/`Linea`/`Color` se crean "al vuelo" vía `POST /catalogos/marcas|lineas|colores`, con deduplicación case-insensitive (RN-VEH-007).
- Bug preexistente de la migración M1-M8 corregido de paso: `VehiculoService.delete_vehiculo` excluía el estado obsoleto `"entregada"` en vez de `"vehiculo_listo"` al verificar órdenes activas antes de eliminar.
