"""motivo_ingreso_mantenimiento_aseguradora_retoma_peritos

Revision ID: 958995e5b87c
Revises: cb5f512005ee
Create Date: 2026-07-28 10:42:36.774051
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '958995e5b87c'
down_revision: Union[str, None] = 'cb5f512005ee'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Nueva columna en ordenes_trabajo — sub-desglose solo para mantenimiento.
    op.add_column('ordenes_trabajo', sa.Column(
        'subtipo_mantenimiento', sa.String(length=30), nullable=True,
        comment="preventivo | correctivo | lamina_pintura — solo si tipo_ingreso='mantenimiento'"
    ))

    # 2. Backfill: tipo_ingreso pasa de normal|siniestro a mantenimiento|aseguradora|retoma
    #    (decisión de negocio ya tomada con el usuario — datos dummy en dev).
    bind = op.get_bind()
    bind.execute(sa.text("UPDATE ordenes_trabajo SET tipo_ingreso = 'mantenimiento' WHERE tipo_ingreso = 'normal'"))
    bind.execute(sa.text("UPDATE ordenes_trabajo SET tipo_ingreso = 'aseguradora' WHERE tipo_ingreso = 'siniestro'"))

    # 3. Aseguradora gana soft-delete (activo) — necesario para Editar/Eliminar en Parametrización.
    op.add_column('aseguradoras', sa.Column('activo', sa.Boolean(), nullable=False, server_default='1'))

    # 4. Tabla de peritos — 1 aseguradora : N peritos, cada uno con correo y teléfono.
    op.create_table(
        'peritos',
        sa.Column('nombre', sa.String(length=150), nullable=False),
        sa.Column('email', sa.String(length=150), nullable=False),
        sa.Column('telefono', sa.String(length=30), nullable=False),
        sa.Column('aseguradora_id', sa.UUID(), nullable=False),
        sa.Column('activo', sa.Boolean(), nullable=False),
        sa.Column('id', sa.UUID(), server_default=sa.text('(gen_random_uuid())'), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.ForeignKeyConstraint(['aseguradora_id'], ['aseguradoras.id'], ondelete='CASCADE'),
    )


def downgrade() -> None:
    op.drop_table('peritos')

    with op.batch_alter_table('aseguradoras') as batch_op:
        batch_op.drop_column('activo')

    bind = op.get_bind()
    bind.execute(sa.text("UPDATE ordenes_trabajo SET tipo_ingreso = 'normal' WHERE tipo_ingreso = 'mantenimiento'"))
    bind.execute(sa.text("UPDATE ordenes_trabajo SET tipo_ingreso = 'siniestro' WHERE tipo_ingreso = 'aseguradora'"))
    # WHY: 'retoma' no existía en el esquema anterior — se degrada a 'normal'
    # (mejor default reversible que perder la fila en el downgrade).
    bind.execute(sa.text("UPDATE ordenes_trabajo SET tipo_ingreso = 'normal' WHERE tipo_ingreso = 'retoma'"))

    with op.batch_alter_table('ordenes_trabajo') as batch_op:
        batch_op.drop_column('subtipo_mantenimiento')
