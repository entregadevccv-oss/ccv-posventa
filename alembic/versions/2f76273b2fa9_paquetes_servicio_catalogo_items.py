"""paquetes_servicio_catalogo_items

Revision ID: 2f76273b2fa9
Revises: 94d5fee8ed56
Create Date: 2026-07-08 10:50:32.545562

WHY: Tablas nuevas del modulo Paquetes de Servicio
     (docs/INSTRUCCION_MODULO_PAQUETES_SERVICIO.md). Autogenerate detecto
     los mismos falsos positivos de siempre (ALTER COLUMN TYPE UUID/VARCHAR
     de SQLite en tablas no relacionadas); se limpio a mano dejando solo
     los create_table de este modulo.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '2f76273b2fa9'
down_revision: Union[str, None] = '94d5fee8ed56'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table('catalogo_items',
    sa.Column('tipo', sa.String(length=20), nullable=False, comment='repuesto | mano_de_obra | consumible'),
    sa.Column('codigo_proveedor', sa.String(length=50), nullable=True, comment='Número de parte o código de operación (no único en la fuente)'),
    sa.Column('descripcion', sa.Text(), nullable=False, comment='Descripción del ítem, tal como viene de la BD maestra'),
    sa.Column('unidad', sa.String(length=10), nullable=False, comment='UND | HRS | L'),
    sa.Column('horas', sa.Numeric(precision=6, scale=2), nullable=True, comment='Solo mano_de_obra con tarifa/hora (nac_ucmp); null si es tarifa fija'),
    sa.Column('precio_unitario', sa.Numeric(precision=12, scale=2), nullable=False, comment='Precio normalizado. Para MO con horas, snapshot = horas*tarifa al importar'),
    sa.Column('afecta_iva', sa.Boolean(), nullable=False, comment='Flag Afecta IVA de la BD (normalizado a boolean), default por ítem'),
    sa.Column('precio_invalido', sa.Boolean(), nullable=False, comment='True si el precio de origen no se pudo parsear — bloquea uso en paquetes'),
    sa.Column('id', sa.UUID(), server_default=sa.text('(gen_random_uuid())'), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
    sa.Column('deleted_at', sa.DateTime(timezone=True), nullable=True),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_catalogo_items_codigo_proveedor'), 'catalogo_items', ['codigo_proveedor'], unique=False)
    op.create_table('configuracion_precios',
    sa.Column('tarifa_hora_mo', sa.Numeric(precision=12, scale=2), nullable=False, comment='TARIFA_HORA_MO — verificado 100% consistente en la BD real'),
    sa.Column('iva_pct', sa.Numeric(precision=5, scale=4), nullable=False, comment='IVA_PCT global (19% Colombia)'),
    sa.Column('id', sa.UUID(), server_default=sa.text('(gen_random_uuid())'), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_table('paquetes_servicio',
    sa.Column('nombre', sa.String(length=150), nullable=False),
    sa.Column('codigo', sa.String(length=30), nullable=False, comment='SKU interno autogenerado (PKG-0001), editable'),
    sa.Column('descripcion', sa.Text(), nullable=True),
    sa.Column('version', sa.Integer(), nullable=False),
    sa.Column('estado', sa.String(length=20), nullable=False, comment='borrador | activo | archivado'),
    sa.Column('margen_pct', sa.Numeric(precision=5, scale=2), nullable=False, comment='Palanca opcional; PRECIO VENTA de la BD ya es precio final (§10)'),
    sa.Column('descuento_pct', sa.Numeric(precision=5, scale=2), nullable=False, comment='Descuento global, aplicado sobre subtotal antes de IVA'),
    sa.Column('id', sa.UUID(), server_default=sa.text('(gen_random_uuid())'), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
    sa.Column('deleted_at', sa.DateTime(timezone=True), nullable=True),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('codigo')
    )
    op.create_table('vehiculo_modelos_paquete',
    sa.Column('nombre', sa.String(length=150), nullable=False, comment='Ej. "REXTON G4 DIESEL", "TIVOLI Y XLV"'),
    sa.Column('motor', sa.String(length=50), nullable=True),
    sa.Column('combustible', sa.String(length=10), nullable=True, comment='GSL | DSL'),
    sa.Column('litros_aceite_default', sa.Numeric(precision=4, scale=1), nullable=True, comment='Default de litros de aceite para este modelo (varía 5-9L en la fuente)'),
    sa.Column('id', sa.UUID(), server_default=sa.text('(gen_random_uuid())'), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
    sa.Column('deleted_at', sa.DateTime(timezone=True), nullable=True),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_table('paquete_componentes',
    sa.Column('paquete_id', sa.UUID(), nullable=False),
    sa.Column('catalogo_item_id', sa.UUID(), nullable=False),
    sa.Column('cantidad', sa.Numeric(precision=8, scale=2), nullable=False, comment='Litros (aceite), unidades (repuesto) o multiplicador (MO)'),
    sa.Column('precio_override', sa.Numeric(precision=12, scale=2), nullable=True, comment='Precio unitario manual para esta línea; None = usa el del catálogo'),
    sa.Column('afecta_iva_override', sa.Boolean(), nullable=True, comment='Fuerza IVA si/no en esta línea; None = usa el default del ítem'),
    sa.Column('obligatorio', sa.Boolean(), nullable=False, comment='False = componente opcional dentro del paquete'),
    sa.Column('id', sa.UUID(), server_default=sa.text('(gen_random_uuid())'), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
    sa.ForeignKeyConstraint(['catalogo_item_id'], ['catalogo_items.id'], ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['paquete_id'], ['paquetes_servicio.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_table('paquete_modelo_aplicable',
    sa.Column('paquete_id', sa.UUID(), nullable=False),
    sa.Column('vehiculo_modelo_id', sa.UUID(), nullable=False),
    sa.ForeignKeyConstraint(['paquete_id'], ['paquetes_servicio.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['vehiculo_modelo_id'], ['vehiculo_modelos_paquete.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('paquete_id', 'vehiculo_modelo_id')
    )


def downgrade() -> None:
    op.drop_table('paquete_modelo_aplicable')
    op.drop_table('paquete_componentes')
    op.drop_table('vehiculo_modelos_paquete')
    op.drop_table('paquetes_servicio')
    op.drop_table('configuracion_precios')
    op.drop_index(op.f('ix_catalogo_items_codigo_proveedor'), table_name='catalogo_items')
    op.drop_table('catalogo_items')
