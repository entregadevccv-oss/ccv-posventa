# Módulo 6: Presentación de Presupuesto y Aprobación del Cliente

## 1. Flujo Lógico
1. **Envío:** El Asesor genera un enlace web seguro (Magic Link/Token) para que el cliente vea el presupuesto sin necesidad de instalar apps ni loguearse.
2. **Aprobación Line-Item (Cliente):** El cliente visualiza y puede aprobar o rechazar cada línea (servicio/repuesto) de forma independiente (Checkboxes).
3. **Consolidación (Sistema):** Al confirmar el cliente, el sistema filtra los rechazados, devuelve el stock reservado de los ítems no aprobados, y genera el "Documento 6.1 Cotización Pre-Aprobada". Notifica al asesor.

## 2. Esquema de Base de Datos
* **Actualización en Entidades Cotizadas:** Se agrega campo `aprobado_cliente` (Boolean) en `Mano_Obra_Cotizada` y `Presupuesto_Repuesto_Item`.
* **Token_Acceso_Cliente:** `token_uuid` (PK), `llave_id` (FK), `fecha_expiracion`.

## 3. Endpoints (API REST)
* `POST /presupuestos/{presupuesto_id}/compartir` (Genera token_uuid y dispara notificación externa).
* `GET /portal-cliente/presupuestos/{token_uuid}` (Renderiza UI externa de solo lectura con opciones de selección).
* `POST /portal-cliente/presupuestos/{token_uuid}/aprobar` (Recibe array de items aprobados. Marca `aprobado_cliente=true`. Libera stock de los false. Genera Doc 6.1 lógicamente).