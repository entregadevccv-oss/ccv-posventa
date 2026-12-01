"""mano_obra_categoria_tarifas_por_especialidad

Revision ID: a3f54eaed0a7
Revises: 2f76273b2fa9
Create Date: 2026-07-08 15:05:31.684255

WHY: Mano de obra dividida en 3 especialidades (mecanica, latoneria_y_pintura,
     electrica) con tarifa/hora independiente por categoria — pedido
     explicito del usuario, el costo por hora difiere entre ellas.
     Autogenerate detecto los mismos falsos positivos de siempre (ALTER
     COLUMN TYPE UUID/VARCHAR en tablas no relacionadas); se limpio a mano.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'a3f54eaed0a7'
down_revision: Union[str, None] = '2f76273b2fa9'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        'catalogo_items',
        sa.Column(
            'categoria_mo',
            sa.String(length=30),
            nullable=True,
            comment='mecanica | latoneria_y_pintura | electrica — solo tipo=mano_de_obra',
        ),
    )
    op.add_column(
        'configuracion_precios',
        sa.Column(
            'tarifa_hora_mecanica',
            sa.Numeric(precision=12, scale=2),
            nullable=False,
            server_default='160000',
            comment="Tarifa/hora para CatalogoItem.categoria_mo='mecanica' (y default de items sin categoria)",
        ),
    )
    op.add_column(
        'configuracion_precios',
        sa.Column(
            'tarifa_hora_latoneria_y_pintura',
            sa.Numeric(precision=12, scale=2),
            nullable=False,
            server_default='160000',
            comment="Tarifa/hora para CatalogoItem.categoria_mo='latoneria_y_pintura'",
        ),
    )
    op.add_column(
        'configuracion_precios',
        sa.Column(
            'tarifa_hora_electrica',
            sa.Numeric(precision=12, scale=2),
            nullable=False,
            server_default='160000',
            comment="Tarifa/hora para CatalogoItem.categoria_mo='electrica'",
        ),
    )
    op.drop_column('configuracion_precios', 'tarifa_hora_mo')


def downgrade() -> None:
    op.add_column(
        'configuracion_precios',
        sa.Column('tarifa_hora_mo', sa.Numeric(precision=12, scale=2), nullable=False, server_default='160000'),
    )
    op.drop_column('configuracion_precios', 'tarifa_hora_electrica')
    op.drop_column('configuracion_precios', 'tarifa_hora_latoneria_y_pintura')
    op.drop_column('configuracion_precios', 'tarifa_hora_mecanica')
    op.drop_column('catalogo_items', 'categoria_mo')
