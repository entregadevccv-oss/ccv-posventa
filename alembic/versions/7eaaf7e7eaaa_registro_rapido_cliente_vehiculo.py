"""registro_rapido_cliente_vehiculo

WHY: Fase 2 del agente de WhatsApp — "registro rápido" para clientes nuevos
     que agendan cita sin estar registrados. Se recolecta lo mínimo posible
     por chat (nombre + placa) y el resto queda pendiente hasta que el
     asesor lo complete en recepción. datos_completos distingue un registro
     provisional de uno real para el resto del sistema (reportes, ordenes).

Revision ID: 7eaaf7e7eaaa
Revises: 182e099d5603
Create Date: 2026-07-10 14:24:56.041464
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '7eaaf7e7eaaa'
down_revision: Union[str, None] = '182e099d5603'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # NOTE: SQLite no soporta ALTER COLUMN para relajar NOT NULL — se usa
    # batch_alter_table (recrea la tabla) en vez de op.alter_column directo.
    # Ver memoria feedback_migraciones_sqlite.md.
    with op.batch_alter_table("clientes") as batch_op:
        batch_op.add_column(sa.Column("datos_completos", sa.Boolean(), nullable=False, server_default=sa.true()))
        batch_op.alter_column("tipo_identificacion_id", existing_type=sa.VARCHAR(32), nullable=True)
        batch_op.alter_column("numero_identificacion", existing_type=sa.String(50), nullable=True)
        batch_op.alter_column("direccion", existing_type=sa.Text(), nullable=True)
        batch_op.alter_column("departamento_id", existing_type=sa.VARCHAR(32), nullable=True)
        batch_op.alter_column("ciudad_id", existing_type=sa.VARCHAR(32), nullable=True)
        batch_op.alter_column("email", existing_type=sa.String(255), nullable=True)

    with op.batch_alter_table("vehiculos") as batch_op:
        batch_op.add_column(sa.Column("datos_completos", sa.Boolean(), nullable=False, server_default=sa.true()))
        batch_op.alter_column("vin", existing_type=sa.String(17), nullable=True)
        batch_op.alter_column("motor", existing_type=sa.String(100), nullable=True)
        batch_op.alter_column("marca_id", existing_type=sa.VARCHAR(32), nullable=True)
        batch_op.alter_column("linea_id", existing_type=sa.VARCHAR(32), nullable=True)
        batch_op.alter_column("color_id", existing_type=sa.VARCHAR(32), nullable=True)
        batch_op.alter_column("año", existing_type=sa.Integer(), nullable=True)
        batch_op.alter_column("clase_vehiculo", existing_type=sa.String(20), nullable=True)
        batch_op.alter_column("tipo_carroceria", existing_type=sa.String(20), nullable=True)
        batch_op.alter_column("combustible", existing_type=sa.String(20), nullable=True)


def downgrade() -> None:
    with op.batch_alter_table("vehiculos") as batch_op:
        batch_op.alter_column("combustible", existing_type=sa.String(20), nullable=False)
        batch_op.alter_column("tipo_carroceria", existing_type=sa.String(20), nullable=False)
        batch_op.alter_column("clase_vehiculo", existing_type=sa.String(20), nullable=False)
        batch_op.alter_column("año", existing_type=sa.Integer(), nullable=False)
        batch_op.alter_column("color_id", existing_type=sa.VARCHAR(32), nullable=False)
        batch_op.alter_column("linea_id", existing_type=sa.VARCHAR(32), nullable=False)
        batch_op.alter_column("marca_id", existing_type=sa.VARCHAR(32), nullable=False)
        batch_op.alter_column("motor", existing_type=sa.String(100), nullable=False)
        batch_op.alter_column("vin", existing_type=sa.String(17), nullable=False)
        batch_op.drop_column("datos_completos")

    with op.batch_alter_table("clientes") as batch_op:
        batch_op.alter_column("email", existing_type=sa.String(255), nullable=False)
        batch_op.alter_column("ciudad_id", existing_type=sa.VARCHAR(32), nullable=False)
        batch_op.alter_column("departamento_id", existing_type=sa.VARCHAR(32), nullable=False)
        batch_op.alter_column("direccion", existing_type=sa.Text(), nullable=False)
        batch_op.alter_column("numero_identificacion", existing_type=sa.String(50), nullable=False)
        batch_op.alter_column("tipo_identificacion_id", existing_type=sa.VARCHAR(32), nullable=False)
        batch_op.drop_column("datos_completos")
