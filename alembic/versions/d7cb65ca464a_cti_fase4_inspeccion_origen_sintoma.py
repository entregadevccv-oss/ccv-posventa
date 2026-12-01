"""cti_fase4_inspeccion_origen_sintoma

Revision ID: d7cb65ca464a
Revises: b3fc5c7fbb6b
Create Date: 2026-07-06 17:37:11.008767

WHY: Autogenerate detecto falsos positivos de ALTER COLUMN TYPE (UUID vs
     VARCHAR/NUMERIC) y recreacion de FKs propios de SQLite; se limpio a
     mano dejando solo el cambio real de Fase 4 (columna origen en
     sintomas_solicitudes), siguiendo la convencion del proyecto.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'd7cb65ca464a'
down_revision: Union[str, None] = 'b3fc5c7fbb6b'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        'sintomas_solicitudes',
        sa.Column(
            'origen',
            sa.String(length=20),
            nullable=False,
            server_default='recepcion',
            comment='recepcion | inspeccion — RN-INS-002/003/004',
        ),
    )


def downgrade() -> None:
    op.drop_column('sintomas_solicitudes', 'origen')
