"""paquete de reparacion checklist ejecucion

Revision ID: 469d38fdb131
Revises: 3ad3568d2a6b
Create Date: 2026-07-23 09:51:26.693182
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '469d38fdb131'
down_revision: Union[str, None] = '3ad3568d2a6b'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'paquetes_aplicados',
        sa.Column('orden_id', sa.UUID(), nullable=False),
        sa.Column('paquete_id', sa.UUID(), nullable=True),
        sa.Column('paquete_nombre', sa.String(length=150), nullable=False, comment='Snapshot de PaqueteServicio.nombre al aplicar'),
        sa.Column('paquete_codigo', sa.String(length=30), nullable=False, comment='Snapshot de PaqueteServicio.codigo al aplicar'),
        sa.Column('id', sa.UUID(), server_default=sa.text('(gen_random_uuid())'), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
        sa.ForeignKeyConstraint(['orden_id'], ['ordenes_trabajo.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['paquete_id'], ['paquetes_servicio.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(op.f('ix_paquetes_aplicados_orden_id'), 'paquetes_aplicados', ['orden_id'], unique=False)
    op.create_table(
        'paquete_aplicado_items',
        sa.Column('paquete_aplicado_id', sa.UUID(), nullable=False),
        sa.Column('catalogo_item_id', sa.UUID(), nullable=True),
        sa.Column('codigo', sa.String(length=50), nullable=True, comment='Snapshot de CatalogoItem.codigo_proveedor'),
        sa.Column('descripcion', sa.Text(), nullable=False, comment='Snapshot de CatalogoItem.descripcion'),
        sa.Column('tipo_formato', sa.String(length=20), nullable=False, comment='referencia (repuesto/consumible) | operacion (mano_de_obra)'),
        sa.Column('completado', sa.Boolean(), nullable=False, comment='Casilla OK marcada por el técnico'),
        sa.Column('id', sa.UUID(), server_default=sa.text('(gen_random_uuid())'), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
        sa.ForeignKeyConstraint(['catalogo_item_id'], ['catalogo_items.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['paquete_aplicado_id'], ['paquetes_aplicados.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.add_column(
        'documento_firmas',
        sa.Column(
            'referencia_id', sa.UUID(), nullable=True,
            comment="PaqueteAplicado.id cuando tipo_documento='paquete_reparacion'; NULL en los demás",
        ),
    )
    with op.batch_alter_table('documento_firmas') as batch_op:
        batch_op.drop_constraint('uq_documento_firma_rol', type_='unique')
        batch_op.create_unique_constraint(
            'uq_documento_firma_rol', ['orden_id', 'tipo_documento', 'rol_firmante', 'referencia_id'],
        )


def downgrade() -> None:
    with op.batch_alter_table('documento_firmas') as batch_op:
        batch_op.drop_constraint('uq_documento_firma_rol', type_='unique')
        batch_op.create_unique_constraint(
            'uq_documento_firma_rol', ['orden_id', 'tipo_documento', 'rol_firmante'],
        )
    op.drop_column('documento_firmas', 'referencia_id')
    op.drop_table('paquete_aplicado_items')
    op.drop_index(op.f('ix_paquetes_aplicados_orden_id'), table_name='paquetes_aplicados')
    op.drop_table('paquetes_aplicados')
