-- Pit Stop IA — esquema completo de base de datos
-- Generado automáticamente desde src/models/ (SQLAlchemy metadata)
-- Dialecto: PostgreSQL (motor de producción)
-- Tablas: 58
--
-- Para regenerar: python scripts/export_schema_ddl.py

-- Tabla: aseguradoras
CREATE TABLE aseguradoras (
	nombre VARCHAR(150) NOT NULL, 
	nit VARCHAR(50), 
	tiene_convenio BOOLEAN NOT NULL, 
	activo BOOLEAN NOT NULL, 
	id UUID DEFAULT gen_random_uuid() NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (nombre)
);

COMMENT ON COLUMN aseguradoras.nombre IS 'Nombre de la aseguradora';
COMMENT ON COLUMN aseguradoras.nit IS 'NIT de la aseguradora (opcional)';
COMMENT ON COLUMN aseguradoras.tiene_convenio IS 'Si el taller tiene convenio vigente con esta aseguradora';
COMMENT ON COLUMN aseguradoras.activo IS 'Soft-delete — administrado desde Parametrización';

-- Tabla: catalogo_tempario
CREATE TABLE catalogo_tempario (
	codigo_operacion VARCHAR(20) NOT NULL, 
	nombre_operacion VARCHAR(255) NOT NULL, 
	categoria VARCHAR(100), 
	valor_estandar NUMERIC(10, 2) NOT NULL, 
	tiempo_estandar_horas NUMERIC(4, 2), 
	activo BOOLEAN NOT NULL, 
	id UUID DEFAULT gen_random_uuid() NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	deleted_at TIMESTAMP WITH TIME ZONE, 
	PRIMARY KEY (id), 
	UNIQUE (codigo_operacion)
);

COMMENT ON COLUMN catalogo_tempario.codigo_operacion IS 'Código único de la operación en el tempario';
COMMENT ON COLUMN catalogo_tempario.nombre_operacion IS 'Nombre de la operación de mano de obra';
COMMENT ON COLUMN catalogo_tempario.categoria IS 'Categoría de la operación (mecanica, electrica, latoneria, etc.)';
COMMENT ON COLUMN catalogo_tempario.valor_estandar IS 'Valor estándar sugerido de la operación';
COMMENT ON COLUMN catalogo_tempario.tiempo_estandar_horas IS 'Tiempo estándar sugerido en horas';
COMMENT ON COLUMN catalogo_tempario.activo IS 'Operación activa y disponible para cotizar';

-- Tabla: categorias_producto
CREATE TABLE categorias_producto (
	nombre VARCHAR(100) NOT NULL, 
	activo BOOLEAN NOT NULL, 
	id UUID DEFAULT gen_random_uuid() NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (nombre)
);


-- Tabla: clases_vehiculo
CREATE TABLE clases_vehiculo (
	nombre VARCHAR(50) NOT NULL, 
	activo BOOLEAN NOT NULL, 
	id UUID DEFAULT gen_random_uuid() NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (nombre)
);

COMMENT ON COLUMN clases_vehiculo.nombre IS 'Clase de vehículo (ej. Automóvil, Camioneta)';
COMMENT ON COLUMN clases_vehiculo.activo IS 'Soft-delete — administrado desde Parametrización';

-- Tabla: colores
CREATE TABLE colores (
	nombre VARCHAR(50) NOT NULL, 
	id UUID DEFAULT gen_random_uuid() NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (nombre)
);

COMMENT ON COLUMN colores.nombre IS 'Nombre del color (ej. Blanco, Gris)';

-- Tabla: combustibles
CREATE TABLE combustibles (
	nombre VARCHAR(50) NOT NULL, 
	activo BOOLEAN NOT NULL, 
	id UUID DEFAULT gen_random_uuid() NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (nombre)
);

COMMENT ON COLUMN combustibles.nombre IS 'Tipo de combustible (ej. Gasolina, Diésel)';
COMMENT ON COLUMN combustibles.activo IS 'Soft-delete — administrado desde Parametrización';

-- Tabla: configuracion_documentos
CREATE TABLE configuracion_documentos (
	nombre_empresa VARCHAR(200) NOT NULL, 
	nit VARCHAR(50), 
	direccion VARCHAR(200), 
	telefono VARCHAR(30), 
	pie_pagina TEXT, 
	logo_ruta VARCHAR(500), 
	id UUID DEFAULT gen_random_uuid() NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id)
);

COMMENT ON COLUMN configuracion_documentos.nombre_empresa IS 'Nombre de la empresa impreso en el encabezado de cada formato';
COMMENT ON COLUMN configuracion_documentos.pie_pagina IS 'Texto libre repetido en el pie de página de cada hoja (además de número de página y fecha, automáticos)';
COMMENT ON COLUMN configuracion_documentos.logo_ruta IS 'Ruta relativa dentro de UPLOAD_DIR al logo (mismo patrón de disco que VehiculoFoto/DocumentoFirma)';

-- Tabla: configuracion_precios
CREATE TABLE configuracion_precios (
	tarifa_hora_mecanica NUMERIC(12, 2) NOT NULL, 
	tarifa_hora_latoneria_y_pintura NUMERIC(12, 2) NOT NULL, 
	tarifa_hora_electrica NUMERIC(12, 2) NOT NULL, 
	iva_pct NUMERIC(5, 4) NOT NULL, 
	id UUID DEFAULT gen_random_uuid() NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id)
);

COMMENT ON COLUMN configuracion_precios.tarifa_hora_mecanica IS 'Tarifa/hora para CatalogoItem.categoria_mo=''mecanica'' (y default de items sin categoria)';
COMMENT ON COLUMN configuracion_precios.tarifa_hora_latoneria_y_pintura IS 'Tarifa/hora para CatalogoItem.categoria_mo=''latoneria_y_pintura''';
COMMENT ON COLUMN configuracion_precios.tarifa_hora_electrica IS 'Tarifa/hora para CatalogoItem.categoria_mo=''electrica''';
COMMENT ON COLUMN configuracion_precios.iva_pct IS 'IVA_PCT global (19% Colombia)';

-- Tabla: departamentos
CREATE TABLE departamentos (
	nombre VARCHAR(100) NOT NULL, 
	id UUID DEFAULT gen_random_uuid() NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (nombre)
);

COMMENT ON COLUMN departamentos.nombre IS 'Nombre del departamento';

-- Tabla: lineas_producto
CREATE TABLE lineas_producto (
	nombre VARCHAR(100) NOT NULL, 
	activo BOOLEAN NOT NULL, 
	id UUID DEFAULT gen_random_uuid() NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (nombre)
);


-- Tabla: marcas
CREATE TABLE marcas (
	nombre VARCHAR(100) NOT NULL, 
	es_propia BOOLEAN NOT NULL, 
	logo_ruta VARCHAR(500), 
	id UUID DEFAULT gen_random_uuid() NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (nombre)
);

COMMENT ON COLUMN marcas.nombre IS 'Nombre de la marca (ej. Toyota, Mazda)';
COMMENT ON COLUMN marcas.es_propia IS 'Marca oficial que la empresa representa — habilita logo propio en los 7 formatos PDF (multimarcas)';
COMMENT ON COLUMN marcas.logo_ruta IS 'Ruta relativa dentro de UPLOAD_DIR al logo de la marca (mismo patrón que ConfiguracionDocumentos.logo_ruta); solo tiene efecto si es_propia=True';

-- Tabla: marcas_producto
CREATE TABLE marcas_producto (
	nombre VARCHAR(100) NOT NULL, 
	activo BOOLEAN NOT NULL, 
	id UUID DEFAULT gen_random_uuid() NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (nombre)
);


-- Tabla: paquetes_servicio
CREATE TABLE paquetes_servicio (
	nombre VARCHAR(150) NOT NULL, 
	codigo VARCHAR(30) NOT NULL, 
	descripcion TEXT, 
	version INTEGER NOT NULL, 
	estado VARCHAR(20) NOT NULL, 
	margen_pct NUMERIC(5, 2) NOT NULL, 
	descuento_pct NUMERIC(5, 2) NOT NULL, 
	id UUID DEFAULT gen_random_uuid() NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	deleted_at TIMESTAMP WITH TIME ZONE, 
	PRIMARY KEY (id), 
	UNIQUE (codigo)
);

COMMENT ON COLUMN paquetes_servicio.codigo IS 'SKU interno autogenerado (PKG-0001), editable';
COMMENT ON COLUMN paquetes_servicio.estado IS 'borrador | activo | archivado';
COMMENT ON COLUMN paquetes_servicio.margen_pct IS 'Palanca opcional; PRECIO VENTA de la BD ya es precio final (§10)';
COMMENT ON COLUMN paquetes_servicio.descuento_pct IS 'Descuento global, aplicado sobre subtotal antes de IVA';

-- Tabla: proveedores
CREATE TABLE proveedores (
	codigo_proveedor VARCHAR(20) NOT NULL, 
	identificacion_tributaria VARCHAR(50), 
	documento_identidad VARCHAR(50), 
	razon_social VARCHAR(255) NOT NULL, 
	direccion TEXT, 
	ubicacion VARCHAR(100), 
	telefono VARCHAR(20), 
	fax VARCHAR(20), 
	contacto VARCHAR(255), 
	tipo_proveedor VARCHAR(50) NOT NULL, 
	email VARCHAR(255), 
	sitio_web VARCHAR(255), 
	condiciones_pago VARCHAR(255), 
	calificacion INTEGER, 
	notas TEXT, 
	id UUID DEFAULT gen_random_uuid() NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	deleted_at TIMESTAMP WITH TIME ZONE, 
	PRIMARY KEY (id), 
	UNIQUE (codigo_proveedor)
);

COMMENT ON COLUMN proveedores.codigo_proveedor IS 'Código único del proveedor';
COMMENT ON COLUMN proveedores.identificacion_tributaria IS 'RUT, RUC o NIT según país';
COMMENT ON COLUMN proveedores.documento_identidad IS 'Cédula, DNI o documento de identidad';
COMMENT ON COLUMN proveedores.razon_social IS 'Razón social del proveedor';
COMMENT ON COLUMN proveedores.direccion IS 'Dirección completa del proveedor';
COMMENT ON COLUMN proveedores.ubicacion IS 'Distrito, comuna o ciudad';
COMMENT ON COLUMN proveedores.telefono IS 'Teléfono principal';
COMMENT ON COLUMN proveedores.fax IS 'Número de fax';
COMMENT ON COLUMN proveedores.contacto IS 'Persona de contacto';
COMMENT ON COLUMN proveedores.tipo_proveedor IS 'Tipo de proveedor (repuestos, servicios, ambos)';
COMMENT ON COLUMN proveedores.email IS 'Email del proveedor';
COMMENT ON COLUMN proveedores.sitio_web IS 'Sitio web del proveedor';
COMMENT ON COLUMN proveedores.condiciones_pago IS 'Condiciones de pago acordadas';
COMMENT ON COLUMN proveedores.calificacion IS 'Calificación del proveedor (1-5)';
COMMENT ON COLUMN proveedores.notas IS 'Notas adicionales sobre el proveedor';

-- Tabla: seniority
CREATE TABLE seniority (
	nombre VARCHAR(50) NOT NULL, 
	porcentaje_comision NUMERIC(5, 2) NOT NULL, 
	activo BOOLEAN NOT NULL, 
	id UUID DEFAULT gen_random_uuid() NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (nombre)
);

COMMENT ON COLUMN seniority.nombre IS 'Nombre del nivel de seniority (ej. junior, senior, master)';
COMMENT ON COLUMN seniority.porcentaje_comision IS '% de comisión asociado a este nivel de seniority';
COMMENT ON COLUMN seniority.activo IS 'Nivel disponible para asignar a empleados';

-- Tabla: servicios
CREATE TABLE servicios (
	codigo_servicio VARCHAR(20) NOT NULL, 
	nombre VARCHAR(255) NOT NULL, 
	descripcion TEXT NOT NULL, 
	categoria VARCHAR(100) NOT NULL, 
	subcategoria VARCHAR(100), 
	precio_mano_obra NUMERIC(10, 2) NOT NULL, 
	precio_por_hora BOOLEAN NOT NULL, 
	tiempo_estimado_horas NUMERIC(4, 2) NOT NULL, 
	tiempo_minimo_horas NUMERIC(4, 2), 
	nivel_complejidad VARCHAR(20) NOT NULL, 
	especialidad_requerida VARCHAR(100), 
	herramientas_especiales TEXT, 
	activo BOOLEAN NOT NULL, 
	requiere_cita BOOLEAN NOT NULL, 
	disponible_walk_in BOOLEAN NOT NULL, 
	es_mantenimiento_preventivo BOOLEAN NOT NULL, 
	intervalo_km INTEGER, 
	intervalo_meses INTEGER, 
	garantia_dias INTEGER, 
	garantia_km INTEGER, 
	id UUID DEFAULT gen_random_uuid() NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	deleted_at TIMESTAMP WITH TIME ZONE, 
	PRIMARY KEY (id), 
	UNIQUE (codigo_servicio)
);

COMMENT ON COLUMN servicios.codigo_servicio IS 'Código único del servicio';
COMMENT ON COLUMN servicios.nombre IS 'Nombre del servicio';
COMMENT ON COLUMN servicios.descripcion IS 'Descripción detallada del servicio';
COMMENT ON COLUMN servicios.categoria IS 'Categoría del servicio (mantenimiento, reparación, diagnóstico, etc.)';
COMMENT ON COLUMN servicios.subcategoria IS 'Subcategoría específica del servicio';
COMMENT ON COLUMN servicios.precio_mano_obra IS 'Precio de mano de obra del servicio';
COMMENT ON COLUMN servicios.precio_por_hora IS 'Si se cobra por hora o precio fijo';
COMMENT ON COLUMN servicios.tiempo_estimado_horas IS 'Tiempo estimado del servicio en horas';
COMMENT ON COLUMN servicios.tiempo_minimo_horas IS 'Tiempo mínimo a cobrar';
COMMENT ON COLUMN servicios.nivel_complejidad IS 'Nivel de complejidad (bajo, medio, alto, especializado)';
COMMENT ON COLUMN servicios.especialidad_requerida IS 'Especialidad técnica requerida';
COMMENT ON COLUMN servicios.herramientas_especiales IS 'Herramientas especiales requeridas';
COMMENT ON COLUMN servicios.activo IS 'Servicio activo y disponible';
COMMENT ON COLUMN servicios.requiere_cita IS 'Si requiere programar cita previa';
COMMENT ON COLUMN servicios.disponible_walk_in IS 'Disponible para clientes sin cita';
COMMENT ON COLUMN servicios.es_mantenimiento_preventivo IS 'Es parte del mantenimiento preventivo';
COMMENT ON COLUMN servicios.intervalo_km IS 'Intervalo en kilómetros para mantenimiento';
COMMENT ON COLUMN servicios.intervalo_meses IS 'Intervalo en meses para mantenimiento';
COMMENT ON COLUMN servicios.garantia_dias IS 'Días de garantía del servicio';
COMMENT ON COLUMN servicios.garantia_km IS 'Kilómetros de garantía del servicio';

-- Tabla: terceros
CREATE TABLE terceros (
	nombre VARCHAR(255) NOT NULL, 
	documento_identidad VARCHAR(50), 
	telefono VARCHAR(20), 
	id UUID DEFAULT gen_random_uuid() NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id)
);

COMMENT ON COLUMN terceros.nombre IS 'Nombre completo del tercero';
COMMENT ON COLUMN terceros.documento_identidad IS 'Documento de identidad del tercero (opcional)';
COMMENT ON COLUMN terceros.telefono IS 'Teléfono de contacto del tercero (opcional)';

-- Tabla: tipos_carroceria
CREATE TABLE tipos_carroceria (
	nombre VARCHAR(50) NOT NULL, 
	activo BOOLEAN NOT NULL, 
	id UUID DEFAULT gen_random_uuid() NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (nombre)
);

COMMENT ON COLUMN tipos_carroceria.nombre IS 'Tipo de carrocería (ej. Sedán, SUV)';
COMMENT ON COLUMN tipos_carroceria.activo IS 'Soft-delete — administrado desde Parametrización';

-- Tabla: tipos_identificacion
CREATE TABLE tipos_identificacion (
	codigo VARCHAR(10) NOT NULL, 
	nombre VARCHAR(100) NOT NULL, 
	id UUID DEFAULT gen_random_uuid() NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (codigo)
);

COMMENT ON COLUMN tipos_identificacion.codigo IS 'Código estable: CC | CE | NIT';
COMMENT ON COLUMN tipos_identificacion.nombre IS 'Nombre visible: Cédula de Ciudadanía | Cédula de Extranjería | NIT';

-- Tabla: tipos_persona
CREATE TABLE tipos_persona (
	codigo VARCHAR(20) NOT NULL, 
	nombre VARCHAR(50) NOT NULL, 
	id UUID DEFAULT gen_random_uuid() NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (codigo)
);

COMMENT ON COLUMN tipos_persona.codigo IS 'Código estable: natural | juridica';
COMMENT ON COLUMN tipos_persona.nombre IS 'Nombre visible: Persona Natural | Persona Jurídica';

-- Tabla: tipos_producto
CREATE TABLE tipos_producto (
	nombre VARCHAR(100) NOT NULL, 
	activo BOOLEAN NOT NULL, 
	id UUID DEFAULT gen_random_uuid() NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (nombre)
);


-- Tabla: tipos_relacion
CREATE TABLE tipos_relacion (
	codigo VARCHAR(30) NOT NULL, 
	nombre VARCHAR(100) NOT NULL, 
	id UUID DEFAULT gen_random_uuid() NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (codigo)
);

COMMENT ON COLUMN tipos_relacion.codigo IS 'Código estable: conductor | asegurado | tercero_afectado';
COMMENT ON COLUMN tipos_relacion.nombre IS 'Nombre visible del tipo de relación';

-- Tabla: transmisiones
CREATE TABLE transmisiones (
	nombre VARCHAR(50) NOT NULL, 
	activo BOOLEAN NOT NULL, 
	id UUID DEFAULT gen_random_uuid() NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (nombre)
);

COMMENT ON COLUMN transmisiones.nombre IS 'Tipo de transmisión (ej. Manual, Automática)';
COMMENT ON COLUMN transmisiones.activo IS 'Soft-delete — administrado desde Parametrización';

-- Tabla: unidades_medida
CREATE TABLE unidades_medida (
	nombre VARCHAR(20) NOT NULL, 
	activo BOOLEAN NOT NULL, 
	id UUID DEFAULT gen_random_uuid() NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (nombre)
);


-- Tabla: usuarios
CREATE TABLE usuarios (
	username VARCHAR(50) NOT NULL, 
	email VARCHAR(255) NOT NULL, 
	hashed_password VARCHAR(255) NOT NULL, 
	nombre_completo VARCHAR(255) NOT NULL, 
	is_active BOOLEAN NOT NULL, 
	is_admin BOOLEAN NOT NULL, 
	front360_id VARCHAR(36), 
	id UUID DEFAULT gen_random_uuid() NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	deleted_at TIMESTAMP WITH TIME ZONE, 
	PRIMARY KEY (id), 
	UNIQUE (username), 
	UNIQUE (email), 
	UNIQUE (front360_id)
);

COMMENT ON COLUMN usuarios.username IS 'Nombre de usuario único para login';
COMMENT ON COLUMN usuarios.email IS 'Email único del usuario';
COMMENT ON COLUMN usuarios.hashed_password IS 'Password hasheado con bcrypt';
COMMENT ON COLUMN usuarios.nombre_completo IS 'Nombre completo del usuario';
COMMENT ON COLUMN usuarios.is_active IS 'Usuario activo en el sistema';
COMMENT ON COLUMN usuarios.is_admin IS 'Usuario con permisos de administrador';
COMMENT ON COLUMN usuarios.front360_id IS 'sub del usuario de front360 — NULL si es un usuario local';

-- Tabla: vehiculo_modelos_paquete
CREATE TABLE vehiculo_modelos_paquete (
	nombre VARCHAR(150) NOT NULL, 
	motor VARCHAR(50), 
	combustible VARCHAR(10), 
	litros_aceite_default NUMERIC(4, 1), 
	id UUID DEFAULT gen_random_uuid() NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	deleted_at TIMESTAMP WITH TIME ZONE, 
	PRIMARY KEY (id)
);

COMMENT ON COLUMN vehiculo_modelos_paquete.nombre IS 'Ej. "REXTON G4 DIESEL", "TIVOLI Y XLV"';
COMMENT ON COLUMN vehiculo_modelos_paquete.combustible IS 'GSL | DSL';
COMMENT ON COLUMN vehiculo_modelos_paquete.litros_aceite_default IS 'Default de litros de aceite para este modelo (varía 5-9L en la fuente)';

-- Tabla: ciudades
CREATE TABLE ciudades (
	nombre VARCHAR(100) NOT NULL, 
	departamento_id UUID NOT NULL, 
	id UUID DEFAULT gen_random_uuid() NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(departamento_id) REFERENCES departamentos (id) ON DELETE CASCADE
);

COMMENT ON COLUMN ciudades.nombre IS 'Nombre de la ciudad';
COMMENT ON COLUMN ciudades.departamento_id IS 'Departamento al que pertenece la ciudad';

-- Tabla: empleados
CREATE TABLE empleados (
	usuario_id UUID, 
	codigo_empleado VARCHAR(20) NOT NULL, 
	cedula VARCHAR(50) NOT NULL, 
	nombre_completo VARCHAR(255) NOT NULL, 
	telefono VARCHAR(20), 
	email VARCHAR(255), 
	direccion TEXT, 
	cargo VARCHAR(100) NOT NULL, 
	especialidades TEXT, 
	nivel_experiencia VARCHAR(20), 
	seniority_id UUID, 
	fecha_ingreso DATE NOT NULL, 
	salario_base NUMERIC(10, 2), 
	activo BOOLEAN NOT NULL, 
	puede_recibir_ordenes BOOLEAN NOT NULL, 
	certificaciones TEXT, 
	licencia_conducir VARCHAR(50), 
	id UUID DEFAULT gen_random_uuid() NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	deleted_at TIMESTAMP WITH TIME ZONE, 
	PRIMARY KEY (id), 
	UNIQUE (usuario_id), 
	FOREIGN KEY(usuario_id) REFERENCES usuarios (id) ON DELETE SET NULL, 
	UNIQUE (codigo_empleado), 
	UNIQUE (cedula), 
	FOREIGN KEY(seniority_id) REFERENCES seniority (id) ON DELETE SET NULL
);

COMMENT ON COLUMN empleados.usuario_id IS 'Usuario del sistema asociado (opcional)';
COMMENT ON COLUMN empleados.codigo_empleado IS 'Código único del empleado';
COMMENT ON COLUMN empleados.cedula IS 'Documento de identidad';
COMMENT ON COLUMN empleados.nombre_completo IS 'Nombre completo del empleado';
COMMENT ON COLUMN empleados.telefono IS 'Teléfono del empleado';
COMMENT ON COLUMN empleados.email IS 'Email del empleado';
COMMENT ON COLUMN empleados.direccion IS 'Dirección del empleado';
COMMENT ON COLUMN empleados.cargo IS 'Cargo del empleado (técnico, mecánico, jefe taller, etc.)';
COMMENT ON COLUMN empleados.especialidades IS 'Especialidades del empleado (motor, frenos, transmisión, etc.)';
COMMENT ON COLUMN empleados.nivel_experiencia IS 'Nivel de experiencia (junior, senior, master) — legado, ver seniority_id';
COMMENT ON COLUMN empleados.seniority_id IS 'Nivel de seniority parametrizado (define % de comisión)';
COMMENT ON COLUMN empleados.fecha_ingreso IS 'Fecha de ingreso al taller';
COMMENT ON COLUMN empleados.salario_base IS 'Salario base mensual';
COMMENT ON COLUMN empleados.activo IS 'Empleado activo en el taller';
COMMENT ON COLUMN empleados.puede_recibir_ordenes IS 'Puede recibir órdenes de trabajo asignadas';
COMMENT ON COLUMN empleados.certificaciones IS 'Certificaciones técnicas del empleado';
COMMENT ON COLUMN empleados.licencia_conducir IS 'Número de licencia de conducir';

-- Tabla: lineas
CREATE TABLE lineas (
	nombre VARCHAR(100) NOT NULL, 
	marca_id UUID NOT NULL, 
	id UUID DEFAULT gen_random_uuid() NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_lineas_marca_nombre UNIQUE (marca_id, nombre), 
	FOREIGN KEY(marca_id) REFERENCES marcas (id) ON DELETE CASCADE
);

COMMENT ON COLUMN lineas.nombre IS 'Nombre de la línea (ej. Corolla, 3, Tracker)';
COMMENT ON COLUMN lineas.marca_id IS 'Marca a la que pertenece la línea';

-- Tabla: paquete_modelo_aplicable
CREATE TABLE paquete_modelo_aplicable (
	paquete_id UUID NOT NULL, 
	vehiculo_modelo_id UUID NOT NULL, 
	PRIMARY KEY (paquete_id, vehiculo_modelo_id), 
	FOREIGN KEY(paquete_id) REFERENCES paquetes_servicio (id) ON DELETE CASCADE, 
	FOREIGN KEY(vehiculo_modelo_id) REFERENCES vehiculo_modelos_paquete (id) ON DELETE CASCADE
);


-- Tabla: peritos
CREATE TABLE peritos (
	nombre VARCHAR(150) NOT NULL, 
	email VARCHAR(150) NOT NULL, 
	telefono VARCHAR(30) NOT NULL, 
	aseguradora_id UUID NOT NULL, 
	activo BOOLEAN NOT NULL, 
	id UUID DEFAULT gen_random_uuid() NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(aseguradora_id) REFERENCES aseguradoras (id) ON DELETE CASCADE
);

COMMENT ON COLUMN peritos.nombre IS 'Nombre completo del perito';
COMMENT ON COLUMN peritos.email IS 'Correo de contacto del perito';
COMMENT ON COLUMN peritos.telefono IS 'Número de contacto del perito';
COMMENT ON COLUMN peritos.aseguradora_id IS 'Aseguradora a la que pertenece este perito';
COMMENT ON COLUMN peritos.activo IS 'Soft-delete — administrado desde Parametrización';

-- Tabla: productos
CREATE TABLE productos (
	linea_producto_id UUID NOT NULL, 
	tipo_producto_id UUID NOT NULL, 
	descripcion TEXT NOT NULL, 
	codigo_proveedor VARCHAR(50), 
	unidad_medida_id UUID NOT NULL, 
	precio_compra NUMERIC(10, 2), 
	precio_venta NUMERIC(10, 2) NOT NULL, 
	lista_precio_publico NUMERIC(10, 2), 
	afecto_impuesto BOOLEAN NOT NULL, 
	porcentaje_impuesto NUMERIC(5, 2), 
	almacenable BOOLEAN NOT NULL, 
	control_stock BOOLEAN NOT NULL, 
	stock_actual INTEGER NOT NULL, 
	stock_reservado INTEGER NOT NULL, 
	stock_minimo INTEGER, 
	stock_maximo INTEGER, 
	costo_promedio NUMERIC(10, 2), 
	tiempo_instalacion_horas NUMERIC(4, 2), 
	categoria_id UUID, 
	marca_id UUID, 
	modelo_compatibilidad TEXT, 
	id UUID DEFAULT gen_random_uuid() NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	deleted_at TIMESTAMP WITH TIME ZONE, 
	PRIMARY KEY (id), 
	FOREIGN KEY(linea_producto_id) REFERENCES lineas_producto (id) ON DELETE RESTRICT, 
	FOREIGN KEY(tipo_producto_id) REFERENCES tipos_producto (id) ON DELETE RESTRICT, 
	FOREIGN KEY(unidad_medida_id) REFERENCES unidades_medida (id) ON DELETE RESTRICT, 
	FOREIGN KEY(categoria_id) REFERENCES categorias_producto (id) ON DELETE RESTRICT, 
	FOREIGN KEY(marca_id) REFERENCES marcas_producto (id) ON DELETE RESTRICT
);

COMMENT ON COLUMN productos.linea_producto_id IS 'Línea de producto (ej: aceites, filtros, servicios)';
COMMENT ON COLUMN productos.tipo_producto_id IS 'Tipo específico de producto';
COMMENT ON COLUMN productos.descripcion IS 'Descripción detallada del producto';
COMMENT ON COLUMN productos.codigo_proveedor IS 'Código del producto según proveedor';
COMMENT ON COLUMN productos.unidad_medida_id IS 'Unidad de medida (ej: litros, unidades, horas)';
COMMENT ON COLUMN productos.precio_compra IS 'Precio de compra al proveedor';
COMMENT ON COLUMN productos.precio_venta IS 'Precio de venta al cliente';
COMMENT ON COLUMN productos.lista_precio_publico IS 'Lista de precio público sugerido';
COMMENT ON COLUMN productos.afecto_impuesto IS 'Si el producto está afecto a impuestos';
COMMENT ON COLUMN productos.porcentaje_impuesto IS 'Porcentaje de impuesto aplicable';
COMMENT ON COLUMN productos.almacenable IS 'Si el producto se almacena físicamente';
COMMENT ON COLUMN productos.control_stock IS 'Si se controla el stock del producto';
COMMENT ON COLUMN productos.stock_actual IS 'Stock físico total en bodega';
COMMENT ON COLUMN productos.stock_reservado IS 'Reservado logicamente para presupuestos aun no despachados';
COMMENT ON COLUMN productos.stock_minimo IS 'Stock mínimo antes de reorder';
COMMENT ON COLUMN productos.stock_maximo IS 'Stock máximo recomendado';
COMMENT ON COLUMN productos.costo_promedio IS 'Costo promedio ponderado';
COMMENT ON COLUMN productos.tiempo_instalacion_horas IS 'Tiempo estimado de instalación en horas';
COMMENT ON COLUMN productos.categoria_id IS 'Categoría del producto para organización';
COMMENT ON COLUMN productos.marca_id IS 'Marca del producto';
COMMENT ON COLUMN productos.modelo_compatibilidad IS 'Modelos de vehículos compatibles';

-- Tabla: tipo_identificacion_tipo_persona
CREATE TABLE tipo_identificacion_tipo_persona (
	tipo_identificacion_id UUID NOT NULL, 
	tipo_persona_id UUID NOT NULL, 
	PRIMARY KEY (tipo_identificacion_id, tipo_persona_id), 
	FOREIGN KEY(tipo_identificacion_id) REFERENCES tipos_identificacion (id) ON DELETE CASCADE, 
	FOREIGN KEY(tipo_persona_id) REFERENCES tipos_persona (id) ON DELETE CASCADE
);


-- Tabla: catalogo_items
CREATE TABLE catalogo_items (
	tipo VARCHAR(20) NOT NULL, 
	codigo_proveedor VARCHAR(50), 
	descripcion TEXT NOT NULL, 
	unidad VARCHAR(10) NOT NULL, 
	horas NUMERIC(6, 2), 
	categoria_mo VARCHAR(30), 
	precio_unitario NUMERIC(12, 2) NOT NULL, 
	afecta_iva BOOLEAN NOT NULL, 
	precio_invalido BOOLEAN NOT NULL, 
	producto_id UUID, 
	id UUID DEFAULT gen_random_uuid() NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	deleted_at TIMESTAMP WITH TIME ZONE, 
	PRIMARY KEY (id), 
	FOREIGN KEY(producto_id) REFERENCES productos (id) ON DELETE SET NULL
);

COMMENT ON COLUMN catalogo_items.tipo IS 'repuesto | mano_de_obra | consumible';
COMMENT ON COLUMN catalogo_items.codigo_proveedor IS 'Número de parte o código de operación (no único en la fuente)';
COMMENT ON COLUMN catalogo_items.descripcion IS 'Descripción del ítem, tal como viene de la BD maestra';
COMMENT ON COLUMN catalogo_items.unidad IS 'UND | HRS | L';
COMMENT ON COLUMN catalogo_items.horas IS 'Solo mano_de_obra con tarifa/hora (nac_ucmp); null si es tarifa fija';
COMMENT ON COLUMN catalogo_items.categoria_mo IS 'mecanica | latoneria_y_pintura | electrica — solo tipo=mano_de_obra';
COMMENT ON COLUMN catalogo_items.precio_unitario IS 'Precio normalizado. Para MO con horas, snapshot = horas*tarifa al importar';
COMMENT ON COLUMN catalogo_items.afecta_iva IS 'Flag Afecta IVA de la BD (normalizado a boolean), default por ítem';
COMMENT ON COLUMN catalogo_items.precio_invalido IS 'True si el precio de origen no se pudo parsear — bloquea uso en paquetes';
COMMENT ON COLUMN catalogo_items.producto_id IS 'Producto de inventario real vinculado — solo repuesto/consumible';

-- Tabla: clientes
CREATE TABLE clientes (
	tipo_persona_id UUID NOT NULL, 
	tipo_identificacion_id UUID, 
	numero_identificacion VARCHAR(50), 
	digito_verificacion VARCHAR(5), 
	razon_social VARCHAR(255) NOT NULL, 
	direccion TEXT, 
	departamento_id UUID, 
	ciudad_id UUID, 
	movil_contacto VARCHAR(20) NOT NULL, 
	email VARCHAR(255), 
	telefono_fijo VARCHAR(20), 
	nombre_contacto VARCHAR(255), 
	datos_completos BOOLEAN NOT NULL, 
	id UUID DEFAULT gen_random_uuid() NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	deleted_at TIMESTAMP WITH TIME ZONE, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_clientes_tipo_identificacion_numero UNIQUE (tipo_identificacion_id, numero_identificacion), 
	FOREIGN KEY(tipo_persona_id) REFERENCES tipos_persona (id) ON DELETE RESTRICT, 
	FOREIGN KEY(tipo_identificacion_id) REFERENCES tipos_identificacion (id) ON DELETE RESTRICT, 
	FOREIGN KEY(departamento_id) REFERENCES departamentos (id) ON DELETE RESTRICT, 
	FOREIGN KEY(ciudad_id) REFERENCES ciudades (id) ON DELETE RESTRICT
);

COMMENT ON COLUMN clientes.tipo_persona_id IS 'Natural o Jurídica';
COMMENT ON COLUMN clientes.tipo_identificacion_id IS 'CC / CE / NIT — debe ser válido para el tipo_persona (RN-CLI-001). Nullable: registro rápido desde WhatsApp (Fase 2) no lo exige de entrada.';
COMMENT ON COLUMN clientes.numero_identificacion IS 'Número de identificación — único junto con tipo_identificacion_id. Nullable: ver datos_completos.';
COMMENT ON COLUMN clientes.digito_verificacion IS 'RN-CLI-010: obligatorio solo si tipo_identificacion es NIT. CL012: por ahora solo se exige no vacío, sin cálculo módulo-11 (decisión pendiente con negocio).';
COMMENT ON COLUMN clientes.razon_social IS 'Razón social o nombre completo — NO es único (RN-CLI-004)';
COMMENT ON COLUMN clientes.direccion IS 'Dirección completa del cliente. Nullable: ver datos_completos.';
COMMENT ON COLUMN clientes.departamento_id IS 'Departamento del cliente. Nullable: ver datos_completos.';
COMMENT ON COLUMN clientes.ciudad_id IS 'Ciudad del cliente — debe pertenecer a departamento_id (RN-CLI-005). Nullable: ver datos_completos.';
COMMENT ON COLUMN clientes.movil_contacto IS 'Celular de contacto — formato validado en schema';
COMMENT ON COLUMN clientes.email IS 'Email del cliente — no es único (RN-CLI-003). Nullable: ver datos_completos.';
COMMENT ON COLUMN clientes.telefono_fijo IS 'Teléfono fijo (opcional)';
COMMENT ON COLUMN clientes.nombre_contacto IS 'Persona de contacto — solo aplica si tipo_persona es Jurídica';
COMMENT ON COLUMN clientes.datos_completos IS 'False si el registro se creó vía registro rápido y falta completarlo';

-- Tabla: paquete_componentes
CREATE TABLE paquete_componentes (
	paquete_id UUID NOT NULL, 
	catalogo_item_id UUID NOT NULL, 
	cantidad NUMERIC(8, 2) NOT NULL, 
	precio_override NUMERIC(12, 2), 
	afecta_iva_override BOOLEAN, 
	obligatorio BOOLEAN NOT NULL, 
	id UUID DEFAULT gen_random_uuid() NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(paquete_id) REFERENCES paquetes_servicio (id) ON DELETE CASCADE, 
	FOREIGN KEY(catalogo_item_id) REFERENCES catalogo_items (id) ON DELETE RESTRICT
);

COMMENT ON COLUMN paquete_componentes.cantidad IS 'Litros (aceite), unidades (repuesto) o multiplicador (MO)';
COMMENT ON COLUMN paquete_componentes.precio_override IS 'Precio unitario manual para esta línea; None = usa el del catálogo';
COMMENT ON COLUMN paquete_componentes.afecta_iva_override IS 'Fuerza IVA si/no en esta línea; None = usa el default del ítem';
COMMENT ON COLUMN paquete_componentes.obligatorio IS 'False = componente opcional dentro del paquete';

-- Tabla: vehiculos
CREATE TABLE vehiculos (
	cliente_id UUID NOT NULL, 
	patente VARCHAR(20) NOT NULL, 
	vin VARCHAR(17), 
	motor VARCHAR(100), 
	marca_id UUID, 
	linea_id UUID, 
	color_id UUID, 
	"año" INTEGER, 
	clase_vehiculo_id UUID, 
	tipo_carroceria_id UUID, 
	combustible_id UUID, 
	transmision_id UUID, 
	cilindrada VARCHAR(20), 
	kilometraje INTEGER, 
	fecha_ultimo_servicio DATE, 
	proximo_servicio_km INTEGER, 
	observaciones TEXT, 
	estado VARCHAR(20) NOT NULL, 
	datos_completos BOOLEAN NOT NULL, 
	id UUID DEFAULT gen_random_uuid() NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	deleted_at TIMESTAMP WITH TIME ZONE, 
	PRIMARY KEY (id), 
	FOREIGN KEY(cliente_id) REFERENCES clientes (id) ON DELETE CASCADE, 
	UNIQUE (patente), 
	UNIQUE (vin), 
	UNIQUE (motor), 
	FOREIGN KEY(marca_id) REFERENCES marcas (id) ON DELETE RESTRICT, 
	FOREIGN KEY(linea_id) REFERENCES lineas (id) ON DELETE RESTRICT, 
	FOREIGN KEY(color_id) REFERENCES colores (id) ON DELETE RESTRICT, 
	FOREIGN KEY(clase_vehiculo_id) REFERENCES clases_vehiculo (id) ON DELETE RESTRICT, 
	FOREIGN KEY(tipo_carroceria_id) REFERENCES tipos_carroceria (id) ON DELETE RESTRICT, 
	FOREIGN KEY(combustible_id) REFERENCES combustibles (id) ON DELETE RESTRICT, 
	FOREIGN KEY(transmision_id) REFERENCES transmisiones (id) ON DELETE SET NULL
);

COMMENT ON COLUMN vehiculos.cliente_id IS 'ID del cliente propietario';
COMMENT ON COLUMN vehiculos.patente IS 'Patente o placa del vehículo (RN-VEH-001, RN-VEH-010)';
COMMENT ON COLUMN vehiculos.vin IS 'VIN (Vehicle Identification Number) — único (RN-VEH-002). Nullable: ver datos_completos.';
COMMENT ON COLUMN vehiculos.motor IS 'Número de motor — único (RN-VEH-003). Nullable: ver datos_completos.';
COMMENT ON COLUMN vehiculos.marca_id IS 'Marca del vehículo. Nullable: ver datos_completos.';
COMMENT ON COLUMN vehiculos.linea_id IS 'Línea del vehículo — debe pertenecer a marca_id (RN-VEH-005). Nullable: ver datos_completos.';
COMMENT ON COLUMN vehiculos.color_id IS 'Color del vehículo. Nullable: ver datos_completos.';
COMMENT ON COLUMN vehiculos.año IS 'Año modelo (AAAA). Nullable: ver datos_completos.';
COMMENT ON COLUMN vehiculos.clase_vehiculo_id IS 'Clase del vehículo. Nullable: ver datos_completos.';
COMMENT ON COLUMN vehiculos.tipo_carroceria_id IS 'Tipo de carrocería. Nullable: ver datos_completos.';
COMMENT ON COLUMN vehiculos.combustible_id IS 'Tipo de combustible. Nullable: ver datos_completos.';
COMMENT ON COLUMN vehiculos.transmision_id IS 'Tipo de transmisión (opcional)';
COMMENT ON COLUMN vehiculos.cilindrada IS 'Cilindrada del motor';
COMMENT ON COLUMN vehiculos.kilometraje IS 'Kilometraje actual del vehículo';
COMMENT ON COLUMN vehiculos.fecha_ultimo_servicio IS 'Fecha del último servicio realizado';
COMMENT ON COLUMN vehiculos.proximo_servicio_km IS 'Kilometraje para próximo servicio';
COMMENT ON COLUMN vehiculos.observaciones IS 'Observaciones especiales del vehículo';
COMMENT ON COLUMN vehiculos.estado IS 'Estado del vehículo — ''activo'' al crear (RN-VEH-004)';
COMMENT ON COLUMN vehiculos.datos_completos IS 'False si el registro se creó vía registro rápido y falta completarlo';

-- Tabla: citas
CREATE TABLE citas (
	cliente_id UUID NOT NULL, 
	vehiculo_id UUID NOT NULL, 
	servicio_id UUID NOT NULL, 
	tecnico_id UUID, 
	fecha_hora TIMESTAMP WITH TIME ZONE NOT NULL, 
	duracion_estimada_horas FLOAT NOT NULL, 
	estado VARCHAR(20) NOT NULL, 
	motivo_consulta TEXT, 
	notas_especiales TEXT, 
	confirmada_cliente BOOLEAN NOT NULL, 
	fecha_confirmacion TIMESTAMP WITH TIME ZONE, 
	recordatorio_enviado BOOLEAN NOT NULL, 
	fecha_recordatorio TIMESTAMP WITH TIME ZONE, 
	motivo_cancelacion TEXT, 
	cancelada_por VARCHAR(20), 
	id UUID DEFAULT gen_random_uuid() NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	deleted_at TIMESTAMP WITH TIME ZONE, 
	PRIMARY KEY (id), 
	FOREIGN KEY(cliente_id) REFERENCES clientes (id) ON DELETE CASCADE, 
	FOREIGN KEY(vehiculo_id) REFERENCES vehiculos (id) ON DELETE CASCADE, 
	FOREIGN KEY(servicio_id) REFERENCES servicios (id) ON DELETE CASCADE, 
	FOREIGN KEY(tecnico_id) REFERENCES empleados (id) ON DELETE SET NULL
);

COMMENT ON COLUMN citas.cliente_id IS 'Cliente que solicita la cita';
COMMENT ON COLUMN citas.vehiculo_id IS 'Vehículo para el servicio';
COMMENT ON COLUMN citas.servicio_id IS 'Servicio solicitado';
COMMENT ON COLUMN citas.tecnico_id IS 'Técnico asignado (opcional hasta confirmar)';
COMMENT ON COLUMN citas.fecha_hora IS 'Fecha y hora programada de la cita';
COMMENT ON COLUMN citas.duracion_estimada_horas IS 'Duración estimada en horas';
COMMENT ON COLUMN citas.estado IS 'Estado: agendada, confirmada, en_proceso, completada, cancelada, no_show, reprogramada';
COMMENT ON COLUMN citas.motivo_consulta IS 'Motivo o síntomas reportados por el cliente';
COMMENT ON COLUMN citas.notas_especiales IS 'Notas especiales para la cita';
COMMENT ON COLUMN citas.confirmada_cliente IS 'Cliente confirmó asistencia';
COMMENT ON COLUMN citas.fecha_confirmacion IS 'Cuándo se confirmó la cita';
COMMENT ON COLUMN citas.recordatorio_enviado IS 'Se envió recordatorio al cliente';
COMMENT ON COLUMN citas.fecha_recordatorio IS 'Cuándo se envió el recordatorio';
COMMENT ON COLUMN citas.motivo_cancelacion IS 'Motivo de cancelación si aplica';
COMMENT ON COLUMN citas.cancelada_por IS 'Quién canceló: cliente, taller, sistema';

-- Tabla: vehiculo_fotos
CREATE TABLE vehiculo_fotos (
	vehiculo_id UUID NOT NULL, 
	ruta_archivo VARCHAR(500) NOT NULL, 
	orden INTEGER NOT NULL, 
	id UUID DEFAULT gen_random_uuid() NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(vehiculo_id) REFERENCES vehiculos (id) ON DELETE CASCADE
);

COMMENT ON COLUMN vehiculo_fotos.vehiculo_id IS 'Vehículo al que pertenece la foto';
COMMENT ON COLUMN vehiculo_fotos.ruta_archivo IS 'Ruta relativa dentro de UPLOAD_DIR';
COMMENT ON COLUMN vehiculo_fotos.orden IS 'Posición de la foto (0-5) para mostrarlas en orden de carga';

-- Tabla: vehiculo_tercero_relacion
CREATE TABLE vehiculo_tercero_relacion (
	vehiculo_id UUID NOT NULL, 
	tercero_id UUID NOT NULL, 
	tipo_relacion_id UUID NOT NULL, 
	id UUID DEFAULT gen_random_uuid() NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(vehiculo_id) REFERENCES vehiculos (id) ON DELETE CASCADE, 
	FOREIGN KEY(tercero_id) REFERENCES terceros (id) ON DELETE CASCADE, 
	FOREIGN KEY(tipo_relacion_id) REFERENCES tipos_relacion (id) ON DELETE RESTRICT
);

COMMENT ON COLUMN vehiculo_tercero_relacion.vehiculo_id IS 'Vehículo relacionado';
COMMENT ON COLUMN vehiculo_tercero_relacion.tercero_id IS 'Tercero relacionado';
COMMENT ON COLUMN vehiculo_tercero_relacion.tipo_relacion_id IS 'Tipo de relación del tercero con el vehículo';

-- Tabla: ordenes_trabajo
CREATE TABLE ordenes_trabajo (
	numero_orden VARCHAR(20) NOT NULL, 
	cliente_id UUID NOT NULL, 
	vehiculo_id UUID NOT NULL, 
	tecnico_id UUID, 
	cita_id UUID, 
	jefe_taller_id UUID, 
	asesor_posventa_id UUID NOT NULL, 
	motivo_excepcion_km TEXT, 
	fecha_vencimiento_soat TIMESTAMP WITH TIME ZONE NOT NULL, 
	fecha_vencimiento_tecnomecanica TIMESTAMP WITH TIME ZONE NOT NULL, 
	fecha_matricula TIMESTAMP WITH TIME ZONE, 
	tipo_ingreso VARCHAR(20) NOT NULL, 
	subtipo_mantenimiento VARCHAR(30), 
	aseguradora_id UUID, 
	perito_id UUID, 
	requiere_prueba_ruta BOOLEAN NOT NULL, 
	bloqueo_trabajo BOOLEAN NOT NULL, 
	presupuesto_consolidado BOOLEAN NOT NULL, 
	estado VARCHAR(40) NOT NULL, 
	fecha_inicio TIMESTAMP WITH TIME ZONE, 
	fecha_completada TIMESTAMP WITH TIME ZONE, 
	fecha_entrega TIMESTAMP WITH TIME ZONE, 
	kilometraje_ingreso INTEGER, 
	kilometraje_salida INTEGER, 
	motivo_ingreso TEXT NOT NULL, 
	diagnostico_inicial TEXT, 
	diagnostico_final TEXT, 
	requiere_autorizacion BOOLEAN NOT NULL, 
	autorizada_cliente BOOLEAN NOT NULL, 
	fecha_autorizacion TIMESTAMP WITH TIME ZONE, 
	total_mano_obra NUMERIC(10, 2) NOT NULL, 
	total_repuestos NUMERIC(10, 2) NOT NULL, 
	total_impuestos NUMERIC(10, 2) NOT NULL, 
	total_descuentos NUMERIC(10, 2) NOT NULL, 
	observaciones_tecnico TEXT, 
	recomendaciones TEXT, 
	observaciones_entrega TEXT, 
	revision_calidad BOOLEAN NOT NULL, 
	revisado_por VARCHAR(100), 
	garantia_dias INTEGER, 
	garantia_km INTEGER, 
	id UUID DEFAULT gen_random_uuid() NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	deleted_at TIMESTAMP WITH TIME ZONE, 
	PRIMARY KEY (id), 
	UNIQUE (numero_orden), 
	FOREIGN KEY(cliente_id) REFERENCES clientes (id) ON DELETE CASCADE, 
	FOREIGN KEY(vehiculo_id) REFERENCES vehiculos (id) ON DELETE CASCADE, 
	FOREIGN KEY(tecnico_id) REFERENCES empleados (id) ON DELETE SET NULL, 
	FOREIGN KEY(cita_id) REFERENCES citas (id) ON DELETE SET NULL, 
	FOREIGN KEY(jefe_taller_id) REFERENCES empleados (id) ON DELETE SET NULL, 
	FOREIGN KEY(asesor_posventa_id) REFERENCES empleados (id) ON DELETE RESTRICT, 
	FOREIGN KEY(aseguradora_id) REFERENCES aseguradoras (id) ON DELETE SET NULL, 
	FOREIGN KEY(perito_id) REFERENCES peritos (id) ON DELETE SET NULL
);

COMMENT ON COLUMN ordenes_trabajo.numero_orden IS 'Número único de orden de trabajo';
COMMENT ON COLUMN ordenes_trabajo.cliente_id IS 'Cliente propietario del vehículo';
COMMENT ON COLUMN ordenes_trabajo.vehiculo_id IS 'Vehículo a reparar';
COMMENT ON COLUMN ordenes_trabajo.tecnico_id IS 'Técnico principal asignado';
COMMENT ON COLUMN ordenes_trabajo.cita_id IS 'Cita que originó esta orden (opcional)';
COMMENT ON COLUMN ordenes_trabajo.jefe_taller_id IS 'Jefe de taller responsable de la orden';
COMMENT ON COLUMN ordenes_trabajo.asesor_posventa_id IS 'Asesor de posventa que atiende la recepción (RN-REC)';
COMMENT ON COLUMN ordenes_trabajo.motivo_excepcion_km IS 'RN-REC-016: obligatorio solo si no se pudo leer el odómetro';
COMMENT ON COLUMN ordenes_trabajo.fecha_vencimiento_soat IS 'Fecha de vencimiento del SOAT al momento de la recepción';
COMMENT ON COLUMN ordenes_trabajo.fecha_vencimiento_tecnomecanica IS 'Fecha de vencimiento de la tecnomecánica al momento de la recepción';
COMMENT ON COLUMN ordenes_trabajo.fecha_matricula IS 'RN-REC-012: fecha de matrícula del vehículo (opcional)';
COMMENT ON COLUMN ordenes_trabajo.tipo_ingreso IS 'mantenimiento | aseguradora | retoma — decide si aplica aseguradora/terceros';
COMMENT ON COLUMN ordenes_trabajo.subtipo_mantenimiento IS 'preventivo | correctivo | lamina_pintura — solo si tipo_ingreso=''mantenimiento''';
COMMENT ON COLUMN ordenes_trabajo.aseguradora_id IS 'Aseguradora asociada — solo si tipo_ingreso=''aseguradora''';
COMMENT ON COLUMN ordenes_trabajo.perito_id IS 'Perito de la aseguradora asignado — solo si tipo_ingreso=''aseguradora''';
COMMENT ON COLUMN ordenes_trabajo.requiere_prueba_ruta IS 'M2: Jefe taller decide si necesita prueba de ruta antes del diagnóstico';
COMMENT ON COLUMN ordenes_trabajo.bloqueo_trabajo IS 'M7: True cuando hay incidencia activa — congela movimientos físicos';
COMMENT ON COLUMN ordenes_trabajo.presupuesto_consolidado IS 'M3: presupuesto (mano de obra + repuestos) listo para presentar al cliente';
COMMENT ON COLUMN ordenes_trabajo.estado IS 'Estados oficiales CTI (seccion 6): abierta → en_diagnostico → pendiente_aprobacion → (aprobada | rechazada) → en_reparacion → (pendiente_repuestos | control_calidad) → lista_entrega → entregada → cerrada; cancelada es terminal alcanzable desde abierta';
COMMENT ON COLUMN ordenes_trabajo.fecha_inicio IS 'Cuándo se inició el trabajo';
COMMENT ON COLUMN ordenes_trabajo.fecha_completada IS 'Cuándo se completó el trabajo';
COMMENT ON COLUMN ordenes_trabajo.fecha_entrega IS 'Cuándo se entregó el vehículo';
COMMENT ON COLUMN ordenes_trabajo.kilometraje_ingreso IS 'Kilometraje al ingresar el vehículo';
COMMENT ON COLUMN ordenes_trabajo.kilometraje_salida IS 'Kilometraje al entregar el vehículo';
COMMENT ON COLUMN ordenes_trabajo.motivo_ingreso IS 'Motivo reportado por el cliente';
COMMENT ON COLUMN ordenes_trabajo.diagnostico_inicial IS 'Diagnóstico inicial del técnico';
COMMENT ON COLUMN ordenes_trabajo.diagnostico_final IS 'Diagnóstico final después del servicio';
COMMENT ON COLUMN ordenes_trabajo.requiere_autorizacion IS 'Si requiere autorización del cliente';
COMMENT ON COLUMN ordenes_trabajo.autorizada_cliente IS 'Cliente autorizó el trabajo';
COMMENT ON COLUMN ordenes_trabajo.fecha_autorizacion IS 'Cuándo autorizó el cliente';
COMMENT ON COLUMN ordenes_trabajo.total_mano_obra IS 'Total de mano de obra';
COMMENT ON COLUMN ordenes_trabajo.total_repuestos IS 'Total de repuestos y productos';
COMMENT ON COLUMN ordenes_trabajo.total_impuestos IS 'Total de impuestos';
COMMENT ON COLUMN ordenes_trabajo.total_descuentos IS 'Total de descuentos aplicados';
COMMENT ON COLUMN ordenes_trabajo.observaciones_tecnico IS 'Observaciones del técnico durante el trabajo';
COMMENT ON COLUMN ordenes_trabajo.recomendaciones IS 'Recomendaciones para el cliente';
COMMENT ON COLUMN ordenes_trabajo.observaciones_entrega IS 'Observaciones al entregar el vehículo';
COMMENT ON COLUMN ordenes_trabajo.revision_calidad IS 'Pasó revisión de calidad';
COMMENT ON COLUMN ordenes_trabajo.revisado_por IS 'Quién hizo la revisión de calidad';
COMMENT ON COLUMN ordenes_trabajo.garantia_dias IS 'Días de garantía del trabajo';
COMMENT ON COLUMN ordenes_trabajo.garantia_km IS 'Kilómetros de garantía del trabajo';

-- Tabla: constancia_reparacion
CREATE TABLE constancia_reparacion (
	orden_id UUID NOT NULL, 
	persona_autorizada_retiro VARCHAR(150), 
	direccion_autorizada_retiro VARCHAR(200), 
	telefono_autorizada_retiro VARCHAR(30), 
	inspeccion_5000 BOOLEAN, 
	inspeccion_10000 BOOLEAN, 
	inspeccion_15000 BOOLEAN, 
	entrega_repuestos BOOLEAN, 
	id UUID DEFAULT gen_random_uuid() NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (orden_id), 
	FOREIGN KEY(orden_id) REFERENCES ordenes_trabajo (id) ON DELETE CASCADE
);

COMMENT ON COLUMN constancia_reparacion.orden_id IS 'Orden de trabajo — una constancia por orden';
COMMENT ON COLUMN constancia_reparacion.entrega_repuestos IS 'Si se entregaron al cliente las piezas reemplazadas';

-- Tabla: control_calidad
CREATE TABLE control_calidad (
	orden_id UUID NOT NULL, 
	numero_incidentes_reportados INTEGER, 
	numero_incidentes_resueltos INTEGER, 
	requiere_retrabajo BOOLEAN, 
	trabajos_pendientes_inmediato TEXT, 
	trabajos_pendientes_de_ser_posible TEXT, 
	trabajos_pendientes_a_prever TEXT, 
	id UUID DEFAULT gen_random_uuid() NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (orden_id), 
	FOREIGN KEY(orden_id) REFERENCES ordenes_trabajo (id) ON DELETE CASCADE
);

COMMENT ON COLUMN control_calidad.orden_id IS 'Orden de trabajo — un control de calidad por orden';

-- Tabla: documento_firmas
CREATE TABLE documento_firmas (
	orden_id UUID NOT NULL, 
	tipo_documento VARCHAR(30) NOT NULL, 
	referencia_id UUID, 
	rol_firmante VARCHAR(20) NOT NULL, 
	nombre_firmante VARCHAR(150), 
	numero_identificacion VARCHAR(30), 
	ruta_archivo VARCHAR(500) NOT NULL, 
	id UUID DEFAULT gen_random_uuid() NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_documento_firma_rol UNIQUE (orden_id, tipo_documento, rol_firmante, referencia_id), 
	FOREIGN KEY(orden_id) REFERENCES ordenes_trabajo (id) ON DELETE CASCADE
);

COMMENT ON COLUMN documento_firmas.orden_id IS 'Orden de trabajo a la que pertenece esta firma';
COMMENT ON COLUMN documento_firmas.tipo_documento IS 'sintomas_solicitud | cotizacion';
COMMENT ON COLUMN documento_firmas.referencia_id IS 'PaqueteAplicado.id cuando tipo_documento=''paquete_reparacion''; NULL en los demás';
COMMENT ON COLUMN documento_firmas.rol_firmante IS 'asesor | cliente | jefe_taller';
COMMENT ON COLUMN documento_firmas.nombre_firmante IS 'Nombre de quien firmó, texto libre (opcional)';
COMMENT ON COLUMN documento_firmas.numero_identificacion IS 'C.C. de quien firmó (opcional)';
COMMENT ON COLUMN documento_firmas.ruta_archivo IS 'Ruta relativa dentro de UPLOAD_DIR al PNG de la firma';

-- Tabla: inventario_recepcion
CREATE TABLE inventario_recepcion (
	orden_id UUID NOT NULL, 
	nivel_combustible INTEGER, 
	rayones TEXT, 
	abolladuras TEXT, 
	vidrios TEXT, 
	llantas TEXT, 
	accesorios TEXT, 
	encendedor BOOLEAN, 
	cenicero BOOLEAN, 
	radio BOOLEAN, 
	parlantes BOOLEAN, 
	documentos BOOLEAN, 
	copas BOOLEAN, 
	espejos BOOLEAN, 
	gato BOOLEAN, 
	herramientas BOOLEAN, 
	tapetes BOOLEAN, 
	extintor BOOLEAN, 
	llanta_repuesto BOOLEAN, 
	manuales BOOLEAN, 
	llavero_llaves BOOLEAN, 
	tapacombustible BOOLEAN, 
	exploradoras BOOLEAN, 
	reloj BOOLEAN, 
	botiquin BOOLEAN, 
	llave_pernos BOOLEAN, 
	plumillas BOOLEAN, 
	triangulos BOOLEAN, 
	antena BOOLEAN, 
	porcentaje_desgaste_llantas INTEGER, 
	observaciones_generales TEXT, 
	recibido_por VARCHAR(100), 
	video_ruta VARCHAR(500), 
	id UUID DEFAULT gen_random_uuid() NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (orden_id), 
	FOREIGN KEY(orden_id) REFERENCES ordenes_trabajo (id) ON DELETE CASCADE
);

COMMENT ON COLUMN inventario_recepcion.orden_id IS 'Orden de trabajo (Llave ID) — un inventario por orden';
COMMENT ON COLUMN inventario_recepcion.nivel_combustible IS 'Nivel de combustible en porcentaje (0-100)';
COMMENT ON COLUMN inventario_recepcion.rayones IS 'Descripción de rayones existentes al ingresar';
COMMENT ON COLUMN inventario_recepcion.abolladuras IS 'Descripción de abolladuras existentes al ingresar';
COMMENT ON COLUMN inventario_recepcion.vidrios IS 'Estado de vidrios (rajados, opacos, etc.)';
COMMENT ON COLUMN inventario_recepcion.llantas IS 'Estado de llantas al ingreso';
COMMENT ON COLUMN inventario_recepcion.accesorios IS 'Lista de accesorios presentes: radio, gato, llanta de repuesto, etc. (legado, texto libre)';
COMMENT ON COLUMN inventario_recepcion.porcentaje_desgaste_llantas IS '% de desgaste de llantas reportado en el inventario (0-100)';
COMMENT ON COLUMN inventario_recepcion.observaciones_generales IS 'Observaciones adicionales del estado físico al recibir';
COMMENT ON COLUMN inventario_recepcion.recibido_por IS 'Nombre del asesor que realizó el inventario de recepción';
COMMENT ON COLUMN inventario_recepcion.video_ruta IS 'Ruta relativa (bajo UPLOAD_DIR) del video de recepción (máx. 100MB)';

-- Tabla: mano_obra_cotizada
CREATE TABLE mano_obra_cotizada (
	orden_id UUID NOT NULL, 
	operacion_id UUID, 
	descripcion TEXT, 
	valor_sugerido NUMERIC(10, 2), 
	valor_final_aplicado NUMERIC(10, 2) NOT NULL, 
	tiempo_horas NUMERIC(4, 2), 
	cotizado_por VARCHAR(100), 
	aprobado_cliente BOOLEAN, 
	id UUID DEFAULT gen_random_uuid() NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(orden_id) REFERENCES ordenes_trabajo (id) ON DELETE CASCADE, 
	FOREIGN KEY(operacion_id) REFERENCES catalogo_tempario (id) ON DELETE SET NULL
);

COMMENT ON COLUMN mano_obra_cotizada.orden_id IS 'Orden de trabajo (Llave ID) a la que pertenece esta mano de obra';
COMMENT ON COLUMN mano_obra_cotizada.operacion_id IS 'Operación del tempario usada como referencia (opcional)';
COMMENT ON COLUMN mano_obra_cotizada.descripcion IS 'Descripción libre de la operación cuando no viene del tempario';
COMMENT ON COLUMN mano_obra_cotizada.valor_sugerido IS 'Valor sugerido por el tempario al momento de cotizar';
COMMENT ON COLUMN mano_obra_cotizada.valor_final_aplicado IS 'Valor final que el jefe de taller decide aplicar (editable)';
COMMENT ON COLUMN mano_obra_cotizada.tiempo_horas IS 'Tiempo en horas asociado a esta mano de obra';
COMMENT ON COLUMN mano_obra_cotizada.cotizado_por IS 'Nombre del jefe de taller que realizó el costeo';
COMMENT ON COLUMN mano_obra_cotizada.aprobado_cliente IS 'None=pendiente, True=aprobado, False=rechazado por el cliente';

-- Tabla: orden_productos
CREATE TABLE orden_productos (
	orden_id UUID NOT NULL, 
	producto_id UUID NOT NULL, 
	cantidad NUMERIC(8, 2) NOT NULL, 
	precio_unitario NUMERIC(10, 2) NOT NULL, 
	costo_unitario NUMERIC(10, 2), 
	descuento_porcentaje NUMERIC(5, 2) NOT NULL, 
	reservado BOOLEAN NOT NULL, 
	despachado BOOLEAN NOT NULL, 
	aprobado_cliente BOOLEAN, 
	id UUID DEFAULT gen_random_uuid() NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(orden_id) REFERENCES ordenes_trabajo (id) ON DELETE CASCADE, 
	FOREIGN KEY(producto_id) REFERENCES productos (id) ON DELETE CASCADE
);

COMMENT ON COLUMN orden_productos.orden_id IS 'Orden de trabajo padre';
COMMENT ON COLUMN orden_productos.producto_id IS 'Producto utilizado';
COMMENT ON COLUMN orden_productos.cantidad IS 'Cantidad del producto utilizada';
COMMENT ON COLUMN orden_productos.precio_unitario IS 'Precio unitario al momento de la orden';
COMMENT ON COLUMN orden_productos.costo_unitario IS 'Costo unitario para cálculo de margen';
COMMENT ON COLUMN orden_productos.descuento_porcentaje IS 'Descuento aplicado en porcentaje';
COMMENT ON COLUMN orden_productos.reservado IS 'Producto reservado del inventario';
COMMENT ON COLUMN orden_productos.despachado IS 'Producto despachado del inventario';
COMMENT ON COLUMN orden_productos.aprobado_cliente IS 'None=pendiente, True=aprobado, False=rechazado por el cliente';

-- Tabla: orden_servicios
CREATE TABLE orden_servicios (
	orden_id UUID NOT NULL, 
	servicio_id UUID NOT NULL, 
	cantidad NUMERIC(8, 2) NOT NULL, 
	precio_unitario NUMERIC(10, 2) NOT NULL, 
	descuento_porcentaje NUMERIC(5, 2) NOT NULL, 
	tiempo_estimado NUMERIC(4, 2), 
	tiempo_real NUMERIC(4, 2), 
	estado VARCHAR(20) NOT NULL, 
	aprobado_cliente BOOLEAN, 
	id UUID DEFAULT gen_random_uuid() NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(orden_id) REFERENCES ordenes_trabajo (id) ON DELETE CASCADE, 
	FOREIGN KEY(servicio_id) REFERENCES servicios (id) ON DELETE CASCADE
);

COMMENT ON COLUMN orden_servicios.orden_id IS 'Orden de trabajo padre';
COMMENT ON COLUMN orden_servicios.servicio_id IS 'Servicio realizado';
COMMENT ON COLUMN orden_servicios.cantidad IS 'Cantidad (usualmente 1, pero puede ser horas)';
COMMENT ON COLUMN orden_servicios.precio_unitario IS 'Precio unitario del servicio al momento de la orden';
COMMENT ON COLUMN orden_servicios.descuento_porcentaje IS 'Descuento aplicado en porcentaje';
COMMENT ON COLUMN orden_servicios.tiempo_estimado IS 'Tiempo estimado en horas';
COMMENT ON COLUMN orden_servicios.tiempo_real IS 'Tiempo real empleado en horas';
COMMENT ON COLUMN orden_servicios.estado IS 'Estado: pendiente, en_proceso, completado';
COMMENT ON COLUMN orden_servicios.aprobado_cliente IS 'None=pendiente, True=aprobado, False=rechazado por el cliente';

-- Tabla: paquetes_aplicados
CREATE TABLE paquetes_aplicados (
	orden_id UUID NOT NULL, 
	paquete_id UUID, 
	paquete_nombre VARCHAR(150) NOT NULL, 
	paquete_codigo VARCHAR(30) NOT NULL, 
	id UUID DEFAULT gen_random_uuid() NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(orden_id) REFERENCES ordenes_trabajo (id) ON DELETE CASCADE, 
	FOREIGN KEY(paquete_id) REFERENCES paquetes_servicio (id) ON DELETE SET NULL
);

COMMENT ON COLUMN paquetes_aplicados.paquete_nombre IS 'Snapshot de PaqueteServicio.nombre al aplicar';
COMMENT ON COLUMN paquetes_aplicados.paquete_codigo IS 'Snapshot de PaqueteServicio.codigo al aplicar';

-- Tabla: pruebas_ruta
CREATE TABLE pruebas_ruta (
	orden_id UUID NOT NULL, 
	fecha_hora_inicial TIMESTAMP WITH TIME ZONE, 
	fecha_hora_final TIMESTAMP WITH TIME ZONE, 
	km_inicial INTEGER, 
	km_final INTEGER, 
	combustible_inicial INTEGER, 
	combustible_final INTEGER, 
	realizado_por VARCHAR(100), 
	terreno VARCHAR(100), 
	en_presencia_cliente BOOLEAN, 
	nombre_acompanante VARCHAR(150), 
	observaciones TEXT, 
	id UUID DEFAULT gen_random_uuid() NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(orden_id) REFERENCES ordenes_trabajo (id) ON DELETE CASCADE
);

COMMENT ON COLUMN pruebas_ruta.orden_id IS 'Orden de trabajo (Llave ID) a la que pertenece esta prueba';
COMMENT ON COLUMN pruebas_ruta.fecha_hora_inicial IS 'Inicio de la prueba de ruta';
COMMENT ON COLUMN pruebas_ruta.fecha_hora_final IS 'Fin de la prueba de ruta';
COMMENT ON COLUMN pruebas_ruta.combustible_inicial IS '% de combustible al iniciar (0-100)';
COMMENT ON COLUMN pruebas_ruta.combustible_final IS '% de combustible al finalizar (0-100)';
COMMENT ON COLUMN pruebas_ruta.realizado_por IS 'Nombre de quien realizó la prueba';
COMMENT ON COLUMN pruebas_ruta.terreno IS 'Tipo de terreno recorrido (urbano, carretera, etc.)';
COMMENT ON COLUMN pruebas_ruta.observaciones IS 'Observaciones técnicas de la prueba (texto libre, varias líneas)';

-- Tabla: sintomas_solicitudes
CREATE TABLE sintomas_solicitudes (
	orden_id UUID NOT NULL, 
	descripcion_problema TEXT NOT NULL, 
	tipo_registro VARCHAR(30) NOT NULL, 
	origen VARCHAR(20) NOT NULL, 
	categoria VARCHAR(50), 
	estado VARCHAR(20) NOT NULL, 
	notas_tecnico TEXT, 
	id UUID DEFAULT gen_random_uuid() NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(orden_id) REFERENCES ordenes_trabajo (id) ON DELETE CASCADE
);

COMMENT ON COLUMN sintomas_solicitudes.orden_id IS 'Orden de trabajo (Llave ID) a la que pertenece este síntoma';
COMMENT ON COLUMN sintomas_solicitudes.descripcion_problema IS 'Síntoma o solicitud tal como lo reporta el cliente';
COMMENT ON COLUMN sintomas_solicitudes.tipo_registro IS 'sintoma | operacion_solicitada';
COMMENT ON COLUMN sintomas_solicitudes.origen IS 'recepcion | inspeccion — RN-INS-002/003/004';
COMMENT ON COLUMN sintomas_solicitudes.categoria IS 'Categoría: mecanica, electrica, latoneria, mantenimiento, otro';
COMMENT ON COLUMN sintomas_solicitudes.estado IS 'Estado: reportado, verificado, descartado';
COMMENT ON COLUMN sintomas_solicitudes.notas_tecnico IS 'Notas del técnico sobre este síntoma específico';

-- Tabla: tokens_acceso_cliente
CREATE TABLE tokens_acceso_cliente (
	token VARCHAR(64) NOT NULL, 
	orden_id UUID NOT NULL, 
	fecha_expiracion TIMESTAMP WITH TIME ZONE NOT NULL, 
	fecha_confirmacion TIMESTAMP WITH TIME ZONE, 
	id UUID DEFAULT gen_random_uuid() NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(orden_id) REFERENCES ordenes_trabajo (id) ON DELETE CASCADE
);

COMMENT ON COLUMN tokens_acceso_cliente.token IS 'Secreto de acceso — generado con secrets.token_urlsafe, no es el id';
COMMENT ON COLUMN tokens_acceso_cliente.orden_id IS 'Orden de trabajo (cotización) a la que da acceso este token';
COMMENT ON COLUMN tokens_acceso_cliente.fecha_expiracion IS 'Después de esta fecha el token deja de ser válido';
COMMENT ON COLUMN tokens_acceso_cliente.fecha_confirmacion IS 'Cuándo el cliente envió sus aprobaciones — None si aún no respondió';

-- Tabla: control_calidad_items
CREATE TABLE control_calidad_items (
	control_calidad_id UUID NOT NULL, 
	grupo VARCHAR(20) NOT NULL, 
	item VARCHAR(50) NOT NULL, 
	resultado VARCHAR(3), 
	id UUID DEFAULT gen_random_uuid() NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(control_calidad_id) REFERENCES control_calidad (id) ON DELETE CASCADE
);

COMMENT ON COLUMN control_calidad_items.grupo IS 'instrumentos | luces | puertas | prueba_ruta';
COMMENT ON COLUMN control_calidad_items.item IS 'Clave canónica del ítem — ver ITEMS_CONTROL_CALIDAD';
COMMENT ON COLUMN control_calidad_items.resultado IS 'ok | mal — None si no se revisó';

-- Tabla: inventario_danos
CREATE TABLE inventario_danos (
	inventario_id UUID NOT NULL, 
	zona VARCHAR(20) NOT NULL, 
	codigo VARCHAR(1) NOT NULL, 
	descripcion TEXT, 
	id UUID DEFAULT gen_random_uuid() NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(inventario_id) REFERENCES inventario_recepcion (id) ON DELETE CASCADE
);

COMMENT ON COLUMN inventario_danos.inventario_id IS 'Inventario de recepción al que pertenece este daño';
COMMENT ON COLUMN inventario_danos.zona IS 'izquierda | superior | derecha | trasera | frontal';
COMMENT ON COLUMN inventario_danos.codigo IS 'R=Rayado S=Sumido C=Corroído M=Manchado D=Descolorido P=Partido';
COMMENT ON COLUMN inventario_danos.descripcion IS 'Detalle libre de qué/dónde exactamente (opcional)';

-- Tabla: inventario_fotos_generales
CREATE TABLE inventario_fotos_generales (
	inventario_id UUID NOT NULL, 
	ruta_archivo VARCHAR(500) NOT NULL, 
	id UUID DEFAULT gen_random_uuid() NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(inventario_id) REFERENCES inventario_recepcion (id) ON DELETE CASCADE
);

COMMENT ON COLUMN inventario_fotos_generales.inventario_id IS 'Inventario de recepción al que pertenece esta foto';
COMMENT ON COLUMN inventario_fotos_generales.ruta_archivo IS 'Ruta relativa (bajo UPLOAD_DIR) del archivo de foto';

-- Tabla: inventario_zonas
CREATE TABLE inventario_zonas (
	inventario_id UUID NOT NULL, 
	zona VARCHAR(20) NOT NULL, 
	id UUID DEFAULT gen_random_uuid() NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_inventario_zona UNIQUE (inventario_id, zona), 
	FOREIGN KEY(inventario_id) REFERENCES inventario_recepcion (id) ON DELETE CASCADE
);

COMMENT ON COLUMN inventario_zonas.inventario_id IS 'Inventario de recepción al que pertenece esta zona';
COMMENT ON COLUMN inventario_zonas.zona IS 'izquierda | superior | derecha | trasera | frontal';

-- Tabla: paquete_aplicado_items
CREATE TABLE paquete_aplicado_items (
	paquete_aplicado_id UUID NOT NULL, 
	catalogo_item_id UUID, 
	codigo VARCHAR(50), 
	descripcion TEXT NOT NULL, 
	tipo_formato VARCHAR(20) NOT NULL, 
	completado BOOLEAN NOT NULL, 
	id UUID DEFAULT gen_random_uuid() NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(paquete_aplicado_id) REFERENCES paquetes_aplicados (id) ON DELETE CASCADE, 
	FOREIGN KEY(catalogo_item_id) REFERENCES catalogo_items (id) ON DELETE SET NULL
);

COMMENT ON COLUMN paquete_aplicado_items.codigo IS 'Snapshot de CatalogoItem.codigo_proveedor';
COMMENT ON COLUMN paquete_aplicado_items.descripcion IS 'Snapshot de CatalogoItem.descripcion';
COMMENT ON COLUMN paquete_aplicado_items.tipo_formato IS 'referencia (repuesto/consumible) | operacion (mano_de_obra)';
COMMENT ON COLUMN paquete_aplicado_items.completado IS 'Casilla OK marcada por el técnico';

-- Tabla: inventario_zona_fotos
CREATE TABLE inventario_zona_fotos (
	inventario_zona_id UUID NOT NULL, 
	ruta_archivo VARCHAR(500) NOT NULL, 
	id UUID DEFAULT gen_random_uuid() NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(inventario_zona_id) REFERENCES inventario_zonas (id) ON DELETE CASCADE
);

COMMENT ON COLUMN inventario_zona_fotos.inventario_zona_id IS 'Zona a la que pertenece esta foto';
COMMENT ON COLUMN inventario_zona_fotos.ruta_archivo IS 'Ruta relativa (bajo UPLOAD_DIR) del archivo de foto';
