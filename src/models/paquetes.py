"""
src/models/paquetes.py

WHY: Modelos del módulo Constructor de Paquetes de Servicio
     (docs/INSTRUCCION_MODULO_PAQUETES_SERVICIO.md). Permite ensamblar
     servicios de taller (ej. "Cambio de Aceite") combinando mano de obra
     y repuestos del catálogo, con precio calculado en vivo.

Responsabilidad única: catálogo unificado de repuestos/mano de obra,
paquetes de servicio parametrizables y su aplicabilidad por modelo.
NO hace: cálculo de precios (ver services/motor_precios.py — debe ser
puro y no vivir en el modelo), órdenes de trabajo, facturación.
"""

from __future__ import annotations

import uuid
from decimal import Decimal

from sqlalchemy import Boolean, ForeignKey, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.core.database import Base
from src.models.base import SoftDeleteMixin, TimestampMixin, UUIDMixin

# WHY: el formato físico "Paquete de Reparación" solo distingue 2 tipos de
# línea en su columna "Tipo" (no los 3 de CatalogoItem): repuesto/consumible
# se imprimen como REFERENCIA, mano_de_obra como OPERACION.
TIPOS_FORMATO_PAQUETE_APLICADO = ("referencia", "operacion")

TIPOS_CATALOGO_ITEM = ("repuesto", "mano_de_obra", "consumible")
UNIDADES_CATALOGO_ITEM = ("UND", "HRS", "L")
ESTADOS_PAQUETE = ("borrador", "activo", "archivado")


class CatalogoItem(Base, UUIDMixin, TimestampMixin, SoftDeleteMixin):
    """
    WHY: Unificación consultable de las hojas REPUESTOS y MANO DE OBRA de
         `BD MANO DE OBRA_REPUESTOS_Draft_Yas_01072026.xlsx`, ya normalizada
         (precios numéricos, Afecta IVA booleano). codigo_proveedor NO es
         único: la fuente tiene 73 códigos repetidos con descripciones/
         precios distintos (verificado en el archivo real) — id (UUID) es
         la única PK confiable.
    """

    __tablename__ = "catalogo_items"

    tipo: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        comment="repuesto | mano_de_obra | consumible"
    )
    codigo_proveedor: Mapped[str | None] = mapped_column(
        String(50),
        nullable=True,
        index=True,
        comment="Número de parte o código de operación (no único en la fuente)"
    )
    descripcion: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        comment="Descripción del ítem, tal como viene de la BD maestra"
    )
    unidad: Mapped[str] = mapped_column(
        String(10),
        nullable=False,
        comment="UND | HRS | L"
    )
    horas: Mapped[Decimal | None] = mapped_column(
        Numeric(6, 2),
        nullable=True,
        comment="Solo mano_de_obra con tarifa/hora (nac_ucmp); null si es tarifa fija"
    )
    # WHY: la mano de obra tiene costos distintos segun especialidad (pedido
    #      explicito del usuario). Solo aplica a tipo='mano_de_obra'; la BD
    #      fuente no trae esta columna, se infiere con heuristica de palabras
    #      clave en el loader (ver scripts/importar_catalogo_repuestos_mo.py).
    categoria_mo: Mapped[str | None] = mapped_column(
        String(30),
        nullable=True,
        comment="mecanica | latoneria_y_pintura | electrica — solo tipo=mano_de_obra"
    )
    precio_unitario: Mapped[Decimal] = mapped_column(
        Numeric(12, 2),
        nullable=False,
        comment="Precio normalizado. Para MO con horas, snapshot = horas*tarifa al importar"
    )
    afecta_iva: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        comment="Flag Afecta IVA de la BD (normalizado a boolean), default por ítem"
    )
    precio_invalido: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False,
        comment="True si el precio de origen no se pudo parsear — bloquea uso en paquetes"
    )
    # WHY: catalogo_items (repuestos/MO del Excel maestro, ~16.700 filas) y
    #      productos (inventario real con stock, M3) son catalogos
    #      independientes que nunca se cruzaron — vinculo opcional para que
    #      "aplicar paquete a orden" pueda chequear/reservar stock real. Solo
    #      aplica a tipo repuesto/consumible; se vincula caso por caso al
    #      construir un paquete, no en bloque para los 5.333 registros.
    producto_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("productos.id", ondelete="SET NULL"),
        nullable=True,
        comment="Producto de inventario real vinculado — solo repuesto/consumible"
    )

    producto: Mapped["Producto | None"] = relationship("Producto")

    def __repr__(self) -> str:
        return f"<CatalogoItem(tipo='{self.tipo}', descripcion='{self.descripcion[:30]}')>"


class VehiculoModelo(Base, UUIDMixin, TimestampMixin, SoftDeleteMixin):
    """
    WHY: Catálogo de modelos+motorización para aplicabilidad de paquetes
         (ej. "REXTON G4 DIESEL", "TIVOLI Y XLV") — distinto de Marca/Linea
         (catalogos.py), que describe vehículos reales de clientes. No
         existía en el documento fuente; se crea como entidad editable
         (§10 del documento lo deja como decisión del agente).
    """

    __tablename__ = "vehiculo_modelos_paquete"

    nombre: Mapped[str] = mapped_column(
        String(150),
        nullable=False,
        comment='Ej. "REXTON G4 DIESEL", "TIVOLI Y XLV"'
    )
    motor: Mapped[str | None] = mapped_column(String(50), nullable=True)
    combustible: Mapped[str | None] = mapped_column(
        String(10),
        nullable=True,
        comment="GSL | DSL"
    )
    litros_aceite_default: Mapped[Decimal | None] = mapped_column(
        Numeric(4, 1),
        nullable=True,
        comment="Default de litros de aceite para este modelo (varía 5-9L en la fuente)"
    )

    def __repr__(self) -> str:
        return f"<VehiculoModelo(nombre='{self.nombre}')>"


class PaqueteServicio(Base, UUIDMixin, TimestampMixin, SoftDeleteMixin):
    """
    WHY: Servicio parametrizable (ej. "Cambio de Aceite") ensamblado a
         partir de CatalogoItem. version + estado soportan clonar/archivar
         sin perder historial de paquetes anteriores.
    """

    __tablename__ = "paquetes_servicio"

    nombre: Mapped[str] = mapped_column(String(150), nullable=False)
    codigo: Mapped[str] = mapped_column(
        String(30),
        unique=True,
        nullable=False,
        comment="SKU interno autogenerado (PKG-0001), editable"
    )
    descripcion: Mapped[str | None] = mapped_column(Text, nullable=True)
    version: Mapped[int] = mapped_column(default=1, nullable=False)
    estado: Mapped[str] = mapped_column(
        String(20),
        default="borrador",
        nullable=False,
        comment="borrador | activo | archivado"
    )
    margen_pct: Mapped[Decimal] = mapped_column(
        Numeric(5, 2),
        default=0,
        nullable=False,
        comment="Palanca opcional; PRECIO VENTA de la BD ya es precio final (§10)"
    )
    descuento_pct: Mapped[Decimal] = mapped_column(
        Numeric(5, 2),
        default=0,
        nullable=False,
        comment="Descuento global, aplicado sobre subtotal antes de IVA"
    )

    componentes: Mapped[list["PaqueteComponente"]] = relationship(
        "PaqueteComponente",
        back_populates="paquete",
        cascade="all, delete-orphan",
        order_by="PaqueteComponente.created_at",
    )
    modelos_aplicables: Mapped[list["VehiculoModelo"]] = relationship(
        "VehiculoModelo",
        # WHY: referencia diferida a la tabla real (no un string con el
        # nombre "pelado") — con Base.metadata.schema="taller" (ecosistema
        # CCV, ver src/core/database.py) la clave de la tabla en el metadata
        # pasa a ser "taller.paquete_modelo_aplicable"; un string bare
        # "paquete_modelo_aplicable" deja de resolver. El lambda difiere la
        # evaluación hasta que PaqueteModeloAplicable ya esté definida más
        # abajo en este mismo módulo.
        secondary=lambda: PaqueteModeloAplicable.__table__,
    )

    def __repr__(self) -> str:
        return f"<PaqueteServicio(codigo='{self.codigo}', nombre='{self.nombre}', v{self.version})>"


class PaqueteComponente(Base, UUIDMixin, TimestampMixin):
    """
    WHY: Línea de un paquete. Enlaza CatalogoItem por id — NO copia su
         precio — para que cambios de tarifa/precio se reflejen en cascada
         en todos los paquetes que lo usan, salvo precio_override explícito.
    """

    __tablename__ = "paquete_componentes"

    paquete_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("paquetes_servicio.id", ondelete="CASCADE"),
        nullable=False,
    )
    catalogo_item_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("catalogo_items.id", ondelete="RESTRICT"),
        nullable=False,
    )
    cantidad: Mapped[Decimal] = mapped_column(
        Numeric(8, 2),
        nullable=False,
        comment="Litros (aceite), unidades (repuesto) o multiplicador (MO)"
    )
    precio_override: Mapped[Decimal | None] = mapped_column(
        Numeric(12, 2),
        nullable=True,
        comment="Precio unitario manual para esta línea; None = usa el del catálogo"
    )
    afecta_iva_override: Mapped[bool | None] = mapped_column(
        Boolean,
        nullable=True,
        comment="Fuerza IVA si/no en esta línea; None = usa el default del ítem"
    )
    obligatorio: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False,
        comment="False = componente opcional dentro del paquete"
    )

    paquete: Mapped["PaqueteServicio"] = relationship(
        "PaqueteServicio",
        back_populates="componentes",
    )
    catalogo_item: Mapped["CatalogoItem"] = relationship("CatalogoItem")

    def __repr__(self) -> str:
        return f"<PaqueteComponente(paquete_id='{self.paquete_id}', cantidad={self.cantidad})>"


class PaqueteModeloAplicable(Base):
    """WHY: Tabla de asociación M2M — a qué VehiculoModelo aplica cada PaqueteServicio."""

    __tablename__ = "paquete_modelo_aplicable"

    paquete_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("paquetes_servicio.id", ondelete="CASCADE"),
        primary_key=True,
    )
    vehiculo_modelo_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("vehiculo_modelos_paquete.id", ondelete="CASCADE"),
        primary_key=True,
    )


class ConfiguracionPrecios(Base, UUIDMixin, TimestampMixin):
    """
    WHY: Parámetros globales configurables del motor de precios (§4/§5.9
         del documento) — fila única (singleton), editable desde una
         pantalla de configuración con recálculo en cascada.
    """

    __tablename__ = "configuracion_precios"

    # WHY: tarifa unica reemplazada por 3 tarifas independientes por
    #      especialidad — el costo de mano de obra difiere entre mecanica,
    #      latoneria/pintura y electrica (pedido explicito del usuario).
    tarifa_hora_mecanica: Mapped[Decimal] = mapped_column(
        Numeric(12, 2),
        default=Decimal("160000"),
        nullable=False,
        comment="Tarifa/hora para CatalogoItem.categoria_mo='mecanica' (y default de items sin categoria)"
    )
    tarifa_hora_latoneria_y_pintura: Mapped[Decimal] = mapped_column(
        Numeric(12, 2),
        default=Decimal("160000"),
        nullable=False,
        comment="Tarifa/hora para CatalogoItem.categoria_mo='latoneria_y_pintura'"
    )
    tarifa_hora_electrica: Mapped[Decimal] = mapped_column(
        Numeric(12, 2),
        default=Decimal("160000"),
        nullable=False,
        comment="Tarifa/hora para CatalogoItem.categoria_mo='electrica'"
    )
    iva_pct: Mapped[Decimal] = mapped_column(
        Numeric(5, 4),
        default=Decimal("0.19"),
        nullable=False,
        comment="IVA_PCT global (19% Colombia)"
    )

    def __repr__(self) -> str:
        return f"<ConfiguracionPrecios(iva_pct={self.iva_pct})>"


class PaqueteAplicado(Base, UUIDMixin, TimestampMixin):
    """
    WHY: PaqueteServicioService.aplicar_a_orden traduce un paquete en líneas
         de ManoObraCotizada/OrdenProducto pero no dejaba rastro de "qué
         paquete, con qué componentes, se aplicó" — necesario para expedir
         el checklist de ejecución (Documento 7, Paquete de Reparación) y
         para que el técnico marque qué línea ya completó en el taller.
         nombre/codigo son snapshot (no relationship-only) porque el
         paquete puede editarse/archivarse después sin afectar checklists
         ya impresos.
    """

    __tablename__ = "paquetes_aplicados"

    orden_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("ordenes_trabajo.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    paquete_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("paquetes_servicio.id", ondelete="SET NULL"),
        nullable=True,
    )
    paquete_nombre: Mapped[str] = mapped_column(
        String(150), nullable=False, comment="Snapshot de PaqueteServicio.nombre al aplicar"
    )
    paquete_codigo: Mapped[str] = mapped_column(
        String(30), nullable=False, comment="Snapshot de PaqueteServicio.codigo al aplicar"
    )

    orden: Mapped["OrdenTrabajo"] = relationship("OrdenTrabajo")
    paquete: Mapped["PaqueteServicio | None"] = relationship("PaqueteServicio")
    items: Mapped[list["PaqueteAplicadoItem"]] = relationship(
        "PaqueteAplicadoItem",
        back_populates="paquete_aplicado",
        cascade="all, delete-orphan",
        order_by="PaqueteAplicadoItem.created_at",
    )

    def __repr__(self) -> str:
        return f"<PaqueteAplicado(orden_id='{self.orden_id}', paquete_codigo='{self.paquete_codigo}')>"


class PaqueteAplicadoItem(Base, UUIDMixin, TimestampMixin):
    """
    WHY: snapshot de cada componente al momento de aplicar el paquete —
         código/descripción/tipo no deben cambiar si el CatalogoItem se
         edita después, y el checklist debe seguir imprimible aunque el
         ítem de catálogo se desactive o elimine.
    """

    __tablename__ = "paquete_aplicado_items"

    paquete_aplicado_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("paquetes_aplicados.id", ondelete="CASCADE"),
        nullable=False,
    )
    catalogo_item_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("catalogo_items.id", ondelete="SET NULL"),
        nullable=True,
    )
    codigo: Mapped[str | None] = mapped_column(
        String(50), nullable=True, comment="Snapshot de CatalogoItem.codigo_proveedor"
    )
    descripcion: Mapped[str] = mapped_column(
        Text, nullable=False, comment="Snapshot de CatalogoItem.descripcion"
    )
    tipo_formato: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        comment="referencia (repuesto/consumible) | operacion (mano_de_obra)",
    )
    completado: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False, comment="Casilla OK marcada por el técnico"
    )

    paquete_aplicado: Mapped["PaqueteAplicado"] = relationship(
        "PaqueteAplicado", back_populates="items"
    )
    catalogo_item: Mapped["CatalogoItem | None"] = relationship("CatalogoItem")

    def __repr__(self) -> str:
        return f"<PaqueteAplicadoItem(codigo='{self.codigo}', completado={self.completado})>"
