# Base de Datos - Pit Stop IA

## Información General

- **Motor:** SQLite (desarrollo) / PostgreSQL (producción)
- **ORM:** SQLAlchemy 2.0 async
- **IDs:** UUID (v4) generados por la base de datos
- **Migraciones:** Alembic
- **Soft Delete:** Todos los modelos principales tienen `deleted_at` (no se eliminan, se marcan como borrados)

---

## Tablas (11 en total)

### 1. USUARIOS (Autenticación)

**Tabla:** `usuarios`  
**Propósito:** Gestión de usuarios del sistema y acceso administrativo

| Campo | Tipo | Atributos | Descripción |
|-------|------|-----------|-------------|
| **id** | UUID | PK, NOT NULL | Identificador único (generado por BD) |
| username | VARCHAR(50) | UNIQUE, NOT NULL | Nombre de usuario único para login |
| email | VARCHAR(255) | UNIQUE, NOT NULL | Email único |
| hashed_password | VARCHAR(255) | NOT NULL | Contraseña hasheada con bcrypt |
| nombre_completo | VARCHAR(255) | NOT NULL | Nombre completo del usuario |
| is_active | BOOLEAN | NOT NULL, default=True | Usuario activo en el sistema |
| is_admin | BOOLEAN | NOT NULL, default=False | Permisos administrativos |
| created_at | DATETIME | NOT NULL | Timestamp de creación (auto) |
| updated_at | DATETIME | NOT NULL | Timestamp de actualización (auto) |
| deleted_at | DATETIME | NULL | Soft delete (si no NULL, está borrado) |

**Relaciones:** Ninguna (tabla independiente)

---

### 2. CLIENTES (Propietarios de Vehículos)

**Tabla:** `clientes`  
**Propósito:** Registro de clientes del taller (personas/empresas propietarias de vehículos)

| Campo | Tipo | Atributos | Descripción |
|-------|------|-----------|-------------|
| **id** | UUID | PK, NOT NULL | Identificador único |
| codigo_cliente | VARCHAR(20) | UNIQUE, NOT NULL | Código único del cliente |
| documento_identidad | VARCHAR(50) | UNIQUE, NOT NULL | CI/DNI/CC del cliente |
| identificacion_tributaria | VARCHAR(50) | NULL | RUT/RUC/NIT (tributario) |
| razon_social | VARCHAR(255) | NOT NULL | Nombre completo o razón social |
| direccion | TEXT | NULL | Dirección completa |
| ubicacion | VARCHAR(100) | NULL | Comuna/Distrito/Ciudad |
| telefono | VARCHAR(20) | NULL | Teléfono principal |
| fax | VARCHAR(20) | NULL | Número de fax |
| email | VARCHAR(255) | NULL | Email del cliente |
| contacto | VARCHAR(255) | NULL | Persona de contacto |
| pagina_web | VARCHAR(255) | NULL | Sitio web |
| telefono_emergencia | VARCHAR(20) | NULL | Teléfono de emergencia |
| notas | TEXT | NULL | Notas adicionales |
| created_at | DATETIME | NOT NULL | (auto) |
| updated_at | DATETIME | NOT NULL | (auto) |
| deleted_at | DATETIME | NULL | Soft delete |

**Relaciones:**
- **1:N con VEHICULOS** - Un cliente puede tener múltiples vehículos (CASCADE delete)
- **1:N con CITAS** - Un cliente puede tener múltiples citas
- **1:N con ORDENES** - Un cliente puede tener múltiples órdenes de trabajo

---

### 3. VEHICULOS (Flota del Taller)

**Tabla:** `vehiculos`  
**Propósito:** Registro de vehículos atendidos en el taller

| Campo | Tipo | Atributos | Descripción |
|-------|------|-----------|-------------|
| **id** | UUID | PK, NOT NULL | Identificador único |
| **cliente_id** | UUID | FK → clientes.id, NOT NULL | Cliente propietario |
| patente | VARCHAR(20) | UNIQUE, NOT NULL | Placa/Patente del vehículo |
| vin | VARCHAR(17) | UNIQUE, NULL | VIN (17 caracteres) |
| marca | VARCHAR(50) | NOT NULL | Marca (Toyota, Ford, etc.) |
| modelo | VARCHAR(100) | NOT NULL | Modelo (Corolla, F-150, etc.) |
| ano | INTEGER | NOT NULL | Año de fabricación |
| color | VARCHAR(50) | NULL | Color del vehículo |
| combustible | VARCHAR(20) | NULL | gasolina\|diesel\|hibrido\|electrico |
| transmision | VARCHAR(20) | NULL | manual\|automatica\|cvt |
| motor | VARCHAR(100) | NULL | Especificaciones del motor |
| cilindrada | VARCHAR(20) | NULL | CC del motor |
| kilometraje | INTEGER | NULL | Km actuales |
| fecha_ultimo_servicio | DATE | NULL | Fecha del último servicio |
| proximo_servicio_km | INTEGER | NULL | Próximo servicio en X km |
| observaciones | TEXT | NULL | Notas técnicas |
| estado | VARCHAR(20) | NOT NULL, default='activo' | activo\|inactivo\|reparacion |
| created_at | DATETIME | NOT NULL | (auto) |
| updated_at | DATETIME | NOT NULL | (auto) |
| deleted_at | DATETIME | NULL | Soft delete |

**Relaciones:**
- **N:1 con CLIENTES** - Cada vehículo pertenece a un cliente
- **1:N con CITAS** - Un vehículo puede tener múltiples citas
- **1:N con ORDENES** - Un vehículo puede tener múltiples órdenes de trabajo

---

### 4. PRODUCTOS (Inventario)

**Tabla:** `productos`  
**Propósito:** Catálogo de repuestos y productos vendidos en el taller

| Campo | Tipo | Atributos | Descripción |
|-------|------|-----------|-------------|
| **id** | UUID | PK, NOT NULL | Identificador único |
| linea_producto | VARCHAR(100) | NOT NULL | Ej: Lubricantes, Filtros |
| tipo_producto | VARCHAR(100) | NOT NULL | Ej: Aceite motor, Filtro aire |
| descripcion | TEXT | NOT NULL | Descripción detallada |
| codigo_proveedor | VARCHAR(50) | NULL | SKU del proveedor |
| unidad_medida | VARCHAR(20) | NOT NULL | unidades\|litros\|kg\|metros |
| precio_compra | NUMERIC(10,2) | NULL | Precio de costo |
| precio_venta | NUMERIC(10,2) | NOT NULL | Precio al público |
| lista_precio_publico | NUMERIC(10,2) | NULL | Precio sugerido |
| afecto_impuesto | BOOLEAN | NOT NULL | ¿Lleva IVA/impuesto? |
| porcentaje_impuesto | NUMERIC(5,2) | NULL | % de impuesto (ej: 19) |
| almacenable | BOOLEAN | NOT NULL | ¿Se puede almacenar? |
| control_stock | BOOLEAN | NOT NULL | ¿Controlar inventario? |
| stock_actual | INTEGER | NOT NULL | Cantidad en stock |
| stock_minimo | INTEGER | NULL | Stock de seguridad |
| stock_maximo | INTEGER | NULL | Stock máximo recomendado |
| costo_promedio | NUMERIC(10,2) | NULL | Costo promedio ponderado |
| tiempo_instalacion_horas | NUMERIC(4,2) | NULL | Horas de instalación |
| categoria | VARCHAR(100) | NULL | Categoría del producto |
| marca | VARCHAR(100) | NULL | Marca fabricante |
| modelo_compatibilidad | TEXT | NULL | Modelos compatibles |
| created_at | DATETIME | NOT NULL | (auto) |
| updated_at | DATETIME | NOT NULL | (auto) |
| deleted_at | DATETIME | NULL | Soft delete |

**Relaciones:**
- **1:N con ORDEN_PRODUCTOS** - Un producto puede estar en múltiples órdenes

---

### 5. PROVEEDORES (Distribuidores)

**Tabla:** `proveedores`  
**Propósito:** Gestión de proveedores de repuestos y productos

| Campo | Tipo | Atributos | Descripción |
|-------|------|-----------|-------------|
| **id** | UUID | PK, NOT NULL | Identificador único |
| codigo_proveedor | VARCHAR(20) | UNIQUE, NOT NULL | Código único |
| documento_identidad | VARCHAR(50) | NULL | RUT/DNI/CC del proveedor |
| identificacion_tributaria | VARCHAR(50) | NULL | Identificación tributaria |
| razon_social | VARCHAR(255) | NOT NULL | Nombre de la empresa |
| direccion | TEXT | NULL | Dirección |
| ubicacion | VARCHAR(100) | NULL | Ciudad/Región |
| telefono | VARCHAR(20) | NULL | Teléfono principal |
| fax | VARCHAR(20) | NULL | Fax |
| contacto | VARCHAR(255) | NULL | Persona de contacto |
| email | VARCHAR(255) | NULL | Email |
| sitio_web | VARCHAR(255) | NULL | Sitio web |
| tipo_proveedor | VARCHAR(50) | NOT NULL | repuestos\|servicios\|insumos |
| condiciones_pago | VARCHAR(255) | NULL | Términos (ej: 30 días) |
| calificacion | INTEGER | NULL | Calificación 1-5 |
| notas | TEXT | NULL | Notas adicionales |
| created_at | DATETIME | NOT NULL | (auto) |
| updated_at | DATETIME | NOT NULL | (auto) |
| deleted_at | DATETIME | NULL | Soft delete |

**Relaciones:** Ninguna directa (tabla de referencia)

---

### 6. SERVICIOS (Catálogo del Taller)

**Tabla:** `servicios`  
**Propósito:** Catálogo de servicios que ofrece el taller

| Campo | Tipo | Atributos | Descripción |
|-------|------|-----------|-------------|
| **id** | UUID | PK, NOT NULL | Identificador único |
| codigo_servicio | VARCHAR(20) | UNIQUE, NOT NULL | Código único |
| nombre | VARCHAR(255) | NOT NULL | Nombre del servicio |
| descripcion | TEXT | NULL | Descripción detallada |
| categoria | VARCHAR(100) | NULL | Ej: Mantenimiento, Reparación |
| es_mantenimiento_preventivo | BOOLEAN | NOT NULL, default=False | ¿Es preventivo? |
| precio_mano_obra | NUMERIC(10,2) | NOT NULL | Precio por hora/tarifa |
| tiempo_estimado_horas | NUMERIC(5,2) | NOT NULL | Duración estimada en horas |
| precio_por_hora | BOOLEAN | NOT NULL, default=True | ¿Se cobra por hora? |
| intervalo_km | INTEGER | NULL | Intervalo recomendado (km) |
| intervalo_meses | INTEGER | NULL | Intervalo recomendado (meses) |
| nivel_complejidad | VARCHAR(20) | NULL | bajo\|medio\|alto\|especializado |
| activo | BOOLEAN | NOT NULL, default=True | Servicio disponible |
| created_at | DATETIME | NOT NULL | (auto) |
| updated_at | DATETIME | NOT NULL | (auto) |
| deleted_at | DATETIME | NULL | Soft delete |

**Relaciones:**
- **1:N con ORDEN_SERVICIOS** - Un servicio puede estar en múltiples órdenes
- **1:N con CITAS** - Un servicio puede tener múltiples citas

---

### 7. EMPLEADOS (Técnicos y Personal)

**Tabla:** `empleados`  
**Propósito:** Registro de empleados técnicos y personal del taller

| Campo | Tipo | Atributos | Descripción |
|-------|------|-----------|-------------|
| **id** | UUID | PK, NOT NULL | Identificador único |
| codigo_empleado | VARCHAR(20) | UNIQUE, NOT NULL | Código único |
| cedula | VARCHAR(50) | UNIQUE, NOT NULL | Número de cédula/DNI |
| nombre_completo | VARCHAR(255) | NOT NULL | Nombre completo |
| email | VARCHAR(255) | NULL | Email del empleado |
| telefono | VARCHAR(20) | NULL | Teléfono |
| fecha_ingreso | DATE | NOT NULL | Fecha de inicio |
| cargo | VARCHAR(100) | NOT NULL | Técnico\|Asesor\|Gerente, etc |
| especialidades | TEXT | NULL | Especialidades (CSV) |
| nivel_experiencia | VARCHAR(20) | NULL | junior\|senior\|master |
| salario_base | NUMERIC(10,2) | NULL | Salario base mensual |
| porcentaje_comision | NUMERIC(5,2) | NULL | % de comisión |
| activo | BOOLEAN | NOT NULL, default=True | Empleado activo |
| puede_recibir_ordenes | BOOLEAN | NOT NULL, default=True | ¿Asignables órdenes? |
| created_at | DATETIME | NOT NULL | (auto) |
| updated_at | DATETIME | NOT NULL | (auto) |
| deleted_at | DATETIME | NULL | Soft delete |

**Relaciones:**
- **1:N con CITAS** - Un empleado puede tener múltiples citas asignadas
- **1:N con ORDENES** - Un empleado puede tener múltiples órdenes asignadas

---

### 8. CITAS (Agenda de Citas)

**Tabla:** `citas`  
**Propósito:** Programación de citas de clientes en el taller

| Campo | Tipo | Atributos | Descripción |
|-------|------|-----------|-------------|
| **id** | UUID | PK, NOT NULL | Identificador único |
| **cliente_id** | UUID | FK → clientes.id, NOT NULL | Cliente dueño |
| **vehiculo_id** | UUID | FK → vehiculos.id, NOT NULL | Vehículo a servir |
| **servicio_id** | UUID | FK → servicios.id, NOT NULL | Servicio solicitado |
| **tecnico_id** | UUID | FK → empleados.id, NULL | Técnico asignado (opcional) |
| fecha_hora | DATETIME | NOT NULL | Fecha y hora de la cita |
| duracion_estimada_horas | NUMERIC(4,2) | NOT NULL | Duración estimada |
| estado | VARCHAR(20) | NOT NULL, default='programada' | programada\|confirmada\|en_proceso\|completada\|cancelada\|no_show |
| motivo_consulta | TEXT | NULL | Motivo/descripción de la cita |
| notas_especiales | TEXT | NULL | Notas especiales |
| confirmada_cliente | BOOLEAN | NOT NULL, default=False | ¿Confirmada por cliente? |
| recordatorio_enviado | BOOLEAN | NOT NULL, default=False | ¿Se envió recordatorio? |
| created_at | DATETIME | NOT NULL | (auto) |
| updated_at | DATETIME | NOT NULL | (auto) |
| deleted_at | DATETIME | NULL | Soft delete |

**Relaciones:**
- **N:1 con CLIENTES** - Cada cita es de un cliente
- **N:1 con VEHICULOS** - Cada cita es para un vehículo
- **N:1 con SERVICIOS** - Cada cita es de un servicio
- **N:1 con EMPLEADOS** - Cada cita puede asignarse a un técnico (opcional)

---

### 9. ORDENES_TRABAJO (Órdenes de Servicio)

**Tabla:** `ordenes_trabajo`  
**Propósito:** Órdenes de trabajo para servicios en el taller

| Campo | Tipo | Atributos | Descripción |
|-------|------|-----------|-------------|
| **id** | UUID | PK, NOT NULL | Identificador único |
| numero_orden | VARCHAR(20) | UNIQUE, NOT NULL | ORD-2026-0001 (auto-generado) |
| **cliente_id** | UUID | FK → clientes.id, NOT NULL | Cliente propietario |
| **vehiculo_id** | UUID | FK → vehiculos.id, NOT NULL | Vehículo a servir |
| **cita_id** | UUID | FK → citas.id, NULL | Cita asociada (opcional) |
| **tecnico_id** | UUID | FK → empleados.id, NULL | Técnico asignado |
| motivo_ingreso | TEXT | NOT NULL | Motivo del servicio |
| diagnostico | TEXT | NULL | Diagnóstico del técnico |
| observaciones | TEXT | NULL | Observaciones adicionales |
| estado | VARCHAR(20) | NOT NULL | abierta\|en_proceso\|pendiente_autorizacion\|pendiente_repuestos\|completada\|entregada\|facturada |
| autorizada_cliente | BOOLEAN | NOT NULL, default=False | ¿Autorizada por cliente? |
| kilometraje_ingreso | INTEGER | NULL | Km al ingresar |
| kilometraje_salida | INTEGER | NULL | Km al salir |
| total_mano_obra | NUMERIC(10,2) | NOT NULL, default=0 | Total de mano de obra |
| total_repuestos | NUMERIC(10,2) | NOT NULL, default=0 | Total de repuestos |
| total_impuestos | NUMERIC(10,2) | NOT NULL, default=0 | Total impuestos (IVA) |
| total_general | NUMERIC(10,2) | NOT NULL, default=0 | Total final |
| created_at | DATETIME | NOT NULL | (auto) |
| updated_at | DATETIME | NOT NULL | (auto) |
| deleted_at | DATETIME | NULL | Soft delete |

**Relaciones:**
- **N:1 con CLIENTES** - Cada orden pertenece a un cliente
- **N:1 con VEHICULOS** - Cada orden es para un vehículo
- **1:N con ORDEN_SERVICIOS** - Una orden puede tener múltiples servicios
- **1:N con ORDEN_PRODUCTOS** - Una orden puede tener múltiples productos
- **N:1 con EMPLEADOS** - Cada orden puede tener un técnico asignado
- **N:1 con CITAS** - Una orden puede originarse de una cita

---

### 10. ORDEN_SERVICIOS (Líneas de Servicios en Orden)

**Tabla:** `orden_servicios`  
**Propósito:** Detalles de servicios agregados a una orden de trabajo

| Campo | Tipo | Atributos | Descripción |
|-------|------|-----------|-------------|
| **id** | UUID | PK, NOT NULL | Identificador único |
| **orden_id** | UUID | FK → ordenes_trabajo.id, NOT NULL | Orden padre |
| **servicio_id** | UUID | FK → servicios.id, NOT NULL | Servicio agregado |
| cantidad | NUMERIC(10,2) | NOT NULL, default=1 | Cantidad (ej: 2 horas) |
| precio_unitario | NUMERIC(10,2) | NOT NULL | Precio por unidad |
| descuento_porcentaje | NUMERIC(5,2) | NOT NULL, default=0 | % de descuento |
| estado | VARCHAR(20) | NOT NULL | completado\|pendiente\|cancelado |
| created_at | DATETIME | NOT NULL | (auto) |
| updated_at | DATETIME | NOT NULL | (auto) |

**Relaciones:**
- **N:1 con ORDENES_TRABAJO** - Cada línea pertenece a una orden
- **N:1 con SERVICIOS** - Cada línea referencia un servicio del catálogo

---

### 11. ORDEN_PRODUCTOS (Líneas de Repuestos en Orden)

**Tabla:** `orden_productos`  
**Propósito:** Detalles de productos/repuestos agregados a una orden de trabajo

| Campo | Tipo | Atributos | Descripción |
|-------|------|-----------|-------------|
| **id** | UUID | PK, NOT NULL | Identificador único |
| **orden_id** | UUID | FK → ordenes_trabajo.id, NOT NULL | Orden padre |
| **producto_id** | UUID | FK → productos.id, NOT NULL | Producto agregado |
| cantidad | NUMERIC(10,2) | NOT NULL | Cantidad |
| precio_unitario | NUMERIC(10,2) | NOT NULL | Precio por unidad |
| descuento_porcentaje | NUMERIC(5,2) | NOT NULL, default=0 | % de descuento |
| created_at | DATETIME | NOT NULL | (auto) |
| updated_at | DATETIME | NOT NULL | (auto) |

**Relaciones:**
- **N:1 con ORDENES_TRABAJO** - Cada línea pertenece a una orden
- **N:1 con PRODUCTOS** - Cada línea referencia un producto del catálogo

---

## Diagrama de Relaciones (Referencial)

```
USUARIOS (admin)
    |
    +--- (1:N) ---> CITAS (tecnico_id)
    |
    +--- (1:N) ---> ORDENES_TRABAJO (tecnico_id)
    |
    +--- (1:N) ---> EMPLEADOS

CLIENTES
    |
    +--- (1:N) ---> VEHICULOS (CASCADE delete)
    |
    +--- (1:N) ---> CITAS
    |
    +--- (1:N) ---> ORDENES_TRABAJO

VEHICULOS
    |
    +--- (N:1) ---> CLIENTES
    |
    +--- (1:N) ---> CITAS
    |
    +--- (1:N) ---> ORDENES_TRABAJO

SERVICIOS
    |
    +--- (1:N) ---> CITAS
    |
    +--- (1:N) ---> ORDEN_SERVICIOS

EMPLEADOS
    |
    +--- (1:N) ---> CITAS
    |
    +--- (1:N) ---> ORDENES_TRABAJO

CITAS
    |
    +--- (N:1) ---> CLIENTES
    |
    +--- (N:1) ---> VEHICULOS
    |
    +--- (N:1) ---> SERVICIOS
    |
    +--- (N:1) ---> EMPLEADOS (opcional)
    |
    +--- (1:N) ---> ORDENES_TRABAJO (origina)

ORDENES_TRABAJO
    |
    +--- (N:1) ---> CLIENTES
    |
    +--- (N:1) ---> VEHICULOS
    |
    +--- (N:1) ---> CITAS (opcional)
    |
    +--- (N:1) ---> EMPLEADOS (opcional)
    |
    +--- (1:N) ---> ORDEN_SERVICIOS
    |
    +--- (1:N) ---> ORDEN_PRODUCTOS

PRODUCTOS
    |
    +--- (1:N) ---> ORDEN_PRODUCTOS

PROVEEDORES
    |
    +--- (sin relaciones directas, tabla de referencia)

ORDEN_SERVICIOS
    |
    +--- (N:1) ---> ORDENES_TRABAJO
    |
    +--- (N:1) ---> SERVICIOS

ORDEN_PRODUCTOS
    |
    +--- (N:1) ---> ORDENES_TRABAJO
    |
    +--- (N:1) ---> PRODUCTOS
```

---

## Características Especiales

### Soft Delete Pattern
Todas las tablas principales tienen la columna `deleted_at`:
- Si `deleted_at IS NULL` → registro activo
- Si `deleted_at IS NOT NULL` → registro marcado como borrado (no se muestra en queries normales)

### Timestamps Automáticos
- `created_at`: Se establece al crear (server_default)
- `updated_at`: Se establece al crear y se actualiza automáticamente en cada cambio

### IDs únicos (UUIDs)
- Todos los registros usan UUID (v4) en lugar de IDs secuenciales
- Se generan en la base de datos para consistencia
- Evita enumeración de recursos

### Migraciones Versionadas
- Ubicadas en `alembic/versions/`
- Primera migración: `042181a335b9_crear_tablas_iniciales_del_taller.py`
- Se aplican con: `alembic upgrade head`

---

## Scripts de Utilidad

```bash
# Ver estado de migraciones
alembic current

# Crear nueva migración automática (basada en cambios de modelos)
alembic revision --autogenerate -m "descripción"

# Aplicar migraciones
alembic upgrade head

# Deshacer última migración
alembic downgrade -1
```

---

## Notas de Desarrollo

1. **Seguridad:** Las contraseñas se hashean con bcrypt (72 bytes máximo)
2. **Concurrencia:** SQLAlchemy async soporta conexiones concurrentes
3. **Integridad referencial:** Cascada delete en CLIENTES → VEHICULOS
4. **Validación:** Los schemas (Pydantic v2) validan datos antes de la BD
5. **Auditoría:** created_at, updated_at, deleted_at permiten rastrear cambios

