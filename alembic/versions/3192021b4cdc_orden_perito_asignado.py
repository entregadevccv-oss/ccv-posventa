"""orden_perito_asignado

Revision ID: 3192021b4cdc
Revises: 958995e5b87c
Create Date: 2026-07-28 10:58:16.329908
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '3192021b4cdc'
down_revision: Union[str, None] = '958995e5b87c'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('ordenes_trabajo', sa.Column(
        'perito_id', sa.UUID(), nullable=True,
        comment="Perito de la aseguradora asignado — solo si tipo_ingreso='aseguradora'"
    ))
    with op.batch_alter_table('ordenes_trabajo') as batch_op:
        batch_op.create_foreign_key(
            'fk_ordenes_trabajo_perito_id', 'peritos', ['perito_id'], ['id'], ondelete='SET NULL'
        )


def downgrade() -> None:
    with op.batch_alter_table('ordenes_trabajo') as batch_op:
        batch_op.drop_constraint('fk_ordenes_trabajo_perito_id', type_='foreignkey')
        batch_op.drop_column('perito_id')
