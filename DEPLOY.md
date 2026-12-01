# 🚀 Guía de Despliegue - Pit Stop IA en Hostinger (EasyPanel)

Este despliegue **hereda accesos** del repo hermano `front360app/front360ccv`
(SSO, dominio, servidor Postgres) — ver `INTEGRACION_MODULOS_SSO.md` en ese
repo para el contrato completo. No dupliques la infraestructura: Pit Stop IA
se crea como un servicio **dentro del mismo proyecto EasyPanel** que front360
para poder resolver el hostname interno de su base de datos.

**Ecosistema CCV — una sola base de datos compartida entre módulos.** Pit
Stop IA (Taller) es uno de 5 módulos del ecosistema (Marketing,
Administrativo, Calidad, Taller, Ventas). En vez de una base de datos propia
por módulo, todos comparten **una sola base de datos física**
(`ccv_ecosystem_db`), organizada con **un schema de Postgres por módulo**
(`taller`, `ventas`, …) — esto permite relaciones (FK) reales entre módulos
(ej. el `Cliente` de Ventas referenciando el `Cliente` normalizado de
Taller) sin colisionar tablas que se repiten entre repos hermanos con
significados distintos (`usuarios`, `vehiculos`). Ver
`src/core/database.py::TALLER_SCHEMA` y `alembic/env.py` para el detalle de
implementación; el repo hermano `gestor_ventasccv` (Ventas) sigue el mismo
patrón con `VENTAS_SCHEMA`.

## Requisitos previos

- ✅ VPS Hostinger con EasyPanel (el mismo donde ya corre front360/`appccv.cloud`)
- ✅ Servicio Postgres de front360 (`bd_ccv360`) accesible desde el mismo proyecto
- ✅ Subdominio `taller.appccv.cloud` apuntando al VPS (mismo dominio raíz que
  front360 — necesario para que el navegador comparta la cookie `access_token`,
  ver más abajo)
- ✅ `SECRET_KEY` real de front360 en producción (pedir por canal seguro al
  equipo de front360 — **nunca** por chat/email en texto plano)

## Paso 1: Crear la base de datos compartida y el schema de este módulo

En el servicio Postgres `bd_ccv360` (misma instancia que usa front360). La
base de datos `ccv_ecosystem_db` es **compartida por todos los módulos** —
si ya existe (porque Ventas u otro módulo la creó primero), saltar la
primera línea:

```sql
CREATE DATABASE ccv_ecosystem_db;

-- Un solo rol de conexión por módulo, con acceso solo a su propio schema
-- (más los privilegios cruzados mínimos que el puente de Cliente/Vehículo
-- con Ventas necesita, ver más abajo).
CREATE USER pitstop_user WITH PASSWORD '<generar-contraseña-fuerte>';
GRANT CONNECT ON DATABASE ccv_ecosystem_db TO pitstop_user;
```

Conectado ya a `ccv_ecosystem_db` (no a `postgres`):

```sql
CREATE SCHEMA IF NOT EXISTS taller AUTHORIZATION pitstop_user;
GRANT ALL PRIVILEGES ON SCHEMA taller TO pitstop_user;
```

(`alembic/env.py` también auto-provisiona el schema con `CREATE SCHEMA IF
NOT EXISTS` al correr `alembic upgrade head` — este paso manual es solo para
fijar el `AUTHORIZATION`/owner correcto de entrada.)

**Cuando el rol de Ventas (`ventas_user`, ver el DEPLOY equivalente de
`gestor_ventasccv`) ya exista**, otorgarle lo mínimo para que su FK cruzada
`ventas.tarjetas/leads.cliente_id -> taller.clientes.id` se pueda crear
(Postgres exige `REFERENCES` sobre la tabla referenciada al rol que declara
la FK — ver migración `.../cliente_id_puente_taller.py` de Ventas):

```sql
GRANT USAGE ON SCHEMA taller TO ventas_user;
GRANT REFERENCES ON taller.clientes TO ventas_user;
```

Al revés, para el puente de Vehículo (`taller.vehiculos.origen_venta_id ->
ventas.vehiculos.id`, ver migración `b3e7a1c5f9d2` de este repo), este rol
(`pitstop_user`) necesita el mismo privilegio sobre la tabla de Ventas —
pedirlo al equipo de Ventas que lo otorgue con su propio rol:
`GRANT USAGE ON SCHEMA ventas TO pitstop_user; GRANT REFERENCES ON
ventas.vehiculos TO pitstop_user;`

## Paso 2: Variables de entorno en EasyPanel

Crear el servicio (Dockerfile, fuente = este repo) dentro del **mismo
proyecto EasyPanel** que front360, y configurar:

```bash
ENV=prod
LOG_LEVEL=INFO

# Mismo host bd_ccv360 y misma base de datos ccv_ecosystem_db que los demás
# módulos del ecosistema — este módulo solo lee/escribe su propio schema
# "taller" (ver src/core/database.py::TALLER_SCHEMA), aislado por rol.
DATABASE_URL=postgresql+asyncpg://pitstop_user:<password>@bd_ccv360:5432/ccv_ecosystem_db
DATABASE_URL_SYNC=postgresql://pitstop_user:<password>@bd_ccv360:5432/ccv_ecosystem_db

# Propio de Pit Stop IA — generar con: python -c "import secrets; print(secrets.token_urlsafe(32))"
SECRET_KEY=<generar-clave-propia>
ACCESS_TOKEN_EXPIRE_MINUTES=60
ALGORITHM=HS256

# HEREDADO de front360 — debe ser el MISMO valor exacto que su SECRET_KEY en
# producción, o el SSO no validará ninguna sesión. Pedir por canal seguro.
FRONT360_SECRET_KEY=<mismo-valor-que-SECRET_KEY-de-front360-en-prod>

# Ecosistema CCV — puente de Cliente: clave que Ventas (gestor_ventasccv) usa
# para llamar a /api/v1/service/*. Generar con:
# python -c "import secrets; print(secrets.token_urlsafe(32))"
# y entregarla al equipo de Ventas por canal seguro (va en su
# TALLER_SERVICE_API_KEY). Agregar una entrada más cuando exista otro módulo
# consumidor (marketing/administrativo/calidad).
SERVICE_API_KEYS={"ventas": "<generar-clave-para-ventas>"}

API_V1_PREFIX=/api/v1
PROJECT_NAME=Pit Stop IA
ALLOWED_ORIGINS=["https://taller.appccv.cloud"]
FRONTEND_URL=https://taller.appccv.cloud

# IA (opcional, sin esto el módulo de asistente IA responde con fallback)
# ANTHROPIC_API_KEY=sk-ant-...
# MINIMAX_API_KEY=...

# WhatsApp / n8n / SMTP — mismo criterio que .env.example, agregar si aplica
```

## Paso 3: Registrar el módulo en front360 (una sola vez)

`module_id` acordado: **`carro-taller`** (ver `src/core/security.py:36`,
`FRONT360_MODULE_ID`). Si la fila del módulo en la BD de front360
(`cv360_db`) todavía no tiene ese `module_id` exacto o le falta el
`redirect_url`, corregirlo directamente en Postgres — el campo `module_id` no
es editable desde la API/UI de front360 (es la clave de negocio, `PATCH
/modules/{module_id}` no lo acepta), así que requiere SQL directo. **Correr
esto en `cv360_db`, no en la BD de Pit Stop IA:**

```sql
BEGIN;

-- 0. Verificar el estado actual antes de tocar nada
SELECT module_id, redirect_url FROM modules WHERE module_id IN ('01taller', 'carro-taller');

-- 1. Si module_id ya es 'carro-taller', solo falta el redirect_url:
UPDATE modules SET redirect_url = 'https://taller.appccv.cloud'
WHERE module_id = 'carro-taller';

-- 2. Si todavía es otro valor (ej. '01taller' como en el dev local),
--    renombrarlo sin romper el FK de user_modules (que no tiene ON UPDATE
--    CASCADE) — insertar la fila nueva, repuntar asignaciones existentes,
--    borrar la vieja:
INSERT INTO modules (id, created_at, updated_at, module_id, name, description, icon_url, redirect_url, is_active, color_hex)
SELECT gen_random_uuid(), created_at, now(), 'carro-taller', name, description, icon_url,
       'https://taller.appccv.cloud', is_active, color_hex
FROM modules WHERE module_id = '01taller';

UPDATE user_modules SET module_id = 'carro-taller' WHERE module_id = '01taller';

DELETE FROM modules WHERE module_id = '01taller';

COMMIT;
```

Después de esto, ir a **Gestión de Usuarios** en front360 y asignar el módulo
"Carro Taller" a los usuarios que deban verlo (opt-in, nadie lo ve por
defecto salvo administradores — ver `INTEGRACION_MODULOS_SSO.md`).

## Paso 4: Deploy

En EasyPanel, servicio de Pit Stop IA:
- Fuente: **Dockerfile** (recomendado) — construye frontend+API en un solo
  contenedor, igual que front360. Click en "Deploy".
- Dominio: `taller.appccv.cloud`, SSL automático (EasyPanel/Traefik).

El `Dockerfile` corre `alembic upgrade head` automáticamente al iniciar
(`start.sh`) — no hace falta ejecutar migraciones a mano.

## Paso 5: Validar

```bash
curl https://taller.appccv.cloud/api/v1/health
```

Login normal (usuario/contraseña propio de Pit Stop IA) sigue funcionando
igual que en dev. Para probar el SSO: iniciar sesión en `appccv.cloud`,
entrar a `taller.appccv.cloud` sin loguearse ahí — debe reconocer la sesión
automáticamente vía la cookie `access_token` compartida (dominio
`.appccv.cloud`). Si da 401/redirige a login propio, revisar que
`FRONT360_SECRET_KEY` sea exactamente igual al `SECRET_KEY` de front360 y que
el usuario tenga el módulo `carro-taller` asignado (o sea superuser).

## Notas

- `docker-compose.prod.yml` **no se usa** en este flujo (bundlea su propio
  nginx, redundante con el proxy de EasyPanel) — queda como referencia para
  un despliegue sin EasyPanel.
- Backups: configurar en EasyPanel sobre el servicio Postgres `bd_ccv360`
  (ya cubre `cv360_db` y `ccv_ecosystem_db` por ser la misma instancia).
- Seed inicial de admin: `python scripts/seed_admin.py` contra
  `ccv_ecosystem_db` (schema `taller`) (o crear el usuario admin
  manualmente vía SQL si se prefiere no exponer el script en el contenedor
  de producción).
- El puente de Cliente con Ventas (`gestor_ventasccv`) y el puente de
  Vehículo se documentan por separado cuando ese servicio se despliegue —
  requieren que el rol de conexión de Ventas tenga `USAGE`/`REFERENCES`
  sobre el schema `taller` (ver plan de arquitectura del ecosistema).
