"""inventario zonas fotos y video

Revision ID: c4c6662888f0
Revises: 23ab91064e9a
Create Date: 2026-07-24 11:11:01.705746
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'c4c6662888f0'
down_revision: Union[str, None] = '23ab91064e9a'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('inventario_recepcion', sa.Column('video_ruta', sa.String(length=500), nullable=True))

    op.create_table(
        'inventario_zonas',
        sa.Column('inventario_id', sa.UUID(), nullable=False),
        sa.Column('zona', sa.String(length=20), nullable=False),
        sa.Column('id', sa.UUID(), server_default=sa.text('(gen_random_uuid())'), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
        sa.ForeignKeyConstraint(['inventario_id'], ['inventario_recepcion.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('inventario_id', 'zona', name='uq_inventario_zona'),
    )
    op.create_table(
        'inventario_zona_fotos',
        sa.Column('inventario_zona_id', sa.UUID(), nullable=False),
        sa.Column('ruta_archivo', sa.String(length=500), nullable=False),
        sa.Column('id', sa.UUID(), server_default=sa.text('(gen_random_uuid())'), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
        sa.ForeignKeyConstraint(['inventario_zona_id'], ['inventario_zonas.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_table(
        'inventario_fotos_generales',
        sa.Column('inventario_id', sa.UUID(), nullable=False),
        sa.Column('ruta_archivo', sa.String(length=500), nullable=False),
        sa.Column('id', sa.UUID(), server_default=sa.text('(gen_random_uuid())'), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
        sa.ForeignKeyConstraint(['inventario_id'], ['inventario_recepcion.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )


def downgrade() -> None:
    op.drop_table('inventario_fotos_generales')
    op.drop_table('inventario_zona_fotos')
    op.drop_table('inventario_zonas')

    with op.batch_alter_table('inventario_recepcion') as batch_op:
        batch_op.drop_column('video_ruta')
