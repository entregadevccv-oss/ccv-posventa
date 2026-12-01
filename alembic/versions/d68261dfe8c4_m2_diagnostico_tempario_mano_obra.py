"""m2_diagnostico_tempario_mano_obra

Revision ID: d68261dfe8c4
Revises: 1635e6fee641
Create Date: 2026-07-03 13:35:30.814926

Módulo 2 — Diagnóstico Físico y Costeo de Taller:
- Tabla catalogo_tempario (catálogo maestro de operaciones de mano de obra)
- Tabla mano_obra_cotizada (mano de obra costeada por Llave ID)

NOTE: Autogenerate también detectó cambios de tipo NUMERIC -> UUID en columnas
      existentes y VARCHAR(20) -> String(40) en ordenes_trabajo.estado. Son
      falsos positivos de la reflexión de tipos de SQLite (ver
      docs/comment-conventions.md / memoria del proyecto) — SQLite no soporta
      ALTER COLUMN TYPE ni agregar constraints FK sin reconstruir la tabla, y
      los tipos ya son correctos a nivel de modelo. Se omiten intencionalmente.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'd68261dfe8c4'
down_revision: Union[str, None] = '1635e6fee641'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'catalogo_tempario',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('codigo_operacion', sa.String(20), nullable=False,
                  comment='Código único de la operación en el tempario'),
        sa.Column('nombre_operacion', sa.String(255), nullable=False,
                  comment='Nombre de la operación de mano de obra'),
        sa.Column('categoria', sa.String(100), nullable=True,
                  comment='Categoría de la operación (mecanica, electrica, latoneria, etc.)'),
        sa.Column('valor_estandar', sa.Numeric(10, 2), nullable=False,
                  comment='Valor estándar sugerido de la operación'),
        sa.Column('tiempo_estandar_horas', sa.Numeric(4, 2), nullable=True,
                  comment='Tiempo estándar sugerido en horas'),
        sa.Column('activo', sa.Boolean(), nullable=False, server_default='1',
                  comment='Operación activa y disponible para cotizar'),
        sa.Column('deleted_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True),
                  server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True),
                  server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('codigo_operacion'),
    )

    op.create_table(
        'mano_obra_cotizada',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('orden_id', sa.UUID(), nullable=False,
                  comment='Orden de trabajo (Llave ID) a la que pertenece esta mano de obra'),
        sa.Column('operacion_id', sa.UUID(), nullable=True,
                  comment='Operación del tempario usada como referencia (opcional)'),
        sa.Column('descripcion', sa.Text(), nullable=True,
                  comment='Descripción libre de la operación cuando no viene del tempario'),
        sa.Column('valor_sugerido', sa.Numeric(10, 2), nullable=True,
                  comment='Valor sugerido por el tempario al momento de cotizar'),
        sa.Column('valor_final_aplicado', sa.Numeric(10, 2), nullable=False,
                  comment='Valor final que el jefe de taller decide aplicar (editable)'),
        sa.Column('tiempo_horas', sa.Numeric(4, 2), nullable=True,
                  comment='Tiempo en horas asociado a esta mano de obra'),
        sa.Column('cotizado_por', sa.String(100), nullable=True,
                  comment='Nombre del jefe de taller que realizó el costeo'),
        sa.Column('created_at', sa.DateTime(timezone=True),
                  server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True),
                  server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.ForeignKeyConstraint(['orden_id'], ['ordenes_trabajo.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['operacion_id'], ['catalogo_tempario.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
    )


def downgrade() -> None:
    op.drop_table('mano_obra_cotizada')
    op.drop_table('catalogo_tempario')
