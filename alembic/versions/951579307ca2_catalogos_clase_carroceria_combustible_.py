"""catalogos_clase_carroceria_combustible_transmision

Revision ID: 951579307ca2
Revises: 3192021b4cdc
Create Date: 2026-07-28 13:42:04.941873
"""
import uuid
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '951579307ca2'
down_revision: Union[str, None] = '3192021b4cdc'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# WHY: (tabla_catalogo, columna_vieja, columna_fk_nueva, {codigo_viejo: nombre_legible})
# — pre-siembra el catálogo completo con nombres legibles (no solo los
# códigos que ya estén en uso) y sirve también para el backfill/downgrade.
_CATALOGOS = [
    (
        "clases_vehiculo", "clase_vehiculo", "clase_vehiculo_id",
        {
            "automovil": "Automóvil", "camioneta": "Camioneta",
            "motocicleta": "Motocicleta", "camion": "Camión", "bus": "Bus",
        },
    ),
    (
        "tipos_carroceria", "tipo_carroceria", "tipo_carroceria_id",
        {
            "sedan": "Sedán", "hatchback": "Hatchback", "suv": "SUV",
            "pickup": "Pickup", "furgon": "Furgón", "coupe": "Coupé",
        },
    ),
    (
        "combustibles", "combustible", "combustible_id",
        {
            "gasolina": "Gasolina", "diesel": "Diésel", "hibrido": "Híbrido",
            "electrico": "Eléctrico", "gas": "Gas", "otro": "Otro",
        },
    ),
    (
        "transmisiones", "transmision", "transmision_id",
        {"manual": "Manual", "automatica": "Automática", "cvt": "CVT", "secuencial": "Secuencial"},
    ),
]


def upgrade() -> None:
    # 1. Tablas de catálogo nuevas, pre-sembradas con los nombres legibles.
    bind = op.get_bind()
    for tabla_catalogo, _columna_vieja, _columna_fk, mapeo in _CATALOGOS:
        op.create_table(
            tabla_catalogo,
            sa.Column('nombre', sa.String(length=50), nullable=False),
            sa.Column('activo', sa.Boolean(), nullable=False),
            sa.Column('id', sa.UUID(), server_default=sa.text('(gen_random_uuid())'), nullable=False),
            sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
            sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
            sa.PrimaryKeyConstraint('id'),
            sa.UniqueConstraint('nombre'),
        )
        for nombre_legible in mapeo.values():
            bind.execute(
                sa.text(f"INSERT INTO {tabla_catalogo} (id, nombre, activo) VALUES (:id, :nombre, true)"),
                {"id": uuid.uuid4().hex, "nombre": nombre_legible},
            )

    # 2. Columnas FK nuevas en vehiculos — nullable (a diferencia de productos,
    #    estos 4 campos ya eran opcionales: registro rápido por WhatsApp los
    #    deja vacíos hasta que el asesor completa el vehículo en recepción).
    op.add_column('vehiculos', sa.Column('clase_vehiculo_id', sa.UUID(), nullable=True))
    op.add_column('vehiculos', sa.Column('tipo_carroceria_id', sa.UUID(), nullable=True))
    op.add_column('vehiculos', sa.Column('combustible_id', sa.UUID(), nullable=True))
    op.add_column('vehiculos', sa.Column('transmision_id', sa.UUID(), nullable=True))

    # 3. Backfill: por cada código viejo presente en vehiculos, apuntar la FK
    #    al catálogo pre-sembrado (mapeo explícito código→nombre legible).
    for tabla_catalogo, columna_vieja, columna_fk, mapeo in _CATALOGOS:
        for codigo_viejo, nombre_legible in mapeo.items():
            bind.execute(
                sa.text(
                    f"UPDATE vehiculos SET {columna_fk} = "
                    f"(SELECT id FROM {tabla_catalogo} WHERE nombre = :nombre) "
                    f"WHERE {columna_vieja} = :codigo"
                ),
                {"nombre": nombre_legible, "codigo": codigo_viejo},
            )

    # 4. FKs y drop de las columnas de texto viejas.
    with op.batch_alter_table('vehiculos') as batch_op:
        batch_op.create_foreign_key(
            'fk_vehiculos_clase_vehiculo_id', 'clases_vehiculo', ['clase_vehiculo_id'], ['id'], ondelete='RESTRICT'
        )
        batch_op.create_foreign_key(
            'fk_vehiculos_tipo_carroceria_id', 'tipos_carroceria', ['tipo_carroceria_id'], ['id'], ondelete='RESTRICT'
        )
        batch_op.create_foreign_key(
            'fk_vehiculos_combustible_id', 'combustibles', ['combustible_id'], ['id'], ondelete='RESTRICT'
        )
        batch_op.create_foreign_key(
            'fk_vehiculos_transmision_id', 'transmisiones', ['transmision_id'], ['id'], ondelete='SET NULL'
        )
        batch_op.drop_column('clase_vehiculo')
        batch_op.drop_column('tipo_carroceria')
        batch_op.drop_column('combustible')
        batch_op.drop_column('transmision')


def downgrade() -> None:
    with op.batch_alter_table('vehiculos') as batch_op:
        batch_op.add_column(sa.Column('clase_vehiculo', sa.String(length=20), nullable=True))
        batch_op.add_column(sa.Column('tipo_carroceria', sa.String(length=20), nullable=True))
        batch_op.add_column(sa.Column('combustible', sa.String(length=20), nullable=True))
        batch_op.add_column(sa.Column('transmision', sa.String(length=20), nullable=True))

    bind = op.get_bind()
    for tabla_catalogo, columna_vieja, columna_fk, mapeo in _CATALOGOS:
        for codigo_viejo, nombre_legible in mapeo.items():
            bind.execute(
                sa.text(
                    f"UPDATE vehiculos SET {columna_vieja} = :codigo "
                    f"WHERE {columna_fk} = (SELECT id FROM {tabla_catalogo} WHERE nombre = :nombre)"
                ),
                {"codigo": codigo_viejo, "nombre": nombre_legible},
            )

    with op.batch_alter_table('vehiculos') as batch_op:
        batch_op.drop_constraint('fk_vehiculos_clase_vehiculo_id', type_='foreignkey')
        batch_op.drop_constraint('fk_vehiculos_tipo_carroceria_id', type_='foreignkey')
        batch_op.drop_constraint('fk_vehiculos_combustible_id', type_='foreignkey')
        batch_op.drop_constraint('fk_vehiculos_transmision_id', type_='foreignkey')
        batch_op.drop_column('clase_vehiculo_id')
        batch_op.drop_column('tipo_carroceria_id')
        batch_op.drop_column('combustible_id')
        batch_op.drop_column('transmision_id')

    for tabla_catalogo, _columna_vieja, _columna_fk, _mapeo in reversed(_CATALOGOS):
        op.drop_table(tabla_catalogo)
