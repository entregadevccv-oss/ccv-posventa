"""
src/models/inventario.py

WHY: Stock de repuestos por bodega (Fase 10 CTI v2). Separa el saldo
     físico por bodega del agregado global en Producto.stock_actual/
     costo_promedio, que se mantiene sincronizado como la suma/promedio
     ponderado across todas las bodegas (ver
     services/inventario_bodegas.py) — así el resto del código que ya lee
     Producto.stock_actual (alertas, RN-PRE de presupuesto, etc.) sigue
     funcionando sin cambios.

     WHY (decisión consciente): Producto.stock_reservado NO se vuelve
     per-bodega. Reservar una línea de presupuesto no compromete una
     bodega física — solo se elige bodega al despachar físicamente
     (Nota de Salida, incremento posterior de Fase 10). Modelarlo distinto
     hoy exigiría tocar todo el flujo de reserva de presupuesto ya en
     producción sin necesidad real todavía.

     WHY (Fase 10.2): MovimientoInventario es el Kardex — historial
     append-only de cada entrada/salida, con el saldo resultante ya
     calculado (saldo_posterior) para que el reporte de Kardex (RN-KDX,
     incremento posterior) no tenga que recalcularlo recorriendo todo el
     historial. Nunca se edita ni se borra un movimiento — una corrección
     es siempre un movimiento nuevo (mismo criterio que RN-OMS-007).

Responsabilidad única: saldo de stock por (producto, bodega) y su
historial de movimientos. NO hace: reserva lógica de presupuesto (ver
Producto.stock_reservado), documentos de compra/salida (ver
models/notas_entrada.py y equivalentes).
"""

from __future__ import annotations

import uuid
from decimal import Decimal

from sqlalchemy import ForeignKey, Integer, Numeric, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.core.database import Base
from src.models.base import TimestampMixin, UUIDMixin


class ProductoBodegaStock(Base, UUIDMixin, TimestampMixin):
    """WHY: fila única por (producto, bodega) — el saldo físico de ese producto en esa bodega."""

    __tablename__ = "producto_bodega_stock"
    __table_args__ = (
        UniqueConstraint("producto_id", "bodega_id", name="uq_producto_bodega_stock_producto_bodega"),
    )

    producto_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("productos.id", ondelete="CASCADE"),
        nullable=False,
        comment="Repuesto/producto al que pertenece este saldo"
    )
    bodega_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("bodegas.id", ondelete="RESTRICT"),
        nullable=False,
        comment="Bodega donde está físicamente este saldo"
    )
    stock_actual: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False,
        comment="Saldo físico de este producto en esta bodega"
    )
    costo_promedio: Mapped[Decimal | None] = mapped_column(
        Numeric(10, 2),
        nullable=True,
        comment="Costo promedio ponderado de este producto en esta bodega"
    )

    producto: Mapped["Producto"] = relationship("Producto")
    bodega: Mapped["Bodega"] = relationship("Bodega")

    def __repr__(self) -> str:
        return f"<ProductoBodegaStock(producto_id='{self.producto_id}', bodega_id='{self.bodega_id}', stock={self.stock_actual})>"


# WHY: subtipos de entrada/salida del insumo (RN-ENT/MEN/SAL/OMS) — texto
# libre validado en el servicio (no Enum de SQLAlchemy) para poder agregar
# subtipos en incrementos posteriores sin migración de esquema.
class MovimientoInventario(Base, UUIDMixin, TimestampMixin):
    """
    WHY: Kardex — un registro append-only por cada entrada/salida de stock
    de un producto en una bodega. Lo escribe StockBodegaService al mismo
    tiempo que actualiza ProductoBodegaStock (misma transacción), nunca un
    endpoint directamente — así ningún movimiento de stock puede quedar
    sin su rastro en el Kardex.
    """

    __tablename__ = "movimientos_inventario"

    producto_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("productos.id", ondelete="RESTRICT"), nullable=False,
    )
    bodega_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("bodegas.id", ondelete="RESTRICT"), nullable=False,
    )
    tipo: Mapped[str] = mapped_column(
        String(10), nullable=False, comment="entrada | salida"
    )
    subtipo: Mapped[str] = mapped_column(
        String(30), nullable=False,
        comment="compra_nacional, compra_importacion, ajuste_positivo, entrega_os, ..."
    )
    cantidad: Mapped[int] = mapped_column(
        Integer, nullable=False, comment="Siempre positiva — el signo lo da `tipo`"
    )
    costo_unitario: Mapped[Decimal | None] = mapped_column(
        Numeric(10, 2), nullable=True,
        comment="Costo de la entrada, o costo promedio de la bodega al momento de la salida"
    )
    saldo_posterior: Mapped[int] = mapped_column(
        Integer, nullable=False,
        comment="Stock de esa bodega/producto inmediatamente después de este movimiento"
    )
    referencia_tipo: Mapped[str | None] = mapped_column(
        String(30), nullable=True,
        comment="nota_entrada, nota_salida, orden_trabajo, ajuste_manual, ..."
    )
    referencia_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), nullable=True,
        comment="ID del documento fuente (NotaEntrada.id, etc.) — sin FK real por ser polimórfico"
    )
    # WHY (Fase 10.4/10.6, RN-MEN/RN-OMS traslados): solo se usa en
    # subtipo='traslado_enviado' — la bodega destino del traslado. El
    # 'traslado_recibido' correspondiente (MEN) referencia este mismo
    # movimiento vía referencia_tipo='traslado_enviado'/referencia_id, así
    # se sabe si un traslado sigue pendiente sin agregar un estado aparte.
    bodega_destino_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("bodegas.id", ondelete="RESTRICT"), nullable=True,
        comment="Solo subtipo='traslado_enviado': bodega destino del traslado"
    )
    usuario_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("usuarios.id", ondelete="SET NULL"), nullable=True,
        comment="Usuario que generó el movimiento"
    )
    observaciones: Mapped[str | None] = mapped_column(Text, nullable=True)

    producto: Mapped["Producto"] = relationship("Producto")
    bodega: Mapped["Bodega"] = relationship("Bodega", foreign_keys=[bodega_id])
    bodega_destino: Mapped["Bodega | None"] = relationship("Bodega", foreign_keys=[bodega_destino_id])

    def __repr__(self) -> str:
        return f"<MovimientoInventario({self.tipo}/{self.subtipo}, cantidad={self.cantidad})>"
