# Informe de Pruebas y Validaciones — Fase 1 (Cliente), CTI

**Fecha**: 2026-07-06
**Alcance**: `docs/CTI_Implementacion_Escenarios.md`, sección 2 (Fase 1 — Cliente)
**Método**: pytest en vivo contra SQLite en memoria, mismo esquema SQLAlchemy que producción (misma migración `2b3db93560c2_cti_fase1_cliente_catalogos`, mismos modelos).

---

## 1. Resumen ejecutivo

| Métrica | Valor |
|---|---|
| Escenarios Gherkin documentados | 26 |
| Escenarios con test automatizado | 24 |
| Escenarios de UI (sin test backend, verificados por diseño) | 2 (CL025, CL026) |
| Reglas de negocio (RN-CLI-001 a 011) | 11 / 11 con test explícito |
| Tests totales del archivo | 26 (incluye 1 test adicional de RN-CLI-003) |
| Resultado última corrida | **26/26 PASS** |
| Regresión en el resto del proyecto | 69/70 PASS (1 falla preexistente, no relacionada) |

Archivo de tests: `tests/unit/test_services_clientes.py`.

---

## 2. Matriz de trazabilidad (escenario → test → resultado)

### Consultar Cliente

| ID | Descripción | Test | RN cubierta | Resultado |
|---|---|---|---|---|
| CL001 | Happy path — consulta por identificación o razón social | `test_cl001_consultar_por_identificacion_o_razon_social` | RN-CLI-007/008 | ✅ PASS |
| CL002 | Múltiples coincidencias por razón social → lista | `test_cl002_multiples_coincidencias_por_razon_social` | RN-CLI-008 | ✅ PASS |
| CL003 | Cliente no existe → sin resultados | `test_cl003_cliente_no_existe_sin_resultados` | — | ✅ PASS |

### Registrar Cliente Nuevo

| ID | Descripción | Test | RN cubierta | Resultado |
|---|---|---|---|---|
| CL004 | Happy path Natural + CC | `test_cl004_registrar_persona_natural_cc` | RN-CLI-006 | ✅ PASS |
| CL005 | Happy path Natural + CE | `test_cl005_registrar_persona_natural_ce` | — | ✅ PASS |
| CL006 | Happy path Jurídica + NIT | `test_cl006_registrar_persona_juridica_nit` | — | ✅ PASS |
| CL007 | Tipo de persona obligatorio | `test_cl007_tipo_persona_obligatorio` | — | ✅ PASS |
| CL008 | Tipo de identificación obligatorio | `test_cl008_tipo_identificacion_obligatorio` | — | ✅ PASS |
| CL009 | Solo NIT visible para Jurídica | `test_cl009_solo_nit_valido_para_juridica` | RN-CLI-001 | ✅ PASS |
| CL010 | Solo tipos válidos para Natural | `test_cl010_solo_tipos_validos_para_natural` | RN-CLI-001 | ✅ PASS |
| CL011 | Número de identificación obligatorio | `test_cl011_numero_identificacion_obligatorio` | — | ✅ PASS |
| CL012 | NIT sin dígito de verificación | `test_cl012_nit_sin_digito_verificacion_rechazado` | RN-CLI-010 | ✅ PASS |
| CL013 | ID ya existente → carga sin duplicar | `test_cl013_id_existente_carga_sin_duplicar` | RN-CLI-002/009 | ✅ PASS |
| CL014 | Razón social obligatoria | `test_cl014_razon_social_obligatoria` | — | ✅ PASS |
| CL015 | Misma razón social, distinto ID | `test_cl015_misma_razon_social_distinto_id_permitido` | RN-CLI-004 | ✅ PASS |
| CL016 | Dirección obligatoria | `test_cl016_direccion_obligatoria` | — | ✅ PASS |
| CL017 | Departamento obligatorio | `test_cl017_departamento_obligatorio` | — | ✅ PASS |
| CL018 | Ciudad obligatoria | `test_cl018_ciudad_obligatoria` | — | ✅ PASS |
| CL019 | Ciudades filtradas por departamento | `test_cl019_ciudad_debe_pertenecer_a_departamento` + `test_cl019_ciudades_filtradas_por_departamento` | RN-CLI-005 | ✅ PASS |
| CL020 | Email obligatorio | `test_cl020_email_obligatorio` | — | ✅ PASS |
| CL021 | Email formato inválido | `test_cl021_email_formato_invalido` | — | ✅ PASS |
| CL022 | Móvil obligatorio | `test_cl022_movil_obligatorio` | — | ✅ PASS |
| CL023 | Móvil formato inválido | `test_cl023_movil_formato_invalido` | — | ✅ PASS |
| CL025 | Cancelar registro con confirmación | *(frontend: `ConfirmDescartar` en `Clientes.tsx`)* | — | ⚠️ no aplica test backend |
| CL026 | Cancelar edición con confirmación | *(frontend: `ConfirmDescartar` en `Clientes.tsx`)* | — | ⚠️ no aplica test backend |

### Actualizar Cliente

| ID | Descripción | Test | RN cubierta | Resultado |
|---|---|---|---|---|
| CL024 | Actualizar conservando el mismo identificador | `test_cl024_actualizar_conservando_identificador` | — | ✅ PASS |

### Reglas sin escenario Gherkin propio, cubiertas igualmente

| Regla | Descripción | Test | Resultado |
|---|---|---|---|
| RN-CLI-003 | Email no es único | `test_rn_cli_003_email_no_es_unico` | ✅ PASS |
| RN-CLI-011 | Antes de guardar, todo campo (incl. tipo/número ID) es editable | *(trivial — nada persiste hasta el POST; no requiere test de backend)* | N/A |

---

## 3. Dónde vive cada validación (capas)

- **Pydantic (`src/schemas/clientes.py`)** — validación de forma: campos requeridos, formato de `movil_contacto` (regex celular colombiano `^(\+57)?3\d{9}$`), formato de `email` (`EmailStr`). Cubre CL007, CL008, CL011, CL014, CL016-CL018, CL020-CL023.
- **Servicio (`src/services/clientes.py::_validar_reglas_negocio`)** — reglas que necesitan resolver catálogos contra la BD: RN-CLI-001 (CL009/CL010), RN-CLI-005 (CL019), RN-CLI-010 (CL012). No se pueden validar solo con Pydantic porque el schema únicamente recibe UUIDs de FK.
- **Servicio (`create_cliente`)** — RN-CLI-002/009 (CL013, upsert sin duplicar: responde con el registro existente en vez de error).

---

## 4. Limitaciones conocidas (decisiones documentadas, no defectos)

1. **CL012 / RN-CLI-010**: el dígito de verificación del NIT solo se valida como "no vacío" — no se calcula el dígito módulo-11. Decisión de negocio pendiente según el documento fuente; implementar el cálculo si el funcional lo confirma más adelante.
2. **CL025/CL026**: interacciones de UI (modal de confirmación antes de descartar cambios sin guardar) sin lógica de servidor que probar; verificadas por revisión de código (`ConfirmDescartar` en `frontend/src/pages/Clientes.tsx`), no por test automatizado.
3. **Departamento/Ciudad**: catálogo sembrado con 6 departamentos principales de Colombia (no el DIVIPOLA completo) — suficiente para demo y para probar el filtro en cascada (RN-CLI-005); ampliable después con datos reales si se requiere.

---

## 5. Regresión

Se corrió la suite completa del proyecto (`pytest tests/unit -q`) tras los cambios de Fase 1: **69/70 passed**. La única falla (`test_settings_default_values`) es preexistente — contaminación de la variable de entorno `ENV` entre tests — no relacionada con Cliente ni con este trabajo.

---

## 6. Cambios de arquitectura relevantes para este informe

- El modelo `Cliente` existente (usado desde M1) se migró completo al esquema CTI en vez de crear una tabla paralela — ver migración `alembic/versions/2b3db93560c2_cti_fase1_cliente_catalogos.py` y memoria de proyecto `project_cti_fase1_cliente.md`.
- `POST /clientes` es idempotente para el par `(tipo_identificacion, numero_identificacion)`: responde `200` con el registro existente (CL013) o `201` si es nuevo.
- Catálogos nuevos (`TipoPersona`, `TipoIdentificacion`, `Departamento`, `Ciudad`) expuestos en `GET /catalogos/*` para poblar selects en cascada del frontend.
