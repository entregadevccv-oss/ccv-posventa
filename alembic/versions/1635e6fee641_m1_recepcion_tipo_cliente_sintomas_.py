"""m1_recepcion_tipo_cliente_sintomas_inventario

Revision ID: 1635e6fee641
Revises: 042181a335b9
Create Date: 2026-06-26 15:02:10.855111

Módulo 1 — Recepción y Registro:
- clientes.tipo_cliente (Natural / Jurídica)
- ordenes_trabajo.jefe_taller_id, requiere_prueba_ruta, bloqueo_trabajo
- Tabla sintomas_solicitudes (Documento 1.3 — Llave ID)
- Tabla inventario_recepcion (Documento 1.4 — Inventario de Vehículo)
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '1635e6fee641'
down_revision: Union[str, None] = '042181a335b9'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # ── Nuevas tablas M1 ──────────────────────────────────────────────────

    op.create_table(
        'sintomas_solicitudes',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('orden_id', sa.UUID(), nullable=False,
                  comment='Orden de trabajo (Llave ID) a la que pertenece este síntoma'),
        sa.Column('descripcion_problema', sa.Text(), nullable=False,
                  comment='Síntoma o solicitud tal como lo reporta el cliente'),
        sa.Column('categoria', sa.String(50), nullable=True,
                  comment='Categoría: mecanica, electrica, latoneria, mantenimiento, otro'),
        sa.Column('estado', sa.String(20), nullable=False, server_default='reportado',
                  comment='Estado: reportado, verificado, descartado'),
        sa.Column('notas_tecnico', sa.Text(), nullable=True,
                  comment='Notas del técnico sobre este síntoma específico'),
        sa.Column('created_at', sa.DateTime(timezone=True),
                  server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True),
                  server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.ForeignKeyConstraint(['orden_id'], ['ordenes_trabajo.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )

    op.create_table(
        'inventario_recepcion',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('orden_id', sa.UUID(), nullable=False,
                  comment='Orden de trabajo (Llave ID) — un inventario por orden'),
        sa.Column('nivel_combustible', sa.Integer(), nullable=True,
                  comment='Nivel de combustible en porcentaje (0-100)'),
        sa.Column('rayones', sa.Text(), nullable=True,
                  comment='Descripción de rayones existentes al ingresar'),
        sa.Column('abolladuras', sa.Text(), nullable=True,
                  comment='Descripción de abolladuras existentes al ingresar'),
        sa.Column('vidrios', sa.Text(), nullable=True,
                  comment='Estado de vidrios (rajados, opacos, etc.)'),
        sa.Column('llantas', sa.Text(), nullable=True,
                  comment='Estado de llantas al ingreso'),
        sa.Column('accesorios', sa.Text(), nullable=True,
                  comment='Lista de accesorios presentes: radio, gato, llanta de repuesto, etc.'),
        sa.Column('observaciones_generales', sa.Text(), nullable=True,
                  comment='Observaciones adicionales del estado físico al recibir'),
        sa.Column('recibido_por', sa.String(100), nullable=True,
                  comment='Nombre del asesor que realizó el inventario de recepción'),
        sa.Column('created_at', sa.DateTime(timezone=True),
                  server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True),
                  server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.ForeignKeyConstraint(['orden_id'], ['ordenes_trabajo.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('orden_id'),
    )

    # ── Columnas nuevas en tablas existentes ──────────────────────────────

    # M1.1 — tipo de cliente (Natural / Jurídica)
    op.add_column('clientes', sa.Column(
        'tipo_cliente', sa.String(20), nullable=False, server_default='natural',
        comment='Tipo: natural (Persona Natural) o juridica (Persona Jurídica)'
    ))

    # M2 — campos de diagnóstico y control en órdenes de trabajo
    op.add_column('ordenes_trabajo', sa.Column(
        'jefe_taller_id', sa.String(32), nullable=True,
        comment='Jefe de taller responsable de la orden'
    ))
    op.add_column('ordenes_trabajo', sa.Column(
        'requiere_prueba_ruta', sa.Boolean(), nullable=False, server_default='0',
        comment='M2: Jefe taller decide si necesita prueba de ruta antes del diagnóstico'
    ))
    op.add_column('ordenes_trabajo', sa.Column(
        'bloqueo_trabajo', sa.Boolean(), nullable=False, server_default='0',
        comment='M7: True cuando hay incidencia activa — congela movimientos físicos'
    ))


def downgrade() -> None:
    op.drop_column('ordenes_trabajo', 'bloqueo_trabajo')
    op.drop_column('ordenes_trabajo', 'requiere_prueba_ruta')
    op.drop_column('ordenes_trabajo', 'jefe_taller_id')
    op.drop_column('clientes', 'tipo_cliente')
    op.drop_table('sintomas_solicitudes')
    op.drop_table('inventario_recepcion')
