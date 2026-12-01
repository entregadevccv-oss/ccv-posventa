"""cliente_telefono_indicativo_codigo_dane

Revision ID: b9c0d1e2f3a4
Revises: a8b9c0d1e2f3
Create Date: 2026-08-14 09:00:00.000000

WHY: Pedido del usuario sobre el módulo Clientes (ago 2026):
     - Renombra Cliente.movil_contacto -> telefono y telefono_fijo ->
       telefono_adicional, y agrega indicativo_telefono/
       indicativo_telefono_adicional (selector de país en el frontend) —
       el número en sí queda como 10 dígitos sin importar el país
       (antes el regex exigía específicamente celular colombiano).
     - Agrega codigo_dane (nullable, sin datos aún) a departamentos/
       ciudades — listo para el import masivo desde
       DAVIPOLA_municipios.xlsx cuando el usuario lo comparta (fase
       separada, fuera de esta migración).

     Backfill: indicativo_telefono se llena con '+57' para todas las filas
     existentes (mismo criterio que el default de la columna) — no hay
     pérdida de datos, solo se le da nombre nuevo a lo que ya existía.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'b9c0d1e2f3a4'
down_revision: Union[str, None] = 'a8b9c0d1e2f3'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table('clientes') as batch_op:
        batch_op.alter_column(
            'movil_contacto', new_column_name='telefono',
            existing_type=sa.String(length=20), type_=sa.String(length=10),
        )
        batch_op.alter_column(
            'telefono_fijo', new_column_name='telefono_adicional',
            existing_type=sa.String(length=20), type_=sa.String(length=10),
        )
        batch_op.add_column(
            sa.Column(
                'indicativo_telefono', sa.String(length=5), nullable=False,
                server_default='+57', comment='Indicativo de país del teléfono principal — default Colombia',
            )
        )
        batch_op.add_column(
            sa.Column(
                'indicativo_telefono_adicional', sa.String(length=5), nullable=True,
                comment='Indicativo de país del teléfono adicional — solo si telefono_adicional está presente',
            )
        )

    op.add_column(
        'departamentos',
        sa.Column('codigo_dane', sa.String(length=2), nullable=True, comment='Código DANE del departamento (2 dígitos)'),
    )
    op.add_column(
        'ciudades',
        sa.Column('codigo_dane', sa.String(length=5), nullable=True, comment='Código DANE del municipio (5 dígitos)'),
    )


def downgrade() -> None:
    op.drop_column('ciudades', 'codigo_dane')
    op.drop_column('departamentos', 'codigo_dane')

    with op.batch_alter_table('clientes') as batch_op:
        batch_op.drop_column('indicativo_telefono_adicional')
        batch_op.drop_column('indicativo_telefono')
        batch_op.alter_column(
            'telefono_adicional', new_column_name='telefono_fijo',
            existing_type=sa.String(length=10), type_=sa.String(length=20),
        )
        batch_op.alter_column(
            'telefono', new_column_name='movil_contacto',
            existing_type=sa.String(length=10), type_=sa.String(length=20),
        )
