# Informe de Implementación y Pruebas — Módulo Paquetes de Servicio, Etapa B

**Fecha**: 2026-07-08
**Alcance**: `docs/INSTRUCCION_MODULO_PAQUETES_SERVICIO.md`, §9.4 — API REST sobre la capa de
Etapa A (`docs/Paquetes_Servicio_Etapa_A_Informe.md`).
**Método**: verificación end-to-end contra un servidor uvicorn real (login, requests HTTP reales),
más regresión de la suite de tests unitarios existente (esta etapa no modifica lógica de negocio,
solo expone la ya construida y probada en Etapa A).

---

## 1. Resumen ejecutivo

| Métrica | Valor |
|---|---|
| Routers nuevos | 4 (`/paquetes`, `/catalogo-items`, `/vehiculo-modelos`, `/configuracion-precios`) |
| Endpoints nuevos | 16 |
| Método de servicio agregado (faltaba en Etapa A) | `PaqueteServicioService.list_paquetes` |
| Regresión suite completa | 159/160 PASS (1 falla preexistente, no relacionada) |
| Verificación end-to-end | ✅ Contra servidor real, con datos reales importados (16.705 ítems de catálogo, 20 modelos de vehículo) |

---

## 2. Endpoints implementados

| Método | Ruta | Servicio |
|---|---|---|
| GET | `/paquetes` | `list_paquetes` (paginado, filtro por `estado`) |
| POST | `/paquetes` | `create_paquete` |
| GET | `/paquetes/{id}` | `get_by_id` |
| PUT | `/paquetes/{id}` | `update_paquete` |
| GET | `/paquetes/{id}/totales` | `calcular_totales` (motor de precios) |
| POST | `/paquetes/{id}/componentes` | `agregar_componente` |
| PUT | `/paquetes/componentes/{id}` | `actualizar_componente` |
| DELETE | `/paquetes/componentes/{id}` | `quitar_componente` |
| PUT | `/paquetes/{id}/modelos-aplicables` | `set_modelos_aplicables` |
| POST | `/paquetes/{id}/ajustar-modelo/{modelo_id}` | `ajustar_a_modelo` |
| POST | `/paquetes/{id}/clonar` | `clonar_paquete` |
| POST | `/paquetes/{id}/activar` | `activar_paquete` |
| POST | `/paquetes/{id}/archivar` | `archivar_paquete` |
| GET | `/catalogo-items` | `CatalogoItemService.search` |
| GET, POST | `/vehiculo-modelos` | `VehiculoModeloService` |
| GET, PUT | `/configuracion-precios` | `ConfiguracionPreciosService` (PUT solo Admin) |

### Naming de rutas

`/catalogo-items` (no `/catalogo`) y `/vehiculo-modelos` (no `/modelos`) para no chocar con rutas ya
existentes en la app: `/catalogos` (Marca/Línea/Color de Fase 1 CTI) y `/vehiculos` (vehículos reales
de clientes, distinto dominio de `VehiculoModelo` que es solo aplicabilidad de paquetes).

### Restricción de admin en configuración global

`PUT /configuracion-precios` (cambiar `tarifa_hora_mo` o `iva_pct`) requiere Admin — mismo patrón que
`POST /productos` de M3 (`current_user.get("is_admin")`). Justificación: cambiar la tarifa global
recalcula en vivo el precio de **todos** los paquetes que tengan mano de obra con horas — mayor radio
de impacto que crear un solo producto.

---

## 3. Panel de totales en vivo — detalle de implementación

`GET /paquetes/{id}/totales` no es un simple passthrough del motor de precios: el motor
(`motor_precios.calcular_paquete`) devuelve `LineaCalculada` (solo los campos de precio), sin
`descripcion`/`codigo_proveedor`/`unidad`/`componente_id` que la UI necesita para renderizar. El
endpoint hace `zip()` posicional entre `paquete.componentes` (filtrados a los mismos que el motor
incluyó, vía `incluir_opcionales`) y `calculado.lineas`, que preservan el mismo orden porque ambos
iteran la misma lista de origen. Esto es correcto porque `calcular_totales` construye
`items_y_componentes` iterando `paquete.componentes` sin reordenar.

---

## 4. Verificación end-to-end (contra servidor real, no solo tests)

Se reinició el servidor de desarrollo (`uvicorn`, sin `--reload` — cambios de código requieren
reinicio manual, ver nota operativa abajo) y se ejecutaron llamadas HTTP reales:

1. **Login** como `admin` → token JWT obtenido.
2. **Búsqueda de catálogo real**: `GET /catalogo-items?q=FILTRO ACEITE MOTOR TIVOLI` → devuelve el
   ítem real importado en Etapa A (código `1731840025`, $44.000, IVA sí).
3. **Flujo completo de paquete**: `POST /paquetes` → `POST /paquetes/{id}/componentes` (agrega el
   filtro anterior) → `GET /paquetes/{id}/totales` → **subtotal $44.000, IVA $8.360, total $52.360**,
   cuadra exacto con el cálculo manual (44.000 × 19% = 8.360) y con los tests del motor de precios.
4. **Modelos de vehículo**: `GET /vehiculo-modelos` → 20 registros (confirma la carga del catálogo
   real hecha después de Etapa A).
5. **Configuración global**: `GET /configuracion-precios` → valores por defecto ($160.000/hora, 19%);
   `PUT /configuracion-precios` (cambio a $170.000, como Admin) → aplicado y confirmado; revertido a
   $160.000 al finalizar la prueba.

### Nota operativa

El servidor de dev corre sin `--reload`. Durante la verificación se detectó (`404` en rutas nuevas)
que el proceso seguía sirviendo el código anterior a Etapa B — hubo que matar el proceso en el puerto
8001 y relanzar `uvicorn` manualmente. Queda documentado para no repetir la confusión en sesiones
futuras.

---

## 5. Regresión

`pytest tests/unit -q`: **159/160 passed** (la única falla, `test_settings_default_values`, es
preexistente y no relacionada). Esta etapa no agrega tests nuevos de lógica de negocio (ya cubierta
exhaustivamente en Etapa A) — la validación de esta capa es funcional/end-to-end, como corresponde a
una capa de transporte HTTP delgada sobre servicios ya probados.

---

## 6. Pendiente

Etapa C (UI constructor: explorador de catálogo, canvas de líneas, panel de totales en vivo) y Etapa D
(exportador a Excel) — bloqueadas hasta confirmación explícita del usuario, según el acuerdo de avanzar
por etapas.
