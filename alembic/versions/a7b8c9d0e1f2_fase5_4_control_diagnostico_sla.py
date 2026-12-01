"""fase5_4_control_diagnostico_sla

Revision ID: a7b8c9d0e1f2
Revises: f6a7b8c9d0e1
Create Date: 2026-08-13 09:00:00.000000

WHY: Auditoría de brecha CTI v2, Fase 5.4 — Control del Diagnóstico / SLA
     (RN-CDG-001 a 016). Crea el control de tiempo (1 hora + hasta 2
     prórrogas de 15 min), su traza de prórrogas, y el historial de
     reasignaciones de técnico durante el diagnóstico.

     Alcance acordado con el usuario: sin scheduler nuevo (vencido/
     minutos_restantes se calculan on-demand, ver services/
     control_diagnostico.py), pero SÍ se aplica el gate literal de
     RN-CDG-016 — no se puede tocar el presupuesto en 'en_diagnostico'
     sin que el Jefe de Taller confirme primero.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'a7b8c9d0e1f2'
down_revision: Union[str, None] = 'f6a7b8c9d0e1'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'control_diagnostico_sla',
        sa.Column('orden_id', sa.UUID(), nullable=False),
        sa.Column('fecha_inicio', sa.DateTime(timezone=True), nullable=False, comment='RN-CDG-002: desde acá se cuenta 1 hora máximo'),
        sa.Column('prorrogas_autorizadas', sa.Integer(), nullable=False, server_default='0', comment='RN-CDG-004/005: 0, 1 o 2'),
        sa.Column('confirmado', sa.Boolean(), nullable=False, server_default=sa.false(), comment='RN-CDG-009: detiene el control'),
        sa.Column('fecha_confirmacion', sa.DateTime(timezone=True), nullable=True),
        sa.Column('confirmado_por_id', sa.UUID(), nullable=True),
        sa.Column('id', sa.UUID(), server_default=sa.text('(gen_random_uuid())'), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('orden_id'),
        sa.ForeignKeyConstraint(['orden_id'], ['ordenes_trabajo.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['confirmado_por_id'], ['empleados.id'], ondelete='SET NULL'),
    )

    op.create_table(
        'prorrogas_diagnostico',
        sa.Column('control_id', sa.UUID(), nullable=False),
        sa.Column('numero', sa.Integer(), nullable=False, comment='1 o 2 (RN-CDG-004/005)'),
        sa.Column('duracion_minutos', sa.Integer(), nullable=False, server_default='15'),
        sa.Column('autorizada_por_id', sa.UUID(), nullable=False),
        sa.Column('id', sa.UUID(), server_default=sa.text('(gen_random_uuid())'), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.ForeignKeyConstraint(['control_id'], ['control_diagnostico_sla.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['autorizada_por_id'], ['empleados.id'], ondelete='RESTRICT'),
    )

    op.create_table(
        'reasignaciones_tecnico',
        sa.Column('orden_id', sa.UUID(), nullable=False),
        sa.Column('tecnico_anterior_id', sa.UUID(), nullable=True),
        sa.Column('tecnico_nuevo_id', sa.UUID(), nullable=False),
        sa.Column('motivo', sa.Text(), nullable=True),
        sa.Column('id', sa.UUID(), server_default=sa.text('(gen_random_uuid())'), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.ForeignKeyConstraint(['orden_id'], ['ordenes_trabajo.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['tecnico_anterior_id'], ['empleados.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['tecnico_nuevo_id'], ['empleados.id'], ondelete='RESTRICT'),
    )


def downgrade() -> None:
    op.drop_table('reasignaciones_tecnico')
    op.drop_table('prorrogas_diagnostico')
    op.drop_table('control_diagnostico_sla')
