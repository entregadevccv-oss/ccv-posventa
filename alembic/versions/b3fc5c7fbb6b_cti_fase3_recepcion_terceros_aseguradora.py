"""cti_fase3_recepcion_terceros_aseguradora

Revision ID: b3fc5c7fbb6b
Revises: 5eb7165175fb
Create Date: 2026-07-06 16:09:29.592084

Fase 3 (Recepción del Vehículo) — docs/CTI_Implementacion_Escenarios.md:
- Catálogos nuevos: aseguradoras, terceros, tipos_relacion,
  vehiculo_tercero_relacion (fusión de siniestro/aseguradora confirmada
  con el usuario, ver memoria project_cti_fase3_recepcion).
- ordenes_trabajo migrada a la máquina de estados oficial CTI (sección 6) +
  nuevos campos: asesor_posventa_id, motivo_excepcion_km,
  fecha_vencimiento_soat, fecha_vencimiento_tecnomecanica, fecha_matricula,
  tipo_ingreso, aseguradora_id.
- sintomas_solicitudes.tipo_registro (sintoma | operacion_solicitada).

NOTE: igual que en migraciones anteriores, la tabla `ordenes_trabajo` se
      recrea completa (drop + create) en vez de ALTER COLUMN, porque
      SQLite no soporta agregar varias columnas NOT NULL con FK a una
      tabla existente sin reconstruirla, y en dev no hay datos que
      preservar (se re-siembran con scripts/seed_data.py). Las tablas
      dependientes (orden_servicios, orden_productos, sintomas_solicitudes,
      inventario_recepcion, mano_obra_cotizada) se limpian manualmente
      después de aplicar esta migración, no dentro de ella.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'b3fc5c7fbb6b'
down_revision: Union[str, None] = '5eb7165175fb'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # ── Catálogos nuevos ──────────────────────────────────────────────────

    op.create_table(
        'aseguradoras',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('nombre', sa.String(150), nullable=False, comment='Nombre de la aseguradora'),
        sa.Column('nit', sa.String(50), nullable=True, comment='NIT de la aseguradora (opcional)'),
        sa.Column('tiene_convenio', sa.Boolean(), nullable=False, server_default='0',
                  comment='Si el taller tiene convenio vigente con esta aseguradora'),
        sa.Column('created_at', sa.DateTime(timezone=True),
                  server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True),
                  server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('nombre'),
    )

    op.create_table(
        'terceros',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('nombre', sa.String(255), nullable=False, comment='Nombre completo del tercero'),
        sa.Column('documento_identidad', sa.String(50), nullable=True),
        sa.Column('telefono', sa.String(20), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True),
                  server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True),
                  server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.PrimaryKeyConstraint('id'),
    )

    op.create_table(
        'tipos_relacion',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('codigo', sa.String(30), nullable=False,
                  comment='Código estable: conductor | asegurado | tercero_afectado'),
        sa.Column('nombre', sa.String(100), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True),
                  server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True),
                  server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('codigo'),
    )

    op.create_table(
        'vehiculo_tercero_relacion',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('vehiculo_id', sa.UUID(), nullable=False),
        sa.Column('tercero_id', sa.UUID(), nullable=False),
        sa.Column('tipo_relacion_id', sa.UUID(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True),
                  server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True),
                  server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.ForeignKeyConstraint(['vehiculo_id'], ['vehiculos.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['tercero_id'], ['terceros.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['tipo_relacion_id'], ['tipos_relacion.id']),
        sa.PrimaryKeyConstraint('id'),
    )

    # ── sintomas_solicitudes: discriminador sintoma / operacion_solicitada ──

    op.add_column('sintomas_solicitudes', sa.Column(
        'tipo_registro', sa.String(30), nullable=False, server_default='sintoma',
        comment='sintoma | operacion_solicitada'
    ))

    # ── ordenes_trabajo recreada con el esquema Fase 3 CTI ─────────────────
    # WHY: dev/SQLite sin datos que preservar — ver nota del módulo.
    # WHY (CASCADE): en Postgres, DROP TABLE falla si hay FKs activos
    # (orden_servicios/orden_productos/sintomas_solicitudes/
    # inventario_recepcion/mano_obra_cotizada.orden_id) — SQLite no valida
    # esto. Ninguna de esas 5 tablas se recrea en la cadena de migraciones,
    # así que sus FKs se restauran explícitamente abajo.

    op.execute('DROP TABLE ordenes_trabajo CASCADE')

    op.create_table(
        'ordenes_trabajo',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('numero_orden', sa.String(20), nullable=False),
        sa.Column('cliente_id', sa.UUID(), nullable=False),
        sa.Column('vehiculo_id', sa.UUID(), nullable=False),
        sa.Column('tecnico_id', sa.UUID(), nullable=True),
        sa.Column('cita_id', sa.UUID(), nullable=True),
        sa.Column('jefe_taller_id', sa.UUID(), nullable=True,
                  comment='Jefe de taller responsable de la orden'),
        sa.Column('requiere_prueba_ruta', sa.Boolean(), nullable=False, server_default='0'),
        sa.Column('bloqueo_trabajo', sa.Boolean(), nullable=False, server_default='0'),
        sa.Column('asesor_posventa_id', sa.UUID(), nullable=False,
                  comment='Asesor de posventa que atiende la recepción (RN-REC)'),
        sa.Column('motivo_excepcion_km', sa.Text(), nullable=True,
                  comment="RN-REC-016: obligatorio solo si no se pudo leer el odómetro"),
        sa.Column('fecha_vencimiento_soat', sa.DateTime(timezone=True), nullable=False),
        sa.Column('fecha_vencimiento_tecnomecanica', sa.DateTime(timezone=True), nullable=False),
        sa.Column('fecha_matricula', sa.DateTime(timezone=True), nullable=True),
        sa.Column('tipo_ingreso', sa.String(20), nullable=False, server_default='normal',
                  comment='normal | siniestro'),
        sa.Column('aseguradora_id', sa.UUID(), nullable=True),
        sa.Column('estado', sa.String(40), nullable=False, server_default='abierta'),
        sa.Column('fecha_inicio', sa.DateTime(timezone=True), nullable=True),
        sa.Column('fecha_completada', sa.DateTime(timezone=True), nullable=True),
        sa.Column('fecha_entrega', sa.DateTime(timezone=True), nullable=True),
        sa.Column('kilometraje_ingreso', sa.Integer(), nullable=True),
        sa.Column('kilometraje_salida', sa.Integer(), nullable=True),
        sa.Column('motivo_ingreso', sa.Text(), nullable=False),
        sa.Column('diagnostico_inicial', sa.Text(), nullable=True),
        sa.Column('diagnostico_final', sa.Text(), nullable=True),
        sa.Column('requiere_autorizacion', sa.Boolean(), nullable=False, server_default='0'),
        sa.Column('autorizada_cliente', sa.Boolean(), nullable=False, server_default='0'),
        sa.Column('fecha_autorizacion', sa.DateTime(timezone=True), nullable=True),
        sa.Column('total_mano_obra', sa.Numeric(10, 2), nullable=False, server_default='0'),
        sa.Column('total_repuestos', sa.Numeric(10, 2), nullable=False, server_default='0'),
        sa.Column('total_impuestos', sa.Numeric(10, 2), nullable=False, server_default='0'),
        sa.Column('total_descuentos', sa.Numeric(10, 2), nullable=False, server_default='0'),
        sa.Column('observaciones_tecnico', sa.Text(), nullable=True),
        sa.Column('recomendaciones', sa.Text(), nullable=True),
        sa.Column('observaciones_entrega', sa.Text(), nullable=True),
        sa.Column('revision_calidad', sa.Boolean(), nullable=False, server_default='0'),
        sa.Column('revisado_por', sa.String(100), nullable=True),
        sa.Column('garantia_dias', sa.Integer(), nullable=True),
        sa.Column('garantia_km', sa.Integer(), nullable=True),
        sa.Column('deleted_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True),
                  server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True),
                  server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.ForeignKeyConstraint(['cliente_id'], ['clientes.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['vehiculo_id'], ['vehiculos.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['tecnico_id'], ['empleados.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['cita_id'], ['citas.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['jefe_taller_id'], ['empleados.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['asesor_posventa_id'], ['empleados.id']),
        sa.ForeignKeyConstraint(['aseguradora_id'], ['aseguradoras.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('numero_orden'),
    )

    # WHY: estas 5 tablas perdieron su FK a ordenes_trabajo con el DROP
    # CASCADE de arriba y ninguna se recrea en una migración posterior —
    # se restauran aquí con el mismo ondelete original.
    op.create_foreign_key(
        'orden_servicios_orden_id_fkey', 'orden_servicios', 'ordenes_trabajo',
        ['orden_id'], ['id'], ondelete='CASCADE',
    )
    op.create_foreign_key(
        'orden_productos_orden_id_fkey', 'orden_productos', 'ordenes_trabajo',
        ['orden_id'], ['id'], ondelete='CASCADE',
    )
    op.create_foreign_key(
        'sintomas_solicitudes_orden_id_fkey', 'sintomas_solicitudes', 'ordenes_trabajo',
        ['orden_id'], ['id'], ondelete='CASCADE',
    )
    op.create_foreign_key(
        'inventario_recepcion_orden_id_fkey', 'inventario_recepcion', 'ordenes_trabajo',
        ['orden_id'], ['id'], ondelete='CASCADE',
    )
    op.create_foreign_key(
        'mano_obra_cotizada_orden_id_fkey', 'mano_obra_cotizada', 'ordenes_trabajo',
        ['orden_id'], ['id'], ondelete='CASCADE',
    )


def downgrade() -> None:
    op.drop_table('ordenes_trabajo')

    op.create_table(
        'ordenes_trabajo',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('numero_orden', sa.String(20), nullable=False),
        sa.Column('cliente_id', sa.UUID(), nullable=False),
        sa.Column('vehiculo_id', sa.UUID(), nullable=False),
        sa.Column('tecnico_id', sa.UUID(), nullable=True),
        sa.Column('cita_id', sa.UUID(), nullable=True),
        sa.Column('jefe_taller_id', sa.UUID(), nullable=True),
        sa.Column('requiere_prueba_ruta', sa.Boolean(), nullable=False, server_default='0'),
        sa.Column('bloqueo_trabajo', sa.Boolean(), nullable=False, server_default='0'),
        sa.Column('estado', sa.String(40), nullable=False, server_default='recepcion'),
        sa.Column('fecha_inicio', sa.DateTime(timezone=True), nullable=True),
        sa.Column('fecha_completada', sa.DateTime(timezone=True), nullable=True),
        sa.Column('fecha_entrega', sa.DateTime(timezone=True), nullable=True),
        sa.Column('kilometraje_ingreso', sa.Integer(), nullable=True),
        sa.Column('kilometraje_salida', sa.Integer(), nullable=True),
        sa.Column('motivo_ingreso', sa.Text(), nullable=False),
        sa.Column('diagnostico_inicial', sa.Text(), nullable=True),
        sa.Column('diagnostico_final', sa.Text(), nullable=True),
        sa.Column('requiere_autorizacion', sa.Boolean(), nullable=False, server_default='0'),
        sa.Column('autorizada_cliente', sa.Boolean(), nullable=False, server_default='0'),
        sa.Column('fecha_autorizacion', sa.DateTime(timezone=True), nullable=True),
        sa.Column('total_mano_obra', sa.Numeric(10, 2), nullable=False, server_default='0'),
        sa.Column('total_repuestos', sa.Numeric(10, 2), nullable=False, server_default='0'),
        sa.Column('total_impuestos', sa.Numeric(10, 2), nullable=False, server_default='0'),
        sa.Column('total_descuentos', sa.Numeric(10, 2), nullable=False, server_default='0'),
        sa.Column('observaciones_tecnico', sa.Text(), nullable=True),
        sa.Column('recomendaciones', sa.Text(), nullable=True),
        sa.Column('observaciones_entrega', sa.Text(), nullable=True),
        sa.Column('revision_calidad', sa.Boolean(), nullable=False, server_default='0'),
        sa.Column('revisado_por', sa.String(100), nullable=True),
        sa.Column('garantia_dias', sa.Integer(), nullable=True),
        sa.Column('garantia_km', sa.Integer(), nullable=True),
        sa.Column('deleted_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True),
                  server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True),
                  server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.ForeignKeyConstraint(['cliente_id'], ['clientes.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['vehiculo_id'], ['vehiculos.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['tecnico_id'], ['empleados.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['cita_id'], ['citas.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['jefe_taller_id'], ['empleados.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('numero_orden'),
    )

    op.drop_column('sintomas_solicitudes', 'tipo_registro')
    op.drop_table('vehiculo_tercero_relacion')
    op.drop_table('tipos_relacion')
    op.drop_table('terceros')
    op.drop_table('aseguradoras')
