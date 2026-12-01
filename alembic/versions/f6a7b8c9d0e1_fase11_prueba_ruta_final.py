"""fase11_prueba_ruta_final

Revision ID: f6a7b8c9d0e1
Revises: e5f6a7b8c9d0
Create Date: 2026-08-12 16:00:00.000000

WHY: Auditoría de brecha CTI v2, Fase 11 — Prueba de Ruta Final
     (RN-PRF-001 a 013). Reutiliza pruebas_ruta (tipo='final', ya
     anticipado desde la migración e3731c300a6f) — solo agrega el
     resultado binario que decide si la orden pasa a 'control_calidad'
     (aprobada) o permanece 'en_reparacion' (no_aprobada).
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'f6a7b8c9d0e1'
down_revision: Union[str, None] = 'e5f6a7b8c9d0'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        'pruebas_ruta',
        sa.Column(
            'resultado', sa.String(length=15), nullable=True,
            comment="aprobada | no_aprobada — RN-PRF, solo tipo='final'",
        ),
    )


def downgrade() -> None:
    op.drop_column('pruebas_ruta', 'resultado')
