"""cti_fase1_cliente_catalogos

Revision ID: 2b3db93560c2
Revises: d68261dfe8c4
Create Date: 2026-07-06 11:30:41.791756

Fase 1 (Cliente) — docs/CTI_Implementacion_Escenarios.md:
- Catálogos nuevos: tipos_persona, tipos_identificacion (N:M vía
  tipo_identificacion_tipo_persona), departamentos, ciudades.
- Tabla clientes migrada al esquema CTI: la clave de negocio pasa de
  codigo_cliente/documento_identidad independientes a
  (tipo_identificacion_id, numero_identificacion) como par único
  (RN-CLI-002/RN-CLI-009).

NOTE: Igual que en M1/M2, se omiten los falsos positivos de autogenerate
      (ALTER COLUMN TYPE NUMERIC->UUID en columnas ya correctas a nivel de
      modelo — ver memoria del proyecto). La tabla `clientes` se recrea
      completa en vez de ALTER COLUMN porque SQLite no soporta agregar
      varias columnas NOT NULL con FK a una tabla existente sin
      reconstruirla, y en dev no hay datos que preservar (se re-siembran
      con scripts/seed_data.py).
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '2b3db93560c2'
down_revision: Union[str, None] = 'd68261dfe8c4'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # ── Catálogos nuevos ──────────────────────────────────────────────────

    op.create_table(
        'tipos_persona',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('codigo', sa.String(20), nullable=False, comment='Código estable: natural | juridica'),
        sa.Column('nombre', sa.String(50), nullable=False, comment='Nombre visible'),
        sa.Column('created_at', sa.DateTime(timezone=True),
                  server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True),
                  server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('codigo'),
    )

    op.create_table(
        'tipos_identificacion',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('codigo', sa.String(10), nullable=False, comment='Código estable: CC | CE | NIT'),
        sa.Column('nombre', sa.String(100), nullable=False, comment='Nombre visible'),
        sa.Column('created_at', sa.DateTime(timezone=True),
                  server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True),
                  server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('codigo'),
    )

    op.create_table(
        'tipo_identificacion_tipo_persona',
        sa.Column('tipo_identificacion_id', sa.UUID(), nullable=False),
        sa.Column('tipo_persona_id', sa.UUID(), nullable=False),
        sa.ForeignKeyConstraint(['tipo_identificacion_id'], ['tipos_identificacion.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['tipo_persona_id'], ['tipos_persona.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('tipo_identificacion_id', 'tipo_persona_id'),
    )

    op.create_table(
        'departamentos',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('nombre', sa.String(100), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True),
                  server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True),
                  server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('nombre'),
    )

    op.create_table(
        'ciudades',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('nombre', sa.String(100), nullable=False),
        sa.Column('departamento_id', sa.UUID(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True),
                  server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True),
                  server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.ForeignKeyConstraint(['departamento_id'], ['departamentos.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )

    # ── Tabla clientes recreada con el esquema CTI Fase 1 ──────────────────
    # WHY: dev/SQLite sin datos que preservar — ver nota del módulo.
    # WHY (CASCADE): en Postgres, DROP TABLE falla si hay FKs activos
    # (vehiculos/citas/ordenes_trabajo.cliente_id) — SQLite no valida esto.
    # citas nunca se recrea en la cadena de migraciones, así que su FK se
    # restaura explícitamente abajo; vehiculos/ordenes_trabajo se recrean
    # con FK nuevo en sus propias migraciones (5eb7165175fb, b3fc5c7fbb6b).

    op.execute('DROP TABLE clientes CASCADE')

    op.create_table(
        'clientes',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('tipo_persona_id', sa.UUID(), nullable=False),
        sa.Column('tipo_identificacion_id', sa.UUID(), nullable=False),
        sa.Column('numero_identificacion', sa.String(50), nullable=False),
        sa.Column('digito_verificacion', sa.String(5), nullable=True),
        sa.Column('razon_social', sa.String(255), nullable=False),
        sa.Column('direccion', sa.Text(), nullable=False),
        sa.Column('departamento_id', sa.UUID(), nullable=False),
        sa.Column('ciudad_id', sa.UUID(), nullable=False),
        sa.Column('movil_contacto', sa.String(20), nullable=False),
        sa.Column('email', sa.String(255), nullable=False),
        sa.Column('telefono_fijo', sa.String(20), nullable=True),
        sa.Column('nombre_contacto', sa.String(255), nullable=True),
        sa.Column('deleted_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True),
                  server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True),
                  server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.ForeignKeyConstraint(['tipo_persona_id'], ['tipos_persona.id']),
        sa.ForeignKeyConstraint(['tipo_identificacion_id'], ['tipos_identificacion.id']),
        sa.ForeignKeyConstraint(['departamento_id'], ['departamentos.id']),
        sa.ForeignKeyConstraint(['ciudad_id'], ['ciudades.id']),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('tipo_identificacion_id', 'numero_identificacion',
                             name='uq_clientes_tipo_identificacion_numero'),
    )

    # WHY: citas.cliente_id perdió su FK con el DROP CASCADE de arriba y no
    # se recrea en ninguna migración posterior — se restaura aquí.
    op.create_foreign_key(
        'citas_cliente_id_fkey', 'citas', 'clientes',
        ['cliente_id'], ['id'], ondelete='CASCADE',
    )


def downgrade() -> None:
    op.drop_table('clientes')

    op.create_table(
        'clientes',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('tipo_cliente', sa.String(20), nullable=False, server_default='natural'),
        sa.Column('codigo_cliente', sa.String(20), nullable=False),
        sa.Column('identificacion_tributaria', sa.String(50), nullable=True),
        sa.Column('documento_identidad', sa.String(50), nullable=False),
        sa.Column('razon_social', sa.String(255), nullable=False),
        sa.Column('direccion', sa.Text(), nullable=True),
        sa.Column('ubicacion', sa.String(100), nullable=True),
        sa.Column('telefono', sa.String(20), nullable=True),
        sa.Column('fax', sa.String(20), nullable=True),
        sa.Column('email', sa.String(255), nullable=True),
        sa.Column('contacto', sa.String(255), nullable=True),
        sa.Column('pagina_web', sa.String(255), nullable=True),
        sa.Column('telefono_emergencia', sa.String(20), nullable=True),
        sa.Column('notas', sa.Text(), nullable=True),
        sa.Column('deleted_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True),
                  server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True),
                  server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('codigo_cliente'),
        sa.UniqueConstraint('documento_identidad'),
    )

    op.drop_table('ciudades')
    op.drop_table('departamentos')
    op.drop_table('tipo_identificacion_tipo_persona')
    op.drop_table('tipos_identificacion')
    op.drop_table('tipos_persona')
