"""categorizar_fotos_vehiculo_e_inventario

Revision ID: cc68db6c2bc1
Revises: b3e7a1c5f9d2
Create Date: 2026-08-05 00:00:00.000000

WHY: convierte el registro fotografico plano (VehiculoFoto,
     InventarioFotoGeneral) en grilla de slots categorizados estilo
     MercadoLibre (pedido explicito del usuario). Backfill de filas
     existentes: se asigna categoria por posicion (orden/created_at)
     dentro de cada padre; si por alguna carrera pre-migracion hay mas
     filas que categorias disponibles, el excedente se descarta (el
     archivo en disco queda huerfano -- limpieza manual aceptable en
     este estadio de desarrollo, sin datos reales de produccion en
     juego).

     WHY sa.text() en vez de sa.Table(autoload_with=bind): reflejar la
     tabla desde SQLite falla -- las columnas UUID quedan con afinidad
     NUMERIC en SQLite (el nombre de tipo "UUID" no matchea ninguna
     palabra clave de afinidad: INT/CHAR/CLOB/TEXT/BLOB/REAL/FLOA/DOUB),
     y SQLAlchemy intenta parsear el valor como Decimal y revienta
     ("must be real number, not str"). SQL parametrizado con sa.text()
     evita el problema por completo (mismo patron ya usado en la
     migracion b3e7a1c5f9d2 de este repo) y es portable entre SQLite
     dev y Postgres real.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'cc68db6c2bc1'
down_revision: Union[str, None] = 'b3e7a1c5f9d2'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

CATEGORIAS_VEHICULO = ['frontal', 'trasera', 'izquierdo', 'derecho', 'interior', 'motor']
CATEGORIAS_GENERALES = ['interior', 'asientos', 'motor', 'detalles', 'kilometraje']


def upgrade() -> None:
    bind = op.get_bind()

    # ── vehiculo_fotos ───────────────────────────────────────────────
    op.add_column('vehiculo_fotos', sa.Column('categoria', sa.String(length=20), nullable=True))

    filas = bind.execute(
        sa.text("SELECT id, vehiculo_id FROM vehiculo_fotos ORDER BY vehiculo_id, orden")
    ).fetchall()
    contador: dict = {}
    for fila_id, vehiculo_id in filas:
        idx = contador.get(vehiculo_id, 0)
        if idx >= len(CATEGORIAS_VEHICULO):
            bind.execute(sa.text("DELETE FROM vehiculo_fotos WHERE id = :id"), {"id": fila_id})
            continue
        bind.execute(
            sa.text("UPDATE vehiculo_fotos SET categoria = :categoria WHERE id = :id"),
            {"categoria": CATEGORIAS_VEHICULO[idx], "id": fila_id},
        )
        contador[vehiculo_id] = idx + 1

    with op.batch_alter_table('vehiculo_fotos') as batch_op:
        batch_op.alter_column('categoria', existing_type=sa.String(length=20), nullable=False)
        batch_op.create_unique_constraint('uq_vehiculo_foto_categoria', ['vehiculo_id', 'categoria'])
        batch_op.drop_column('orden')

    # ── inventario_fotos_generales ──────────────────────────────────
    op.add_column('inventario_fotos_generales', sa.Column('categoria', sa.String(length=20), nullable=True))

    filas2 = bind.execute(
        sa.text(
            "SELECT id, inventario_id FROM inventario_fotos_generales "
            "ORDER BY inventario_id, created_at, id"
        )
    ).fetchall()
    contador2: dict = {}
    for fila_id, inventario_id in filas2:
        idx = contador2.get(inventario_id, 0)
        if idx >= len(CATEGORIAS_GENERALES):
            bind.execute(sa.text("DELETE FROM inventario_fotos_generales WHERE id = :id"), {"id": fila_id})
            continue
        bind.execute(
            sa.text("UPDATE inventario_fotos_generales SET categoria = :categoria WHERE id = :id"),
            {"categoria": CATEGORIAS_GENERALES[idx], "id": fila_id},
        )
        contador2[inventario_id] = idx + 1

    with op.batch_alter_table('inventario_fotos_generales') as batch_op:
        batch_op.alter_column('categoria', existing_type=sa.String(length=20), nullable=False)
        batch_op.create_unique_constraint('uq_inventario_foto_general_categoria', ['inventario_id', 'categoria'])


def downgrade() -> None:
    with op.batch_alter_table('inventario_fotos_generales') as batch_op:
        batch_op.drop_constraint('uq_inventario_foto_general_categoria', type_='unique')
        batch_op.drop_column('categoria')

    with op.batch_alter_table('vehiculo_fotos') as batch_op:
        batch_op.add_column(sa.Column('orden', sa.Integer(), nullable=False, server_default='0'))
        batch_op.drop_constraint('uq_vehiculo_foto_categoria', type_='unique')
        batch_op.drop_column('categoria')
