"""configuracion documentos empresa logo pie pagina

Revision ID: 21de7e47eb1a
Revises: 9218b004351d
Create Date: 2026-07-23 16:07:30.683259
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '21de7e47eb1a'
down_revision: Union[str, None] = '9218b004351d'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'configuracion_documentos',
        sa.Column('nombre_empresa', sa.String(length=200), nullable=False, comment='Nombre de la empresa impreso en el encabezado de cada formato'),
        sa.Column('nit', sa.String(length=50), nullable=True),
        sa.Column('direccion', sa.String(length=200), nullable=True),
        sa.Column('telefono', sa.String(length=30), nullable=True),
        sa.Column('pie_pagina', sa.Text(), nullable=True, comment='Texto libre repetido en el pie de página de cada hoja (además de número de página y fecha, automáticos)'),
        sa.Column('logo_ruta', sa.String(length=500), nullable=True, comment='Ruta relativa dentro de UPLOAD_DIR al logo (mismo patrón de disco que VehiculoFoto/DocumentoFirma)'),
        sa.Column('id', sa.UUID(), server_default=sa.text('(gen_random_uuid())'), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
        sa.PrimaryKeyConstraint('id'),
    )


def downgrade() -> None:
    op.drop_table('configuracion_documentos')
