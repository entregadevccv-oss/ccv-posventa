"""
src/models/documentos.py

WHY: Expedición de formatos CCV (docs/FORMATOS_CCV_Yas_16072026) — captura de
     firmas digitales para los PDF de cada formato (Cotización, Síntomas y
     Solicitud de Reparación, y los que se agreguen a futuro).

Responsabilidad única: firmas capturadas en pantalla por rol/documento/orden.
NO hace: generación del PDF en sí (ver services/documentos.py), lógica de
negocio de cada formato (reutiliza CotizacionService/RecepcionService).
"""

from __future__ import annotations

import uuid

from sqlalchemy import ForeignKey, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.core.database import Base
from src.models.base import TimestampMixin, UUIDMixin

# WHY: extensible a futuro sin tocar el modelo — solo agregar el valor acá
# y su template/servicio.
TIPOS_DOCUMENTO = (
    "sintomas_solicitud", "cotizacion", "inventario", "prueba_ruta",
    "control_calidad", "constancia_reparacion", "paquete_reparacion",
)

# WHY: roles de firma que aparecen en los formatos reales — no todos los
# documentos usan los 3 (ver qué roles pide cada template).
ROLES_FIRMANTE = ("asesor", "cliente", "jefe_taller")


class DocumentoFirma(Base, UUIDMixin, TimestampMixin):
    """
    WHY: Guarda solo la ruta relativa en disco (mismo patrón que
         VehiculoFoto, ver src/models/vehiculos.py) — el PNG real vive en
         UPLOAD_DIR/documentos/{orden_id}/{uuid}.png. Un registro por
         (orden_id, tipo_documento, rol_firmante, referencia_id): volver a
         capturar la firma de un rol sobrescribe la anterior, no se
         acumulan versiones.
    """

    __tablename__ = "documento_firmas"
    __table_args__ = (
        UniqueConstraint(
            "orden_id", "tipo_documento", "rol_firmante", "referencia_id",
            name="uq_documento_firma_rol",
        ),
    )

    orden_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("ordenes_trabajo.id", ondelete="CASCADE"),
        nullable=False,
        comment="Orden de trabajo a la que pertenece esta firma"
    )
    tipo_documento: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        comment="sintomas_solicitud | cotizacion"
    )
    # WHY: paquete_reparacion puede tener varias instancias por orden (un
    # paquete se puede aplicar más de una vez) — a diferencia de los demás
    # tipos (1 sola instancia por orden), necesita distinguir a cuál
    # PaqueteAplicado pertenece esta firma. NULL para todos los tipos que
    # solo tienen una instancia por orden (comportamiento sin cambios).
    referencia_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
        comment="PaqueteAplicado.id cuando tipo_documento='paquete_reparacion'; NULL en los demás",
    )
    rol_firmante: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        comment="asesor | cliente | jefe_taller"
    )
    nombre_firmante: Mapped[str | None] = mapped_column(
        String(150),
        nullable=True,
        comment="Nombre de quien firmó, texto libre (opcional)"
    )
    numero_identificacion: Mapped[str | None] = mapped_column(
        String(30),
        nullable=True,
        comment="C.C. de quien firmó (opcional)"
    )
    ruta_archivo: Mapped[str] = mapped_column(
        String(500),
        nullable=False,
        comment="Ruta relativa dentro de UPLOAD_DIR al PNG de la firma"
    )

    orden: Mapped["OrdenTrabajo"] = relationship("OrdenTrabajo")

    def __repr__(self) -> str:
        return f"<DocumentoFirma(orden_id='{self.orden_id}', tipo='{self.tipo_documento}', rol='{self.rol_firmante}')>"
