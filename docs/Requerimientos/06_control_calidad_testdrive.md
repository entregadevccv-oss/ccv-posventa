# Módulo 8: Control de Calidad y Prueba de Ruta

## 1. Flujo Lógico
1. **Cierre Técnico:** El técnico finaliza su labor. La orden pasa a "En Control de Calidad".
2. **Validación (Jefe Taller):** Inspecciona contra el Documento 6.1 (Lo pre-aprobado).
3. **Decisión de Test Drive:** Define dinámicamente si el vehículo requiere Prueba de Ruta.
    * **Si requiere:** Se abre "Documento 8.1" (Registra kilometraje salida/llegada, conductor, observaciones, y resultado 'Aprobado/Rechazado').
    * **Si no requiere:** Se omite el Doc 8.1.
4. **Cierre de Ciclo:** Si falla la calidad o el test drive, la orden vuelve a "En Reparación" (al técnico). Si es exitosa, pasa a estado "Vehículo Listo - Pendiente Facturación".

## 2. Esquema de Base de Datos
* **Orden_Servicio (Actualización):** Estados -> 'En Control de Calidad', 'Vehículo Listo'.
* **Documento_Prueba_Ruta:** `prueba_id` (PK), `llave_id` (FK), `requiere_prueba` (Boolean), `kilometraje_salida`, `kilometraje_llegada`, `resultado_aprobado` (Boolean).

## 3. Endpoints (API REST)
* `PUT /ordenes-servicio/{llave_id}/terminar-reparacion`
* `POST /ordenes-servicio/{llave_id}/prueba-ruta` (Inicia Documento 8.1).
* `PUT /prueba-ruta/{prueba_id}/finalizar` (Contiene lógica: si `resultado_aprobado=false`, retorna estado a 'En Reparación'. Si `true`, pasa a 'Vehículo Listo').