"""fase10_bodegas_stock_por_bodega

Revision ID: b2c3d4e5f6a7
Revises: a1b2c3d4e5f6
Create Date: 2026-08-11 18:00:00.000000

WHY: Auditoría de brecha CTI v2, Fase 10.1 — catálogo de Bodegas (RN-BOD)
     y saldo de stock por bodega (ProductoBodegaStock). Primer incremento
     del subsistema de Inventario/Compras (76 RN entre PRV/BOD/ENT/MEN/
     SAL/OMS/KDX) — el resto (Notas de Entrada/Salida, Kardex) se
     construye en incrementos posteriores sobre esta base.

     - bodegas: catálogo nuevo, soft-delete (mismo patrón que proveedores).
     - producto_bodega_stock: saldo físico por (producto, bodega).
     - Backfill: se crea una bodega "BOD-001 / Bodega Principal" y se
       copia ahí el stock_actual/costo_promedio que ya tenía cada
       Producto — sin esto, el inventario real ya existente quedaría
       huérfano al introducir el stock particionado por bodega.
       Producto.stock_actual/costo_promedio NO se tocan: siguen siendo el
       agregado global, ahora sincronizado por el código de aplicación
       (ver services/inventario_bodegas.py) en vez de ser la fuente única.
"""
import uuid
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'b2c3d4e5f6a7'
down_revision: Union[str, None] = 'a1b2c3d4e5f6'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'bodegas',
        sa.Column('codigo_bodega', sa.String(length=20), nullable=False, comment='Código único de la bodega'),
        sa.Column('nombre', sa.String(length=100), nullable=False, comment='Nombre único de la bodega (RN-BOD)'),
        sa.Column('direccion', sa.Text(), nullable=True, comment='Dirección física de la bodega'),
        sa.Column('responsable', sa.String(length=255), nullable=True, comment='Persona responsable de la bodega'),
        sa.Column('id', sa.UUID(), server_default=sa.text('(gen_random_uuid())'), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
        sa.Column('deleted_at', sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('codigo_bodega'),
        sa.UniqueConstraint('nombre'),
    )

    op.create_table(
        'producto_bodega_stock',
        sa.Column('producto_id', sa.UUID(), nullable=False, comment='Repuesto/producto al que pertenece este saldo'),
        sa.Column('bodega_id', sa.UUID(), nullable=False, comment='Bodega donde está físicamente este saldo'),
        sa.Column('stock_actual', sa.Integer(), nullable=False, server_default='0', comment='Saldo físico de este producto en esta bodega'),
        sa.Column('costo_promedio', sa.Numeric(10, 2), nullable=True, comment='Costo promedio ponderado de este producto en esta bodega'),
        sa.Column('id', sa.UUID(), server_default=sa.text('(gen_random_uuid())'), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.ForeignKeyConstraint(['producto_id'], ['productos.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['bodega_id'], ['bodegas.id'], ondelete='RESTRICT'),
        sa.UniqueConstraint('producto_id', 'bodega_id', name='uq_producto_bodega_stock_producto_bodega'),
    )

    bind = op.get_bind()
    bodega_id = uuid.uuid4().hex
    bind.execute(
        sa.text(
            "INSERT INTO bodegas (id, codigo_bodega, nombre) VALUES (:id, 'BOD-001', 'Bodega Principal')"
        ),
        {"id": bodega_id},
    )

    productos = bind.execute(sa.text("SELECT id, stock_actual, costo_promedio FROM productos")).fetchall()
    for producto_id, stock_actual, costo_promedio in productos:
        bind.execute(
            sa.text(
                "INSERT INTO producto_bodega_stock (id, producto_id, bodega_id, stock_actual, costo_promedio) "
                "VALUES (:id, :producto_id, :bodega_id, :stock_actual, :costo_promedio)"
            ),
            {
                "id": uuid.uuid4().hex,
                "producto_id": producto_id,
                "bodega_id": bodega_id,
                "stock_actual": stock_actual,
                "costo_promedio": costo_promedio,
            },
        )


def downgrade() -> None:
    op.drop_table('producto_bodega_stock')
    op.drop_table('bodegas')
