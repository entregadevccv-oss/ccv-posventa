"""
src/models/notas_salida.py

WHY: Nota de Salida — entrega de repuestos a la Orden de Servicio
     (RN-SAL-001 a 016, Fase 10.5 CTI v2). Una única por OS (RN-SAL-002:
     solo generable con la OS en 'en_reparacion'), con líneas cargadas
     automáticamente desde los repuestos aprobados del presupuesto
     (RN-SAL-004). Cada entrega parcial (RN-SAL-005/007) aplica una
     salida vía StockBodegaService.aplicar_salida — el Kardex ya es el
     rastro de cada entrega individual, así que no se modela una tabla
     de "entregas" aparte: NotaSalidaItem solo guarda el acumulado
     (cantidad_entregada) contra el objetivo (cantidad_solicitada).

     WHY (alcance incremental, decisión consciente): no se implementa
     RN-SAL-018 (cancelar una línea pendiente exigiendo nueva versión de
     presupuesto) — hoy no se soporta reabrir un presupuesto desde
     'en_reparacion' (ver services/cotizacion.py, Fase 8), así que esa
     rama queda fuera de este incremento. Una línea puede quedar
     parcialmente entregada indefinidamente sin bloquear nada.

Responsabilidad única: cabecera y líneas de la entrega a la OS. NO hace:
cálculo de stock/costo (ver services/inventario_bodegas.py).
"""

from __future__ import annotations

import uuid

from sqlalchemy import ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.core.database import Base
from src.models.base import TimestampMixin, UUIDMixin


class NotaSalida(Base, UUIDMixin, TimestampMixin):
    """WHY: una única nota de salida por OS — RN-SAL-002."""

    __tablename__ = "notas_salida"

    orden_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("ordenes_trabajo.id", ondelete="CASCADE"), nullable=False, unique=True,
    )
    numero_nota: Mapped[str] = mapped_column(
        String(20), unique=True, nullable=False, comment="Consecutivo autogenerado SAL-00001"
    )
    estado: Mapped[str] = mapped_column(
        String(20), nullable=False, default="pendiente",
        comment="pendiente | completa (RN-SAL-013/017: completa cuando todas las líneas quedan entregadas)"
    )
    usuario_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("usuarios.id", ondelete="SET NULL"), nullable=True,
    )

    orden: Mapped["OrdenTrabajo"] = relationship("OrdenTrabajo")
    items: Mapped[list["NotaSalidaItem"]] = relationship(
        "NotaSalidaItem", back_populates="nota_salida",
        cascade="all, delete-orphan", order_by="NotaSalidaItem.created_at",
    )

    def __repr__(self) -> str:
        return f"<NotaSalida(numero='{self.numero_nota}', estado='{self.estado}')>"


class NotaSalidaItem(Base, UUIDMixin, TimestampMixin):
    """WHY: una línea por OrdenProducto aprobado — objetivo (solicitada) vs entregado acumulado."""

    __tablename__ = "nota_salida_items"

    nota_salida_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("notas_salida.id", ondelete="CASCADE"), nullable=False,
    )
    orden_producto_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("orden_productos.id", ondelete="CASCADE"), nullable=False, unique=True,
    )
    producto_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("productos.id", ondelete="RESTRICT"), nullable=False,
    )
    cantidad_solicitada: Mapped[int] = mapped_column(Integer, nullable=False)
    cantidad_entregada: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    nota_salida: Mapped["NotaSalida"] = relationship("NotaSalida", back_populates="items")
    producto: Mapped["Producto"] = relationship("Producto")

    def __repr__(self) -> str:
        return f"<NotaSalidaItem(producto_id='{self.producto_id}', {self.cantidad_entregada}/{self.cantidad_solicitada})>"
