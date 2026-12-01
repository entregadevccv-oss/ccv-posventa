"""fase9_ejecutor_por_linea

Revision ID: a1b2c3d4e5f6
Revises: fc5dcc9a015b
Create Date: 2026-08-11 16:00:00.000000

WHY: Auditoría de brecha CTI v2, Fase 9 — Planificación y Asignación de la
     Reparación (RN-PLA), alcance incremental acordado con el usuario: se
     agrega el ejecutor (técnico interno o externo, ver
     Empleado.tipo_tecnico/especialidades) directamente sobre las líneas de
     mano_obra_cotizada / orden_servicios ya existentes — sin crear una
     entidad "Orden de Trabajo" separada. Mismo criterio que Fase 8
     (fc5dcc9a015b).

     - mano_obra_cotizada.ejecutor_id, orden_servicios.ejecutor_id: FK
       nullable a empleados — solo se asigna sobre líneas ya aprobadas por
       el cliente (ver PlanificacionService).
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'a1b2c3d4e5f6'
down_revision: Union[str, None] = 'fc5dcc9a015b'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        'mano_obra_cotizada',
        sa.Column(
            'ejecutor_id', sa.UUID(), nullable=True,
            comment='RN-PLA-009: técnico responsable de ejecutar esta línea aprobada',
        ),
    )
    with op.batch_alter_table('mano_obra_cotizada') as batch_op:
        batch_op.create_foreign_key(
            'fk_mano_obra_cotizada_ejecutor_id', 'empleados', ['ejecutor_id'], ['id'], ondelete='SET NULL'
        )

    op.add_column(
        'orden_servicios',
        sa.Column(
            'ejecutor_id', sa.UUID(), nullable=True,
            comment='RN-PLA-009: técnico responsable de ejecutar esta línea aprobada',
        ),
    )
    with op.batch_alter_table('orden_servicios') as batch_op:
        batch_op.create_foreign_key(
            'fk_orden_servicios_ejecutor_id', 'empleados', ['ejecutor_id'], ['id'], ondelete='SET NULL'
        )


def downgrade() -> None:
    with op.batch_alter_table('orden_servicios') as batch_op:
        batch_op.drop_constraint('fk_orden_servicios_ejecutor_id', type_='foreignkey')
        batch_op.drop_column('ejecutor_id')

    with op.batch_alter_table('mano_obra_cotizada') as batch_op:
        batch_op.drop_constraint('fk_mano_obra_cotizada_ejecutor_id', type_='foreignkey')
        batch_op.drop_column('ejecutor_id')
