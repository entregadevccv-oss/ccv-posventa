"""fase10_movimientos_otros

Revision ID: e5f6a7b8c9d0
Revises: d4e5f6a7b8c9
Create Date: 2026-08-12 14:00:00.000000

WHY: Auditoría de brecha CTI v2, Fase 10.4/10.6 — Otros Movimientos de
     Entrada/Salida (RN-MEN-001 a 025, RN-OMS-001 a 017). No requieren
     tablas nuevas — reutilizan movimientos_inventario (Kardex) con
     subtipos adicionales validados en el servicio — salvo
     bodega_destino_id, necesario para el par traslado_enviado/
     traslado_recibido (movimientos_inventario solo tenía una bodega).
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'e5f6a7b8c9d0'
down_revision: Union[str, None] = 'd4e5f6a7b8c9'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        'movimientos_inventario',
        sa.Column(
            'bodega_destino_id', sa.UUID(), nullable=True,
            comment="Solo subtipo='traslado_enviado': bodega destino del traslado",
        ),
    )
    with op.batch_alter_table('movimientos_inventario') as batch_op:
        batch_op.create_foreign_key(
            'fk_movimientos_inventario_bodega_destino_id', 'bodegas', ['bodega_destino_id'], ['id'], ondelete='RESTRICT'
        )


def downgrade() -> None:
    with op.batch_alter_table('movimientos_inventario') as batch_op:
        batch_op.drop_constraint('fk_movimientos_inventario_bodega_destino_id', type_='foreignkey')
        batch_op.drop_column('bodega_destino_id')
