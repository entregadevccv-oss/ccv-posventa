"""documento_firmas expedicion formatos CCV

Revision ID: 3c482d7324e5
Revises: 278debbc8668
Create Date: 2026-07-22 14:02:52.181357
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '3c482d7324e5'
down_revision: Union[str, None] = '278debbc8668'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'documento_firmas',
        sa.Column('orden_id', sa.UUID(), nullable=False, comment='Orden de trabajo a la que pertenece esta firma'),
        sa.Column('tipo_documento', sa.String(length=30), nullable=False, comment='sintomas_solicitud | cotizacion'),
        sa.Column('rol_firmante', sa.String(length=20), nullable=False, comment='asesor | cliente | jefe_taller'),
        sa.Column('nombre_firmante', sa.String(length=150), nullable=True, comment='Nombre de quien firmó, texto libre (opcional)'),
        sa.Column('numero_identificacion', sa.String(length=30), nullable=True, comment='C.C. de quien firmó (opcional)'),
        sa.Column('ruta_archivo', sa.String(length=500), nullable=False, comment='Ruta relativa dentro de UPLOAD_DIR al PNG de la firma'),
        sa.Column('id', sa.UUID(), server_default=sa.text('(gen_random_uuid())'), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
        sa.ForeignKeyConstraint(['orden_id'], ['ordenes_trabajo.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('orden_id', 'tipo_documento', 'rol_firmante', name='uq_documento_firma_rol'),
    )


def downgrade() -> None:
    op.drop_table('documento_firmas')
