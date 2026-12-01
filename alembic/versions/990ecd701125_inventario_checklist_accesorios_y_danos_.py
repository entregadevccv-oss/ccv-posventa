"""inventario checklist accesorios y danos por zona

Revision ID: 990ecd701125
Revises: 3c482d7324e5
Create Date: 2026-07-22 15:13:27.725241
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '990ecd701125'
down_revision: Union[str, None] = '3c482d7324e5'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_CAMPOS_ACCESORIO = [
    "encendedor", "cenicero", "radio", "parlantes", "documentos", "copas", "espejos",
    "gato", "herramientas", "tapetes", "extintor", "llanta_repuesto", "manuales",
    "llavero_llaves", "tapacombustible", "exploradoras", "reloj", "botiquin",
    "llave_pernos", "plumillas", "triangulos", "antena",
]


def upgrade() -> None:
    op.create_table(
        'inventario_danos',
        sa.Column('inventario_id', sa.UUID(), nullable=False, comment='Inventario de recepción al que pertenece este daño'),
        sa.Column('zona', sa.String(length=20), nullable=False, comment='izquierda | superior | derecha | trasera | frontal'),
        sa.Column('codigo', sa.String(length=1), nullable=False, comment='R=Rayado S=Sumido C=Corroído M=Manchado D=Descolorido P=Partido'),
        sa.Column('descripcion', sa.Text(), nullable=True, comment='Detalle libre de qué/dónde exactamente (opcional)'),
        sa.Column('id', sa.UUID(), server_default=sa.text('(gen_random_uuid())'), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
        sa.ForeignKeyConstraint(['inventario_id'], ['inventario_recepcion.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    for campo in _CAMPOS_ACCESORIO:
        op.add_column('inventario_recepcion', sa.Column(campo, sa.Boolean(), nullable=True))
    op.add_column(
        'inventario_recepcion',
        sa.Column(
            'porcentaje_desgaste_llantas', sa.Integer(), nullable=True,
            comment='% de desgaste de llantas reportado en el inventario (0-100)',
        ),
    )


def downgrade() -> None:
    op.drop_column('inventario_recepcion', 'porcentaje_desgaste_llantas')
    for campo in reversed(_CAMPOS_ACCESORIO):
        op.drop_column('inventario_recepcion', campo)
    op.drop_table('inventario_danos')
