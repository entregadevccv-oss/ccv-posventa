"""seniority parametrizacion empleados

Revision ID: 23ab91064e9a
Revises: 21de7e47eb1a
Create Date: 2026-07-24 11:04:45.725284
"""
import uuid
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '23ab91064e9a'
down_revision: Union[str, None] = '21de7e47eb1a'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# WHY: 0% de comisión por defecto para los 3 niveles legado — se ajustan
# después desde Parametrización (decisión ya tomada con el usuario).
_NIVELES_LEGADO = ("junior", "senior", "master")


def upgrade() -> None:
    # 1. Tabla de catálogo nueva.
    op.create_table(
        'seniority',
        sa.Column('nombre', sa.String(length=50), nullable=False),
        sa.Column('porcentaje_comision', sa.Numeric(5, 2), nullable=False),
        sa.Column('activo', sa.Boolean(), nullable=False),
        sa.Column('id', sa.UUID(), server_default=sa.text('(gen_random_uuid())'), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('nombre'),
    )

    bind = op.get_bind()
    for nivel in _NIVELES_LEGADO:
        bind.execute(
            sa.text(
                "INSERT INTO seniority (id, nombre, porcentaje_comision, activo) "
                "VALUES (:id, :nombre, 0, true)"
            ),
            {"id": uuid.uuid4().hex, "nombre": nivel},
        )

    # 2. FK nullable en empleados — backfill por nivel_experiencia, columna
    #    vieja se conserva intacta (texto legado, no se elimina).
    op.add_column('empleados', sa.Column('seniority_id', sa.UUID(), nullable=True))

    bind.execute(
        sa.text(
            "UPDATE empleados SET seniority_id = "
            "(SELECT id FROM seniority WHERE nombre = empleados.nivel_experiencia) "
            "WHERE nivel_experiencia IS NOT NULL "
            "AND nivel_experiencia IN (SELECT nombre FROM seniority)"
        )
    )

    with op.batch_alter_table('empleados') as batch_op:
        batch_op.create_foreign_key(
            'fk_empleados_seniority_id', 'seniority', ['seniority_id'], ['id'], ondelete='SET NULL'
        )


def downgrade() -> None:
    with op.batch_alter_table('empleados') as batch_op:
        batch_op.drop_constraint('fk_empleados_seniority_id', type_='foreignkey')
        batch_op.drop_column('seniority_id')

    op.drop_table('seniority')
