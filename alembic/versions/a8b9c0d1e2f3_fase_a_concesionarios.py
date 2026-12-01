"""fase_a_concesionarios

Revision ID: a8b9c0d1e2f3
Revises: a7b8c9d0e1f2
Create Date: 2026-08-12 09:00:00.000000

WHY: Multi-concesionario (multi-tenancy), Fase A — catálogo de
     Concesionario y usuarios.concesionario_id. Fase puramente aditiva:
     no toca ningún endpoint existente todavía, solo sienta las bases
     (modelo, FK, backfill) para que Fase B pueda empezar a filtrar
     Cliente/Vehiculo/Empleado/Citas/OrdenTrabajo por concesionario.

     - concesionarios: catálogo nuevo, soft-delete (mismo patrón que
       proveedores/bodegas).
     - usuarios.concesionario_id: NULL = super-admin (ve todos). Backfill
       conservador: se crea "CON-001 / Concesionario Principal" y se
       asigna a TODOS los usuarios existentes (incluidos los admin) —
       nadie queda bloqueado al desplegar esta migración; un admin puede
       reasignarse a NULL después si de verdad debe ver todos los
       concesionarios (ver UsuarioService._validar_concesionario).
"""
import uuid
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'a8b9c0d1e2f3'
down_revision: Union[str, None] = 'a7b8c9d0e1f2'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'concesionarios',
        sa.Column('codigo_concesionario', sa.String(length=20), nullable=False, comment='Código único del concesionario'),
        sa.Column('nombre', sa.String(length=150), nullable=False, comment='Nombre único del concesionario'),
        sa.Column('direccion', sa.Text(), nullable=True, comment='Dirección física del concesionario'),
        sa.Column('id', sa.UUID(), server_default=sa.text('(gen_random_uuid())'), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
        sa.Column('deleted_at', sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('codigo_concesionario'),
        sa.UniqueConstraint('nombre'),
    )

    op.add_column(
        'usuarios',
        sa.Column(
            'concesionario_id', sa.UUID(), nullable=True,
            comment='NULL = super-admin (ve todos) — obligatorio si is_admin=False',
        ),
    )
    with op.batch_alter_table('usuarios') as batch_op:
        batch_op.create_foreign_key(
            'fk_usuarios_concesionario_id', 'concesionarios', ['concesionario_id'], ['id'], ondelete='RESTRICT'
        )

    bind = op.get_bind()
    concesionario_id = uuid.uuid4().hex
    bind.execute(
        sa.text(
            "INSERT INTO concesionarios (id, codigo_concesionario, nombre) "
            "VALUES (:id, 'CON-001', 'Concesionario Principal')"
        ),
        {"id": concesionario_id},
    )
    bind.execute(
        sa.text("UPDATE usuarios SET concesionario_id = :concesionario_id"),
        {"concesionario_id": concesionario_id},
    )


def downgrade() -> None:
    with op.batch_alter_table('usuarios') as batch_op:
        batch_op.drop_constraint('fk_usuarios_concesionario_id', type_='foreignkey')
        batch_op.drop_column('concesionario_id')
    op.drop_table('concesionarios')
