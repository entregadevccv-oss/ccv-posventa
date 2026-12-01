"""fase5_separar_inspeccion_asignacion_pri

Revision ID: e3731c300a6f
Revises: ff4eba316860
Create Date: 2026-08-11 12:10:00.000000

WHY: Auditoría de brecha CTI v2 (docs/CTI_Implementacion_Escenarios.md,
     Fase 5.1/5.2/5.3 — Inspección, Prueba de Ruta Inicial, Asignación de
     Técnico Responsable), bloque 3:

     - ordenes_trabajo.fecha_inspeccion: separa Inspección de Asignación de
       Técnico (antes fusionadas en una sola llamada) — marca cuándo se
       completó la inspección, independiente de si ya se asignó técnico.
     - pruebas_ruta.tipo: distingue esta prueba (Fase 5, diagnóstico) de la
       Prueba de Ruta Final (Fase 11, aún sin implementar) que reutilizará
       el mismo modelo.
     - pruebas_ruta.finalizada: RN-PRI-009 — inmutable tras finalizar.

NOTE: pruebas_ruta ya tenía filas creadas por el flujo anterior (un solo
      POST con datos de inicio Y cierre a la vez) — se backfillea
      finalizada=true para las que ya tienen fecha_hora_final, porque bajo
      el flujo anterior esas ya representaban un registro completo. Sin
      este backfill, órdenes que ya pasaron su prueba de ruta quedarían
      bloqueadas retroactivamente por el nuevo gate en asignar_tecnico
      (RN-INS-007/008).
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'e3731c300a6f'
down_revision: Union[str, None] = 'ff4eba316860'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        'ordenes_trabajo',
        sa.Column(
            'fecha_inspeccion', sa.DateTime(timezone=True), nullable=True,
            comment='Cuándo se completó la inspección (separada de la asignación de técnico)',
        ),
    )
    op.add_column(
        'pruebas_ruta',
        sa.Column(
            'tipo', sa.String(10), nullable=False, server_default='inicial',
            comment='inicial (Fase 5) | final (Fase 11)',
        ),
    )
    op.add_column(
        'pruebas_ruta',
        sa.Column(
            'finalizada', sa.Boolean(), nullable=False, server_default=sa.false(),
            comment='RN-PRI-009: inmutable tras finalizar',
        ),
    )

    pruebas_ruta = sa.table(
        'pruebas_ruta',
        sa.column('finalizada', sa.Boolean()),
        sa.column('fecha_hora_final', sa.DateTime(timezone=True)),
    )
    op.execute(
        pruebas_ruta.update()
        .where(pruebas_ruta.c.fecha_hora_final.isnot(None))
        .values(finalizada=True)
    )

    # WHY: ordenes ya en/tras 'en_diagnostico' obviamente ya pasaron su
    # inspección bajo el flujo anterior -- backfill para no dejarlas con
    # fecha_inspeccion NULL (que ahora significaria "nunca inspeccionada").
    ordenes_trabajo = sa.table(
        'ordenes_trabajo',
        sa.column('estado', sa.String()),
        sa.column('fecha_inspeccion', sa.DateTime(timezone=True)),
        sa.column('created_at', sa.DateTime(timezone=True)),
    )
    op.execute(
        ordenes_trabajo.update()
        .where(ordenes_trabajo.c.estado.notin_(['abierta', 'cancelada']))
        .values(fecha_inspeccion=ordenes_trabajo.c.created_at)
    )


def downgrade() -> None:
    op.drop_column('pruebas_ruta', 'finalizada')
    op.drop_column('pruebas_ruta', 'tipo')
    op.drop_column('ordenes_trabajo', 'fecha_inspeccion')
