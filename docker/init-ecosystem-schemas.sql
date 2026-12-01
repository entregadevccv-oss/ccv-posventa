-- WHY (ecosistema CCV): Postgres compartido por todos los módulos del
-- ecosistema (Taller, Ventas, y a futuro Marketing/Administrativo/Calidad),
-- un schema por módulo en vez de una base de datos por módulo — permite FKs
-- reales entre módulos (ver src/core/database.py::TALLER_SCHEMA en este repo
-- y su equivalente en gestor_ventasccv) sin colisionar nombres de tabla que
-- se repiten entre repos hermanos (`usuarios`, `vehiculos`).
--
-- Postgres ejecuta automáticamente todo archivo .sql en
-- /docker-entrypoint-initdb.d/ la PRIMERA vez que el volumen de datos se
-- crea (no en reinicios subsiguientes) — ver docker-compose.yml::db.

CREATE SCHEMA IF NOT EXISTS taller;
CREATE SCHEMA IF NOT EXISTS ventas;
-- Reservados para cuando esos módulos existan como repos reales:
CREATE SCHEMA IF NOT EXISTS marketing;
CREATE SCHEMA IF NOT EXISTS administrativo;
CREATE SCHEMA IF NOT EXISTS calidad;
