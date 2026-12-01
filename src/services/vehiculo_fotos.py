"""
src/services/vehiculo_fotos.py

WHY: Lógica de negocio del registro fotográfico de vehículos — guarda el
     archivo en disco (UPLOAD_DIR) y el registro en BD por separado, para
     que la limpieza de huérfanos sea sencilla si algo falla a mitad de camino.

Responsabilidad única: guardar/listar/eliminar fotos de un vehículo.
NO hace: validación de schemas, definición de endpoints.
"""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from pathlib import Path

from fastapi import UploadFile
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.config import PROJECT_ROOT, get_settings
from src.models.vehiculos import CATEGORIAS_FOTO_VEHICULO, VehiculoFoto
from src.schemas.vehiculo_fotos import EXTENSIONES_PERMITIDAS

settings = get_settings()


def _upload_root() -> Path:
    root = Path(settings.UPLOAD_DIR)
    return root if root.is_absolute() else PROJECT_ROOT / root


class VehiculoFotoService:
    """WHY: separado de VehiculoService — maneja I/O de archivos, no solo BD."""

    @staticmethod
    async def listar_fotos(db: AsyncSession, vehiculo_id: uuid.UUID) -> Sequence[VehiculoFoto]:
        result = await db.execute(
            select(VehiculoFoto)
            .where(VehiculoFoto.vehiculo_id == vehiculo_id)
            .order_by(VehiculoFoto.categoria)
        )
        return result.scalars().all()

    @staticmethod
    async def agregar_foto(
        db: AsyncSession, vehiculo_id: uuid.UUID, categoria: str, archivo: UploadFile
    ) -> VehiculoFoto:
        """WHY: grilla de slots fijos (CATEGORIAS_FOTO_VEHICULO) — subir a una
        categoría ya ocupada REEMPLAZA la foto existente (upsert), igual que
        el patrón de referencia MercadoLibre pedido por el usuario. El archivo
        nuevo se escribe antes de borrar el viejo: un crash a mitad de camino
        nunca deja el slot sin foto."""
        if categoria not in CATEGORIAS_FOTO_VEHICULO:
            raise ValueError(
                f"categoria debe ser una de: {', '.join(CATEGORIAS_FOTO_VEHICULO)}"
            )

        extension = Path(archivo.filename or "").suffix.lower()
        if extension not in EXTENSIONES_PERMITIDAS:
            raise ValueError(
                f"Formato no permitido ('{extension}'). Use: {', '.join(EXTENSIONES_PERMITIDAS)}"
            )

        contenido = await archivo.read()
        max_bytes = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024
        if len(contenido) > max_bytes:
            raise ValueError(f"La foto supera el tamaño máximo de {settings.MAX_UPLOAD_SIZE_MB}MB")

        result = await db.execute(
            select(VehiculoFoto).where(
                VehiculoFoto.vehiculo_id == vehiculo_id, VehiculoFoto.categoria == categoria
            )
        )
        existente = result.scalar_one_or_none()

        carpeta_vehiculo = _upload_root() / "vehiculos" / str(vehiculo_id)
        carpeta_vehiculo.mkdir(parents=True, exist_ok=True)
        nombre_archivo = f"{uuid.uuid4().hex}{extension}"
        ruta_completa = carpeta_vehiculo / nombre_archivo
        ruta_completa.write_bytes(contenido)
        ruta_relativa = f"vehiculos/{vehiculo_id}/{nombre_archivo}"

        if existente:
            ruta_anterior = _upload_root() / existente.ruta_archivo
            if ruta_anterior.exists():
                ruta_anterior.unlink()
            existente.ruta_archivo = ruta_relativa
            await db.flush()
            await db.refresh(existente)
            return existente

        foto = VehiculoFoto(vehiculo_id=vehiculo_id, categoria=categoria, ruta_archivo=ruta_relativa)
        db.add(foto)
        await db.flush()
        await db.refresh(foto)
        return foto

    @staticmethod
    async def eliminar_foto(db: AsyncSession, foto_id: uuid.UUID) -> bool:
        result = await db.execute(select(VehiculoFoto).where(VehiculoFoto.id == foto_id))
        foto = result.scalar_one_or_none()
        if not foto:
            return False

        ruta_completa = _upload_root() / foto.ruta_archivo
        if ruta_completa.exists():
            ruta_completa.unlink()

        await db.delete(foto)
        await db.flush()
        return True

    @staticmethod
    def construir_url(ruta_archivo: str) -> str:
        return f"/uploads/{ruta_archivo}"
