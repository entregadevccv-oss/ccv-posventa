"""
scripts/seed_data.py

WHY: Poblar tablas del taller con datos de prueba realistas para desarrollo
     y demostración del frontend + flujos n8n.

Uso:
  python scripts/seed_data.py          # Solo datos faltantes
  python scripts/seed_data.py --force  # Re-crear todos los datos
"""

import sqlite3
import uuid
from pathlib import Path

DB_PATH = Path(__file__).parent.parent / "taller.db"


def get_uuid():
    # WHY: Usar hex (sin guiones) para compatibilidad con SQLAlchemy UUID(as_uuid=True) en SQLite
    return uuid.uuid4().hex


SERVICIOS = [
    ("SRV-001", "Cambio de aceite y filtro", "Drenado de aceite viejo, remplazo de filtro y carga de aceite nuevo 5W-30", "Mecánica", 45000, 1.0, "bajo", True),
    ("SRV-002", "Alineación y balanceo", "Alineación de dirección computarizada y balanceo de las 4 ruedas", "Suspensión", 60000, 1.5, "medio", False),
    ("SRV-003", "Cambio de pastillas de freno", "Remplazo de pastillas delanteras y traseras con verificación de discos", "Frenos", 85000, 2.0, "medio", False),
    ("SRV-004", "Revisión general 30.000 km", "Inspección completa de fluidos, filtros, frenos, suspensión y electricidad", "Mantenimiento", 120000, 3.0, "alto", True),
    ("SRV-005", "Cambio de batería", "Prueba de carga, retiro de batería vieja e instalación de nueva", "Eléctrico", 25000, 0.5, "bajo", False),
    ("SRV-006", "Cambio de correa de distribución", "Remplazo de correa, tensores y bomba de agua preventiva", "Motor", 350000, 5.0, "especializado", True),
    ("SRV-007", "Diagnóstico computarizado", "Escaneo OBD-II completo con lectura y borrado de códigos de falla", "Diagnóstico", 35000, 0.5, "bajo", False),
    ("SRV-008", "Cambio de bujías", "Remplazo de bujías y revisión del sistema de encendido", "Motor", 55000, 1.0, "medio", False),
    ("SRV-009", "Recarga de aire acondicionado", "Vacío del sistema, recarga de gas R134a y prueba de funcionamiento", "Climatización", 90000, 1.5, "medio", False),
    ("SRV-010", "Cambio de aceite de caja", "Drenado y remplazo de aceite de caja automática o manual", "Transmisión", 75000, 1.5, "medio", True),
]

EMPLEADOS = [
    ("EMP-001", "12345678", "Carlos Rodríguez", "tecnico senior", "Motor, transmisión, diagnóstico computarizado"),
    ("EMP-002", "23456789", "Andrés Martínez", "tecnico", "Frenos, suspensión, alineación"),
    ("EMP-003", "34567890", "Luis García", "mecanico", "Motor, correa de distribución, general"),
    ("EMP-004", "45678901", "Pedro Sánchez", "electricista", "Sistema eléctrico, baterías, encendido"),
    ("EMP-005", "56789012", "Jorge López", "pintor", "Latonería y pintura automotriz"),
    ("EMP-006", "67890123", "Miguel Torres", "tecnico", "Aire acondicionado, climatización"),
    ("EMP-007", "78901234", "Roberto Díaz", "asesor", "Atención al cliente, cotizaciones"),
    ("EMP-008", "89012345", "Fernando Herrera", "tecnico senior", "Diagnóstico eléctrico, inyección"),
]

PROVEEDORES = [
    ("PROV-001", "Autopartes Colombia S.A.", "repuestos", "900123456-7", "3101234567", "contacto@autopartes.co", "Calle 45 #12-34, Bogotá", "repuestos", 4),
    ("PROV-002", "Lubricantes del Valle", "repuestos", "900234567-8", "3202345678", "ventas@lubricantes.co", "Carrera 8 #56-78, Cali", "lubricantes", 5),
    ("PROV-003", "Frenos y Suspensión Ltda.", "repuestos", "900345678-9", "3153456789", "info@frenos.co", "Avenida 68 #23-45, Medellín", "frenos", 4),
    ("PROV-004", "Electro Auto S.A.S.", "repuestos", "900456789-0", "3004567890", "ventas@electroauto.co", "Calle 100 #15-30, Bogotá", "eléctrico", 3),
    ("PROV-005", "Servicios Generales Automotrices", "servicios", "900567890-1", "3165678901", "contacto@servgen.co", "Zona Industrial, Barranquilla", "servicios", 4),
    ("PROV-006", "Pinturas Automotrices Premium", "ambos", "900678901-2", "3186789012", "ventas@pintpremium.co", "Carrera 30 #45-67, Bucaramanga", "pintura", 5),
]

# WHY: Catálogos base de Fase 1 CTI (Cliente) — ver docs/CTI_Implementacion_Escenarios.md
TIPOS_PERSONA = [
    ("natural", "Persona Natural"),
    ("juridica", "Persona Jurídica"),
]

# WHY: (codigo, nombre, [codigos de tipo_persona validos]) — RN-CLI-001:
#      Jurídica solo NIT; Natural CC o CE.
TIPOS_IDENTIFICACION = [
    ("CC", "Cédula de Ciudadanía", ["natural"]),
    ("CE", "Cédula de Extranjería", ["natural"]),
    ("NIT", "NIT", ["juridica"]),
]

# WHY: Departamentos/ciudades principales — no es el DIVIPOLA completo,
#      solo lo necesario para probar el filtro en cascada (RN-CLI-005).
DEPARTAMENTOS_CIUDADES = {
    "Bogotá D.C.": ["Bogotá"],
    "Antioquia": ["Medellín", "Envigado", "Itagüí"],
    "Valle del Cauca": ["Cali", "Palmira"],
    "Atlántico": ["Barranquilla", "Soledad"],
    "Santander": ["Bucaramanga"],
    "Cundinamarca": ["Soacha", "Chía"],
}

# WHY: Clientes con teléfonos reales (+57) para que los flujos n8n de WhatsApp funcionen.
# numero_identificacion, razon_social, telefono (10 dígitos, sin indicativo), email, direccion, ciudad
CLIENTES = [
    ("12345678", "Juan Pérez", "3001234567", "juan.perez@email.com", "Calle 10 #20-30, Bogotá", "Bogotá"),
    ("87654321", "María García", "3109876543", "maria.garcia@email.com", "Carrera 15 #45-67, Bogotá", "Bogotá"),
    ("11223344", "Carlos López", "3201122334", "carlos.lopez@email.com", "Avenida 68 #12-34, Medellín", "Medellín"),
    ("44332211", "Ana Rodríguez", "3154433221", "ana.rodriguez@email.com", "Calle 80 #56-78, Cali", "Cali"),
    ("55667788", "Pedro Martínez", "3005566778", "pedro.martinez@email.com", "Carrera 7 #90-12, Barranquilla", "Barranquilla"),
]

# WHY: Catálogos de Fase 2 CTI (Vehículo) — creados al vuelo en producción,
#      pero sembrados aquí de una vez para tener datos de demo consistentes.
MARCAS_LINEAS = [
    # marca, linea
    ("Toyota", "Corolla"),
    ("Mazda", "3"),
    ("Chevrolet", "Tracker"),
    ("Ford", "Ranger"),
    ("Nissan", "Sentra"),
    ("Hyundai", "Tucson"),
    ("Kia", "Sportage"),
    ("Volkswagen", "Gol"),
]
COLORES = ["Blanco", "Gris", "Negro", "Azul", "Rojo", "Plata"]

# WHY: Catálogo de Fase 3 CTI (Recepción) — tipos de relación de un tercero
#      con el vehículo, solo relevante si tipo_ingreso='siniestro'.
TIPOS_RELACION = [
    ("conductor", "Conductor"),
    ("asegurado", "Asegurado"),
    ("tercero_afectado", "Tercero Afectado"),
]

# WHY: Aseguradora de ejemplo con convenio, para probar el flujo de siniestro
ASEGURADORAS = [
    ("Seguros Bolívar", "860002964-1", True),
]

# WHY: Vehículos distribuidos entre los clientes
VEHICULOS = [
    # cliente_idx, patente, marca, linea, año, color, combustible, kilometraje, vin, motor, clase_vehiculo, tipo_carroceria
    (0, "ABC123", "Toyota", "Corolla", 2020, "Blanco", "gasolina", 45000, "1HGCM82633A123456", "MTR-0001", "automovil", "sedan"),
    (0, "DEF456", "Mazda", "3", 2022, "Gris", "gasolina", 18000, "3N1AB7AP8HL678901", "MTR-0002", "automovil", "hatchback"),
    (1, "GHI789", "Chevrolet", "Tracker", 2021, "Negro", "gasolina", 32000, "9BWZZZ377VT234567", "MTR-0003", "camioneta", "suv"),
    (2, "JKL012", "Ford", "Ranger", 2019, "Azul", "diesel", 78000, "1FTFW1ET5DFB45678", "MTR-0004", "camioneta", "pickup"),
    (2, "MNO345", "Nissan", "Sentra", 2023, "Rojo", "gasolina", 12000, "3N1AB7AP1JL789012", "MTR-0005", "automovil", "sedan"),
    (3, "PQR678", "Hyundai", "Tucson", 2020, "Plata", "gasolina", 55000, "KMHJ281CBHU345678", "MTR-0006", "camioneta", "suv"),
    (4, "STU901", "Kia", "Sportage", 2022, "Blanco", "diesel", 28000, "KNDPMCAC1G7890123", "MTR-0007", "camioneta", "suv"),
    (4, "VWX234", "Volkswagen", "Gol", 2018, "Gris", "gasolina", 95000, "WVWZZZ1JZXW456789", "MTR-0008", "automovil", "hatchback"),
]

# WHY: Productos de repuestos — algunos con stock bajo para disparar alertas de inventario
PRODUCTOS = [
    # linea, tipo, descripcion, codigo_prov, unidad, precio_compra, precio_venta, stock, stock_min, stock_max, categoria, marca
    ("Lubricantes", "Aceite", "Aceite motor sintético 5W-30 1L", "LUB-001", "litros", 18000, 28000, 45, 20, 100, "Lubricantes", "Mobil"),
    ("Lubricantes", "Aceite", "Aceite motor sintético 10W-40 1L", "LUB-002", "litros", 15000, 24000, 8, 20, 100, "Lubricantes", "Castrol"),
    ("Lubricantes", "Filtro", "Filtro de aceite universal", "FIL-001", "unidades", 8000, 15000, 35, 15, 80, "Filtros", "Mann"),
    ("Frenos", "Pastilla", "Pastillas de freno delanteras Toyota", "FRE-001", "pares", 25000, 45000, 12, 10, 50, "Frenos", "Brembo"),
    ("Frenos", "Pastilla", "Pastillas de freno traseras universal", "FRE-002", "pares", 20000, 38000, 3, 10, 50, "Frenos", "Brembo"),
    ("Frenos", "Disco", "Disco de freno delantero ventilado", "FRE-003", "unidades", 35000, 65000, 6, 8, 30, "Frenos", "Bosch"),
    ("Eléctrico", "Batería", "Batería 12V 60Ah", "ELE-001", "unidades", 85000, 135000, 10, 5, 25, "Eléctrico", "Bosch"),
    ("Eléctrico", "Batería", "Batería 12V 75Ah", "ELE-002", "unidades", 110000, 170000, 2, 5, 25, "Eléctrico", "Interstate"),
    ("Eléctrico", "Bujía", "Bujía iridio estándar", "ELE-003", "unidades", 8000, 15000, 60, 30, 120, "Eléctrico", "NGK"),
    ("Motor", "Correa", "Correa de distribución kit completo", "MOT-001", "unidades", 85000, 150000, 4, 5, 20, "Motor", "Gates"),
    ("Motor", "Filtro", "Filtro de aire universal", "MOT-002", "unidades", 12000, 22000, 0, 10, 60, "Filtros", "K&N"),
    ("Climatización", "Gas", "Gas R134a para AC 1kg", "CLI-001", "kg", 25000, 42000, 15, 8, 40, "Climatización", "DuPont"),
]


def seed(force=False):
    if not DB_PATH.exists():
        print(f"Error: No se encontró la base de datos en {DB_PATH}")
        return

    conn = sqlite3.connect(str(DB_PATH))
    cursor = conn.cursor()

    from datetime import datetime, timedelta
    now = datetime.now().isoformat()

    # ── Catálogos base (servicios, empleados, proveedores) ──

    cursor.execute("SELECT COUNT(*) FROM servicios")
    srv_count = cursor.fetchone()[0]
    cursor.execute("SELECT COUNT(*) FROM empleados")
    emp_count = cursor.fetchone()[0]
    cursor.execute("SELECT COUNT(*) FROM proveedores")
    prov_count = cursor.fetchone()[0]

    if srv_count == 0:
        for s in SERVICIOS:
            cursor.execute(
                "INSERT INTO servicios (id, codigo_servicio, nombre, descripcion, categoria, precio_mano_obra, tiempo_estimado_horas, nivel_complejidad, es_mantenimiento_preventivo, activo, precio_por_hora, requiere_cita, disponible_walk_in, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 1, 0, 1, 0, ?, ?)",
                (get_uuid(), s[0], s[1], s[2], s[3], s[4], s[5], s[6], s[7], now, now)
            )
        print(f"  Insertados {len(SERVICIOS)} servicios")
    else:
        print(f"  Servicios ya existen ({srv_count})")

    if emp_count == 0:
        for e in EMPLEADOS:
            cursor.execute(
                "INSERT INTO empleados (id, codigo_empleado, cedula, nombre_completo, cargo, especialidades, fecha_ingreso, activo, puede_recibir_ordenes, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, '2024-01-15', 1, 1, ?, ?)",
                (get_uuid(), e[0], e[1], e[2], e[3], e[4], now, now)
            )
        print(f"  Insertados {len(EMPLEADOS)} empleados")
    else:
        print(f"  Empleados ya existen ({emp_count})")

    if prov_count == 0:
        for p in PROVEEDORES:
            cursor.execute(
                "INSERT INTO proveedores (id, codigo_proveedor, razon_social, tipo_proveedor, identificacion_tributaria, telefono, email, direccion, contacto, calificacion, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (get_uuid(), p[0], p[1], p[2], p[3], p[4], p[5], p[6], p[7], p[8], now, now)
            )
        print(f"  Insertados {len(PROVEEDORES)} proveedores")
    else:
        print(f"  Proveedores ya existen ({prov_count})")

    # ── Catálogos de Fase 1 CTI (Cliente): TipoPersona/TipoIdentificacion/Departamento/Ciudad ──

    cursor.execute("SELECT COUNT(*) FROM tipos_persona")
    tipo_persona_count = cursor.fetchone()[0]

    if tipo_persona_count == 0:
        for codigo, nombre in TIPOS_PERSONA:
            cursor.execute(
                "INSERT INTO tipos_persona (id, codigo, nombre, created_at, updated_at) VALUES (?, ?, ?, ?, ?)",
                (get_uuid(), codigo, nombre, now, now)
            )

        tipo_persona_ids = {}
        cursor.execute("SELECT id, codigo FROM tipos_persona")
        for tid, codigo in cursor.fetchall():
            tipo_persona_ids[codigo] = tid

        for codigo, nombre, tipos_persona_validos in TIPOS_IDENTIFICACION:
            tiid = get_uuid()
            cursor.execute(
                "INSERT INTO tipos_identificacion (id, codigo, nombre, created_at, updated_at) VALUES (?, ?, ?, ?, ?)",
                (tiid, codigo, nombre, now, now)
            )
            for tp_codigo in tipos_persona_validos:
                cursor.execute(
                    "INSERT INTO tipo_identificacion_tipo_persona (tipo_identificacion_id, tipo_persona_id) VALUES (?, ?)",
                    (tiid, tipo_persona_ids[tp_codigo])
                )

        for dep_nombre, ciudades in DEPARTAMENTOS_CIUDADES.items():
            did = get_uuid()
            cursor.execute(
                "INSERT INTO departamentos (id, nombre, created_at, updated_at) VALUES (?, ?, ?, ?)",
                (did, dep_nombre, now, now)
            )
            for ciudad_nombre in ciudades:
                cursor.execute(
                    "INSERT INTO ciudades (id, nombre, departamento_id, created_at, updated_at) VALUES (?, ?, ?, ?, ?)",
                    (get_uuid(), ciudad_nombre, did, now, now)
                )

        print(f"  Insertados catálogos Fase 1: {len(TIPOS_PERSONA)} tipos de persona, "
              f"{len(TIPOS_IDENTIFICACION)} tipos de identificación, "
              f"{len(DEPARTAMENTOS_CIUDADES)} departamentos")
    else:
        print(f"  Catálogos Fase 1 ya existen ({tipo_persona_count} tipos de persona)")

    # ── Catálogos de Fase 2 CTI (Vehículo): Marca/Linea/Color ──

    cursor.execute("SELECT COUNT(*) FROM marcas")
    marca_count = cursor.fetchone()[0]

    if marca_count == 0:
        marca_ids = {}
        for marca_nombre, linea_nombre in MARCAS_LINEAS:
            if marca_nombre not in marca_ids:
                mid = get_uuid()
                marca_ids[marca_nombre] = mid
                cursor.execute(
                    "INSERT INTO marcas (id, nombre, created_at, updated_at) VALUES (?, ?, ?, ?)",
                    (mid, marca_nombre, now, now)
                )
            cursor.execute(
                "INSERT INTO lineas (id, nombre, marca_id, created_at, updated_at) VALUES (?, ?, ?, ?, ?)",
                (get_uuid(), linea_nombre, marca_ids[marca_nombre], now, now)
            )

        for color_nombre in COLORES:
            cursor.execute(
                "INSERT INTO colores (id, nombre, created_at, updated_at) VALUES (?, ?, ?, ?)",
                (get_uuid(), color_nombre, now, now)
            )

        print(f"  Insertados catálogos Fase 2: {len(marca_ids)} marcas, "
              f"{len(MARCAS_LINEAS)} líneas, {len(COLORES)} colores")
    else:
        print(f"  Catálogos Fase 2 ya existen ({marca_count} marcas)")

    # ── Catálogos de Fase 3 CTI (Recepción): TipoRelacion / Aseguradora ──

    cursor.execute("SELECT COUNT(*) FROM tipos_relacion")
    tipo_relacion_count = cursor.fetchone()[0]

    if tipo_relacion_count == 0:
        for codigo, nombre in TIPOS_RELACION:
            cursor.execute(
                "INSERT INTO tipos_relacion (id, codigo, nombre, created_at, updated_at) VALUES (?, ?, ?, ?, ?)",
                (get_uuid(), codigo, nombre, now, now)
            )
        for nombre, nit, tiene_convenio in ASEGURADORAS:
            cursor.execute(
                "INSERT INTO aseguradoras (id, nombre, nit, tiene_convenio, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?)",
                (get_uuid(), nombre, nit, int(tiene_convenio), now, now)
            )
        print(f"  Insertados catálogos Fase 3: {len(TIPOS_RELACION)} tipos de relación, "
              f"{len(ASEGURADORAS)} aseguradoras")
    else:
        print(f"  Catálogos Fase 3 ya existen ({tipo_relacion_count} tipos de relación)")

    # ── Datos de negocio (clientes, vehículos, productos, citas, órdenes) ──

    cursor.execute("SELECT COUNT(*) FROM clientes")
    cli_count = cursor.fetchone()[0]

    cliente_ids = []
    vehiculo_ids = []

    if cli_count == 0 or force:
        if force and cli_count > 0:
            cursor.execute("DELETE FROM ordenes_trabajo")
            cursor.execute("DELETE FROM citas")
            cursor.execute("DELETE FROM vehiculos")
            cursor.execute("DELETE FROM clientes")
            cursor.execute("DELETE FROM productos")
            print("  Datos de negocio anteriores eliminados (force)")

        # Clientes (Fase 1 CTI): todos Persona Natural con CC para el seed de demo
        cursor.execute("SELECT id FROM tipos_persona WHERE codigo = 'natural'")
        tipo_persona_natural_id = cursor.fetchone()[0]
        cursor.execute("SELECT id FROM tipos_identificacion WHERE codigo = 'CC'")
        tipo_identificacion_cc_id = cursor.fetchone()[0]

        for c in CLIENTES:
            cid = get_uuid()
            cliente_ids.append(cid)
            numero_identificacion, razon_social, telefono, email, direccion, ciudad_nombre = c
            cursor.execute("SELECT id, departamento_id FROM ciudades WHERE nombre = ?", (ciudad_nombre,))
            ciudad_id, departamento_id = cursor.fetchone()
            cursor.execute(
                "INSERT INTO clientes (id, tipo_persona_id, tipo_identificacion_id, numero_identificacion, "
                "razon_social, direccion, departamento_id, ciudad_id, indicativo_telefono, telefono, email, created_at, updated_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (cid, tipo_persona_natural_id, tipo_identificacion_cc_id, numero_identificacion,
                 razon_social, direccion, departamento_id, ciudad_id, "+57", telefono, email, now, now)
            )
        print(f"  Insertados {len(CLIENTES)} clientes")

        # Vehículos (Fase 2 CTI): marca/línea/color resueltos contra los catálogos ya sembrados
        for v in VEHICULOS:
            (cliente_idx, patente, marca_nombre, linea_nombre, anio, color_nombre,
             combustible, kilometraje, vin, motor, clase_vehiculo, tipo_carroceria) = v

            cursor.execute("SELECT id FROM marcas WHERE nombre = ?", (marca_nombre,))
            marca_id = cursor.fetchone()[0]
            cursor.execute(
                "SELECT id FROM lineas WHERE nombre = ? AND marca_id = ?", (linea_nombre, marca_id)
            )
            linea_id = cursor.fetchone()[0]
            cursor.execute("SELECT id FROM colores WHERE nombre = ?", (color_nombre,))
            color_id = cursor.fetchone()[0]

            vid = get_uuid()
            vehiculo_ids.append(vid)
            cursor.execute(
                "INSERT INTO vehiculos (id, cliente_id, patente, vin, motor, marca_id, linea_id, color_id, "
                "\"a\u00f1o\", clase_vehiculo, tipo_carroceria, combustible, kilometraje, estado, created_at, updated_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'activo', ?, ?)",
                (vid, cliente_ids[cliente_idx], patente, vin, motor, marca_id, linea_id, color_id,
                 anio, clase_vehiculo, tipo_carroceria, combustible, kilometraje, now, now)
            )
        print(f"  Insertados {len(VEHICULOS)} vehículos")

        # Productos
        for p in PRODUCTOS:
            cursor.execute(
                "INSERT INTO productos (id, linea_producto, tipo_producto, descripcion, codigo_proveedor, unidad_medida, precio_compra, precio_venta, stock_actual, stock_minimo, stock_maximo, categoria, marca, afecto_impuesto, almacenable, control_stock, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, 1, 1, ?, ?)",
                (get_uuid(), p[0], p[1], p[2], p[3], p[4], p[5], p[6], p[7], p[8], p[9], p[10], p[11], now, now)
            )
        print(f"  Insertados {len(PRODUCTOS)} productos")

        # Obtener IDs de servicios y empleados para citas/órdenes
        cursor.execute("SELECT id FROM servicios ORDER BY codigo_servicio")
        srv_ids = [r[0] for r in cursor.fetchall()]
        cursor.execute("SELECT id FROM empleados WHERE cargo LIKE '%tecnico%' OR cargo LIKE '%mecanico%' ORDER BY codigo_empleado")
        emp_ids = [r[0] for r in cursor.fetchall()]
        # WHY: RN-REC — asesor_posventa_id es obligatorio en toda orden (Fase 3 CTI)
        cursor.execute("SELECT id FROM empleados WHERE cargo LIKE '%asesor%' ORDER BY codigo_empleado LIMIT 1")
        asesor_row = cursor.fetchone()
        asesor_id = asesor_row[0] if asesor_row else emp_ids[0]

        manana = (datetime.now() + timedelta(days=1)).replace(hour=10, minute=0, second=0, microsecond=0)
        pasado = (datetime.now() + timedelta(days=2)).replace(hour=14, minute=0, second=0, microsecond=0)
        hoy_9am = datetime.now().replace(hour=9, minute=0, second=0, microsecond=0)
        hoy_2pm = datetime.now().replace(hour=14, minute=0, second=0, microsecond=0)

        # Citas: distintos estados y fechas
        citas_data = [
            # cliente_idx, vehiculo_idx, srv_idx, emp_idx, fecha, duracion, estado, motivo
            (0, 0, 0, 0, manana, 1.0, "confirmada", "Cambio de aceite y filtro regular"),
            (0, 1, 2, 1, manana, 2.0, "agendada", "Las pastillas de freno están chirriando"),
            (1, 2, 1, 1, pasado, 1.5, "confirmada", "Alineación después de cambio de llantas"),
            (2, 3, 3, 2, pasado, 3.0, "agendada", "Revisión general antes de viaje largo"),
            (3, 5, 8, 4, manana, 1.5, "confirmada", "El aire acondicionado no enfría bien"),
            (4, 6, 0, 0, hoy_9am, 1.0, "completada", "Cambio de aceite preventivo"),
            (2, 4, 4, 2, hoy_2pm, 0.5, "cancelada", "Cancelada por el cliente - reprogramar"),
        ]

        cita_ids = []
        for cd in citas_data:
            cid = get_uuid()
            cita_ids.append(cd)  # store reference
            confirmada = cd[6] == "confirmada"
            fecha_conf = now if confirmada else None
            cursor.execute(
                "INSERT INTO citas (id, cliente_id, vehiculo_id, servicio_id, tecnico_id, fecha_hora, duracion_estimada_horas, estado, motivo_consulta, confirmada_cliente, fecha_confirmacion, recordatorio_enviado, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?, ?)",
                (cid, cliente_ids[cd[0]], vehiculo_ids[cd[1]], srv_ids[cd[2]], emp_ids[cd[3]], cd[4].isoformat(), cd[5], cd[6], cd[7], int(confirmada), fecha_conf, now, now)
            )
        print(f"  Insertadas {len(citas_data)} citas")

        # Órdenes de trabajo: distintos estados de la máquina oficial CTI (sección 6)
        ordenes_data = [
            # cliente_idx, vehiculo_idx, srv_idx, emp_idx, estado, motivo, km_ingreso, total_mano, total_rep
            (4, 6, 0, 0, "cerrada", "Cambio de aceite preventivo", 28000, 45000, 28000),
            (0, 0, 2, 1, "en_reparacion", "Cambio de pastillas de freno delanteras", 45000, 85000, 45000),
            (2, 3, 3, 2, "abierta", "Revisión general 30.000 km", 78000, 120000, 0),
            (1, 2, 1, 1, "pendiente_aprobacion", "Alineación + cambio de discos", 32000, 60000, 65000),
            (3, 5, 8, 4, "lista_entrega", "Recarga de AC completada", 55000, 90000, 42000),
        ]

        # WHY: Estados en los que ya se inicio la reparacion / se completo / se entrego,
        #      segun la maquina de estados oficial CTI (abierta -> ... -> en_reparacion -> ... -> cerrada).
        ESTADOS_EN_REPARACION_O_DESPUES = {
            "en_reparacion", "pendiente_repuestos", "control_calidad",
            "lista_entrega", "entregada", "cerrada",
        }
        ESTADOS_COMPLETADOS = {"lista_entrega", "entregada", "cerrada"}
        ESTADOS_ENTREGADOS = {"entregada", "cerrada"}
        ESTADOS_REQUIEREN_AUTORIZACION = {
            "pendiente_aprobacion", "aprobada", "en_reparacion", "pendiente_repuestos",
            "control_calidad", "lista_entrega", "entregada", "cerrada",
        }
        ESTADOS_AUTORIZADOS = {
            "aprobada", "en_reparacion", "pendiente_repuestos",
            "control_calidad", "lista_entrega", "entregada", "cerrada",
        }

        # RN-REC: vencimientos de SOAT/tecnomecánica al momento de la recepción
        soat_vigente = (datetime.now() + timedelta(days=180)).isoformat()
        tecno_vigente = (datetime.now() + timedelta(days=90)).isoformat()

        for i, od in enumerate(ordenes_data, 1):
            oid = get_uuid()
            numero = f"OT-2026-{i:04d}"
            estado = od[4]
            fecha_inicio = now if estado in ESTADOS_EN_REPARACION_O_DESPUES else None
            fecha_completada = now if estado in ESTADOS_COMPLETADOS else None
            fecha_entrega = now if estado in ESTADOS_ENTREGADOS else None
            requiere_autorizacion = int(estado in ESTADOS_REQUIEREN_AUTORIZACION)
            autorizada_cliente = int(estado in ESTADOS_AUTORIZADOS)
            cursor.execute(
                "INSERT INTO ordenes_trabajo (id, numero_orden, cliente_id, vehiculo_id, tecnico_id, "
                "asesor_posventa_id, fecha_vencimiento_soat, fecha_vencimiento_tecnomecanica, tipo_ingreso, "
                "estado, fecha_inicio, fecha_completada, fecha_entrega, kilometraje_ingreso, motivo_ingreso, "
                "diagnostico_inicial, total_mano_obra, total_repuestos, total_impuestos, total_descuentos, "
                "requiere_autorizacion, autorizada_cliente, revision_calidad, created_at, updated_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'normal', ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, 0, ?, ?, 0, ?, ?)",
                (oid, numero, cliente_ids[od[0]], vehiculo_ids[od[1]], emp_ids[od[3]],
                 asesor_id, soat_vigente, tecno_vigente,
                 estado, fecha_inicio, fecha_completada, fecha_entrega, od[6], od[5], od[5], od[7], od[8],
                 requiere_autorizacion, autorizada_cliente, now, now)
            )
        print(f"  Insertadas {len(ordenes_data)} órdenes de trabajo")

        # WHY: Colectar IDs de órdenes para crear detalle
        orden_ids = []
        cursor.execute("SELECT id FROM ordenes_trabajo ORDER BY numero_orden DESC LIMIT 10")
        orden_ids = [r[0] for r in cursor.fetchall()]

        # Órdenes — detalle de servicios y productos
        for oid in orden_ids:
            cursor.execute("SELECT id FROM servicios ORDER BY precio_mano_obra DESC LIMIT 3")
            srv_ids = [r[0] for r in cursor.fetchall()]
            cursor.execute("SELECT id FROM productos ORDER BY precio_venta DESC LIMIT 4")
            prod_ids = [r[0] for r in cursor.fetchall()]

            for i in range(1):
                srv_idx = i % len(srv_ids)
                cursor.execute(
                    "INSERT INTO orden_servicios (id, orden_id, servicio_id, cantidad, precio_unitario, descuento_porcentaje, tiempo_estimado, estado, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, 'completado', ?, ?)",
                    (get_uuid(), oid, srv_ids[srv_idx], 1, 85000, 0, 1.5, now, now)
                )

            for j in range(min(2, len(prod_ids))):
                cursor.execute(
                    "INSERT INTO orden_productos (id, orden_id, producto_id, cantidad, precio_unitario, costo_unitario, descuento_porcentaje, reservado, despachado, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, 0, 1, ?, ?)",
                    (get_uuid(), oid, prod_ids[j], 2, 45000, 38000, 0, now, now)
                )

        # Actualizar totales de las órdenes con sumas reales
        cursor.execute("""
            UPDATE ordenes_trabajo SET
            total_mano_obra = COALESCE((SELECT SUM(cantidad * precio_unitario * (1 - descuento_porcentaje/100.0)) FROM orden_servicios WHERE orden_id = ordenes_trabajo.id), 0),
            total_repuestos = COALESCE((SELECT SUM(cantidad * precio_unitario * (1 - descuento_porcentaje/100.0)) FROM orden_productos WHERE orden_id = ordenes_trabajo.id), 0)
        """)

        print(f"  Insertados detalles (servicios/productos) en {len(orden_ids)} órdenes")

    else:
        print(f"  Datos de negocio ya existen ({cli_count} clientes)")

    conn.commit()
    conn.close()
    print("\nSeed completado exitosamente!")


if __name__ == "__main__":
    import sys
    force = "--force" in sys.argv
    seed(force=force)
