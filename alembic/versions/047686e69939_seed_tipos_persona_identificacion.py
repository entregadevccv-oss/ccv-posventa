"""seed_tipos_persona_identificacion

Revision ID: 047686e69939
Revises: 60705662e7f5
Create Date: 2026-08-10 17:23:48.245155

WHY: tipos_persona y tipos_identificacion son catálogos semilla fijos
     (sin CRUD — solo GET/list, ver src/api/catalogos.py) de los que
     depende RN-CLI-001/CL009/CL010 (frontend compara por `codigo`:
     'natural'/'juridica'/'NIT'). La migración 2b3db93560c2 creó las
     tablas pero nunca insertó las filas — en dev se poblaban solo vía
     scripts/seed_data.py (sqlite3 crudo sobre taller.db), que nunca
     corre contra Postgres de producción. Resultado: en prod el combo
     "Tipo de persona" del formulario de Cliente queda sin opciones y
     el formulario es inoperable. A diferencia de Departamento/Ciudad
     (60705662e7f5), estos catálogos NO se volvieron administrables
     desde Parametrización porque su `codigo` está hardcodeado en la
     lógica de negocio — se siembran aquí, en la migración, como el
     único punto que corre en todos los ambientes.

NOTE: usa un sa.Table ligero + op.bulk_insert (no INSERT INTO crudo)
      para que SQLAlchemy adapte el tipo UUID por dialecto (hex sin
      guiones en SQLite, nativo en Postgres) — ver lección de
      las notas de desarrollo sobre sa.String(32) vs sa.UUID() en migraciones.

NOTE: upgrade() verifica `SELECT COUNT(*)` antes de insertar (mismo
      patrón que scripts/seed_data.py) porque un dev local que ya
      corrió seed_data.py contra taller.db tendrá estas filas con
      `codigo` UNIQUE — sin el guard, `alembic upgrade head` falla
      con IntegrityError en cualquier entorno que ya tenga los datos
      (confirmado corriendo esta migración localmente).
"""
from typing import Sequence, Union
import uuid

from alembic import op
import sqlalchemy as sa


revision: str = '047686e69939'
down_revision: Union[str, None] = '60705662e7f5'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# WHY: IDs fijos (no uuid4() al vuelo) para que upgrade/downgrade sean
#      deterministas y para poder referenciarlos en la tabla N:M sin
#      un SELECT intermedio.
ID_NATURAL = uuid.UUID('a1c1e9f0-0001-4000-8000-000000000001')
ID_JURIDICA = uuid.UUID('a1c1e9f0-0001-4000-8000-000000000002')
ID_CC = uuid.UUID('a1c1e9f0-0002-4000-8000-000000000001')
ID_CE = uuid.UUID('a1c1e9f0-0002-4000-8000-000000000002')
ID_NIT = uuid.UUID('a1c1e9f0-0002-4000-8000-000000000003')


def _tabla_tipos_persona() -> sa.Table:
    meta = sa.MetaData()
    return sa.Table(
        'tipos_persona', meta,
        sa.Column('id', sa.UUID()),
        sa.Column('codigo', sa.String(20)),
        sa.Column('nombre', sa.String(50)),
    )


def _tabla_tipos_identificacion() -> sa.Table:
    meta = sa.MetaData()
    return sa.Table(
        'tipos_identificacion', meta,
        sa.Column('id', sa.UUID()),
        sa.Column('codigo', sa.String(10)),
        sa.Column('nombre', sa.String(100)),
    )


def _tabla_relacion() -> sa.Table:
    meta = sa.MetaData()
    return sa.Table(
        'tipo_identificacion_tipo_persona', meta,
        sa.Column('tipo_identificacion_id', sa.UUID()),
        sa.Column('tipo_persona_id', sa.UUID()),
    )


def upgrade() -> None:
    bind = op.get_bind()

    tipos_persona = _tabla_tipos_persona()
    if bind.execute(sa.select(sa.func.count()).select_from(tipos_persona)).scalar() == 0:
        op.bulk_insert(tipos_persona, [
            {'id': ID_NATURAL, 'codigo': 'natural', 'nombre': 'Persona Natural'},
            {'id': ID_JURIDICA, 'codigo': 'juridica', 'nombre': 'Persona Jurídica'},
        ])

    tipos_identificacion = _tabla_tipos_identificacion()
    if bind.execute(sa.select(sa.func.count()).select_from(tipos_identificacion)).scalar() == 0:
        op.bulk_insert(tipos_identificacion, [
            {'id': ID_CC, 'codigo': 'CC', 'nombre': 'Cédula de Ciudadanía'},
            {'id': ID_CE, 'codigo': 'CE', 'nombre': 'Cédula de Extranjería'},
            {'id': ID_NIT, 'codigo': 'NIT', 'nombre': 'NIT'},
        ])

    relacion = _tabla_relacion()
    if bind.execute(sa.select(sa.func.count()).select_from(relacion)).scalar() == 0:
        # RN-CLI-001: Natural -> CC/CE; Jurídica -> solo NIT.
        # WHY: se resuelven los IDs reales por `codigo` (SELECT) en vez de
        #      reusar ID_CC/ID_NATURAL directamente — si las tablas de
        #      arriba ya tenían datos (guard anterior), esas constantes no
        #      corresponden a las filas existentes.
        cc_id = bind.execute(sa.select(tipos_identificacion.c.id).where(tipos_identificacion.c.codigo == 'CC')).scalar()
        ce_id = bind.execute(sa.select(tipos_identificacion.c.id).where(tipos_identificacion.c.codigo == 'CE')).scalar()
        nit_id = bind.execute(sa.select(tipos_identificacion.c.id).where(tipos_identificacion.c.codigo == 'NIT')).scalar()
        natural_id = bind.execute(sa.select(tipos_persona.c.id).where(tipos_persona.c.codigo == 'natural')).scalar()
        juridica_id = bind.execute(sa.select(tipos_persona.c.id).where(tipos_persona.c.codigo == 'juridica')).scalar()

        if all([cc_id, ce_id, nit_id, natural_id, juridica_id]):
            op.bulk_insert(relacion, [
                {'tipo_identificacion_id': cc_id, 'tipo_persona_id': natural_id},
                {'tipo_identificacion_id': ce_id, 'tipo_persona_id': natural_id},
                {'tipo_identificacion_id': nit_id, 'tipo_persona_id': juridica_id},
            ])


def downgrade() -> None:
    # WHY: borra por `codigo` (no por los IDs fijos de arriba) — si upgrade()
    #      encontró datos preexistentes, los IDs reales son otros.
    bind = op.get_bind()
    tipos_persona = _tabla_tipos_persona()
    tipos_id = _tabla_tipos_identificacion()
    relacion = _tabla_relacion()

    natural_id = bind.execute(sa.select(tipos_persona.c.id).where(tipos_persona.c.codigo == 'natural')).scalar()
    juridica_id = bind.execute(sa.select(tipos_persona.c.id).where(tipos_persona.c.codigo == 'juridica')).scalar()
    ids_persona = [i for i in (natural_id, juridica_id) if i is not None]
    if ids_persona:
        op.execute(relacion.delete().where(relacion.c.tipo_persona_id.in_(ids_persona)))

    op.execute(tipos_id.delete().where(tipos_id.c.codigo.in_(['CC', 'CE', 'NIT'])))
    op.execute(tipos_persona.delete().where(tipos_persona.c.codigo.in_(['natural', 'juridica'])))
