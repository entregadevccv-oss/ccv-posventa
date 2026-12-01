"""
src/services/configuracion_documentos.py

WHY: Datos de empresa + logo + pie de página para los 7 formatos CCV en
     PDF — administrados desde Parametrización (antes hardcodeados en
     settings.EMPRESA_* / .env).

Responsabilidad única: CRUD de la fila única de configuración + subida del
logo. NO hace: generación del PDF en sí (ver services/documentos.py).
"""

from __future__ import annotations

import uuid
from pathlib import Path

from fastapi import UploadFile
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.config import PROJECT_ROOT, get_settings
from src.models.configuracion_documentos import ConfiguracionDocumentos
from src.schemas.configuracion_documentos import ConfiguracionDocumentosUpdate

settings = get_settings()

EXTENSIONES_LOGO_PERMITIDAS = (".png", ".jpg", ".jpeg")


def _upload_root() -> Path:
    root = Path(settings.UPLOAD_DIR)
    return root if root.is_absolute() else PROJECT_ROOT / root


class ConfiguracionDocumentosService:
    """WHY: fila única (singleton) — mismo patrón que ConfiguracionPreciosService
    (src/services/paquetes.py), get_or_create evita duplicados."""

    @staticmethod
    async def get_or_create(db: AsyncSession) -> ConfiguracionDocumentos:
        result = await db.execute(select(ConfiguracionDocumentos).limit(1))
        config = result.scalar_one_or_none()
        if config is None:
            config = ConfiguracionDocumentos()
            db.add(config)
            await db.flush()
            await db.refresh(config)
        return config

    @staticmethod
    async def update(
        db: AsyncSession, data: ConfiguracionDocumentosUpdate
    ) -> ConfiguracionDocumentos:
        config = await ConfiguracionDocumentosService.get_or_create(db)
        for field, value in data.model_dump(exclude_unset=True).items():
            setattr(config, field, value)
        await db.flush()
        await db.refresh(config)
        return config

    @staticmethod
    async def actualizar_logo(
        db: AsyncSession, archivo: UploadFile
    ) -> ConfiguracionDocumentos:
        """WHY: subir un logo nuevo reemplaza el anterior — no se acumulan
        versiones (mismo criterio que DocumentoFirma)."""
        extension = Path(archivo.filename or "").suffix.lower()
        if extension not in EXTENSIONES_LOGO_PERMITIDAS:
            raise ValueError(
                f"El logo debe ser uno de estos formatos: {', '.join(EXTENSIONES_LOGO_PERMITIDAS)}"
            )

        contenido = await archivo.read()
        max_bytes = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024
        if len(contenido) > max_bytes:
            raise ValueError(f"El logo supera el tamaño máximo de {settings.MAX_UPLOAD_SIZE_MB}MB")

        config = await ConfiguracionDocumentosService.get_or_create(db)

        carpeta = _upload_root() / "configuracion"
        carpeta.mkdir(parents=True, exist_ok=True)
        nombre_archivo = f"logo_{uuid.uuid4().hex}{extension}"
        ruta_completa = carpeta / nombre_archivo
        ruta_completa.write_bytes(contenido)
        ruta_relativa = f"configuracion/{nombre_archivo}"

        ruta_anterior = _upload_root() / config.logo_ruta if config.logo_ruta else None
        config.logo_ruta = ruta_relativa
        await db.flush()
        await db.refresh(config)

        if ruta_anterior and ruta_anterior.exists():
            ruta_anterior.unlink()

        return config

    @staticmethod
    async def eliminar_logo(db: AsyncSession) -> ConfiguracionDocumentos:
        config = await ConfiguracionDocumentosService.get_or_create(db)
        if config.logo_ruta:
            ruta_anterior = _upload_root() / config.logo_ruta
            if ruta_anterior.exists():
                ruta_anterior.unlink()
            config.logo_ruta = None
            await db.flush()
            await db.refresh(config)
        return config
