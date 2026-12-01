# Esquema de base de datos — Pit Stop IA

Generado automáticamente desde `src/models/` — 58 tablas.
Para regenerar: `python -m scripts.export_schema_docs`

Ver también [`database_schema.sql`](./database_schema.sql) (DDL PostgreSQL, importable en drawdb.app).

## Auth / Usuarios

### `usuarios`

| Columna | Tipo | Nulo | PK | FK | Comentario |
|---|---|---|---|---|---|
| `username` | VARCHAR(50) | no |  |  | Nombre de usuario único para login |
| `email` | VARCHAR(255) | no |  |  | Email único del usuario |
| `hashed_password` | VARCHAR(255) | no |  |  | Password hasheado con bcrypt |
| `nombre_completo` | VARCHAR(255) | no |  |  | Nombre completo del usuario |
| `is_active` | BOOLEAN | no |  |  | Usuario activo en el sistema |
| `is_admin` | BOOLEAN | no |  |  | Usuario con permisos de administrador |
| `front360_id` | VARCHAR(36) | sí |  |  | sub del usuario de front360 — NULL si es un usuario local |
| `id` | UUID | no | ✓ |  |  |
| `created_at` | DATETIME | no |  |  |  |
| `updated_at` | DATETIME | no |  |  |  |
| `deleted_at` | DATETIME | sí |  |  |  |

## Clientes (Fase 1 CTI)

### `clientes`

| Columna | Tipo | Nulo | PK | FK | Comentario |
|---|---|---|---|---|---|
| `tipo_persona_id` | UUID | no |  | → `tipos_persona.id` (ON DELETE RESTRICT) | Natural o Jurídica |
| `tipo_identificacion_id` | UUID | sí |  | → `tipos_identificacion.id` (ON DELETE RESTRICT) | CC / CE / NIT — debe ser válido para el tipo_persona (RN-CLI-001). Nullable: registro rápido desde WhatsApp (Fase 2) no lo exige de entrada. |
| `numero_identificacion` | VARCHAR(50) | sí |  |  | Número de identificación — único junto con tipo_identificacion_id. Nullable: ver datos_completos. |
| `digito_verificacion` | VARCHAR(5) | sí |  |  | RN-CLI-010: obligatorio solo si tipo_identificacion es NIT. CL012: por ahora solo se exige no vacío, sin cálculo módulo-11 (decisión pendiente con negocio). |
| `razon_social` | VARCHAR(255) | no |  |  | Razón social o nombre completo — NO es único (RN-CLI-004) |
| `direccion` | TEXT | sí |  |  | Dirección completa del cliente. Nullable: ver datos_completos. |
| `departamento_id` | UUID | sí |  | → `departamentos.id` (ON DELETE RESTRICT) | Departamento del cliente. Nullable: ver datos_completos. |
| `ciudad_id` | UUID | sí |  | → `ciudades.id` (ON DELETE RESTRICT) | Ciudad del cliente — debe pertenecer a departamento_id (RN-CLI-005). Nullable: ver datos_completos. |
| `movil_contacto` | VARCHAR(20) | no |  |  | Celular de contacto — formato validado en schema |
| `email` | VARCHAR(255) | sí |  |  | Email del cliente — no es único (RN-CLI-003). Nullable: ver datos_completos. |
| `telefono_fijo` | VARCHAR(20) | sí |  |  | Teléfono fijo (opcional) |
| `nombre_contacto` | VARCHAR(255) | sí |  |  | Persona de contacto — solo aplica si tipo_persona es Jurídica |
| `datos_completos` | BOOLEAN | no |  |  | False si el registro se creó vía registro rápido y falta completarlo |
| `id` | UUID | no | ✓ |  |  |
| `created_at` | DATETIME | no |  |  |  |
| `updated_at` | DATETIME | no |  |  |  |
| `deleted_at` | DATETIME | sí |  |  |  |

### `tipos_persona`

| Columna | Tipo | Nulo | PK | FK | Comentario |
|---|---|---|---|---|---|
| `codigo` | VARCHAR(20) | no |  |  | Código estable: natural | juridica |
| `nombre` | VARCHAR(50) | no |  |  | Nombre visible: Persona Natural | Persona Jurídica |
| `id` | UUID | no | ✓ |  |  |
| `created_at` | DATETIME | no |  |  |  |
| `updated_at` | DATETIME | no |  |  |  |

### `tipos_identificacion`

| Columna | Tipo | Nulo | PK | FK | Comentario |
|---|---|---|---|---|---|
| `codigo` | VARCHAR(10) | no |  |  | Código estable: CC | CE | NIT |
| `nombre` | VARCHAR(100) | no |  |  | Nombre visible: Cédula de Ciudadanía | Cédula de Extranjería | NIT |
| `id` | UUID | no | ✓ |  |  |
| `created_at` | DATETIME | no |  |  |  |
| `updated_at` | DATETIME | no |  |  |  |

### `tipo_identificacion_tipo_persona`

| Columna | Tipo | Nulo | PK | FK | Comentario |
|---|---|---|---|---|---|
| `tipo_identificacion_id` | UUID | no | ✓ | → `tipos_identificacion.id` (ON DELETE CASCADE) |  |
| `tipo_persona_id` | UUID | no | ✓ | → `tipos_persona.id` (ON DELETE CASCADE) |  |

### `departamentos`

| Columna | Tipo | Nulo | PK | FK | Comentario |
|---|---|---|---|---|---|
| `nombre` | VARCHAR(100) | no |  |  | Nombre del departamento |
| `id` | UUID | no | ✓ |  |  |
| `created_at` | DATETIME | no |  |  |  |
| `updated_at` | DATETIME | no |  |  |  |

### `ciudades`

| Columna | Tipo | Nulo | PK | FK | Comentario |
|---|---|---|---|---|---|
| `nombre` | VARCHAR(100) | no |  |  | Nombre de la ciudad |
| `departamento_id` | UUID | no |  | → `departamentos.id` (ON DELETE CASCADE) | Departamento al que pertenece la ciudad |
| `id` | UUID | no | ✓ |  |  |
| `created_at` | DATETIME | no |  |  |  |
| `updated_at` | DATETIME | no |  |  |  |

## Vehículos (Fase 2 CTI)

### `vehiculos`

| Columna | Tipo | Nulo | PK | FK | Comentario |
|---|---|---|---|---|---|
| `cliente_id` | UUID | no |  | → `clientes.id` (ON DELETE CASCADE) | ID del cliente propietario |
| `patente` | VARCHAR(20) | no |  |  | Patente o placa del vehículo (RN-VEH-001, RN-VEH-010) |
| `vin` | VARCHAR(17) | sí |  |  | VIN (Vehicle Identification Number) — único (RN-VEH-002). Nullable: ver datos_completos. |
| `motor` | VARCHAR(100) | sí |  |  | Número de motor — único (RN-VEH-003). Nullable: ver datos_completos. |
| `marca_id` | UUID | sí |  | → `marcas.id` (ON DELETE RESTRICT) | Marca del vehículo. Nullable: ver datos_completos. |
| `linea_id` | UUID | sí |  | → `lineas.id` (ON DELETE RESTRICT) | Línea del vehículo — debe pertenecer a marca_id (RN-VEH-005). Nullable: ver datos_completos. |
| `color_id` | UUID | sí |  | → `colores.id` (ON DELETE RESTRICT) | Color del vehículo. Nullable: ver datos_completos. |
| `año` | INTEGER | sí |  |  | Año modelo (AAAA). Nullable: ver datos_completos. |
| `clase_vehiculo_id` | UUID | sí |  | → `clases_vehiculo.id` (ON DELETE RESTRICT) | Clase del vehículo. Nullable: ver datos_completos. |
| `tipo_carroceria_id` | UUID | sí |  | → `tipos_carroceria.id` (ON DELETE RESTRICT) | Tipo de carrocería. Nullable: ver datos_completos. |
| `combustible_id` | UUID | sí |  | → `combustibles.id` (ON DELETE RESTRICT) | Tipo de combustible. Nullable: ver datos_completos. |
| `transmision_id` | UUID | sí |  | → `transmisiones.id` (ON DELETE SET NULL) | Tipo de transmisión (opcional) |
| `cilindrada` | VARCHAR(20) | sí |  |  | Cilindrada del motor |
| `kilometraje` | INTEGER | sí |  |  | Kilometraje actual del vehículo |
| `fecha_ultimo_servicio` | DATE | sí |  |  | Fecha del último servicio realizado |
| `proximo_servicio_km` | INTEGER | sí |  |  | Kilometraje para próximo servicio |
| `observaciones` | TEXT | sí |  |  | Observaciones especiales del vehículo |
| `estado` | VARCHAR(20) | no |  |  | Estado del vehículo — 'activo' al crear (RN-VEH-004) |
| `datos_completos` | BOOLEAN | no |  |  | False si el registro se creó vía registro rápido y falta completarlo |
| `id` | UUID | no | ✓ |  |  |
| `created_at` | DATETIME | no |  |  |  |
| `updated_at` | DATETIME | no |  |  |  |
| `deleted_at` | DATETIME | sí |  |  |  |

### `marcas`

| Columna | Tipo | Nulo | PK | FK | Comentario |
|---|---|---|---|---|---|
| `nombre` | VARCHAR(100) | no |  |  | Nombre de la marca (ej. Toyota, Mazda) |
| `es_propia` | BOOLEAN | no |  |  | Marca oficial que la empresa representa — habilita logo propio en los 7 formatos PDF (multimarcas) |
| `logo_ruta` | VARCHAR(500) | sí |  |  | Ruta relativa dentro de UPLOAD_DIR al logo de la marca (mismo patrón que ConfiguracionDocumentos.logo_ruta); solo tiene efecto si es_propia=True |
| `id` | UUID | no | ✓ |  |  |
| `created_at` | DATETIME | no |  |  |  |
| `updated_at` | DATETIME | no |  |  |  |

### `lineas`

| Columna | Tipo | Nulo | PK | FK | Comentario |
|---|---|---|---|---|---|
| `nombre` | VARCHAR(100) | no |  |  | Nombre de la línea (ej. Corolla, 3, Tracker) |
| `marca_id` | UUID | no |  | → `marcas.id` (ON DELETE CASCADE) | Marca a la que pertenece la línea |
| `id` | UUID | no | ✓ |  |  |
| `created_at` | DATETIME | no |  |  |  |
| `updated_at` | DATETIME | no |  |  |  |

### `colores`

| Columna | Tipo | Nulo | PK | FK | Comentario |
|---|---|---|---|---|---|
| `nombre` | VARCHAR(50) | no |  |  | Nombre del color (ej. Blanco, Gris) |
| `id` | UUID | no | ✓ |  |  |
| `created_at` | DATETIME | no |  |  |  |
| `updated_at` | DATETIME | no |  |  |  |

### `clases_vehiculo`

| Columna | Tipo | Nulo | PK | FK | Comentario |
|---|---|---|---|---|---|
| `nombre` | VARCHAR(50) | no |  |  | Clase de vehículo (ej. Automóvil, Camioneta) |
| `activo` | BOOLEAN | no |  |  | Soft-delete — administrado desde Parametrización |
| `id` | UUID | no | ✓ |  |  |
| `created_at` | DATETIME | no |  |  |  |
| `updated_at` | DATETIME | no |  |  |  |

### `tipos_carroceria`

| Columna | Tipo | Nulo | PK | FK | Comentario |
|---|---|---|---|---|---|
| `nombre` | VARCHAR(50) | no |  |  | Tipo de carrocería (ej. Sedán, SUV) |
| `activo` | BOOLEAN | no |  |  | Soft-delete — administrado desde Parametrización |
| `id` | UUID | no | ✓ |  |  |
| `created_at` | DATETIME | no |  |  |  |
| `updated_at` | DATETIME | no |  |  |  |

### `combustibles`

| Columna | Tipo | Nulo | PK | FK | Comentario |
|---|---|---|---|---|---|
| `nombre` | VARCHAR(50) | no |  |  | Tipo de combustible (ej. Gasolina, Diésel) |
| `activo` | BOOLEAN | no |  |  | Soft-delete — administrado desde Parametrización |
| `id` | UUID | no | ✓ |  |  |
| `created_at` | DATETIME | no |  |  |  |
| `updated_at` | DATETIME | no |  |  |  |

### `transmisiones`

| Columna | Tipo | Nulo | PK | FK | Comentario |
|---|---|---|---|---|---|
| `nombre` | VARCHAR(50) | no |  |  | Tipo de transmisión (ej. Manual, Automática) |
| `activo` | BOOLEAN | no |  |  | Soft-delete — administrado desde Parametrización |
| `id` | UUID | no | ✓ |  |  |
| `created_at` | DATETIME | no |  |  |  |
| `updated_at` | DATETIME | no |  |  |  |

### `vehiculo_fotos`

| Columna | Tipo | Nulo | PK | FK | Comentario |
|---|---|---|---|---|---|
| `vehiculo_id` | UUID | no |  | → `vehiculos.id` (ON DELETE CASCADE) | Vehículo al que pertenece la foto |
| `ruta_archivo` | VARCHAR(500) | no |  |  | Ruta relativa dentro de UPLOAD_DIR |
| `orden` | INTEGER | no |  |  | Posición de la foto (0-5) para mostrarlas en orden de carga |
| `id` | UUID | no | ✓ |  |  |
| `created_at` | DATETIME | no |  |  |  |
| `updated_at` | DATETIME | no |  |  |  |

## Terceros / Aseguradoras (Fase 3 CTI)

### `terceros`

| Columna | Tipo | Nulo | PK | FK | Comentario |
|---|---|---|---|---|---|
| `nombre` | VARCHAR(255) | no |  |  | Nombre completo del tercero |
| `documento_identidad` | VARCHAR(50) | sí |  |  | Documento de identidad del tercero (opcional) |
| `telefono` | VARCHAR(20) | sí |  |  | Teléfono de contacto del tercero (opcional) |
| `id` | UUID | no | ✓ |  |  |
| `created_at` | DATETIME | no |  |  |  |
| `updated_at` | DATETIME | no |  |  |  |

### `tipos_relacion`

| Columna | Tipo | Nulo | PK | FK | Comentario |
|---|---|---|---|---|---|
| `codigo` | VARCHAR(30) | no |  |  | Código estable: conductor | asegurado | tercero_afectado |
| `nombre` | VARCHAR(100) | no |  |  | Nombre visible del tipo de relación |
| `id` | UUID | no | ✓ |  |  |
| `created_at` | DATETIME | no |  |  |  |
| `updated_at` | DATETIME | no |  |  |  |

### `vehiculo_tercero_relacion`

| Columna | Tipo | Nulo | PK | FK | Comentario |
|---|---|---|---|---|---|
| `vehiculo_id` | UUID | no |  | → `vehiculos.id` (ON DELETE CASCADE) | Vehículo relacionado |
| `tercero_id` | UUID | no |  | → `terceros.id` (ON DELETE CASCADE) | Tercero relacionado |
| `tipo_relacion_id` | UUID | no |  | → `tipos_relacion.id` (ON DELETE RESTRICT) | Tipo de relación del tercero con el vehículo |
| `id` | UUID | no | ✓ |  |  |
| `created_at` | DATETIME | no |  |  |  |
| `updated_at` | DATETIME | no |  |  |  |

### `aseguradoras`

| Columna | Tipo | Nulo | PK | FK | Comentario |
|---|---|---|---|---|---|
| `nombre` | VARCHAR(150) | no |  |  | Nombre de la aseguradora |
| `nit` | VARCHAR(50) | sí |  |  | NIT de la aseguradora (opcional) |
| `tiene_convenio` | BOOLEAN | no |  |  | Si el taller tiene convenio vigente con esta aseguradora |
| `activo` | BOOLEAN | no |  |  | Soft-delete — administrado desde Parametrización |
| `id` | UUID | no | ✓ |  |  |
| `created_at` | DATETIME | no |  |  |  |
| `updated_at` | DATETIME | no |  |  |  |

### `peritos`

| Columna | Tipo | Nulo | PK | FK | Comentario |
|---|---|---|---|---|---|
| `nombre` | VARCHAR(150) | no |  |  | Nombre completo del perito |
| `email` | VARCHAR(150) | no |  |  | Correo de contacto del perito |
| `telefono` | VARCHAR(30) | no |  |  | Número de contacto del perito |
| `aseguradora_id` | UUID | no |  | → `aseguradoras.id` (ON DELETE CASCADE) | Aseguradora a la que pertenece este perito |
| `activo` | BOOLEAN | no |  |  | Soft-delete — administrado desde Parametrización |
| `id` | UUID | no | ✓ |  |  |
| `created_at` | DATETIME | no |  |  |  |
| `updated_at` | DATETIME | no |  |  |  |

## Citas

### `citas`

| Columna | Tipo | Nulo | PK | FK | Comentario |
|---|---|---|---|---|---|
| `cliente_id` | UUID | no |  | → `clientes.id` (ON DELETE CASCADE) | Cliente que solicita la cita |
| `vehiculo_id` | UUID | no |  | → `vehiculos.id` (ON DELETE CASCADE) | Vehículo para el servicio |
| `servicio_id` | UUID | no |  | → `servicios.id` (ON DELETE CASCADE) | Servicio solicitado |
| `tecnico_id` | UUID | sí |  | → `empleados.id` (ON DELETE SET NULL) | Técnico asignado (opcional hasta confirmar) |
| `fecha_hora` | DATETIME | no |  |  | Fecha y hora programada de la cita |
| `duracion_estimada_horas` | FLOAT | no |  |  | Duración estimada en horas |
| `estado` | VARCHAR(20) | no |  |  | Estado: agendada, confirmada, en_proceso, completada, cancelada, no_show, reprogramada |
| `motivo_consulta` | TEXT | sí |  |  | Motivo o síntomas reportados por el cliente |
| `notas_especiales` | TEXT | sí |  |  | Notas especiales para la cita |
| `confirmada_cliente` | BOOLEAN | no |  |  | Cliente confirmó asistencia |
| `fecha_confirmacion` | DATETIME | sí |  |  | Cuándo se confirmó la cita |
| `recordatorio_enviado` | BOOLEAN | no |  |  | Se envió recordatorio al cliente |
| `fecha_recordatorio` | DATETIME | sí |  |  | Cuándo se envió el recordatorio |
| `motivo_cancelacion` | TEXT | sí |  |  | Motivo de cancelación si aplica |
| `cancelada_por` | VARCHAR(20) | sí |  |  | Quién canceló: cliente, taller, sistema |
| `id` | UUID | no | ✓ |  |  |
| `created_at` | DATETIME | no |  |  |  |
| `updated_at` | DATETIME | no |  |  |  |
| `deleted_at` | DATETIME | sí |  |  |  |

## Empleados

### `empleados`

| Columna | Tipo | Nulo | PK | FK | Comentario |
|---|---|---|---|---|---|
| `usuario_id` | UUID | sí |  | → `usuarios.id` (ON DELETE SET NULL) | Usuario del sistema asociado (opcional) |
| `codigo_empleado` | VARCHAR(20) | no |  |  | Código único del empleado |
| `cedula` | VARCHAR(50) | no |  |  | Documento de identidad |
| `nombre_completo` | VARCHAR(255) | no |  |  | Nombre completo del empleado |
| `telefono` | VARCHAR(20) | sí |  |  | Teléfono del empleado |
| `email` | VARCHAR(255) | sí |  |  | Email del empleado |
| `direccion` | TEXT | sí |  |  | Dirección del empleado |
| `cargo` | VARCHAR(100) | no |  |  | Cargo del empleado (técnico, mecánico, jefe taller, etc.) |
| `especialidades` | TEXT | sí |  |  | Especialidades del empleado (motor, frenos, transmisión, etc.) |
| `nivel_experiencia` | VARCHAR(20) | sí |  |  | Nivel de experiencia (junior, senior, master) — legado, ver seniority_id |
| `seniority_id` | UUID | sí |  | → `seniority.id` (ON DELETE SET NULL) | Nivel de seniority parametrizado (define % de comisión) |
| `fecha_ingreso` | DATE | no |  |  | Fecha de ingreso al taller |
| `salario_base` | NUMERIC(10, 2) | sí |  |  | Salario base mensual |
| `activo` | BOOLEAN | no |  |  | Empleado activo en el taller |
| `puede_recibir_ordenes` | BOOLEAN | no |  |  | Puede recibir órdenes de trabajo asignadas |
| `certificaciones` | TEXT | sí |  |  | Certificaciones técnicas del empleado |
| `licencia_conducir` | VARCHAR(50) | sí |  |  | Número de licencia de conducir |
| `id` | UUID | no | ✓ |  |  |
| `created_at` | DATETIME | no |  |  |  |
| `updated_at` | DATETIME | no |  |  |  |
| `deleted_at` | DATETIME | sí |  |  |  |

### `seniority`

| Columna | Tipo | Nulo | PK | FK | Comentario |
|---|---|---|---|---|---|
| `nombre` | VARCHAR(50) | no |  |  | Nombre del nivel de seniority (ej. junior, senior, master) |
| `porcentaje_comision` | NUMERIC(5, 2) | no |  |  | % de comisión asociado a este nivel de seniority |
| `activo` | BOOLEAN | no |  |  | Nivel disponible para asignar a empleados |
| `id` | UUID | no | ✓ |  |  |
| `created_at` | DATETIME | no |  |  |  |
| `updated_at` | DATETIME | no |  |  |  |

## Órdenes de trabajo

### `ordenes_trabajo`

| Columna | Tipo | Nulo | PK | FK | Comentario |
|---|---|---|---|---|---|
| `numero_orden` | VARCHAR(20) | no |  |  | Número único de orden de trabajo |
| `cliente_id` | UUID | no |  | → `clientes.id` (ON DELETE CASCADE) | Cliente propietario del vehículo |
| `vehiculo_id` | UUID | no |  | → `vehiculos.id` (ON DELETE CASCADE) | Vehículo a reparar |
| `tecnico_id` | UUID | sí |  | → `empleados.id` (ON DELETE SET NULL) | Técnico principal asignado |
| `cita_id` | UUID | sí |  | → `citas.id` (ON DELETE SET NULL) | Cita que originó esta orden (opcional) |
| `jefe_taller_id` | UUID | sí |  | → `empleados.id` (ON DELETE SET NULL) | Jefe de taller responsable de la orden |
| `asesor_posventa_id` | UUID | no |  | → `empleados.id` (ON DELETE RESTRICT) | Asesor de posventa que atiende la recepción (RN-REC) |
| `motivo_excepcion_km` | TEXT | sí |  |  | RN-REC-016: obligatorio solo si no se pudo leer el odómetro |
| `fecha_vencimiento_soat` | DATETIME | no |  |  | Fecha de vencimiento del SOAT al momento de la recepción |
| `fecha_vencimiento_tecnomecanica` | DATETIME | no |  |  | Fecha de vencimiento de la tecnomecánica al momento de la recepción |
| `fecha_matricula` | DATETIME | sí |  |  | RN-REC-012: fecha de matrícula del vehículo (opcional) |
| `tipo_ingreso` | VARCHAR(20) | no |  |  | mantenimiento | aseguradora | retoma — decide si aplica aseguradora/terceros |
| `subtipo_mantenimiento` | VARCHAR(30) | sí |  |  | preventivo | correctivo | lamina_pintura — solo si tipo_ingreso='mantenimiento' |
| `aseguradora_id` | UUID | sí |  | → `aseguradoras.id` (ON DELETE SET NULL) | Aseguradora asociada — solo si tipo_ingreso='aseguradora' |
| `perito_id` | UUID | sí |  | → `peritos.id` (ON DELETE SET NULL) | Perito de la aseguradora asignado — solo si tipo_ingreso='aseguradora' |
| `requiere_prueba_ruta` | BOOLEAN | no |  |  | M2: Jefe taller decide si necesita prueba de ruta antes del diagnóstico |
| `bloqueo_trabajo` | BOOLEAN | no |  |  | M7: True cuando hay incidencia activa — congela movimientos físicos |
| `presupuesto_consolidado` | BOOLEAN | no |  |  | M3: presupuesto (mano de obra + repuestos) listo para presentar al cliente |
| `estado` | VARCHAR(40) | no |  |  | Estados oficiales CTI (seccion 6): abierta → en_diagnostico → pendiente_aprobacion → (aprobada | rechazada) → en_reparacion → (pendiente_repuestos | control_calidad) → lista_entrega → entregada → cerrada; cancelada es terminal alcanzable desde abierta |
| `fecha_inicio` | DATETIME | sí |  |  | Cuándo se inició el trabajo |
| `fecha_completada` | DATETIME | sí |  |  | Cuándo se completó el trabajo |
| `fecha_entrega` | DATETIME | sí |  |  | Cuándo se entregó el vehículo |
| `kilometraje_ingreso` | INTEGER | sí |  |  | Kilometraje al ingresar el vehículo |
| `kilometraje_salida` | INTEGER | sí |  |  | Kilometraje al entregar el vehículo |
| `motivo_ingreso` | TEXT | no |  |  | Motivo reportado por el cliente |
| `diagnostico_inicial` | TEXT | sí |  |  | Diagnóstico inicial del técnico |
| `diagnostico_final` | TEXT | sí |  |  | Diagnóstico final después del servicio |
| `requiere_autorizacion` | BOOLEAN | no |  |  | Si requiere autorización del cliente |
| `autorizada_cliente` | BOOLEAN | no |  |  | Cliente autorizó el trabajo |
| `fecha_autorizacion` | DATETIME | sí |  |  | Cuándo autorizó el cliente |
| `total_mano_obra` | NUMERIC(10, 2) | no |  |  | Total de mano de obra |
| `total_repuestos` | NUMERIC(10, 2) | no |  |  | Total de repuestos y productos |
| `total_impuestos` | NUMERIC(10, 2) | no |  |  | Total de impuestos |
| `total_descuentos` | NUMERIC(10, 2) | no |  |  | Total de descuentos aplicados |
| `observaciones_tecnico` | TEXT | sí |  |  | Observaciones del técnico durante el trabajo |
| `recomendaciones` | TEXT | sí |  |  | Recomendaciones para el cliente |
| `observaciones_entrega` | TEXT | sí |  |  | Observaciones al entregar el vehículo |
| `revision_calidad` | BOOLEAN | no |  |  | Pasó revisión de calidad |
| `revisado_por` | VARCHAR(100) | sí |  |  | Quién hizo la revisión de calidad |
| `garantia_dias` | INTEGER | sí |  |  | Días de garantía del trabajo |
| `garantia_km` | INTEGER | sí |  |  | Kilómetros de garantía del trabajo |
| `id` | UUID | no | ✓ |  |  |
| `created_at` | DATETIME | no |  |  |  |
| `updated_at` | DATETIME | no |  |  |  |
| `deleted_at` | DATETIME | sí |  |  |  |

### `orden_servicios`

| Columna | Tipo | Nulo | PK | FK | Comentario |
|---|---|---|---|---|---|
| `orden_id` | UUID | no |  | → `ordenes_trabajo.id` (ON DELETE CASCADE) | Orden de trabajo padre |
| `servicio_id` | UUID | no |  | → `servicios.id` (ON DELETE CASCADE) | Servicio realizado |
| `cantidad` | NUMERIC(8, 2) | no |  |  | Cantidad (usualmente 1, pero puede ser horas) |
| `precio_unitario` | NUMERIC(10, 2) | no |  |  | Precio unitario del servicio al momento de la orden |
| `descuento_porcentaje` | NUMERIC(5, 2) | no |  |  | Descuento aplicado en porcentaje |
| `tiempo_estimado` | NUMERIC(4, 2) | sí |  |  | Tiempo estimado en horas |
| `tiempo_real` | NUMERIC(4, 2) | sí |  |  | Tiempo real empleado en horas |
| `estado` | VARCHAR(20) | no |  |  | Estado: pendiente, en_proceso, completado |
| `aprobado_cliente` | BOOLEAN | sí |  |  | None=pendiente, True=aprobado, False=rechazado por el cliente |
| `id` | UUID | no | ✓ |  |  |
| `created_at` | DATETIME | no |  |  |  |
| `updated_at` | DATETIME | no |  |  |  |

### `orden_productos`

| Columna | Tipo | Nulo | PK | FK | Comentario |
|---|---|---|---|---|---|
| `orden_id` | UUID | no |  | → `ordenes_trabajo.id` (ON DELETE CASCADE) | Orden de trabajo padre |
| `producto_id` | UUID | no |  | → `productos.id` (ON DELETE CASCADE) | Producto utilizado |
| `cantidad` | NUMERIC(8, 2) | no |  |  | Cantidad del producto utilizada |
| `precio_unitario` | NUMERIC(10, 2) | no |  |  | Precio unitario al momento de la orden |
| `costo_unitario` | NUMERIC(10, 2) | sí |  |  | Costo unitario para cálculo de margen |
| `descuento_porcentaje` | NUMERIC(5, 2) | no |  |  | Descuento aplicado en porcentaje |
| `reservado` | BOOLEAN | no |  |  | Producto reservado del inventario |
| `despachado` | BOOLEAN | no |  |  | Producto despachado del inventario |
| `aprobado_cliente` | BOOLEAN | sí |  |  | None=pendiente, True=aprobado, False=rechazado por el cliente |
| `id` | UUID | no | ✓ |  |  |
| `created_at` | DATETIME | no |  |  |  |
| `updated_at` | DATETIME | no |  |  |  |

### `mano_obra_cotizada`

| Columna | Tipo | Nulo | PK | FK | Comentario |
|---|---|---|---|---|---|
| `orden_id` | UUID | no |  | → `ordenes_trabajo.id` (ON DELETE CASCADE) | Orden de trabajo (Llave ID) a la que pertenece esta mano de obra |
| `operacion_id` | UUID | sí |  | → `catalogo_tempario.id` (ON DELETE SET NULL) | Operación del tempario usada como referencia (opcional) |
| `descripcion` | TEXT | sí |  |  | Descripción libre de la operación cuando no viene del tempario |
| `valor_sugerido` | NUMERIC(10, 2) | sí |  |  | Valor sugerido por el tempario al momento de cotizar |
| `valor_final_aplicado` | NUMERIC(10, 2) | no |  |  | Valor final que el jefe de taller decide aplicar (editable) |
| `tiempo_horas` | NUMERIC(4, 2) | sí |  |  | Tiempo en horas asociado a esta mano de obra |
| `cotizado_por` | VARCHAR(100) | sí |  |  | Nombre del jefe de taller que realizó el costeo |
| `aprobado_cliente` | BOOLEAN | sí |  |  | None=pendiente, True=aprobado, False=rechazado por el cliente |
| `id` | UUID | no | ✓ |  |  |
| `created_at` | DATETIME | no |  |  |  |
| `updated_at` | DATETIME | no |  |  |  |

## Recepción / Inventario del vehículo

### `inventario_recepcion`

| Columna | Tipo | Nulo | PK | FK | Comentario |
|---|---|---|---|---|---|
| `orden_id` | UUID | no |  | → `ordenes_trabajo.id` (ON DELETE CASCADE) | Orden de trabajo (Llave ID) — un inventario por orden |
| `nivel_combustible` | INTEGER | sí |  |  | Nivel de combustible en porcentaje (0-100) |
| `rayones` | TEXT | sí |  |  | Descripción de rayones existentes al ingresar |
| `abolladuras` | TEXT | sí |  |  | Descripción de abolladuras existentes al ingresar |
| `vidrios` | TEXT | sí |  |  | Estado de vidrios (rajados, opacos, etc.) |
| `llantas` | TEXT | sí |  |  | Estado de llantas al ingreso |
| `accesorios` | TEXT | sí |  |  | Lista de accesorios presentes: radio, gato, llanta de repuesto, etc. (legado, texto libre) |
| `encendedor` | BOOLEAN | sí |  |  |  |
| `cenicero` | BOOLEAN | sí |  |  |  |
| `radio` | BOOLEAN | sí |  |  |  |
| `parlantes` | BOOLEAN | sí |  |  |  |
| `documentos` | BOOLEAN | sí |  |  |  |
| `copas` | BOOLEAN | sí |  |  |  |
| `espejos` | BOOLEAN | sí |  |  |  |
| `gato` | BOOLEAN | sí |  |  |  |
| `herramientas` | BOOLEAN | sí |  |  |  |
| `tapetes` | BOOLEAN | sí |  |  |  |
| `extintor` | BOOLEAN | sí |  |  |  |
| `llanta_repuesto` | BOOLEAN | sí |  |  |  |
| `manuales` | BOOLEAN | sí |  |  |  |
| `llavero_llaves` | BOOLEAN | sí |  |  |  |
| `tapacombustible` | BOOLEAN | sí |  |  |  |
| `exploradoras` | BOOLEAN | sí |  |  |  |
| `reloj` | BOOLEAN | sí |  |  |  |
| `botiquin` | BOOLEAN | sí |  |  |  |
| `llave_pernos` | BOOLEAN | sí |  |  |  |
| `plumillas` | BOOLEAN | sí |  |  |  |
| `triangulos` | BOOLEAN | sí |  |  |  |
| `antena` | BOOLEAN | sí |  |  |  |
| `porcentaje_desgaste_llantas` | INTEGER | sí |  |  | % de desgaste de llantas reportado en el inventario (0-100) |
| `observaciones_generales` | TEXT | sí |  |  | Observaciones adicionales del estado físico al recibir |
| `recibido_por` | VARCHAR(100) | sí |  |  | Nombre del asesor que realizó el inventario de recepción |
| `video_ruta` | VARCHAR(500) | sí |  |  | Ruta relativa (bajo UPLOAD_DIR) del video de recepción (máx. 100MB) |
| `id` | UUID | no | ✓ |  |  |
| `created_at` | DATETIME | no |  |  |  |
| `updated_at` | DATETIME | no |  |  |  |

### `inventario_zonas`

| Columna | Tipo | Nulo | PK | FK | Comentario |
|---|---|---|---|---|---|
| `inventario_id` | UUID | no |  | → `inventario_recepcion.id` (ON DELETE CASCADE) | Inventario de recepción al que pertenece esta zona |
| `zona` | VARCHAR(20) | no |  |  | izquierda | superior | derecha | trasera | frontal |
| `id` | UUID | no | ✓ |  |  |
| `created_at` | DATETIME | no |  |  |  |
| `updated_at` | DATETIME | no |  |  |  |

### `inventario_zona_fotos`

| Columna | Tipo | Nulo | PK | FK | Comentario |
|---|---|---|---|---|---|
| `inventario_zona_id` | UUID | no |  | → `inventario_zonas.id` (ON DELETE CASCADE) | Zona a la que pertenece esta foto |
| `ruta_archivo` | VARCHAR(500) | no |  |  | Ruta relativa (bajo UPLOAD_DIR) del archivo de foto |
| `id` | UUID | no | ✓ |  |  |
| `created_at` | DATETIME | no |  |  |  |
| `updated_at` | DATETIME | no |  |  |  |

### `inventario_fotos_generales`

| Columna | Tipo | Nulo | PK | FK | Comentario |
|---|---|---|---|---|---|
| `inventario_id` | UUID | no |  | → `inventario_recepcion.id` (ON DELETE CASCADE) | Inventario de recepción al que pertenece esta foto |
| `ruta_archivo` | VARCHAR(500) | no |  |  | Ruta relativa (bajo UPLOAD_DIR) del archivo de foto |
| `id` | UUID | no | ✓ |  |  |
| `created_at` | DATETIME | no |  |  |  |
| `updated_at` | DATETIME | no |  |  |  |

### `inventario_danos`

| Columna | Tipo | Nulo | PK | FK | Comentario |
|---|---|---|---|---|---|
| `inventario_id` | UUID | no |  | → `inventario_recepcion.id` (ON DELETE CASCADE) | Inventario de recepción al que pertenece este daño |
| `zona` | VARCHAR(20) | no |  |  | izquierda | superior | derecha | trasera | frontal |
| `codigo` | VARCHAR(1) | no |  |  | R=Rayado S=Sumido C=Corroído M=Manchado D=Descolorido P=Partido |
| `descripcion` | TEXT | sí |  |  | Detalle libre de qué/dónde exactamente (opcional) |
| `id` | UUID | no | ✓ |  |  |
| `created_at` | DATETIME | no |  |  |  |
| `updated_at` | DATETIME | no |  |  |  |

## Diagnóstico / Calidad

### `sintomas_solicitudes`

| Columna | Tipo | Nulo | PK | FK | Comentario |
|---|---|---|---|---|---|
| `orden_id` | UUID | no |  | → `ordenes_trabajo.id` (ON DELETE CASCADE) | Orden de trabajo (Llave ID) a la que pertenece este síntoma |
| `descripcion_problema` | TEXT | no |  |  | Síntoma o solicitud tal como lo reporta el cliente |
| `tipo_registro` | VARCHAR(30) | no |  |  | sintoma | operacion_solicitada |
| `origen` | VARCHAR(20) | no |  |  | recepcion | inspeccion — RN-INS-002/003/004 |
| `categoria` | VARCHAR(50) | sí |  |  | Categoría: mecanica, electrica, latoneria, mantenimiento, otro |
| `estado` | VARCHAR(20) | no |  |  | Estado: reportado, verificado, descartado |
| `notas_tecnico` | TEXT | sí |  |  | Notas del técnico sobre este síntoma específico |
| `id` | UUID | no | ✓ |  |  |
| `created_at` | DATETIME | no |  |  |  |
| `updated_at` | DATETIME | no |  |  |  |

### `pruebas_ruta`

| Columna | Tipo | Nulo | PK | FK | Comentario |
|---|---|---|---|---|---|
| `orden_id` | UUID | no |  | → `ordenes_trabajo.id` (ON DELETE CASCADE) | Orden de trabajo (Llave ID) a la que pertenece esta prueba |
| `fecha_hora_inicial` | DATETIME | sí |  |  | Inicio de la prueba de ruta |
| `fecha_hora_final` | DATETIME | sí |  |  | Fin de la prueba de ruta |
| `km_inicial` | INTEGER | sí |  |  |  |
| `km_final` | INTEGER | sí |  |  |  |
| `combustible_inicial` | INTEGER | sí |  |  | % de combustible al iniciar (0-100) |
| `combustible_final` | INTEGER | sí |  |  | % de combustible al finalizar (0-100) |
| `realizado_por` | VARCHAR(100) | sí |  |  | Nombre de quien realizó la prueba |
| `terreno` | VARCHAR(100) | sí |  |  | Tipo de terreno recorrido (urbano, carretera, etc.) |
| `en_presencia_cliente` | BOOLEAN | sí |  |  |  |
| `nombre_acompanante` | VARCHAR(150) | sí |  |  |  |
| `observaciones` | TEXT | sí |  |  | Observaciones técnicas de la prueba (texto libre, varias líneas) |
| `id` | UUID | no | ✓ |  |  |
| `created_at` | DATETIME | no |  |  |  |
| `updated_at` | DATETIME | no |  |  |  |

### `control_calidad`

| Columna | Tipo | Nulo | PK | FK | Comentario |
|---|---|---|---|---|---|
| `orden_id` | UUID | no |  | → `ordenes_trabajo.id` (ON DELETE CASCADE) | Orden de trabajo — un control de calidad por orden |
| `numero_incidentes_reportados` | INTEGER | sí |  |  |  |
| `numero_incidentes_resueltos` | INTEGER | sí |  |  |  |
| `requiere_retrabajo` | BOOLEAN | sí |  |  |  |
| `trabajos_pendientes_inmediato` | TEXT | sí |  |  |  |
| `trabajos_pendientes_de_ser_posible` | TEXT | sí |  |  |  |
| `trabajos_pendientes_a_prever` | TEXT | sí |  |  |  |
| `id` | UUID | no | ✓ |  |  |
| `created_at` | DATETIME | no |  |  |  |
| `updated_at` | DATETIME | no |  |  |  |

### `control_calidad_items`

| Columna | Tipo | Nulo | PK | FK | Comentario |
|---|---|---|---|---|---|
| `control_calidad_id` | UUID | no |  | → `control_calidad.id` (ON DELETE CASCADE) |  |
| `grupo` | VARCHAR(20) | no |  |  | instrumentos | luces | puertas | prueba_ruta |
| `item` | VARCHAR(50) | no |  |  | Clave canónica del ítem — ver ITEMS_CONTROL_CALIDAD |
| `resultado` | VARCHAR(3) | sí |  |  | ok | mal — None si no se revisó |
| `id` | UUID | no | ✓ |  |  |
| `created_at` | DATETIME | no |  |  |  |
| `updated_at` | DATETIME | no |  |  |  |

### `constancia_reparacion`

| Columna | Tipo | Nulo | PK | FK | Comentario |
|---|---|---|---|---|---|
| `orden_id` | UUID | no |  | → `ordenes_trabajo.id` (ON DELETE CASCADE) | Orden de trabajo — una constancia por orden |
| `persona_autorizada_retiro` | VARCHAR(150) | sí |  |  |  |
| `direccion_autorizada_retiro` | VARCHAR(200) | sí |  |  |  |
| `telefono_autorizada_retiro` | VARCHAR(30) | sí |  |  |  |
| `inspeccion_5000` | BOOLEAN | sí |  |  |  |
| `inspeccion_10000` | BOOLEAN | sí |  |  |  |
| `inspeccion_15000` | BOOLEAN | sí |  |  |  |
| `entrega_repuestos` | BOOLEAN | sí |  |  | Si se entregaron al cliente las piezas reemplazadas |
| `id` | UUID | no | ✓ |  |  |
| `created_at` | DATETIME | no |  |  |  |
| `updated_at` | DATETIME | no |  |  |  |

## Servicios y Paquetes

### `servicios`

| Columna | Tipo | Nulo | PK | FK | Comentario |
|---|---|---|---|---|---|
| `codigo_servicio` | VARCHAR(20) | no |  |  | Código único del servicio |
| `nombre` | VARCHAR(255) | no |  |  | Nombre del servicio |
| `descripcion` | TEXT | no |  |  | Descripción detallada del servicio |
| `categoria` | VARCHAR(100) | no |  |  | Categoría del servicio (mantenimiento, reparación, diagnóstico, etc.) |
| `subcategoria` | VARCHAR(100) | sí |  |  | Subcategoría específica del servicio |
| `precio_mano_obra` | NUMERIC(10, 2) | no |  |  | Precio de mano de obra del servicio |
| `precio_por_hora` | BOOLEAN | no |  |  | Si se cobra por hora o precio fijo |
| `tiempo_estimado_horas` | NUMERIC(4, 2) | no |  |  | Tiempo estimado del servicio en horas |
| `tiempo_minimo_horas` | NUMERIC(4, 2) | sí |  |  | Tiempo mínimo a cobrar |
| `nivel_complejidad` | VARCHAR(20) | no |  |  | Nivel de complejidad (bajo, medio, alto, especializado) |
| `especialidad_requerida` | VARCHAR(100) | sí |  |  | Especialidad técnica requerida |
| `herramientas_especiales` | TEXT | sí |  |  | Herramientas especiales requeridas |
| `activo` | BOOLEAN | no |  |  | Servicio activo y disponible |
| `requiere_cita` | BOOLEAN | no |  |  | Si requiere programar cita previa |
| `disponible_walk_in` | BOOLEAN | no |  |  | Disponible para clientes sin cita |
| `es_mantenimiento_preventivo` | BOOLEAN | no |  |  | Es parte del mantenimiento preventivo |
| `intervalo_km` | INTEGER | sí |  |  | Intervalo en kilómetros para mantenimiento |
| `intervalo_meses` | INTEGER | sí |  |  | Intervalo en meses para mantenimiento |
| `garantia_dias` | INTEGER | sí |  |  | Días de garantía del servicio |
| `garantia_km` | INTEGER | sí |  |  | Kilómetros de garantía del servicio |
| `id` | UUID | no | ✓ |  |  |
| `created_at` | DATETIME | no |  |  |  |
| `updated_at` | DATETIME | no |  |  |  |
| `deleted_at` | DATETIME | sí |  |  |  |

### `paquetes_servicio`

| Columna | Tipo | Nulo | PK | FK | Comentario |
|---|---|---|---|---|---|
| `nombre` | VARCHAR(150) | no |  |  |  |
| `codigo` | VARCHAR(30) | no |  |  | SKU interno autogenerado (PKG-0001), editable |
| `descripcion` | TEXT | sí |  |  |  |
| `version` | INTEGER | no |  |  |  |
| `estado` | VARCHAR(20) | no |  |  | borrador | activo | archivado |
| `margen_pct` | NUMERIC(5, 2) | no |  |  | Palanca opcional; PRECIO VENTA de la BD ya es precio final (§10) |
| `descuento_pct` | NUMERIC(5, 2) | no |  |  | Descuento global, aplicado sobre subtotal antes de IVA |
| `id` | UUID | no | ✓ |  |  |
| `created_at` | DATETIME | no |  |  |  |
| `updated_at` | DATETIME | no |  |  |  |
| `deleted_at` | DATETIME | sí |  |  |  |

### `paquete_componentes`

| Columna | Tipo | Nulo | PK | FK | Comentario |
|---|---|---|---|---|---|
| `paquete_id` | UUID | no |  | → `paquetes_servicio.id` (ON DELETE CASCADE) |  |
| `catalogo_item_id` | UUID | no |  | → `catalogo_items.id` (ON DELETE RESTRICT) |  |
| `cantidad` | NUMERIC(8, 2) | no |  |  | Litros (aceite), unidades (repuesto) o multiplicador (MO) |
| `precio_override` | NUMERIC(12, 2) | sí |  |  | Precio unitario manual para esta línea; None = usa el del catálogo |
| `afecta_iva_override` | BOOLEAN | sí |  |  | Fuerza IVA si/no en esta línea; None = usa el default del ítem |
| `obligatorio` | BOOLEAN | no |  |  | False = componente opcional dentro del paquete |
| `id` | UUID | no | ✓ |  |  |
| `created_at` | DATETIME | no |  |  |  |
| `updated_at` | DATETIME | no |  |  |  |

### `paquete_modelo_aplicable`

| Columna | Tipo | Nulo | PK | FK | Comentario |
|---|---|---|---|---|---|
| `paquete_id` | UUID | no | ✓ | → `paquetes_servicio.id` (ON DELETE CASCADE) |  |
| `vehiculo_modelo_id` | UUID | no | ✓ | → `vehiculo_modelos_paquete.id` (ON DELETE CASCADE) |  |

### `paquete_aplicado_items`

| Columna | Tipo | Nulo | PK | FK | Comentario |
|---|---|---|---|---|---|
| `paquete_aplicado_id` | UUID | no |  | → `paquetes_aplicados.id` (ON DELETE CASCADE) |  |
| `catalogo_item_id` | UUID | sí |  | → `catalogo_items.id` (ON DELETE SET NULL) |  |
| `codigo` | VARCHAR(50) | sí |  |  | Snapshot de CatalogoItem.codigo_proveedor |
| `descripcion` | TEXT | no |  |  | Snapshot de CatalogoItem.descripcion |
| `tipo_formato` | VARCHAR(20) | no |  |  | referencia (repuesto/consumible) | operacion (mano_de_obra) |
| `completado` | BOOLEAN | no |  |  | Casilla OK marcada por el técnico |
| `id` | UUID | no | ✓ |  |  |
| `created_at` | DATETIME | no |  |  |  |
| `updated_at` | DATETIME | no |  |  |  |

### `paquetes_aplicados`

| Columna | Tipo | Nulo | PK | FK | Comentario |
|---|---|---|---|---|---|
| `orden_id` | UUID | no |  | → `ordenes_trabajo.id` (ON DELETE CASCADE) |  |
| `paquete_id` | UUID | sí |  | → `paquetes_servicio.id` (ON DELETE SET NULL) |  |
| `paquete_nombre` | VARCHAR(150) | no |  |  | Snapshot de PaqueteServicio.nombre al aplicar |
| `paquete_codigo` | VARCHAR(30) | no |  |  | Snapshot de PaqueteServicio.codigo al aplicar |
| `id` | UUID | no | ✓ |  |  |
| `created_at` | DATETIME | no |  |  |  |
| `updated_at` | DATETIME | no |  |  |  |

### `vehiculo_modelos_paquete`

| Columna | Tipo | Nulo | PK | FK | Comentario |
|---|---|---|---|---|---|
| `nombre` | VARCHAR(150) | no |  |  | Ej. "REXTON G4 DIESEL", "TIVOLI Y XLV" |
| `motor` | VARCHAR(50) | sí |  |  |  |
| `combustible` | VARCHAR(10) | sí |  |  | GSL | DSL |
| `litros_aceite_default` | NUMERIC(4, 1) | sí |  |  | Default de litros de aceite para este modelo (varía 5-9L en la fuente) |
| `id` | UUID | no | ✓ |  |  |
| `created_at` | DATETIME | no |  |  |  |
| `updated_at` | DATETIME | no |  |  |  |
| `deleted_at` | DATETIME | sí |  |  |  |

### `catalogo_tempario`

| Columna | Tipo | Nulo | PK | FK | Comentario |
|---|---|---|---|---|---|
| `codigo_operacion` | VARCHAR(20) | no |  |  | Código único de la operación en el tempario |
| `nombre_operacion` | VARCHAR(255) | no |  |  | Nombre de la operación de mano de obra |
| `categoria` | VARCHAR(100) | sí |  |  | Categoría de la operación (mecanica, electrica, latoneria, etc.) |
| `valor_estandar` | NUMERIC(10, 2) | no |  |  | Valor estándar sugerido de la operación |
| `tiempo_estandar_horas` | NUMERIC(4, 2) | sí |  |  | Tiempo estándar sugerido en horas |
| `activo` | BOOLEAN | no |  |  | Operación activa y disponible para cotizar |
| `id` | UUID | no | ✓ |  |  |
| `created_at` | DATETIME | no |  |  |  |
| `updated_at` | DATETIME | no |  |  |  |
| `deleted_at` | DATETIME | sí |  |  |  |

## Inventario de productos (Parametrización)

### `productos`

| Columna | Tipo | Nulo | PK | FK | Comentario |
|---|---|---|---|---|---|
| `linea_producto_id` | UUID | no |  | → `lineas_producto.id` (ON DELETE RESTRICT) | Línea de producto (ej: aceites, filtros, servicios) |
| `tipo_producto_id` | UUID | no |  | → `tipos_producto.id` (ON DELETE RESTRICT) | Tipo específico de producto |
| `descripcion` | TEXT | no |  |  | Descripción detallada del producto |
| `codigo_proveedor` | VARCHAR(50) | sí |  |  | Código del producto según proveedor |
| `unidad_medida_id` | UUID | no |  | → `unidades_medida.id` (ON DELETE RESTRICT) | Unidad de medida (ej: litros, unidades, horas) |
| `precio_compra` | NUMERIC(10, 2) | sí |  |  | Precio de compra al proveedor |
| `precio_venta` | NUMERIC(10, 2) | no |  |  | Precio de venta al cliente |
| `lista_precio_publico` | NUMERIC(10, 2) | sí |  |  | Lista de precio público sugerido |
| `afecto_impuesto` | BOOLEAN | no |  |  | Si el producto está afecto a impuestos |
| `porcentaje_impuesto` | NUMERIC(5, 2) | sí |  |  | Porcentaje de impuesto aplicable |
| `almacenable` | BOOLEAN | no |  |  | Si el producto se almacena físicamente |
| `control_stock` | BOOLEAN | no |  |  | Si se controla el stock del producto |
| `stock_actual` | INTEGER | no |  |  | Stock físico total en bodega |
| `stock_reservado` | INTEGER | no |  |  | Reservado logicamente para presupuestos aun no despachados |
| `stock_minimo` | INTEGER | sí |  |  | Stock mínimo antes de reorder |
| `stock_maximo` | INTEGER | sí |  |  | Stock máximo recomendado |
| `costo_promedio` | NUMERIC(10, 2) | sí |  |  | Costo promedio ponderado |
| `tiempo_instalacion_horas` | NUMERIC(4, 2) | sí |  |  | Tiempo estimado de instalación en horas |
| `categoria_id` | UUID | sí |  | → `categorias_producto.id` (ON DELETE RESTRICT) | Categoría del producto para organización |
| `marca_id` | UUID | sí |  | → `marcas_producto.id` (ON DELETE RESTRICT) | Marca del producto |
| `modelo_compatibilidad` | TEXT | sí |  |  | Modelos de vehículos compatibles |
| `id` | UUID | no | ✓ |  |  |
| `created_at` | DATETIME | no |  |  |  |
| `updated_at` | DATETIME | no |  |  |  |
| `deleted_at` | DATETIME | sí |  |  |  |

### `marcas_producto`

| Columna | Tipo | Nulo | PK | FK | Comentario |
|---|---|---|---|---|---|
| `nombre` | VARCHAR(100) | no |  |  |  |
| `activo` | BOOLEAN | no |  |  |  |
| `id` | UUID | no | ✓ |  |  |
| `created_at` | DATETIME | no |  |  |  |
| `updated_at` | DATETIME | no |  |  |  |

### `lineas_producto`

| Columna | Tipo | Nulo | PK | FK | Comentario |
|---|---|---|---|---|---|
| `nombre` | VARCHAR(100) | no |  |  |  |
| `activo` | BOOLEAN | no |  |  |  |
| `id` | UUID | no | ✓ |  |  |
| `created_at` | DATETIME | no |  |  |  |
| `updated_at` | DATETIME | no |  |  |  |

### `tipos_producto`

| Columna | Tipo | Nulo | PK | FK | Comentario |
|---|---|---|---|---|---|
| `nombre` | VARCHAR(100) | no |  |  |  |
| `activo` | BOOLEAN | no |  |  |  |
| `id` | UUID | no | ✓ |  |  |
| `created_at` | DATETIME | no |  |  |  |
| `updated_at` | DATETIME | no |  |  |  |

### `categorias_producto`

| Columna | Tipo | Nulo | PK | FK | Comentario |
|---|---|---|---|---|---|
| `nombre` | VARCHAR(100) | no |  |  |  |
| `activo` | BOOLEAN | no |  |  |  |
| `id` | UUID | no | ✓ |  |  |
| `created_at` | DATETIME | no |  |  |  |
| `updated_at` | DATETIME | no |  |  |  |

### `unidades_medida`

| Columna | Tipo | Nulo | PK | FK | Comentario |
|---|---|---|---|---|---|
| `nombre` | VARCHAR(20) | no |  |  |  |
| `activo` | BOOLEAN | no |  |  |  |
| `id` | UUID | no | ✓ |  |  |
| `created_at` | DATETIME | no |  |  |  |
| `updated_at` | DATETIME | no |  |  |  |

### `proveedores`

| Columna | Tipo | Nulo | PK | FK | Comentario |
|---|---|---|---|---|---|
| `codigo_proveedor` | VARCHAR(20) | no |  |  | Código único del proveedor |
| `identificacion_tributaria` | VARCHAR(50) | sí |  |  | RUT, RUC o NIT según país |
| `documento_identidad` | VARCHAR(50) | sí |  |  | Cédula, DNI o documento de identidad |
| `razon_social` | VARCHAR(255) | no |  |  | Razón social del proveedor |
| `direccion` | TEXT | sí |  |  | Dirección completa del proveedor |
| `ubicacion` | VARCHAR(100) | sí |  |  | Distrito, comuna o ciudad |
| `telefono` | VARCHAR(20) | sí |  |  | Teléfono principal |
| `fax` | VARCHAR(20) | sí |  |  | Número de fax |
| `contacto` | VARCHAR(255) | sí |  |  | Persona de contacto |
| `tipo_proveedor` | VARCHAR(50) | no |  |  | Tipo de proveedor (repuestos, servicios, ambos) |
| `email` | VARCHAR(255) | sí |  |  | Email del proveedor |
| `sitio_web` | VARCHAR(255) | sí |  |  | Sitio web del proveedor |
| `condiciones_pago` | VARCHAR(255) | sí |  |  | Condiciones de pago acordadas |
| `calificacion` | INTEGER | sí |  |  | Calificación del proveedor (1-5) |
| `notas` | TEXT | sí |  |  | Notas adicionales sobre el proveedor |
| `id` | UUID | no | ✓ |  |  |
| `created_at` | DATETIME | no |  |  |  |
| `updated_at` | DATETIME | no |  |  |  |
| `deleted_at` | DATETIME | sí |  |  |  |

### `catalogo_items`

| Columna | Tipo | Nulo | PK | FK | Comentario |
|---|---|---|---|---|---|
| `tipo` | VARCHAR(20) | no |  |  | repuesto | mano_de_obra | consumible |
| `codigo_proveedor` | VARCHAR(50) | sí |  |  | Número de parte o código de operación (no único en la fuente) |
| `descripcion` | TEXT | no |  |  | Descripción del ítem, tal como viene de la BD maestra |
| `unidad` | VARCHAR(10) | no |  |  | UND | HRS | L |
| `horas` | NUMERIC(6, 2) | sí |  |  | Solo mano_de_obra con tarifa/hora (nac_ucmp); null si es tarifa fija |
| `categoria_mo` | VARCHAR(30) | sí |  |  | mecanica | latoneria_y_pintura | electrica — solo tipo=mano_de_obra |
| `precio_unitario` | NUMERIC(12, 2) | no |  |  | Precio normalizado. Para MO con horas, snapshot = horas*tarifa al importar |
| `afecta_iva` | BOOLEAN | no |  |  | Flag Afecta IVA de la BD (normalizado a boolean), default por ítem |
| `precio_invalido` | BOOLEAN | no |  |  | True si el precio de origen no se pudo parsear — bloquea uso en paquetes |
| `producto_id` | UUID | sí |  | → `productos.id` (ON DELETE SET NULL) | Producto de inventario real vinculado — solo repuesto/consumible |
| `id` | UUID | no | ✓ |  |  |
| `created_at` | DATETIME | no |  |  |  |
| `updated_at` | DATETIME | no |  |  |  |
| `deleted_at` | DATETIME | sí |  |  |  |

## Documentos / Configuración

### `documento_firmas`

| Columna | Tipo | Nulo | PK | FK | Comentario |
|---|---|---|---|---|---|
| `orden_id` | UUID | no |  | → `ordenes_trabajo.id` (ON DELETE CASCADE) | Orden de trabajo a la que pertenece esta firma |
| `tipo_documento` | VARCHAR(30) | no |  |  | sintomas_solicitud | cotizacion |
| `referencia_id` | UUID | sí |  |  | PaqueteAplicado.id cuando tipo_documento='paquete_reparacion'; NULL en los demás |
| `rol_firmante` | VARCHAR(20) | no |  |  | asesor | cliente | jefe_taller |
| `nombre_firmante` | VARCHAR(150) | sí |  |  | Nombre de quien firmó, texto libre (opcional) |
| `numero_identificacion` | VARCHAR(30) | sí |  |  | C.C. de quien firmó (opcional) |
| `ruta_archivo` | VARCHAR(500) | no |  |  | Ruta relativa dentro de UPLOAD_DIR al PNG de la firma |
| `id` | UUID | no | ✓ |  |  |
| `created_at` | DATETIME | no |  |  |  |
| `updated_at` | DATETIME | no |  |  |  |

### `configuracion_documentos`

| Columna | Tipo | Nulo | PK | FK | Comentario |
|---|---|---|---|---|---|
| `nombre_empresa` | VARCHAR(200) | no |  |  | Nombre de la empresa impreso en el encabezado de cada formato |
| `nit` | VARCHAR(50) | sí |  |  |  |
| `direccion` | VARCHAR(200) | sí |  |  |  |
| `telefono` | VARCHAR(30) | sí |  |  |  |
| `pie_pagina` | TEXT | sí |  |  | Texto libre repetido en el pie de página de cada hoja (además de número de página y fecha, automáticos) |
| `logo_ruta` | VARCHAR(500) | sí |  |  | Ruta relativa dentro de UPLOAD_DIR al logo (mismo patrón de disco que VehiculoFoto/DocumentoFirma) |
| `id` | UUID | no | ✓ |  |  |
| `created_at` | DATETIME | no |  |  |  |
| `updated_at` | DATETIME | no |  |  |  |

### `configuracion_precios`

| Columna | Tipo | Nulo | PK | FK | Comentario |
|---|---|---|---|---|---|
| `tarifa_hora_mecanica` | NUMERIC(12, 2) | no |  |  | Tarifa/hora para CatalogoItem.categoria_mo='mecanica' (y default de items sin categoria) |
| `tarifa_hora_latoneria_y_pintura` | NUMERIC(12, 2) | no |  |  | Tarifa/hora para CatalogoItem.categoria_mo='latoneria_y_pintura' |
| `tarifa_hora_electrica` | NUMERIC(12, 2) | no |  |  | Tarifa/hora para CatalogoItem.categoria_mo='electrica' |
| `iva_pct` | NUMERIC(5, 4) | no |  |  | IVA_PCT global (19% Colombia) |
| `id` | UUID | no | ✓ |  |  |
| `created_at` | DATETIME | no |  |  |  |
| `updated_at` | DATETIME | no |  |  |  |

### `tokens_acceso_cliente`

| Columna | Tipo | Nulo | PK | FK | Comentario |
|---|---|---|---|---|---|
| `token` | VARCHAR(64) | no |  |  | Secreto de acceso — generado con secrets.token_urlsafe, no es el id |
| `orden_id` | UUID | no |  | → `ordenes_trabajo.id` (ON DELETE CASCADE) | Orden de trabajo (cotización) a la que da acceso este token |
| `fecha_expiracion` | DATETIME | no |  |  | Después de esta fecha el token deja de ser válido |
| `fecha_confirmacion` | DATETIME | sí |  |  | Cuándo el cliente envió sus aprobaciones — None si aún no respondió |
| `id` | UUID | no | ✓ |  |  |
| `created_at` | DATETIME | no |  |  |  |
| `updated_at` | DATETIME | no |  |  |  |
