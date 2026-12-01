"""cliente_yasmin_pais_telefono_unificado

Revision ID: d1e2f3a4b5c6
Revises: c0d1e2f3a4b5
Create Date: 2026-08-18 09:00:00.000000

WHY: docs/CTI_Fixes_QA_Yasmin.md, sección "Módulo Cliente" (hallazgos
     confirmados por Yasmin, ago 2026) — reemplaza el modelo de teléfonos
     que dejó b9c0d1e2f3a4:
     - #7: telefono/telefono_adicional se colapsan en un solo campo
       `telefono` (ya existía, se amplía de String(10) a String(15) — ver
       #13b). Se elimina `telefono_adicional`/`indicativo_telefono_adicional`.
     - #3: nuevo catálogo `paises`, con `Cliente.pais_id` obligatorio.
       Se siembra con la misma lista de países de
       frontend/src/lib/indicativosPais.ts para que el selector de
       Parametrización no arranque vacío (Colombia primero/default).
     - #2, #14, #18: nuevas columnas `contacto_telefono`/
       `indicativo_contacto_telefono` (teléfono de la persona de
       contacto), `whatsapp_usuario`, `es_aseguradora`.

     Backfill (verificado contra taller.db dev antes de escribir esta
     migración — 4 clientes existentes, NO se asumió base vacía):
     - `pais_id`: las 4 filas existentes se asignan a la fila "Colombia"
       recién sembrada.
     - `telefono_adicional` se descarta: de los 4 clientes, solo 1 tenía
       valor ("Omar Leonardo Ura Acosta" = "3246891440"), idéntico a su
       `telefono` — no hay pérdida de información nueva, era un duplicado
       del mismo número. Los otros 3 estaban NULL/vacíos.
"""
import uuid
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'd1e2f3a4b5c6'
down_revision: Union[str, None] = 'c0d1e2f3a4b5'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# WHY: misma lista de frontend/src/lib/indicativosPais.ts (sin el emoji de
# bandera, no aplica al catálogo de backend) — mantiene los dos en sync.
PAISES_SEED = [
    "Colombia", "Estados Unidos / Canadá", "México", "Perú", "Ecuador",
    "Venezuela", "Panamá", "Costa Rica", "Guatemala", "El Salvador",
    "Honduras", "Nicaragua", "Argentina", "Chile", "Brasil", "Bolivia",
    "Paraguay", "Uruguay", "Cuba", "República Dominicana", "España",
    "Francia", "Alemania", "Italia", "Reino Unido", "Portugal",
    "Países Bajos", "Suiza", "China", "Japón", "Corea del Sur", "India",
    "Australia", "Nueva Zelanda", "Sudáfrica", "Emiratos Árabes Unidos",
]


def upgrade() -> None:
    op.create_table(
        'paises',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('nombre', sa.String(100), nullable=False, comment='Nombre del país'),
        sa.Column('codigo_iso', sa.String(3), nullable=True,
                  comment='Código ISO 3166-1 alpha-2/alpha-3 (opcional, para integraciones FE)'),
        sa.Column('activo', sa.Boolean(), nullable=False, server_default='1',
                  comment='Soft-delete — administrado desde Parametrización'),
        sa.Column('created_at', sa.DateTime(timezone=True),
                  server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True),
                  server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('nombre'),
    )

    bind = op.get_bind()
    colombia_id = None
    for nombre in PAISES_SEED:
        pais_id = uuid.uuid4().hex
        bind.execute(
            sa.text("INSERT INTO paises (id, nombre, activo) VALUES (:id, :nombre, :activo)"),
            {"id": pais_id, "nombre": nombre, "activo": True},
        )
        if nombre == "Colombia":
            colombia_id = pais_id
    assert colombia_id is not None

    with op.batch_alter_table('clientes') as batch_op:
        batch_op.alter_column(
            'telefono', existing_type=sa.String(length=10), type_=sa.String(length=15),
        )
        batch_op.drop_column('telefono_adicional')
        batch_op.drop_column('indicativo_telefono_adicional')
        batch_op.add_column(
            sa.Column(
                'pais_id', sa.UUID(), nullable=True,
                comment='País del cliente — obligatorio para FE (QA Yasmin #3)',
            )
        )
        batch_op.add_column(
            sa.Column(
                'indicativo_contacto_telefono', sa.String(length=5), nullable=True,
                comment='Indicativo de país del teléfono de la persona de contacto',
            )
        )
        batch_op.add_column(
            sa.Column(
                'contacto_telefono', sa.String(length=15), nullable=True,
                comment='Teléfono de la persona de contacto — solo aplica si tipo_persona es Jurídica',
            )
        )
        batch_op.add_column(
            sa.Column(
                'whatsapp_usuario', sa.String(length=15), nullable=True,
                comment='Número/usuario de WhatsApp del cliente, si es distinto al teléfono principal',
            )
        )
        batch_op.add_column(
            sa.Column(
                'es_aseguradora', sa.Boolean(), nullable=False, server_default='0',
                comment='Si el cliente (persona jurídica con NIT) es una aseguradora',
            )
        )

    bind.execute(
        sa.text("UPDATE clientes SET pais_id = :pais_id WHERE pais_id IS NULL"),
        {"pais_id": colombia_id},
    )

    with op.batch_alter_table('clientes') as batch_op:
        batch_op.alter_column('pais_id', existing_type=sa.UUID(), nullable=False)
        batch_op.create_foreign_key(
            'fk_clientes_pais_id', 'paises', ['pais_id'], ['id'], ondelete='RESTRICT'
        )


def downgrade() -> None:
    with op.batch_alter_table('clientes') as batch_op:
        batch_op.drop_constraint('fk_clientes_pais_id', type_='foreignkey')
        batch_op.drop_column('es_aseguradora')
        batch_op.drop_column('whatsapp_usuario')
        batch_op.drop_column('contacto_telefono')
        batch_op.drop_column('indicativo_contacto_telefono')
        batch_op.drop_column('pais_id')
        batch_op.add_column(
            sa.Column('telefono_adicional', sa.String(length=10), nullable=True)
        )
        batch_op.add_column(
            sa.Column('indicativo_telefono_adicional', sa.String(length=5), nullable=True)
        )
        batch_op.alter_column(
            'telefono', existing_type=sa.String(length=15), type_=sa.String(length=10),
        )

    op.drop_table('paises')
