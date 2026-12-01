# Módulo 4 y 5: Digitación de Presupuesto y Costeo de Repuestos

## 1. Flujo Lógico
1. **Digitación (Asesor Postventa):** Con base en la revisión física aprobada, el asesor digita el Documento 4.1. 
    * Si hay paquete/revisión default: El sistema precarga servicios/repuestos.
    * Si no existe el ítem: Lo busca por palabras clave. Si no está en el maestro, solo un Admin puede crearlo.
    * El asesor SOLO guarda la mano de obra.
2. **Validación de Stock (Jefe de Repuestos):** Recibe la orden. Valida stock en bodega de los repuestos solicitados. Si hay, los vincula al presupuesto (reservando el stock lógicamente). Carga precios de venta.

## 2. Esquema de Base de Datos
* **Catalogo_Maestro_Servicios / Paquetes:** Tablas maestras administrables solo por Admin.
* **Inventario_Repuestos:** `repuesto_id` (PK), `sku`, `stock_disponible`, `stock_reservado`, `precio_venta`.
* **Presupuesto (Doc 4.1):** `presupuesto_id` (PK), `llave_id` (FK).
* **Presupuesto_Repuesto_Item:** `item_id` (PK), `presupuesto_id` (FK), `repuesto_id` (FK), `cantidad_aprobada`, `precio_unitario`.

## 3. Endpoints (API REST)
* `GET /catalogo/servicios?search={keyword}`
* `POST /presupuestos/{llave_id}/mano-obra`
* `GET /inventario/repuestos?search={keyword}`
* `POST /presupuestos/{presupuesto_id}/repuestos` (Ejecuta lógica de suma a `stock_reservado` y resta a `stock_disponible`).
* `PUT /ordenes-servicio/{llave_id}/estado` (Pasa a: 'Presupuesto Consolidado - Pendiente Presentación').