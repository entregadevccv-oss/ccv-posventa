"""constancia de reparacion documento 4

Revision ID: 3ad3568d2a6b
Revises: 9b0c571bf828
Create Date: 2026-07-23 06:31:39.709339
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '3ad3568d2a6b'
down_revision: Union[str, None] = '9b0c571bf828'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'constancia_reparacion',
        sa.Column('orden_id', sa.UUID(), nullable=False, comment='Orden de trabajo — una constancia por orden'),
        sa.Column('persona_autorizada_retiro', sa.String(length=150), nullable=True),
        sa.Column('direccion_autorizada_retiro', sa.String(length=200), nullable=True),
        sa.Column('telefono_autorizada_retiro', sa.String(length=30), nullable=True),
        sa.Column('inspeccion_5000', sa.Boolean(), nullable=True),
        sa.Column('inspeccion_10000', sa.Boolean(), nullable=True),
        sa.Column('inspeccion_15000', sa.Boolean(), nullable=True),
        sa.Column('entrega_repuestos', sa.Boolean(), nullable=True, comment='Si se entregaron al cliente las piezas reemplazadas'),
        sa.Column('id', sa.UUID(), server_default=sa.text('(gen_random_uuid())'), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
        sa.ForeignKeyConstraint(['orden_id'], ['ordenes_trabajo.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('orden_id'),
    )


def downgrade() -> None:
    op.drop_table('constancia_reparacion')
