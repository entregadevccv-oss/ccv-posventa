# Módulo 7: Reparación, Fulfillment y Manejo de Incidencias

## 1. Flujo Lógico
1. **Inicio y Despacho:** Jefe de taller autoriza. El Técnico solicita los repuestos pre-aprobados. Jefe de almacén los entrega físicamente (el stock pasa de "Reservado" a "Consumido").
2. **Manejo de Incidencia (Loop/Hold):** Si el técnico encuentra un daño no presupuestado:
    * Reporta la incidencia en el sistema.
    * El sistema pausa tiempos y bloquea la orden (`bloqueo_trabajo=true`). No se hace ningún movimiento físico en el vehículo.
    * El flujo retorna al Paso 2 (Jefe Taller) para re-evaluar, re-cotizar y pedir aprobación de este anexo al cliente.

## 2. Esquema de Base de Datos
* **Orden_Servicio (Actualización):** Estados -> 'En Reparación', 'Pausado por Incidencia'. Campo `bloqueo_trabajo` (Boolean).
* **Despacho_Inventario:** `despacho_id` (PK), `llave_id` (FK), `item_repuesto_id` (FK), `cantidad_entregada`.
* **Incidencia_Reparacion:** `incidencia_id` (PK), `llave_id` (FK), `descripcion`, `estado`.

## 3. Endpoints (API REST)
* `POST /ordenes-servicio/{llave_id}/solicitud-repuestos`
* `POST /almacen/despachos` (Confirma entrega, descuenta inventario definitivo).
* `POST /ordenes-servicio/{llave_id}/incidencias` (Dispara pausa de orden y notifica al jefe).
* `PUT /ordenes-servicio/{llave_id}/desbloquear` (Reactiva la orden tras aprobación del cliente).