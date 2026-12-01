"""fase3_siniestro_inventario_gate

Revision ID: ff4eba316860
Revises: 69fe3c18a20b
Create Date: 2026-08-11 10:35:00.000000

WHY: Auditoría de brecha CTI v2 (docs/CTI_Implementacion_Escenarios.md,
     Fase 3 — Recepción / Fase 4 — Inventario de Ingreso):

     - OrdenTrabajo.identificador_siniestro / numero_poliza: campos que v2
       exige cuando tipo_ingreso='aseguradora' (RN-REC-024/025) y que no
       existían en ningún lado del modelo.
     - OrdenTrabajo.requiere_inventario_ingreso: booleano que el Asesor
       decide en la recepción (RN-REC-022/023) — sin esto no había forma
       de saber si el inventario de ingreso era obligatorio para esa OS.
     - InventarioRecepcion.finalizado / fecha_finalizacion: sin esto el
       gate de RN-INV-001/008 ("bloquear el avance a inspección hasta
       finalizar el inventario obligatorio") no tenía nada que verificar.

     server_default='false' en requiere_inventario_ingreso y finalizado
     para que las OS/inventarios ya existentes en producción no queden
     retroactivamente bloqueados por una regla que no existía cuando se
     crearon.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'ff4eba316860'
down_revision: Union[str, None] = '69fe3c18a20b'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        'ordenes_trabajo',
        sa.Column(
            'identificador_siniestro', sa.String(50), nullable=True,
            comment="Obligatorio si tipo_ingreso='aseguradora' (RN-REC-024/025)",
        ),
    )
    op.add_column(
        'ordenes_trabajo',
        sa.Column(
            'numero_poliza', sa.String(50), nullable=True,
            comment="Obligatorio si tipo_ingreso='aseguradora' (RN-REC-024/025)",
        ),
    )
    op.add_column(
        'ordenes_trabajo',
        sa.Column(
            'requiere_inventario_ingreso', sa.Boolean(), nullable=False, server_default=sa.false(),
            comment="Decidido por el Asesor en la recepción (RN-REC-022/023)",
        ),
    )
    op.add_column(
        'inventario_recepcion',
        sa.Column(
            'finalizado', sa.Boolean(), nullable=False, server_default=sa.false(),
            comment="RN-INV-001/008: True solo cuando asesor y cliente ya firmaron",
        ),
    )
    op.add_column(
        'inventario_recepcion',
        sa.Column('fecha_finalizacion', sa.DateTime(timezone=True), nullable=True),
    )


def downgrade() -> None:
    op.drop_column('inventario_recepcion', 'fecha_finalizacion')
    op.drop_column('inventario_recepcion', 'finalizado')
    op.drop_column('ordenes_trabajo', 'requiere_inventario_ingreso')
    op.drop_column('ordenes_trabajo', 'numero_poliza')
    op.drop_column('ordenes_trabajo', 'identificador_siniestro')
