"""origen_venta_puente_ventas

WHY (ecosistema CCV): puente de Vehículo con Ventas (repo hermano
     gestor_ventasccv) — referencia opcional a `ventas.vehiculos.id` (misma
     base de datos física, `ccv_ecosystem_db`, schema distinto — ver
     src/core/database.py::TALLER_SCHEMA y DEPLOY.md).

     La columna se agrega SIN sa.ForeignKeyConstraint/create_foreign_key:
     `ventas.vehiculos` no existe en el metadata de este repo (vive en el
     proceso/repo de gestor_ventasccv) — a diferencia de una FK dentro del
     mismo repo, SQLAlchemy no puede resolver ese nombre de tabla nunca
     (mismo motivo por el que el modelo tampoco usa ForeignKey(), ver
     models/vehiculos.py::Vehiculo.origen_venta_id). La restricción de
     integridad real se agrega con DDL crudo, y SOLO contra Postgres —
     SQLite dev no tiene la tabla `ventas.vehiculos` (vive en la BD de otro
     repo en dev local) y no soporta ALTER TABLE ADD CONSTRAINT de todas
     formas.

     WHY (orden de deploy): Taller puede desplegarse antes que Ventas (visto
     en producción, ver DEPLOY.md) — si `ventas.vehiculos` todavía no existe
     en este momento, el ALTER TABLE ADD CONSTRAINT truena y bloquea TODO el
     `alembic upgrade head` (y por tanto el arranque del contenedor, que lo
     corre en cada boot vía start.sh). Se verifica la existencia de la tabla
     antes de intentar el FK: si no está, se agrega solo la columna y se deja
     pendiente — hay que correr el FK a mano (o una migración de
     seguimiento) una vez Ventas despliegue su schema.

Revision ID: b3e7a1c5f9d2
Revises: a2ee878bf542
Create Date: 2026-07-31 12:40:00.000000
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = 'b3e7a1c5f9d2'
down_revision: Union[str, None] = 'a2ee878bf542'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table('vehiculos', schema=None) as batch_op:
        batch_op.add_column(sa.Column('origen_venta_id', sa.UUID(), nullable=True))

    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        ventas_vehiculos_exists = bind.execute(
            sa.text(
                "SELECT 1 FROM information_schema.tables "
                "WHERE table_schema = 'ventas' AND table_name = 'vehiculos'"
            )
        ).scalar()
        if ventas_vehiculos_exists:
            op.execute(
                "ALTER TABLE taller.vehiculos ADD CONSTRAINT fk_vehiculos_origen_venta_id_ventas_vehiculos "
                "FOREIGN KEY (origen_venta_id) REFERENCES ventas.vehiculos(id) ON DELETE SET NULL"
            )
        else:
            print(
                "AVISO: ventas.vehiculos no existe todavia -- se omite el FK "
                "fk_vehiculos_origen_venta_id_ventas_vehiculos. Crearlo a mano "
                "una vez el modulo Ventas despliegue su schema."
            )


def downgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        constraint_exists = bind.execute(
            sa.text(
                "SELECT 1 FROM information_schema.table_constraints "
                "WHERE constraint_schema = 'taller' "
                "AND constraint_name = 'fk_vehiculos_origen_venta_id_ventas_vehiculos'"
            )
        ).scalar()
        if constraint_exists:
            op.execute(
                "ALTER TABLE taller.vehiculos DROP CONSTRAINT fk_vehiculos_origen_venta_id_ventas_vehiculos"
            )

    with op.batch_alter_table('vehiculos', schema=None) as batch_op:
        batch_op.drop_column('origen_venta_id')
