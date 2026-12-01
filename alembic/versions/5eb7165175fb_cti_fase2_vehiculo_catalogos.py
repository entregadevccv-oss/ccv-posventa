"""cti_fase2_vehiculo_catalogos

Revision ID: 5eb7165175fb
Revises: 2b3db93560c2
Create Date: 2026-07-06 15:00:19.998746

Fase 2 (Vehículo) — docs/CTI_Implementacion_Escenarios.md:
- Catálogos nuevos: marcas, lineas (FK marca), colores — creación "al vuelo"
  (RN-VEH-006 a 009).
- Tabla vehiculos migrada al esquema CTI: marca/modelo/color (texto libre)
  pasan a marca_id/linea_id/color_id (FK); vin/motor/combustible pasan a
  obligatorios; se agregan clase_vehiculo y tipo_carroceria.

NOTE: Igual que en migraciones anteriores (M1/M2/Fase 1 Cliente), se omiten
      los falsos positivos de autogenerate (ALTER COLUMN TYPE NUMERIC->UUID
      en columnas ya correctas a nivel de modelo). La tabla `vehiculos` se
      recrea completa en vez de ALTER COLUMN porque SQLite no soporta
      agregar varias columnas NOT NULL con FK a una tabla existente sin
      reconstruirla, y en dev no hay datos que preservar (se re-siembran
      con scripts/seed_data.py).
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '5eb7165175fb'
down_revision: Union[str, None] = '2b3db93560c2'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # ── Catálogos nuevos ──────────────────────────────────────────────────

    op.create_table(
        'marcas',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('nombre', sa.String(100), nullable=False, comment='Nombre de la marca (ej. Toyota, Mazda)'),
        sa.Column('created_at', sa.DateTime(timezone=True),
                  server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True),
                  server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('nombre'),
    )

    op.create_table(
        'lineas',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('nombre', sa.String(100), nullable=False, comment='Nombre de la línea (ej. Corolla, 3, Tracker)'),
        sa.Column('marca_id', sa.UUID(), nullable=False, comment='Marca a la que pertenece la línea'),
        sa.Column('created_at', sa.DateTime(timezone=True),
                  server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True),
                  server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.ForeignKeyConstraint(['marca_id'], ['marcas.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('marca_id', 'nombre', name='uq_lineas_marca_nombre'),
    )

    op.create_table(
        'colores',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('nombre', sa.String(50), nullable=False, comment='Nombre del color (ej. Blanco, Gris)'),
        sa.Column('created_at', sa.DateTime(timezone=True),
                  server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True),
                  server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('nombre'),
    )

    # ── Tabla vehiculos recreada con el esquema CTI Fase 2 ─────────────────
    # WHY: dev/SQLite sin datos que preservar — ver nota del módulo.
    # WHY (CASCADE): en Postgres, DROP TABLE falla si hay FKs activos
    # (citas/ordenes_trabajo.vehiculo_id) — SQLite no valida esto. citas
    # nunca se recrea en la cadena de migraciones, así que su FK se
    # restaura explícitamente abajo; ordenes_trabajo se recrea con FK
    # nuevo en su propia migración (b3fc5c7fbb6b).

    op.execute('DROP TABLE vehiculos CASCADE')

    op.create_table(
        'vehiculos',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('cliente_id', sa.UUID(), nullable=False, comment='ID del cliente propietario'),
        sa.Column('patente', sa.String(20), nullable=False,
                  comment='Patente o placa del vehículo (RN-VEH-001, RN-VEH-010)'),
        sa.Column('vin', sa.String(17), nullable=False, comment='VIN — único (RN-VEH-002)'),
        sa.Column('motor', sa.String(100), nullable=False, comment='Número de motor — único (RN-VEH-003)'),
        sa.Column('marca_id', sa.UUID(), nullable=False, comment='Marca del vehículo'),
        sa.Column('linea_id', sa.UUID(), nullable=False,
                  comment='Línea — debe pertenecer a marca_id (RN-VEH-005)'),
        sa.Column('color_id', sa.UUID(), nullable=False, comment='Color del vehículo'),
        sa.Column('año', sa.Integer(), nullable=False, comment='Año modelo (AAAA)'),
        sa.Column('clase_vehiculo', sa.String(20), nullable=False,
                  comment='Clase: automovil, camioneta, motocicleta, camion, bus'),
        sa.Column('tipo_carroceria', sa.String(20), nullable=False,
                  comment='Carrocería: sedan, hatchback, suv, pickup, furgon, coupe'),
        sa.Column('combustible', sa.String(20), nullable=False, comment='Tipo de combustible'),
        sa.Column('transmision', sa.String(20), nullable=True),
        sa.Column('cilindrada', sa.String(20), nullable=True),
        sa.Column('kilometraje', sa.Integer(), nullable=True),
        sa.Column('fecha_ultimo_servicio', sa.Date(), nullable=True),
        sa.Column('proximo_servicio_km', sa.Integer(), nullable=True),
        sa.Column('observaciones', sa.Text(), nullable=True),
        sa.Column('estado', sa.String(20), nullable=False, server_default='activo'),
        sa.Column('deleted_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True),
                  server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True),
                  server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.ForeignKeyConstraint(['cliente_id'], ['clientes.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['marca_id'], ['marcas.id']),
        sa.ForeignKeyConstraint(['linea_id'], ['lineas.id']),
        sa.ForeignKeyConstraint(['color_id'], ['colores.id']),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('patente'),
        sa.UniqueConstraint('vin'),
        sa.UniqueConstraint('motor'),
    )

    # WHY: citas.vehiculo_id perdió su FK con el DROP CASCADE de arriba y no
    # se recrea en ninguna migración posterior — se restaura aquí.
    op.create_foreign_key(
        'citas_vehiculo_id_fkey', 'citas', 'vehiculos',
        ['vehiculo_id'], ['id'], ondelete='CASCADE',
    )


def downgrade() -> None:
    op.drop_table('vehiculos')

    op.create_table(
        'vehiculos',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('cliente_id', sa.UUID(), nullable=False),
        sa.Column('patente', sa.String(20), nullable=False),
        sa.Column('vin', sa.String(17), nullable=True),
        sa.Column('marca', sa.String(50), nullable=False),
        sa.Column('modelo', sa.String(100), nullable=False),
        sa.Column('año', sa.Integer(), nullable=False),
        sa.Column('color', sa.String(50), nullable=True),
        sa.Column('combustible', sa.String(20), nullable=True),
        sa.Column('transmision', sa.String(20), nullable=True),
        sa.Column('motor', sa.String(100), nullable=True),
        sa.Column('cilindrada', sa.String(20), nullable=True),
        sa.Column('kilometraje', sa.Integer(), nullable=True),
        sa.Column('fecha_ultimo_servicio', sa.Date(), nullable=True),
        sa.Column('proximo_servicio_km', sa.Integer(), nullable=True),
        sa.Column('observaciones', sa.Text(), nullable=True),
        sa.Column('estado', sa.String(20), nullable=False, server_default='activo'),
        sa.Column('deleted_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True),
                  server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True),
                  server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.ForeignKeyConstraint(['cliente_id'], ['clientes.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('patente'),
        sa.UniqueConstraint('vin'),
    )

    op.drop_table('colores')
    op.drop_table('lineas')
    op.drop_table('marcas')
