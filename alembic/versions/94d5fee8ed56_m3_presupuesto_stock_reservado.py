"""m3_presupuesto_stock_reservado

Revision ID: 94d5fee8ed56
Revises: d7cb65ca464a
Create Date: 2026-07-06 18:20:20.612757

WHY: Autogenerate detecto los mismos falsos positivos de siempre (ALTER
     COLUMN TYPE UUID/VARCHAR y recreacion de FKs de SQLite); se limpio a
     mano dejando solo las 2 columnas nuevas de M3 (Presupuesto y Repuestos).
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '94d5fee8ed56'
down_revision: Union[str, None] = 'd7cb65ca464a'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        'ordenes_trabajo',
        sa.Column(
            'presupuesto_consolidado',
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
            comment='M3: presupuesto (mano de obra + repuestos) listo para presentar al cliente',
        ),
    )
    op.add_column(
        'productos',
        sa.Column(
            'stock_reservado',
            sa.Integer(),
            nullable=False,
            server_default='0',
            comment='Reservado logicamente para presupuestos aun no despachados',
        ),
    )


def downgrade() -> None:
    op.drop_column('productos', 'stock_reservado')
    op.drop_column('ordenes_trabajo', 'presupuesto_consolidado')
