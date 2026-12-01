"""fase8_versionamiento_cotizacion

Revision ID: fc5dcc9a015b
Revises: e3731c300a6f
Create Date: 2026-08-11 14:20:00.000000

WHY: Auditoría de brecha CTI v2, Fase 8 — Nuevas Versiones del Presupuesto
     (RN-PREV), alcance incremental acordado con el usuario: NO se
     reconstruye el módulo de cotización como entidad separada con
     responsables de pago múltiples (eso quedó fuera de alcance) — se
     agrega versionamiento sobre el flujo ya en producción (líneas
     directas de OrdenTrabajo, reutilizado por CotizacionService).

     - ordenes_trabajo.version_cotizacion: ronda de cotización actual.
     - mano_obra_cotizada / orden_servicios / orden_productos .version:
       en qué ronda se creó o reincorporó cada línea.

     Todo con default=1 (server_default) para que las órdenes y líneas ya
     existentes queden consistentes con "primera versión" sin migración de
     datos adicional.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'fc5dcc9a015b'
down_revision: Union[str, None] = 'e3731c300a6f'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        'ordenes_trabajo',
        sa.Column(
            'version_cotizacion', sa.Integer(), nullable=False, server_default='1',
            comment='RN-PREV: ronda de cotización actual',
        ),
    )
    op.add_column(
        'mano_obra_cotizada',
        sa.Column(
            'version', sa.Integer(), nullable=False, server_default='1',
            comment='Ronda de cotización de esta línea',
        ),
    )
    op.add_column(
        'orden_servicios',
        sa.Column(
            'version', sa.Integer(), nullable=False, server_default='1',
            comment='Ronda de cotización de esta línea',
        ),
    )
    op.add_column(
        'orden_productos',
        sa.Column(
            'version', sa.Integer(), nullable=False, server_default='1',
            comment='Ronda de cotización de esta línea',
        ),
    )


def downgrade() -> None:
    op.drop_column('orden_productos', 'version')
    op.drop_column('orden_servicios', 'version')
    op.drop_column('mano_obra_cotizada', 'version')
    op.drop_column('ordenes_trabajo', 'version_cotizacion')
