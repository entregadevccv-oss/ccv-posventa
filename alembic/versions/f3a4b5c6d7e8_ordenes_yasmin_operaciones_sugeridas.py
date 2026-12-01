"""ordenes_yasmin_operaciones_sugeridas

Revision ID: f3a4b5c6d7e8
Revises: e2f3a4b5c6d7
Create Date: 2026-08-20 09:00:00.000000

WHY: docs/CTI_Fixes_QA_Yasmin.md, sección "Módulo Órdenes de Servicio" —
     ítem 47: nuevo campo "Operaciones sugeridas", distinto de
     síntomas/operaciones solicitadas (SintomaSolicitud) — texto libre,
     sin autogenerar todavía (pendiente confirmar con funcional).

     Aditiva simple: columna nullable, sin backfill (no hay dato previo
     que migrar — el campo no existía en ninguna forma anterior).
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'f3a4b5c6d7e8'
down_revision: Union[str, None] = 'e2f3a4b5c6d7'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        'ordenes_trabajo',
        sa.Column(
            'operaciones_sugeridas', sa.Text(), nullable=True,
            comment='Operaciones sugeridas — distinto de síntomas/operaciones solicitadas (QA Yasmin #47)',
        ),
    )


def downgrade() -> None:
    op.drop_column('ordenes_trabajo', 'operaciones_sugeridas')
