"""catalogo_items_vinculo_producto

WHY: catalogo_items (repuestos/MO del Excel maestro, Paquetes de Servicio)
     y productos (inventario real con stock, M3) son catalogos separados
     que nunca se cruzaron. Vinculo opcional para que "aplicar paquete a
     una orden" pueda chequear/reservar stock real de los componentes
     tipo repuesto/consumible. Autogenerate detecto los mismos falsos
     positivos de siempre (ALTER COLUMN TYPE UUID en decenas de tablas no
     relacionadas) — se limpio a mano dejando solo el cambio real.

Revision ID: c62905e8ab9e
Revises: afb96262f350
Create Date: 2026-07-14 14:39:12.125467
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'c62905e8ab9e'
down_revision: Union[str, None] = 'afb96262f350'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table('catalogo_items') as batch_op:
        batch_op.add_column(
            sa.Column(
                'producto_id', sa.UUID(), nullable=True,
                comment='Producto de inventario real vinculado — solo repuesto/consumible',
            )
        )
        batch_op.create_foreign_key(
            'fk_catalogo_items_producto_id', 'productos', ['producto_id'], ['id'], ondelete='SET NULL'
        )


def downgrade() -> None:
    with op.batch_alter_table('catalogo_items') as batch_op:
        batch_op.drop_constraint('fk_catalogo_items_producto_id', type_='foreignkey')
        batch_op.drop_column('producto_id')
