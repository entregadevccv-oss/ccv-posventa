"""control de calidad documento 6

Revision ID: 9b0c571bf828
Revises: b4e86772ba29
Create Date: 2026-07-22 16:07:41.241496
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '9b0c571bf828'
down_revision: Union[str, None] = 'b4e86772ba29'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'control_calidad',
        sa.Column('orden_id', sa.UUID(), nullable=False, comment='Orden de trabajo — un control de calidad por orden'),
        sa.Column('numero_incidentes_reportados', sa.Integer(), nullable=True),
        sa.Column('numero_incidentes_resueltos', sa.Integer(), nullable=True),
        sa.Column('requiere_retrabajo', sa.Boolean(), nullable=True),
        sa.Column('trabajos_pendientes_inmediato', sa.Text(), nullable=True),
        sa.Column('trabajos_pendientes_de_ser_posible', sa.Text(), nullable=True),
        sa.Column('trabajos_pendientes_a_prever', sa.Text(), nullable=True),
        sa.Column('id', sa.UUID(), server_default=sa.text('(gen_random_uuid())'), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
        sa.ForeignKeyConstraint(['orden_id'], ['ordenes_trabajo.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('orden_id'),
    )
    op.create_table(
        'control_calidad_items',
        sa.Column('control_calidad_id', sa.UUID(), nullable=False),
        sa.Column('grupo', sa.String(length=20), nullable=False, comment='instrumentos | luces | puertas | prueba_ruta'),
        sa.Column('item', sa.String(length=50), nullable=False, comment='Clave canónica del ítem — ver ITEMS_CONTROL_CALIDAD'),
        sa.Column('resultado', sa.String(length=3), nullable=True, comment='ok | mal — None si no se revisó'),
        sa.Column('id', sa.UUID(), server_default=sa.text('(gen_random_uuid())'), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
        sa.ForeignKeyConstraint(['control_calidad_id'], ['control_calidad.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )


def downgrade() -> None:
    op.drop_table('control_calidad_items')
    op.drop_table('control_calidad')
