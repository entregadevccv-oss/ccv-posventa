"""marca_es_propia_logo_multimarcas

Revision ID: a2ee878bf542
Revises: 951579307ca2
Create Date: 2026-07-30 10:44:49.987138
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'a2ee878bf542'
down_revision: Union[str, None] = '951579307ca2'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# WHY: autogenerate detecta cientos de falsos positivos de alter_column en
# SQLite (NUMERIC/VARCHAR -> UUID en columnas ya existentes, no soportado —
# ver feedback_migraciones_sqlite) — esta migración se reescribió a mano
# para dejar solo lo real: 2 columnas nuevas en marcas (multimarcas).
def upgrade() -> None:
    with op.batch_alter_table('marcas', schema=None) as batch_op:
        batch_op.add_column(
            sa.Column(
                'es_propia', sa.Boolean(), nullable=False, server_default=sa.false(),
                comment='Marca oficial que la empresa representa — habilita logo propio en los 7 formatos PDF (multimarcas)',
            )
        )
        batch_op.add_column(
            sa.Column(
                'logo_ruta', sa.String(length=500), nullable=True,
                comment='Ruta relativa dentro de UPLOAD_DIR al logo de la marca (mismo patrón que ConfiguracionDocumentos.logo_ruta); solo tiene efecto si es_propia=True',
            )
        )


def downgrade() -> None:
    with op.batch_alter_table('marcas', schema=None) as batch_op:
        batch_op.drop_column('logo_ruta')
        batch_op.drop_column('es_propia')
