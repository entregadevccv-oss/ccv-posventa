# Flujos n8n - Pit Stop IA

## Flujos Disponibles

### 1. Recordatorio de Cita
**Archivo**: `workflows/recordatorio-cita.json`

**Descripción**: Envía recordatorios automáticos de citas programadas para el día siguiente.

**Configuración**:
- **Trigger**: Ejecución diaria a las 9:00 AM
- **Endpoint API**: `GET /api/v1/citas/`
- **Webhook**: `POST /api/v1/webhooks/n8n/recordatorio-programado`

**Flujo**:
1. Consulta citas confirmadas para mañana
2. Si hay citas, envía recordatorio via WhatsApp a cada cliente
3. Si no hay citas, finaliza sin acción

---

### 2. Alerta de Inventario
**Archivo**: `workflows/alerta-inventario.json`

**Descripción**: Monitorea productos con stock bajo y envía alertas.

**Configuración**:
- **Trigger**: Ejecución diaria a las 8:00 AM
- **Endpoint API**: `GET /api/v1/productos/`
- **Webhook**: `POST /api/v1/webhooks/n8n/alerta-inventario`

**Flujo**:
1. Consulta todos los productos
2. Filtra productos donde `stock_actual <= stock_minimo`
3. Si hay productos con stock bajo, envía alerta
4. Si no hay, finaliza sin acción

---

### 3. Orden Actualizada
**Archivo**: `workflows/orden-actualizada.json`

**Descripción**: Procesa actualizaciones de órdenes de trabajo y notifica al cliente.

**Configuración**:
- **Trigger**: Webhook `POST /webhook/orden-actualizada`
- **Endpoints API**:
  - `GET /api/v1/ordenes-trabajo/{id}`
  - `GET /api/v1/clientes/{id}`
  - `POST /api/v1/notifications/whatsapp`

**Flujo**:
1. Recibe notificación de cambio de estado de orden
2. Si el estado es "completada":
   - Obtiene datos de la orden
   - Obtiene datos del cliente
   - Envía notificación WhatsApp al cliente
3. Si es otro estado, solo registra en log

---

## Importar Flujos en n8n

### Pasos:

1. **Acceder a n8n**:
   - URL: http://localhost:5678
   - Credenciales: admin / admin123

2. **Importar cada flujo**:
   - Click en "Add workflow" (esquina superior derecha)
   - Seleccionar "Import from File"
   - Seleccionar el archivo JSON correspondiente

3. **Configurar credenciales HTTP** (si es necesario):
   - Ir a Settings → Credentials
   - Crear credencial "Header Auth" para la API
   - Configurar el header `Authorization` con el token JWT

4. **Activar los flujos**:
   - Abrir cada flujo importado
   - Click en el switch "Active" (esquina superior derecha)
   - El flujo se ejecutará automáticamente según su trigger

---

## Variables de Entorno

Los flujos usan `host.docker.internal` para acceder a la API local desde el contenedor Docker de n8n.

Si la API no está corriendo en Docker, asegúrate de que:
- La API está corriendo en `http://localhost:8000`
- n8n puede acceder a `host.docker.internal:8000`

---

## Webhooks Configurados en la API

| Endpoint | Método | Descripción |
|----------|--------|-------------|
| `/api/v1/webhooks/n8n/cita-creada` | POST | Recibe citas creadas externamente |
| `/api/v1/webhooks/n8n/recordatorio-programado` | POST | Envía recordatorios de citas |
| `/api/v1/webhooks/n8n/alerta-inventario` | POST | Recibe alertas de stock bajo |
| `/api/v1/webhooks/n8n/orden-actualizada` | POST | Recibe actualizaciones de órdenes |
| `/api/v1/webhooks/whatsapp/incoming` | POST | Procesa mensajes entrantes de WhatsApp |

---

## Troubleshooting

### La API no responde desde n8n
- Verificar que la API está corriendo: `python -m uvicorn src.main:app --reload --port 8000`
- Verificar conectividad: `curl http://localhost:8000/health`

### Los webhooks no se ejecutan
- Verificar que el flujo está activo en n8n
- Revisar logs de n8n en la UI (sección "Executions")
- Verificar que los endpoints de la API son correctos

### WhatsApp no envía mensajes
- Verificar configuración de 360dialog en `.env`
- Revisar logs de la API para errores de WhatsApp
- Verificar que el número de teléfono tiene formato correcto (+57...)
