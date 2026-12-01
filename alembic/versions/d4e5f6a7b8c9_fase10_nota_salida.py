"""fase10_nota_salida

Revision ID: d4e5f6a7b8c9
Revises: c3d4e5f6a7b8
Create Date: 2026-08-12 12:00:00.000000

WHY: Auditoría de brecha CTI v2, Fase 10.5 — Nota de Salida: entrega de
     repuestos a la OS (RN-SAL-001 a 016). Tercer incremento del
     subsistema de Inventario/Compras — cierra el ciclo compra -> stock
     -> entrega física que empezó en b2c3d4e5f6a7/c3d4e5f6a7b8.

     - notas_salida: una única por OS (orden_id unique).
     - nota_salida_items: una línea por OrdenProducto aprobado, con
       cantidad_solicitada vs cantidad_entregada acumulada — cada entrega
       parcial ya queda en el Kardex (movimientos_inventario), así que no
       se modela una tabla de "entregas" aparte.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'd4e5f6a7b8c9'
down_revision: Union[str, None] = 'c3d4e5f6a7b8'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'notas_salida',
        sa.Column('orden_id', sa.UUID(), nullable=False),
        sa.Column('numero_nota', sa.String(length=20), nullable=False, comment='Consecutivo autogenerado SAL-00001'),
        sa.Column('estado', sa.String(length=20), nullable=False, server_default='pendiente', comment='pendiente | completa'),
        sa.Column('usuario_id', sa.UUID(), nullable=True),
        sa.Column('id', sa.UUID(), server_default=sa.text('(gen_random_uuid())'), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('orden_id'),
        sa.UniqueConstraint('numero_nota'),
        sa.ForeignKeyConstraint(['orden_id'], ['ordenes_trabajo.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['usuario_id'], ['usuarios.id'], ondelete='SET NULL'),
    )

    op.create_table(
        'nota_salida_items',
        sa.Column('nota_salida_id', sa.UUID(), nullable=False),
        sa.Column('orden_producto_id', sa.UUID(), nullable=False),
        sa.Column('producto_id', sa.UUID(), nullable=False),
        sa.Column('cantidad_solicitada', sa.Integer(), nullable=False),
        sa.Column('cantidad_entregada', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('id', sa.UUID(), server_default=sa.text('(gen_random_uuid())'), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('orden_producto_id'),
        sa.ForeignKeyConstraint(['nota_salida_id'], ['notas_salida.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['orden_producto_id'], ['orden_productos.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['producto_id'], ['productos.id'], ondelete='RESTRICT'),
    )


def downgrade() -> None:
    op.drop_table('nota_salida_items')
    op.drop_table('notas_salida')
