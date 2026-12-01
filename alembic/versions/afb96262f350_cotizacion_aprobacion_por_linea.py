"""cotizacion_aprobacion_por_linea

WHY: Modulo de cotizacion — aprobacion por linea individual del cliente
     sobre mano de obra/repuestos ya digitados (M3), via link magico sin
     login. Autogenerate detecto los mismos falsos positivos de siempre
     (ALTER COLUMN TYPE UUID/VARCHAR/NUMERIC y recreacion de FKs de
     SQLite); se limpio a mano dejando solo los cambios reales.

Revision ID: afb96262f350
Revises: 7eaaf7e7eaaa
Create Date: 2026-07-14 12:19:00.512334
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'afb96262f350'
down_revision: Union[str, None] = '7eaaf7e7eaaa'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'tokens_acceso_cliente',
        sa.Column('token', sa.String(length=64), nullable=False, comment='Secreto de acceso — generado con secrets.token_urlsafe, no es el id'),
        sa.Column('orden_id', sa.UUID(), nullable=False, comment='Orden de trabajo (cotizacion) a la que da acceso este token'),
        sa.Column('fecha_expiracion', sa.DateTime(timezone=True), nullable=False, comment='Despues de esta fecha el token deja de ser valido'),
        sa.Column('fecha_confirmacion', sa.DateTime(timezone=True), nullable=True, comment='Cuando el cliente envio sus aprobaciones — None si aun no respondio'),
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
        sa.ForeignKeyConstraint(['orden_id'], ['ordenes_trabajo.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(op.f('ix_tokens_acceso_cliente_token'), 'tokens_acceso_cliente', ['token'], unique=True)

    op.add_column(
        'mano_obra_cotizada',
        sa.Column('aprobado_cliente', sa.Boolean(), nullable=True, comment='None=pendiente, True=aprobado, False=rechazado por el cliente'),
    )
    op.add_column(
        'orden_productos',
        sa.Column('aprobado_cliente', sa.Boolean(), nullable=True, comment='None=pendiente, True=aprobado, False=rechazado por el cliente'),
    )


def downgrade() -> None:
    op.drop_column('orden_productos', 'aprobado_cliente')
    op.drop_column('mano_obra_cotizada', 'aprobado_cliente')
    op.drop_index(op.f('ix_tokens_acceso_cliente_token'), table_name='tokens_acceso_cliente')
    op.drop_table('tokens_acceso_cliente')
