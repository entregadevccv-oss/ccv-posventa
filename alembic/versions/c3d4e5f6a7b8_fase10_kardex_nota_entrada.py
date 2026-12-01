"""fase10_kardex_nota_entrada

Revision ID: c3d4e5f6a7b8
Revises: b2c3d4e5f6a7
Create Date: 2026-08-12 10:00:00.000000

WHY: Auditoría de brecha CTI v2, Fase 10.2/10.3 — Kardex (ledger de
     movimientos de inventario, append-only) y Nota de Entrada por
     Compra (RN-ENT-001 a 020). Segundo incremento del subsistema de
     Inventario/Compras, sobre la base de bodegas/stock por bodega de
     b2c3d4e5f6a7.

     - movimientos_inventario: un registro por cada entrada/salida de
       stock, con saldo_posterior ya calculado (evita recalcular el
       historial completo en el reporte de Kardex, incremento posterior).
     - notas_entrada / nota_entrada_items: cabecera y líneas de la compra.
       Cada línea referencia el movimiento de Kardex que generó.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'c3d4e5f6a7b8'
down_revision: Union[str, None] = 'b2c3d4e5f6a7'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'movimientos_inventario',
        sa.Column('producto_id', sa.UUID(), nullable=False),
        sa.Column('bodega_id', sa.UUID(), nullable=False),
        sa.Column('tipo', sa.String(length=10), nullable=False, comment='entrada | salida'),
        sa.Column('subtipo', sa.String(length=30), nullable=False, comment='compra_nacional, compra_importacion, ajuste_positivo, entrega_os, ...'),
        sa.Column('cantidad', sa.Integer(), nullable=False, comment='Siempre positiva — el signo lo da `tipo`'),
        sa.Column('costo_unitario', sa.Numeric(10, 2), nullable=True, comment='Costo de la entrada, o costo promedio de la bodega al momento de la salida'),
        sa.Column('saldo_posterior', sa.Integer(), nullable=False, comment='Stock de esa bodega/producto inmediatamente después de este movimiento'),
        sa.Column('referencia_tipo', sa.String(length=30), nullable=True, comment='nota_entrada, nota_salida, orden_trabajo, ajuste_manual, ...'),
        sa.Column('referencia_id', sa.UUID(), nullable=True, comment='ID del documento fuente — sin FK real por ser polimórfico'),
        sa.Column('usuario_id', sa.UUID(), nullable=True, comment='Usuario que generó el movimiento'),
        sa.Column('observaciones', sa.Text(), nullable=True),
        sa.Column('id', sa.UUID(), server_default=sa.text('(gen_random_uuid())'), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.ForeignKeyConstraint(['producto_id'], ['productos.id'], ondelete='RESTRICT'),
        sa.ForeignKeyConstraint(['bodega_id'], ['bodegas.id'], ondelete='RESTRICT'),
        sa.ForeignKeyConstraint(['usuario_id'], ['usuarios.id'], ondelete='SET NULL'),
    )

    op.create_table(
        'notas_entrada',
        sa.Column('numero_nota', sa.String(length=20), nullable=False, comment='Consecutivo autogenerado ENT-00001'),
        sa.Column('tipo_compra', sa.String(length=20), nullable=False, comment='nacional | importacion'),
        sa.Column('proveedor_id', sa.UUID(), nullable=False),
        sa.Column('bodega_id', sa.UUID(), nullable=False),
        sa.Column('orden_id', sa.UUID(), nullable=True, comment='Compra por demanda asociada a una OS específica (opcional)'),
        sa.Column('numero_factura', sa.String(length=50), nullable=True),
        sa.Column('usuario_id', sa.UUID(), nullable=True, comment='Usuario que registró la compra'),
        sa.Column('observaciones', sa.Text(), nullable=True),
        sa.Column('id', sa.UUID(), server_default=sa.text('(gen_random_uuid())'), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('numero_nota'),
        sa.ForeignKeyConstraint(['proveedor_id'], ['proveedores.id'], ondelete='RESTRICT'),
        sa.ForeignKeyConstraint(['bodega_id'], ['bodegas.id'], ondelete='RESTRICT'),
        sa.ForeignKeyConstraint(['orden_id'], ['ordenes_trabajo.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['usuario_id'], ['usuarios.id'], ondelete='SET NULL'),
    )

    op.create_table(
        'nota_entrada_items',
        sa.Column('nota_entrada_id', sa.UUID(), nullable=False),
        sa.Column('producto_id', sa.UUID(), nullable=False),
        sa.Column('cantidad', sa.Integer(), nullable=False),
        sa.Column('costo_unitario', sa.Numeric(10, 2), nullable=False),
        sa.Column('movimiento_id', sa.UUID(), nullable=True, comment='Movimiento de Kardex generado por esta línea'),
        sa.Column('id', sa.UUID(), server_default=sa.text('(gen_random_uuid())'), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.ForeignKeyConstraint(['nota_entrada_id'], ['notas_entrada.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['producto_id'], ['productos.id'], ondelete='RESTRICT'),
        sa.ForeignKeyConstraint(['movimiento_id'], ['movimientos_inventario.id'], ondelete='SET NULL'),
    )


def downgrade() -> None:
    op.drop_table('nota_entrada_items')
    op.drop_table('notas_entrada')
    op.drop_table('movimientos_inventario')
