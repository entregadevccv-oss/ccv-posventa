# Deuda Técnica — Pit Stop IA

> Documento vivo. Actualizar con: `python scripts/debt_report.py`
> Revisar en cada sprint planning.

---

## Estado actual

| Métrica | Valor | Fecha |
|---------|-------|-------|
| HACKs activos | 0 | 2026-06-01 |
| TODOs con issue | 0 | 2026-06-01 |
| ADRs pendientes | 0 | 2026-06-01 |
| Cobertura de tests | 96% | 2026-06-01 |

**Umbral de alerta**: más de 5 HACKs activos → sprint de reducción de deuda.

---

## HACKs activos

<!-- Actualizado automáticamente por scripts/debt_report.py -->
<!-- También registrar manualmente los HACKs importantes con contexto adicional -->

| Archivo | Línea | Descripción | Prioridad | Condición de remoción |
|---------|-------|-------------|-----------|----------------------|
| — | — | Sin HACKs activos | — | — |

---

## Decisiones con deuda aceptada

<!-- ADRs donde explícitamente se aceptó deuda técnica -->

| ADR | Decisión | Deuda generada | Condición de resolución |
|-----|----------|---------------|------------------------|
| — | Puente de Vehículo con Ventas (ecosistema CCV) — `Vehiculo.origen_venta_id` (nullable, sin FK de SQLAlchemy, restricción real solo en Postgres — ver migración `b3e7a1c5f9d2`) referencia `ventas.vehiculos.id` pero **sin disparador automático** que la llene | Hoy solo se llena a mano. Un auto vendido por Ventas que entra a servicio en Taller no queda vinculado automáticamente | Requiere decisión de negocio: ¿se crea el vínculo automático al marcar "Entregado" en Ventas, o solo cuando el auto efectivamente aparece en Taller por placa/VIN? Ver plan de arquitectura del ecosistema |

---

## Historial de deuda resuelta

<!-- Registrar HACKs eliminados para aprendizaje del equipo -->

| Fecha | Descripción | Cómo se resolvió |
|-------|-------------|-----------------|
