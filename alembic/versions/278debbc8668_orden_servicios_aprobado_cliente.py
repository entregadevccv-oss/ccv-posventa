"""orden_servicios aprobado_cliente

Revision ID: 278debbc8668
Revises: c62905e8ab9e
Create Date: 2026-07-14 18:44:52.006422
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '278debbc8668'
down_revision: Union[str, None] = 'c62905e8ab9e'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        'orden_servicios',
        sa.Column(
            'aprobado_cliente',
            sa.Boolean(),
            nullable=True,
            comment='None=pendiente, True=aprobado, False=rechazado por el cliente',
        ),
    )


def downgrade() -> None:
    op.drop_column('orden_servicios', 'aprobado_cliente')
