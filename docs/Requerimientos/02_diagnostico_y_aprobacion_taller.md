# Módulo 2 y 3: Diagnóstico Físico y Costeo de Taller

## 1. Flujo Lógico
1. **Asignación (Jefe Taller):** Revisa la orden en estado "Pendiente de Diagnóstico". Decide si requiere prueba de ruta previa y asigna un Técnico.
2. **Inspección Física (Técnico):** El técnico revisa el vehículo y genera un borrador manual/físico con hallazgos, servicios adicionales y repuestos.
3. **Validación y Costeo (Jefe Taller):** El jefe revisa el borrador. Selecciona la Mano de Obra consultando el "Tempario" (Catálogo). El sistema arroja un valor/tiempo sugerido que el Jefe de Taller puede sobrescribir/editar a su criterio.

## 2. Esquema de Base de Datos
* **Orden_Servicio (Actualización):** Se agregan `requiere_prueba_ruta` (Boolean), `tecnico_asignado_id` (FK), `jefe_taller_id` (FK). Estados: 'En Diagnóstico', 'En Inspección', 'Pendiente Presupuesto'.
* **Catalogo_Tempario:** `operacion_id` (PK), `nombre_operacion`, `valor_estandar`.
* **Mano_Obra_Cotizada:** `item_id` (PK), `llave_id` (FK), `operacion_id` (FK, opcional), `valor_sugerido`, `valor_final_aplicado` (Editable).

## 3. Endpoints (API REST)
* `PUT /ordenes-servicio/{llave_id}/asignar` (Asigna técnico y flag de ruta).
* `GET /tempario` (Consulta de catálogo maestro).
* `POST /ordenes-servicio/{llave_id}/mano-obra` (Guarda la mano de obra costeada por el jefe).
* `PUT /ordenes-servicio/{llave_id}/estado` (Pasa a estado: 'Pendiente Presupuesto').