"""vehiculo_fotos_registro_fotografico

Revision ID: 182e099d5603
Revises: a3f54eaed0a7
Create Date: 2026-07-08 23:47:27.132116

WHY: Registro fotografico de vehiculos (max. 6 fotos, pedido explicito del
     usuario). Autogenerate detecto los mismos falsos positivos de siempre
     (ALTER COLUMN TYPE UUID/VARCHAR en tablas no relacionadas); se limpio
     a mano dejando solo la tabla nueva.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '182e099d5603'
down_revision: Union[str, None] = 'a3f54eaed0a7'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table('vehiculo_fotos',
    sa.Column('vehiculo_id', sa.UUID(), nullable=False, comment='Vehículo al que pertenece la foto'),
    sa.Column('ruta_archivo', sa.String(length=500), nullable=False, comment='Ruta relativa dentro de UPLOAD_DIR'),
    sa.Column('orden', sa.Integer(), nullable=False, comment='Posición de la foto (0-5) para mostrarlas en orden de carga'),
    sa.Column('id', sa.UUID(), server_default=sa.text('(gen_random_uuid())'), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
    sa.ForeignKeyConstraint(['vehiculo_id'], ['vehiculos.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id')
    )


def downgrade() -> None:
    op.drop_table('vehiculo_fotos')
