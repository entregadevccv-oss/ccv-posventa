"""empleados_tipo_tecnico

Revision ID: 69fe3c18a20b
Revises: 047686e69939
Create Date: 2026-08-11 10:05:02.693270

WHY: Auditoría de brecha CTI v2 (docs/CTI_Implementacion_Escenarios.md,
     Fase 5.3 — Asignación de Técnico Responsable). RN-AST-003/004
     distingue técnico Interno (solo asignable por Jefe de Taller, solo
     si Activo) de Externo (asignable también por Asesor de Posventa,
     requiere especialidad — RN-AST-005/006). El modelo Empleado no tenía
     ninguna forma de distinguir esto — se agrega tipo_tecnico con
     server_default='interno' para que los ~8 empleados ya sembrados
     (todo personal propio del taller) queden clasificados correctamente
     sin intervención manual.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '69fe3c18a20b'
down_revision: Union[str, None] = '047686e69939'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        'empleados',
        sa.Column(
            'tipo_tecnico', sa.String(20), nullable=False, server_default='interno',
            comment='interno | externo — RN-AST-003/004/005/006',
        ),
    )


def downgrade() -> None:
    op.drop_column('empleados', 'tipo_tecnico')
