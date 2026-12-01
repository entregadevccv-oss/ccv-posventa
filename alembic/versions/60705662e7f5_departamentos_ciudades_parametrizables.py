"""departamentos_ciudades_parametrizables

Revision ID: 60705662e7f5
Revises: cc68db6c2bc1
Create Date: 2026-08-09 00:00:00.000000

WHY: Departamento y Ciudad se administran ahora desde Parametrizacion
     (pedido explicito del usuario, ago 2026) -- antes eran catalogos
     semilla fijos sin CRUD (solo GET/list). Se agrega `activo`
     (soft-delete, mismo patron que Aseguradora/Perito en este mismo
     archivo de modelos) y una unique constraint en
     Ciudad(departamento_id, nombre) que faltaba -- Ciudad.nombre no
     tenia ninguna unicidad, ni siquiera compuesta (a diferencia de
     Linea, que si la tiene con marca_id), asi que sin esto el nuevo
     CRUD podria crear duplicados dentro del mismo departamento.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '60705662e7f5'
down_revision: Union[str, None] = 'cc68db6c2bc1'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        'departamentos',
        sa.Column('activo', sa.Boolean(), nullable=False, server_default=sa.true()),
    )
    op.add_column(
        'ciudades',
        sa.Column('activo', sa.Boolean(), nullable=False, server_default=sa.true()),
    )

    with op.batch_alter_table('ciudades') as batch_op:
        batch_op.create_unique_constraint(
            'uq_ciudades_departamento_nombre', ['departamento_id', 'nombre'],
        )


def downgrade() -> None:
    with op.batch_alter_table('ciudades') as batch_op:
        batch_op.drop_constraint('uq_ciudades_departamento_nombre', type_='unique')
        batch_op.drop_column('activo')

    op.drop_column('departamentos', 'activo')
