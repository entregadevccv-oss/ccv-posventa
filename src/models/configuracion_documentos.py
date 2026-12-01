"""
src/models/configuracion_documentos.py

WHY: Datos de empresa + logo + pie de página usados al expedir los 7
     formatos CCV en PDF (src/templates/documentos/*.html) — antes
     hardcodeados en .env (settings.EMPRESA_*), ahora administrables desde
     el módulo de Parametrización sin reiniciar el servidor.

Responsabilidad única: fila única (singleton) de configuración de
documentos. NO hace: generación del PDF en sí (ver services/documentos.py).
"""

from __future__ import annotations

from sqlalchemy import String, Text
from sqlalchemy.orm import Mapped, mapped_column

from src.core.database import Base
from src.models.base import TimestampMixin, UUIDMixin


class ConfiguracionDocumentos(Base, UUIDMixin, TimestampMixin):
    """
    WHY: fila única (singleton, mismo patrón que ConfiguracionPrecios en
    src/models/paquetes.py) — el default de nombre_empresa iguala al que
    ya tenía settings.EMPRESA_NOMBRE, así el comportamiento no cambia hasta
    que un admin edite algo desde la UI.
    """

    __tablename__ = "configuracion_documentos"

    nombre_empresa: Mapped[str] = mapped_column(
        String(200), default="Compañía Colombiana de Vehículos", nullable=False,
        comment="Nombre de la empresa impreso en el encabezado de cada formato",
    )
    nit: Mapped[str | None] = mapped_column(String(50), nullable=True)
    direccion: Mapped[str | None] = mapped_column(String(200), nullable=True)
    telefono: Mapped[str | None] = mapped_column(String(30), nullable=True)
    pie_pagina: Mapped[str | None] = mapped_column(
        Text, nullable=True,
        comment="Texto libre repetido en el pie de página de cada hoja (además de número de página y fecha, automáticos)",
    )
    logo_ruta: Mapped[str | None] = mapped_column(
        String(500), nullable=True,
        comment="Ruta relativa dentro de UPLOAD_DIR al logo (mismo patrón de disco que VehiculoFoto/DocumentoFirma)",
    )

    def __repr__(self) -> str:
        return f"<ConfiguracionDocumentos(nombre_empresa='{self.nombre_empresa}')>"
