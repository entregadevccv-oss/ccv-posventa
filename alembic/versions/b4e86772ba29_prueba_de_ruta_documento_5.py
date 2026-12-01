"""prueba de ruta documento 5

Revision ID: b4e86772ba29
Revises: 990ecd701125
Create Date: 2026-07-22 15:39:34.199130
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'b4e86772ba29'
down_revision: Union[str, None] = '990ecd701125'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'pruebas_ruta',
        sa.Column('orden_id', sa.UUID(), nullable=False, comment='Orden de trabajo (Llave ID) a la que pertenece esta prueba'),
        sa.Column('fecha_hora_inicial', sa.DateTime(timezone=True), nullable=True, comment='Inicio de la prueba de ruta'),
        sa.Column('fecha_hora_final', sa.DateTime(timezone=True), nullable=True, comment='Fin de la prueba de ruta'),
        sa.Column('km_inicial', sa.Integer(), nullable=True),
        sa.Column('km_final', sa.Integer(), nullable=True),
        sa.Column('combustible_inicial', sa.Integer(), nullable=True, comment='% de combustible al iniciar (0-100)'),
        sa.Column('combustible_final', sa.Integer(), nullable=True, comment='% de combustible al finalizar (0-100)'),
        sa.Column('realizado_por', sa.String(length=100), nullable=True, comment='Nombre de quien realizó la prueba'),
        sa.Column('terreno', sa.String(length=100), nullable=True, comment='Tipo de terreno recorrido (urbano, carretera, etc.)'),
        sa.Column('en_presencia_cliente', sa.Boolean(), nullable=True),
        sa.Column('nombre_acompanante', sa.String(length=150), nullable=True),
        sa.Column('observaciones', sa.Text(), nullable=True, comment='Observaciones técnicas de la prueba (texto libre, varias líneas)'),
        sa.Column('id', sa.UUID(), server_default=sa.text('(gen_random_uuid())'), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
        sa.ForeignKeyConstraint(['orden_id'], ['ordenes_trabajo.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )


def downgrade() -> None:
    op.drop_table('pruebas_ruta')
