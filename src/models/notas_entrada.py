"""
src/models/notas_entrada.py

WHY: Nota de Entrada por Compra (RN-ENT-001 a 020, Fase 10.3 CTI v2) —
     documento que registra la compra de repuestos a un proveedor
     (Nacional o Importación), opcionalmente asociada a una orden de
     trabajo específica (compra por demanda). Cada línea aplica una
     entrada de stock vía StockBodegaService.aplicar_entrada, que a su
     vez genera el movimiento correspondiente en el Kardex — el
     movimiento queda referenciado en NotaEntradaItem.movimiento_id.

     WHY (alcance incremental, decisión consciente): esta primera versión
     NO soporta editar ni anular una nota ya registrada (RN-ENT-017/018:
     "solo modificable si el repuesto no tuvo salidas posteriores") — la
     nota es inmutable desde que se crea. Editar correctamente exigiría
     poder revertir con seguridad el efecto en costo promedio ponderado,
     que solo es matemáticamente invertible bajo esa condición — se deja
     documentado como pendiente para no construirlo a medias.

Responsabilidad única: cabecera y líneas de la compra. NO hace: cálculo
de stock/costo (ver services/inventario_bodegas.py).
"""

from __future__ import annotations

import uuid
from decimal import Decimal

from sqlalchemy import ForeignKey, Integer, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.core.database import Base
from src.models.base import TimestampMixin, UUIDMixin


class NotaEntrada(Base, UUIDMixin, TimestampMixin):
    """WHY: cabecera de una compra — Nacional o Importación."""

    __tablename__ = "notas_entrada"

    numero_nota: Mapped[str] = mapped_column(
        String(20), unique=True, nullable=False, comment="Consecutivo autogenerado ENT-00001"
    )
    tipo_compra: Mapped[str] = mapped_column(
        String(20), nullable=False, comment="nacional | importacion"
    )
    proveedor_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("proveedores.id", ondelete="RESTRICT"), nullable=False,
    )
    bodega_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("bodegas.id", ondelete="RESTRICT"), nullable=False,
    )
    orden_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("ordenes_trabajo.id", ondelete="SET NULL"), nullable=True,
        comment="Compra por demanda asociada a una OS específica (opcional)"
    )
    numero_factura: Mapped[str | None] = mapped_column(String(50), nullable=True)
    usuario_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("usuarios.id", ondelete="SET NULL"), nullable=True,
        comment="Usuario que registró la compra"
    )
    observaciones: Mapped[str | None] = mapped_column(Text, nullable=True)

    proveedor: Mapped["Proveedor"] = relationship("Proveedor")
    bodega: Mapped["Bodega"] = relationship("Bodega")
    items: Mapped[list["NotaEntradaItem"]] = relationship(
        "NotaEntradaItem", back_populates="nota_entrada",
        cascade="all, delete-orphan", order_by="NotaEntradaItem.created_at",
    )

    def __repr__(self) -> str:
        return f"<NotaEntrada(numero='{self.numero_nota}', tipo='{self.tipo_compra}')>"


class NotaEntradaItem(Base, UUIDMixin, TimestampMixin):
    """WHY: una línea por repuesto comprado — snapshot de cantidad/costo al momento de la compra."""

    __tablename__ = "nota_entrada_items"

    nota_entrada_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("notas_entrada.id", ondelete="CASCADE"), nullable=False,
    )
    producto_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("productos.id", ondelete="RESTRICT"), nullable=False,
    )
    cantidad: Mapped[int] = mapped_column(Integer, nullable=False)
    costo_unitario: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    movimiento_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("movimientos_inventario.id", ondelete="SET NULL"), nullable=True,
        comment="Movimiento de Kardex generado por esta línea"
    )

    nota_entrada: Mapped["NotaEntrada"] = relationship("NotaEntrada", back_populates="items")
    producto: Mapped["Producto"] = relationship("Producto")

    def __repr__(self) -> str:
        return f"<NotaEntradaItem(producto_id='{self.producto_id}', cantidad={self.cantidad})>"
