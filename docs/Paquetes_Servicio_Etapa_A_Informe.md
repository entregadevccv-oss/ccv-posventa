# Informe de Implementación y Pruebas — Módulo Paquetes de Servicio, Etapa A

**Fecha**: 2026-07-08
**Alcance**: `docs/INSTRUCCION_MODULO_PAQUETES_SERVICIO.md` — Etapa A: capa de datos, modelo,
motor de precios y tests (backend puro, sin API ni UI todavía).
**Método**: pytest en vivo contra SQLite en memoria; loader corrido contra `taller.db` real con
el archivo fuente completo.

---

## 1. Resumen ejecutivo

| Métrica | Valor |
|---|---|
| Ítems de catálogo importados | 16.705 (5.333 repuesto + 22 consumible + 11.350 mano_de_obra) |
| Ítems con precio_invalido | 2 (coincide exacto con lo declarado en el documento) |
| Tests nuevos | 44 (13 motor de precios + 12 servicio de paquetes + 19 normalización del loader) |
| Resultado última corrida | **44/44 PASS** |
| Regresión en el resto del proyecto | 158/159 PASS (1 falla preexistente, no relacionada) |
| Tablas nuevas | 6 |
| Bug de SQLAlchemy async encontrado y corregido | 1 (ver §6) |

---

## 2. Verificación de los datos fuente (antes de codificar)

Se inspeccionaron ambos archivos `.xlsx` con openpyxl antes de escribir cualquier modelo, como exige
el documento ("No los inventes ni los cambies sin confirmar"):

| Hecho declarado en el documento | Verificado |
|---|---|
| MANO DE OBRA: 11.350 filas | ✅ Exacto |
| `precio = horas × 160.000` en el 100% de MANO DE OBRA | ✅ 0 excepciones |
| REPUESTOS: 5.355 filas | ✅ Exacto |
| 1.197 precios como texto con separador de miles | ✅ Exacto |
| 2 precios nulos | ✅ Exacto |
| Afecta IVA: 5.335 SI / 19 NO / 1 nulo (REPUESTOS) | ✅ Exacto |
| Afecta IVA: 100% SI (MANO DE OBRA, con espacios "SI ") | ✅ Exacto |

**Discrepancias nuevas encontradas** (no anticipadas por el documento, resueltas con el usuario
antes de codificar — ver sección 3):
1. Precios de repuestos del ejemplo `ACEITE 2025` no coinciden con la BD maestra para los mismos
   códigos de proveedor.
2. La mano de obra de "cambio de aceite" del ejemplo no se deriva de la tarifa de 160.000/hora ni
   corresponde a ninguna operación real de las 11.350 de la hoja MANO DE OBRA.

---

## 3. Decisiones confirmadas con el usuario antes de codificar

| Decisión | Resolución |
|---|---|
| Fuente de verdad de precios | BD maestra (más reciente); el ejemplo ACEITE valida estructura, no cifras exactas |
| Mano de obra de tarifa fija (ej. cambio de aceite) | `CatalogoItem` tipo `mano_de_obra` con `horas=None`, `precio_unitario` fijo — el motor de precios ya soporta esto nativamente |
| Descuento global vs. IVA | Descuento sobre el subtotal, **antes** de IVA (estándar fiscal colombiano) |
| Alcance de esta sesión | Por etapas confirmando cada una — Etapa A ahora, B/C/D pendientes |

---

## 4. Modelo de datos (§3 del documento)

Todo nuevo — no existía nada previo que reconciliar. 6 tablas en `src/models/paquetes.py`:

| Entidad documento | Modelo implementado | Nota |
|---|---|---|
| `CatalogoItem` | `CatalogoItem` | `codigo_proveedor` NO único — 73 códigos repetidos en la BD real con descripciones distintas |
| `VehiculoModelo` | `VehiculoModelo` (tabla `vehiculo_modelos_paquete`) | Nombre distinto de tabla para no chocar con `Marca`/`Linea`/`Vehiculo` (vehículos reales de clientes) |
| `PaqueteServicio` | `PaqueteServicio` | `codigo` autogenerado `PKG-0001`, único |
| `PaqueteComponente` | `PaqueteComponente` | Enlaza `catalogo_item_id` por FK — no copia precio (RN de integridad del §3) |
| — (M2M implícito) | `PaqueteModeloAplicable` | Tabla de asociación |
| — (no mencionado, necesario para §5.9) | `ConfiguracionPrecios` | Singleton: `tarifa_hora_mo`, `iva_pct` |

### Categorización "consumible" (heurística documentada)

La BD no distingue "consumible" con un flag propio. El loader usa:
`descripcion.strip().upper().startswith("ACEITE")`. Verificado manualmente: 22 ítems, todos
aceites/lubricantes genuinos (motor, caja, diferencial, ATF), **sin falsos positivos** — partes como
"BOMBA ACEITE MOTOR" o "FILTRO ACEITE MOTOR" no empiezan con "ACEITE" y quedan como `repuesto`.

---

## 5. Motor de precios (§4 del documento)

`src/services/motor_precios.py` — funciones puras, sin acceso a BD, testeadas en aislamiento
(`tests/unit/test_motor_precios.py`, 13 tests). Implementa exactamente la fórmula del §4:

```
precio_unit = override ?? (horas × tarifa_hora_mo si tipo=mano_de_obra y horas no es None) ?? precio_unitario
base_linea  = precio_unit × cantidad
iva_linea   = base_linea × IVA_PCT si aplica_iva else 0
total_linea = base_linea + iva_linea
subtotal    = Σ base_linea
descuento   = subtotal × descuento_pct   (antes de IVA — decisión confirmada §3)
total_pkg   = (subtotal - descuento) + iva_total
```

Redondeo: `ROUND_HALF_UP` a peso colombiano entero (recomendado explícitamente por el documento),
aplicado por línea y en el total.

### Matriz de trazabilidad — escenarios BDD (§8 del documento)

Reconstruidos con precios **reales de la BD maestra** (no las cifras literales del ejemplo ACEITE,
por la decisión de fuente de verdad de la sección 3), a nivel de motor puro y de servicio con BD:

| Escenario | Test (motor puro) | Test (servicio + BD) | Resultado |
|---|---|---|---|
| Reconstruir "Cambio de Aceite" para un modelo | `test_reconstruir_cambio_de_aceite_tivoli_desde_bd` | `test_reconstruir_cambio_de_aceite_para_un_modelo` | ✅ PASS |
| Cambiar litros de aceite por modelo | `test_cambiar_litros_por_modelo_recalcula_en_vivo` | `test_cambiar_litros_de_aceite_por_modelo` | ✅ PASS |
| Override de IVA en línea de aceite | `test_override_iva_fuerza_cero_sin_tocar_base` | `test_override_iva_en_linea_de_aceite` | ✅ PASS |
| Recálculo global al cambiar tarifa/hora | `test_recalculo_global_al_cambiar_tarifa_hora` | `test_recalculo_global_al_cambiar_tarifa_hora` | ✅ PASS |
| Bloqueo por dato inválido | — | `test_bloqueo_por_dato_invalido`, `test_agregar_componente_con_precio_invalido_rechaza` | ✅ PASS |

Reconstrucción numérica del paquete "Cambio de Aceite — TIVOLI" (con precios reales de la BD:
M.O. fija $18.000, Filtro Aceite $44.000, Filtro Aire $54.000, Aceite 5W30 $56.000/L × 5L con IVA
forzado a 0): subtotal $396.000, IVA $22.040, total $418.040 — cuadra línea por línea contra el
motor de precios puro y el servicio con BD real (mismo resultado en ambos niveles).

---

## 6. Bug de SQLAlchemy async encontrado y corregido

Al escribir `tests/unit/test_services_paquetes.py` aparecieron 5 fallas con síntomas superficialmente
distintos (`StopIteration`, `IndexError`, `MissingGreenlet`) en escenarios que combinaban múltiples
mutaciones sobre el mismo `PaqueteServicio`. Causa raíz aislada con un repro mínimo: `db.refresh(obj)`
después de que una relación fue cargada con `selectinload` **expira** esa relación; el siguiente
acceso dispara un lazy-load síncrono que no es válido en contexto async (`MissingGreenlet`). Además,
si el método con `selectinload` se usa para un chequeo de existencia ANTES de insertar una fila hija,
la colección queda "congelada" vacía en el mapa de identidad — llamadas posteriores con el mismo
`selectinload` no la vuelven a poblar (sin excepción, silenciosamente).

**Fix aplicado**: se eliminaron los `db.refresh(paquete)` posteriores a `get_by_id` (innecesarios,
`flush()` ya persiste los cambios); se agregó un helper `_get_paquete_simple` (sin eager load) para
chequeos de existencia previos a insertar componentes, con `db.expire(paquete, ["componentes"])`
explícito tras cada inserción/eliminación de un hijo. Documentado como memoria de proyecto
(`feedback_selectinload_refresh_staleness`) para que no se repita en servicios futuros con el mismo
patrón de eager loading.

---

## 7. Regresión

Suite completa del proyecto (`pytest tests/unit -q`) tras Etapa A: **158/159 passed**. La única
falla (`test_settings_default_values`) es preexistente, no relacionada.

---

## 8. Entregables de Etapa A vs. §9 del documento

| Entregable (§9) | Estado |
|---|---|
| 1. Capa de datos: cargador + normalizador | ✅ `scripts/importar_catalogo_repuestos_mo.py`, corrido contra `taller.db` |
| 2. Modelo y persistencia | ✅ `src/models/paquetes.py` + migración |
| 3. Motor de precios puro y testeado | ✅ `src/services/motor_precios.py` |
| 4. API para CRUD/búsqueda/cálculo | ⏳ Etapa B (pendiente de confirmación) |
| 5. Módulo/UI de construcción | ⏳ Etapa C (pendiente de confirmación) |
| 6. Exportador a Excel | ⏳ Etapa D (pendiente de confirmación) |
| 7. Suite de tests con escenarios BDD | ✅ 44 tests, caso ACEITE como regresión |
| 8. Estructura conforme a plantilla del proyecto | ✅ Mismos patrones que el resto del código (services/schemas/models separados, migraciones limpiadas a mano) |

---

## 9. Pendiente

No avanzar a Etapa B (API REST) sin confirmación explícita del usuario. Pendientes adicionales fuera
de esta etapa: catálogo real de `VehiculoModelo` poblado desde los bloques del ejemplo ACEITE (hoy
solo existen los modelos que crean los tests), pantalla de configuración global (`tarifa_hora_mo`,
`iva_pct`) — depende de Etapa B/C.
