"""vehiculo_yasmin_propietario_importador

Revision ID: e2f3a4b5c6d7
Revises: d1e2f3a4b5c6
Create Date: 2026-08-19 09:00:00.000000

WHY: docs/CTI_Fixes_QA_Yasmin.md, sección "Módulo Vehículo" (hallazgos
     confirmados por Yasmin, ago 2026):
     - #38: el propietario del vehículo ya no es una FK obligatoria a
       Cliente — nueva entidad `propietarios` (nombre siempre presente, FK
       opcional a `clientes` cuando coincide). `vehiculos.cliente_id` se
       reemplaza por `vehiculos.propietario_id` (NOT NULL, FK a
       `propietarios`).
     - #20: nuevo catálogo `importadores`, con `marcas.importador_id`
       (nullable — la marca se sigue creando "al vuelo" sin importador).
     - #26: se elimina `vehiculos.transmision_id` y el catálogo
       `transmisiones` completo ("no es necesario almacenarla").

     Backfill (verificado contra taller.db dev antes de escribir esta
     migración — 4 vehículos existentes, NO se asumió base vacía): cada
     vehículo existente obtiene una fila `propietarios` nueva, derivada de
     su Cliente actual (nombre=razon_social, cliente_id=el mismo cliente) —
     no hay pérdida de información, el propietario queda igual de enlazado
     a como estaba antes, solo a través de la nueva indirección.
"""
import uuid
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'e2f3a4b5c6d7'
down_revision: Union[str, None] = 'd1e2f3a4b5c6'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # ── #20: catálogo Importador + Marca.importador_id ──────────────────────
    op.create_table(
        'importadores',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('nombre', sa.String(150), nullable=False, comment='Nombre del importador'),
        sa.Column('activo', sa.Boolean(), nullable=False, server_default='1',
                  comment='Soft-delete — administrado desde Parametrización'),
        sa.Column('created_at', sa.DateTime(timezone=True),
                  server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True),
                  server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('nombre'),
    )
    with op.batch_alter_table('marcas') as batch_op:
        batch_op.add_column(
            sa.Column('importador_id', sa.UUID(), nullable=True, comment='Importador asociado a la marca (QA Yasmin #20)')
        )
        batch_op.create_foreign_key(
            'fk_marcas_importador_id', 'importadores', ['importador_id'], ['id'], ondelete='SET NULL'
        )

    # ── #38: Propietario independiente de Cliente ───────────────────────────
    op.create_table(
        'propietarios',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('nombre', sa.String(255), nullable=False, comment='Nombre o razón social del propietario (tarjeta de propiedad)'),
        sa.Column('cliente_id', sa.UUID(), nullable=True, comment='Cliente registrado que coincide con este propietario, si existe'),
        sa.Column('created_at', sa.DateTime(timezone=True),
                  server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True),
                  server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.ForeignKeyConstraint(['cliente_id'], ['clientes.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
    )

    op.add_column('vehiculos', sa.Column('propietario_id', sa.UUID(), nullable=True))

    bind = op.get_bind()
    vehiculos = bind.execute(sa.text("SELECT id, cliente_id FROM vehiculos")).fetchall()
    for vehiculo_id, cliente_id in vehiculos:
        cliente = bind.execute(
            sa.text("SELECT razon_social FROM clientes WHERE id = :id"), {"id": cliente_id}
        ).fetchone()
        propietario_id = uuid.uuid4().hex
        bind.execute(
            sa.text("INSERT INTO propietarios (id, nombre, cliente_id) VALUES (:id, :nombre, :cliente_id)"),
            {"id": propietario_id, "nombre": cliente[0] if cliente else "PROPIETARIO SIN NOMBRE", "cliente_id": cliente_id},
        )
        bind.execute(
            sa.text("UPDATE vehiculos SET propietario_id = :propietario_id WHERE id = :id"),
            {"propietario_id": propietario_id, "id": vehiculo_id},
        )

    with op.batch_alter_table('vehiculos') as batch_op:
        batch_op.alter_column('propietario_id', existing_type=sa.UUID(), nullable=False)
        batch_op.create_foreign_key(
            'fk_vehiculos_propietario_id', 'propietarios', ['propietario_id'], ['id'], ondelete='RESTRICT'
        )
        # WHY: el FK de cliente_id se creó sin `name=` explícito en
        # 5eb7165175fb (sa.ForeignKeyConstraint inline) — SQLite no expone
        # un nombre reflejable para él, así que no se puede dropear por
        # nombre acá (a diferencia de fk_vehiculos_transmision_id, que sí
        # tiene nombre). drop_column ya se lleva la constraint consigo, en
        # SQLite (recreate completo de la tabla en batch mode) y en
        # Postgres (DROP COLUMN elimina cualquier FK que dependa de ella).
        batch_op.drop_column('cliente_id')
        # ── #26: eliminar Transmisión ────────────────────────────────────────
        batch_op.drop_constraint('fk_vehiculos_transmision_id', type_='foreignkey')
        batch_op.drop_column('transmision_id')

    op.drop_table('transmisiones')


def downgrade() -> None:
    op.create_table(
        'transmisiones',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('nombre', sa.String(50), nullable=False, comment='Tipo de transmisión (ej. Manual, Automática)'),
        sa.Column('activo', sa.Boolean(), nullable=False, server_default='1'),
        sa.Column('created_at', sa.DateTime(timezone=True),
                  server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True),
                  server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('nombre'),
    )

    with op.batch_alter_table('vehiculos') as batch_op:
        batch_op.add_column(sa.Column('transmision_id', sa.UUID(), nullable=True))
        batch_op.add_column(sa.Column('cliente_id', sa.UUID(), nullable=True))

    # WHY: no se puede restaurar transmision_id (el dato ya no existe) ni
    # garantizar que todo propietario tenga un cliente enlazado — mismo
    # criterio de downgrade "estructural, no de datos" que d1e2f3a4b5c6.
    bind = op.get_bind()
    bind.execute(sa.text(
        "UPDATE vehiculos SET cliente_id = "
        "(SELECT cliente_id FROM propietarios WHERE propietarios.id = vehiculos.propietario_id)"
    ))

    with op.batch_alter_table('vehiculos') as batch_op:
        batch_op.alter_column('cliente_id', existing_type=sa.UUID(), nullable=False)
        batch_op.create_foreign_key(
            'vehiculos_cliente_id_fkey', 'clientes', ['cliente_id'], ['id'], ondelete='CASCADE'
        )
        batch_op.create_foreign_key(
            'fk_vehiculos_transmision_id', 'transmisiones', ['transmision_id'], ['id'], ondelete='SET NULL'
        )
        batch_op.drop_constraint('fk_vehiculos_propietario_id', type_='foreignkey')
        batch_op.drop_column('propietario_id')

    op.drop_table('propietarios')

    with op.batch_alter_table('marcas') as batch_op:
        batch_op.drop_constraint('fk_marcas_importador_id', type_='foreignkey')
        batch_op.drop_column('importador_id')

    op.drop_table('importadores')
