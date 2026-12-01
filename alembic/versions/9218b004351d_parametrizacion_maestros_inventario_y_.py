"""parametrizacion maestros inventario y fk en producto

Revision ID: 9218b004351d
Revises: 469d38fdb131
Create Date: 2026-07-23 14:50:16.818087
"""
import uuid
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '9218b004351d'
down_revision: Union[str, None] = '469d38fdb131'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# WHY: (tabla_catalogo, columna_vieja_en_productos, columna_fk_nueva) — se
# reusa para el backfill y para el downgrade.
_CATALOGOS = [
    ("marcas_producto", "marca", "marca_id"),
    ("lineas_producto", "linea_producto", "linea_producto_id"),
    ("tipos_producto", "tipo_producto", "tipo_producto_id"),
    ("categorias_producto", "categoria", "categoria_id"),
    ("unidades_medida", "unidad_medida", "unidad_medida_id"),
]
# Las 3 que eran NOT NULL como texto libre — vuelven NOT NULL como FK.
_OBLIGATORIAS = {"linea_producto_id", "tipo_producto_id", "unidad_medida_id"}


def upgrade() -> None:
    # 1. Tablas de catálogo nuevas.
    op.create_table(
        'categorias_producto',
        sa.Column('nombre', sa.String(length=100), nullable=False),
        sa.Column('activo', sa.Boolean(), nullable=False),
        sa.Column('id', sa.UUID(), server_default=sa.text('(gen_random_uuid())'), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('nombre'),
    )
    op.create_table(
        'lineas_producto',
        sa.Column('nombre', sa.String(length=100), nullable=False),
        sa.Column('activo', sa.Boolean(), nullable=False),
        sa.Column('id', sa.UUID(), server_default=sa.text('(gen_random_uuid())'), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('nombre'),
    )
    op.create_table(
        'marcas_producto',
        sa.Column('nombre', sa.String(length=100), nullable=False),
        sa.Column('activo', sa.Boolean(), nullable=False),
        sa.Column('id', sa.UUID(), server_default=sa.text('(gen_random_uuid())'), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('nombre'),
    )
    op.create_table(
        'tipos_producto',
        sa.Column('nombre', sa.String(length=100), nullable=False),
        sa.Column('activo', sa.Boolean(), nullable=False),
        sa.Column('id', sa.UUID(), server_default=sa.text('(gen_random_uuid())'), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('nombre'),
    )
    op.create_table(
        'unidades_medida',
        sa.Column('nombre', sa.String(length=20), nullable=False),
        sa.Column('activo', sa.Boolean(), nullable=False),
        sa.Column('id', sa.UUID(), server_default=sa.text('(gen_random_uuid())'), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('nombre'),
    )

    # 2. Columnas FK nuevas en productos — NULLABLE por ahora (taller.db ya
    #    tiene filas reales; se vuelven NOT NULL en el paso 4, después del
    #    backfill).
    op.add_column('productos', sa.Column('linea_producto_id', sa.UUID(), nullable=True))
    op.add_column('productos', sa.Column('tipo_producto_id', sa.UUID(), nullable=True))
    op.add_column('productos', sa.Column('unidad_medida_id', sa.UUID(), nullable=True))
    op.add_column('productos', sa.Column('categoria_id', sa.UUID(), nullable=True))
    op.add_column('productos', sa.Column('marca_id', sa.UUID(), nullable=True))

    # 3. Backfill: por cada valor de texto distinto ya presente en
    #    productos, crear (o reusar) la fila de catálogo y apuntar el FK.
    bind = op.get_bind()
    for tabla_catalogo, columna_vieja, columna_fk in _CATALOGOS:
        valores = bind.execute(
            sa.text(f"SELECT DISTINCT {columna_vieja} FROM productos WHERE {columna_vieja} IS NOT NULL")
        ).scalars().all()
        for valor in valores:
            existente = bind.execute(
                sa.text(f"SELECT id FROM {tabla_catalogo} WHERE nombre = :nombre"),
                {"nombre": valor},
            ).scalar_one_or_none()
            if existente is None:
                bind.execute(
                    sa.text(f"INSERT INTO {tabla_catalogo} (id, nombre, activo) VALUES (:id, :nombre, true)"),
                    {"id": uuid.uuid4().hex, "nombre": valor},
                )
            bind.execute(
                sa.text(
                    f"UPDATE productos SET {columna_fk} = "
                    f"(SELECT id FROM {tabla_catalogo} WHERE nombre = :nombre) "
                    f"WHERE {columna_vieja} = :nombre"
                ),
                {"nombre": valor},
            )

    # 4. FKs, NOT NULL en las 3 obligatorias, y drop de las columnas de texto viejas.
    with op.batch_alter_table('productos') as batch_op:
        batch_op.create_foreign_key(
            'fk_productos_linea_producto_id', 'lineas_producto', ['linea_producto_id'], ['id'], ondelete='RESTRICT'
        )
        batch_op.create_foreign_key(
            'fk_productos_tipo_producto_id', 'tipos_producto', ['tipo_producto_id'], ['id'], ondelete='RESTRICT'
        )
        batch_op.create_foreign_key(
            'fk_productos_unidad_medida_id', 'unidades_medida', ['unidad_medida_id'], ['id'], ondelete='RESTRICT'
        )
        batch_op.create_foreign_key(
            'fk_productos_categoria_id', 'categorias_producto', ['categoria_id'], ['id'], ondelete='RESTRICT'
        )
        batch_op.create_foreign_key(
            'fk_productos_marca_id', 'marcas_producto', ['marca_id'], ['id'], ondelete='RESTRICT'
        )
        batch_op.alter_column('linea_producto_id', existing_type=sa.UUID(), nullable=False)
        batch_op.alter_column('tipo_producto_id', existing_type=sa.UUID(), nullable=False)
        batch_op.alter_column('unidad_medida_id', existing_type=sa.UUID(), nullable=False)
        batch_op.drop_column('linea_producto')
        batch_op.drop_column('tipo_producto')
        batch_op.drop_column('unidad_medida')
        batch_op.drop_column('categoria')
        batch_op.drop_column('marca')


def downgrade() -> None:
    with op.batch_alter_table('productos') as batch_op:
        batch_op.add_column(sa.Column('linea_producto', sa.String(length=100), nullable=True))
        batch_op.add_column(sa.Column('tipo_producto', sa.String(length=100), nullable=True))
        batch_op.add_column(sa.Column('unidad_medida', sa.String(length=20), nullable=True))
        batch_op.add_column(sa.Column('categoria', sa.String(length=100), nullable=True))
        batch_op.add_column(sa.Column('marca', sa.String(length=100), nullable=True))

    bind = op.get_bind()
    for tabla_catalogo, columna_vieja, columna_fk in _CATALOGOS:
        bind.execute(
            sa.text(
                f"UPDATE productos SET {columna_vieja} = "
                f"(SELECT nombre FROM {tabla_catalogo} WHERE id = productos.{columna_fk})"
            )
        )

    with op.batch_alter_table('productos') as batch_op:
        batch_op.alter_column('linea_producto', existing_type=sa.String(length=100), nullable=False)
        batch_op.alter_column('tipo_producto', existing_type=sa.String(length=100), nullable=False)
        batch_op.alter_column('unidad_medida', existing_type=sa.String(length=20), nullable=False)
        batch_op.drop_constraint('fk_productos_linea_producto_id', type_='foreignkey')
        batch_op.drop_constraint('fk_productos_tipo_producto_id', type_='foreignkey')
        batch_op.drop_constraint('fk_productos_unidad_medida_id', type_='foreignkey')
        batch_op.drop_constraint('fk_productos_categoria_id', type_='foreignkey')
        batch_op.drop_constraint('fk_productos_marca_id', type_='foreignkey')
        batch_op.drop_column('linea_producto_id')
        batch_op.drop_column('tipo_producto_id')
        batch_op.drop_column('unidad_medida_id')
        batch_op.drop_column('categoria_id')
        batch_op.drop_column('marca_id')

    op.drop_table('unidades_medida')
    op.drop_table('tipos_producto')
    op.drop_table('marcas_producto')
    op.drop_table('lineas_producto')
    op.drop_table('categorias_producto')
