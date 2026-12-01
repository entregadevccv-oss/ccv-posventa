"""usuario front360 sso

Revision ID: cb5f512005ee
Revises: c4c6662888f0
Create Date: 2026-07-27 12:05:46.210881
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'cb5f512005ee'
down_revision: Union[str, None] = 'c4c6662888f0'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('usuarios', sa.Column('front360_id', sa.String(length=36), nullable=True))
    with op.batch_alter_table('usuarios') as batch_op:
        batch_op.create_unique_constraint('uq_usuarios_front360_id', ['front360_id'])


def downgrade() -> None:
    with op.batch_alter_table('usuarios') as batch_op:
        batch_op.drop_constraint('uq_usuarios_front360_id', type_='unique')
        batch_op.drop_column('front360_id')
