# Informe de Implementación y Pruebas — M3 (Presupuesto y Repuestos)

**Fecha**: 2026-07-06
**Alcance**: `docs/Requerimientos/03_presupuesto_y_repuestos.md` (titulado internamente "Módulo 4 y 5" en el documento, pero corresponde al M3 del track de planificación)
**Método**: pytest en vivo contra SQLite en memoria, mismo esquema SQLAlchemy que producción (misma migración `94d5fee8ed56_m3_presupuesto_stock_reservado`, mismos modelos).

---

## 1. Contexto: por qué este track y no CTI

`docs/CTI_Implementacion_Escenarios.md` (usado en Fases 1-4) no tiene escenarios Gherkin para
Presupuesto (0% de cobertura, según la hoja "Cobertura" citada por el propio documento). Por
decisión explícita del usuario, se avanzó con `docs/Requerimientos/` para M3, con el entendido de
que se enriquecerá más adelante si aparecen escenarios CTI equivalentes.

---

## 2. Resumen ejecutivo

| Métrica | Valor |
|---|---|
| Tests nuevos (M3) | 5 |
| Resultado última corrida (archivo) | **5/5 PASS** |
| Regresión en el resto del proyecto | 114/115 PASS (1 falla preexistente, no relacionada) |
| Tablas nuevas creadas | 0 (reconciliado con `OrdenTrabajo`/`OrdenProducto`/`ManoObraCotizada`) |
| Columnas nuevas | 2 (`ordenes_trabajo.presupuesto_consolidado`, `productos.stock_reservado`) |

Tests en `tests/unit/test_services_ordenes.py` (sección "M3 — Presupuesto y Repuestos").

---

## 3. Reconciliación con el modelo existente

| Entidad del documento M3 | Reconciliada como | Nota |
|---|---|---|
| `Presupuesto` (presupuesto_id, llave_id) | `OrdenTrabajo` | Relación 1:1 con `llave_id`; no necesita tabla propia |
| `Presupuesto_Repuesto_Item` | `OrdenProducto` | Ya existía con columnas `reservado`/`despachado` sin usar — el diseño original ya anticipaba este flujo |
| Digitación de mano de obra | `ManoObraCotizada` (M2) | Ya construida en sesión previa, expuesta vía `POST /ordenes/{id}/mano-obra` |
| `Inventario_Repuestos.stock_disponible/stock_reservado` | `Producto.stock_reservado` (columna nueva) + `Producto.stock_disponible` (property) | Ver sección 4 |

No se crearon tablas paralelas — mismo patrón de reconciliación usado en Cliente/Vehículo/OrdenServicio (CTI Fases 1-3).

---

## 4. Mecanismo central: reserva de stock en dos fases

Antes de M3, `OrdenTrabajoService.agregar_producto` descontaba `stock_actual` inmediatamente al
agregar un repuesto a la orden, sin distinguir "reservado para presupuesto" de "consumido
físicamente". Se cambió a:

- `Producto.stock_reservado` (columna nueva, default 0).
- `Producto.stock_disponible` (property: `stock_actual - stock_reservado`).
- `agregar_producto` valida stock contra `stock_disponible` y **reserva** (incrementa
  `stock_reservado`) en vez de descontar `stock_actual`.
- La salida física real (descuento de `stock_actual`, marcar `OrdenProducto.despachado=True`) queda
  para M5 (Reparación e Incidencias — "DespachoInventario", aún no construido). El diseño es
  coherente con ese trabajo futuro: `OrdenProducto.despachado` ya existe y sigue en `False` hasta
  que M5 lo complete.

| Test | Verifica |
|---|---|
| `test_agregar_producto_reserva_stock_sin_descontar_actual` | `stock_actual` no cambia; `stock_reservado` sube; `stock_disponible` baja |
| `test_agregar_producto_sin_stock_disponible_rechaza` | Rechaza si `stock_disponible < cantidad` solicitada |

---

## 5. Flag `presupuesto_consolidado` (sin nuevo estado)

El documento pide una transición a "Presupuesto Consolidado - Pendiente Presentación", inexistente en
la máquina de estados oficial CTI ya adoptada. Para no fragmentarla de nuevo (reconciliada dos veces
en Fases 3 y 4), se implementó como flag booleano dentro del estado `en_diagnostico`:

- `OrdenTrabajo.presupuesto_consolidado` (bool, default False).
- `OrdenTrabajoService.consolidar_presupuesto`: valida que la orden esté en `en_diagnostico` y que
  exista al menos una `ManoObraCotizada` u `OrdenProducto` (no se puede consolidar un presupuesto
  vacío).
- Endpoint `PUT /ordenes/{orden_id}/presupuesto-consolidado`.

| Test | Verifica |
|---|---|
| `test_consolidar_presupuesto_vacio_rechaza` | Rechaza si no hay mano de obra ni repuestos |
| `test_consolidar_presupuesto_fuera_de_en_diagnostico_rechaza` | Rechaza si la orden no está en `en_diagnostico` |
| `test_consolidar_presupuesto_con_mano_de_obra` | Happy path: marca `presupuesto_consolidado=True`, mantiene `estado='en_diagnostico'` |

---

## 6. Restricción de catálogo (Admin-only)

`POST /productos` estaba abierto a cualquier usuario autenticado. Se restringió a Admin (mismo patrón
que `delete_producto`/`reactivate_producto`), siguiendo la regla del documento: "si no está en el
maestro, solo un Admin puede crearlo". Sin test unitario dedicado (la restricción vive en la capa API,
no en el servicio; no hay infraestructura de tests de integración HTTP en el proyecto todavía —
verificado por revisión de código, mismo patrón ya usado sin tests en `delete_producto`).

---

## 7. Fuera de alcance de esta pasada (documentado, no defecto)

1. **Paquetes/revisión default** (precarga automática de servicios/repuestos por tipo de
   mantenimiento): el documento lo menciona pero no es central al flujo mínimo de presupuesto. Se
   deja explícitamente para una pasada de "enriquecimiento" posterior, según lo acordado con el
   usuario.
2. **Liberar stock reservado al cancelar/eliminar una orden**: no existía tampoco con el descuento
   inmediato anterior (gap preexistente). No se expandió el alcance de M3 para resolverlo.
3. **Búsqueda por palabra clave** (`GET /catalogo/servicios?search=`, `GET /inventario/repuestos?search=`
   del documento): ya existían como `GET /servicios/search?q=` y `GET /productos/search?q=` de
   sesiones anteriores a M3 — se confirmó que ya cumplen el requisito, sin necesidad de código nuevo.

---

## 8. Regresión

Se corrió la suite completa del proyecto (`pytest tests/unit -q`) tras los cambios de M3:
**114/115 passed**. La única falla (`test_settings_default_values`) es preexistente — contaminación
de la variable de entorno `ENV` entre tests — no relacionada con este trabajo. `npx tsc --noEmit -p .`
en `frontend/` sin errores (se actualizó `Producto`/selector de repuestos en `Ordenes.tsx` para mostrar
`stock_disponible` en vez de `stock_actual`).

---

## 9. Migración

`alembic/versions/94d5fee8ed56_m3_presupuesto_stock_reservado.py` — limpiada a mano dejando solo 2
`add_column` (`ordenes_trabajo.presupuesto_consolidado`, `productos.stock_reservado`), ambos con
`server_default` para no romper filas existentes. Aplicada contra `taller.db`.
