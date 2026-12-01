"""
src/services/recepcion.py

WHY: Lógica de negocio del Módulo 1 — Recepción y Registro.
     Centraliza las operaciones sobre SintomaSolicitud e InventarioRecepcion
     separadas del endpoint para facilitar testing y reutilización.

Responsabilidad única: operaciones transaccionales de recepción.
NO hace: validación de schemas, definición de endpoints.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from pathlib import Path

from fastapi import UploadFile
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from src.core.config import PROJECT_ROOT, get_settings
from src.models.ordenes_trabajo import OrdenTrabajo
from src.models.recepcion import (
    CATEGORIAS_FOTO_GENERAL,
    InventarioDano,
    InventarioFotoGeneral,
    InventarioRecepcion,
    InventarioZona,
    InventarioZonaFoto,
    SintomaSolicitud,
)
from src.schemas.recepcion import (
    EXTENSIONES_FOTO_PERMITIDAS,
    EXTENSIONES_VIDEO_PERMITIDAS,
    MAX_FOTOS_POR_ZONA,
    ZONAS_VEHICULO,
    InventarioRecepcionCreate,
    SintomaSolicitudCreate,
    SintomaSolicitudUpdate,
)

settings = get_settings()


def _upload_root() -> Path:
    root = Path(settings.UPLOAD_DIR)
    return root if root.is_absolute() else PROJECT_ROOT / root


_CARGA_COMPLETA = (
    selectinload(InventarioRecepcion.danos),
    selectinload(InventarioRecepcion.zonas).selectinload(InventarioZona.fotos),
    selectinload(InventarioRecepcion.fotos_generales),
)


class RecepcionService:
    """
    WHY: Servicio que encapsula las operaciones de recepción (M1).
         Separar de endpoints facilita pruebas unitarias sin HTTP.
    """

    # ── Síntomas / Solicitudes ─────────────────────────────────────────────

    @staticmethod
    async def get_orden_activa(db: AsyncSession, orden_id: uuid.UUID) -> OrdenTrabajo | None:
        """Obtener orden verificando que exista y no esté eliminada."""
        query = select(OrdenTrabajo).where(
            OrdenTrabajo.id == orden_id,
            OrdenTrabajo.deleted_at.is_(None)
        )
        result = await db.execute(query)
        return result.scalar_one_or_none()

    @staticmethod
    async def agregar_sintoma(
        db: AsyncSession,
        orden_id: uuid.UUID,
        data: SintomaSolicitudCreate,
    ) -> SintomaSolicitud:
        """
        Registrar un síntoma o solicitud vinculado a la Llave ID.
        WHY: Un cliente puede reportar múltiples síntomas en el ingreso;
             cada uno se registra por separado para trazabilidad individual.
        """
        sintoma = SintomaSolicitud(
            orden_id=orden_id,
            descripcion_problema=data.descripcion_problema,
            categoria=data.categoria,
            tipo_registro=data.tipo_registro,
            origen=data.origen,
            estado="reportado",
        )
        db.add(sintoma)
        await db.flush()
        await db.refresh(sintoma)
        return sintoma

    @staticmethod
    async def listar_sintomas(
        db: AsyncSession,
        orden_id: uuid.UUID,
    ) -> list[SintomaSolicitud]:
        """Listar todos los síntomas de una orden."""
        query = select(SintomaSolicitud).where(
            SintomaSolicitud.orden_id == orden_id
        ).order_by(SintomaSolicitud.created_at)
        result = await db.execute(query)
        return list(result.scalars().all())

    @staticmethod
    async def actualizar_sintoma(
        db: AsyncSession,
        sintoma_id: uuid.UUID,
        data: SintomaSolicitudUpdate,
    ) -> SintomaSolicitud | None:
        """Actualizar estado o notas de un síntoma (uso del técnico)."""
        query = select(SintomaSolicitud).where(SintomaSolicitud.id == sintoma_id)
        result = await db.execute(query)
        sintoma = result.scalar_one_or_none()
        if not sintoma:
            return None
        if data.estado is not None:
            sintoma.estado = data.estado
        if data.notas_tecnico is not None:
            sintoma.notas_tecnico = data.notas_tecnico
        await db.flush()
        await db.refresh(sintoma)
        return sintoma

    # ── Inventario de Recepción ────────────────────────────────────────────

    @staticmethod
    async def registrar_inventario(
        db: AsyncSession,
        orden_id: uuid.UUID,
        data: InventarioRecepcionCreate,
    ) -> InventarioRecepcion:
        """
        Registrar o reemplazar el inventario físico de recepción.
        WHY: Solo existe un inventario por orden (1-a-1).
             Si ya existe, se actualiza para permitir correcciones del asesor
             antes de que el jefe de taller tome la orden.
        """
        # Verificar si ya existe un inventario para esta orden
        query = (
            select(InventarioRecepcion)
            .where(InventarioRecepcion.orden_id == orden_id)
            .options(*_CARGA_COMPLETA)
        )
        result = await db.execute(query)
        inventario = result.scalar_one_or_none()

        if inventario:
            # WHY: una vez finalizado (firmas de asesor y cliente ya
            # capturadas, RN-INV-005) es un documento legal — mismo criterio
            # de inmutabilidad que PruebaRuta, ver finalizar_inventario().
            if inventario.finalizado:
                raise ValueError(
                    "El inventario ya fue finalizado — no puede editarse (RN-INV-005)"
                )
            # Actualizar existente
            for field, value in data.model_dump(exclude={"danos"}, exclude_none=True).items():
                setattr(inventario, field, value)
            # WHY: el diagrama de daños se reemplaza completo en cada registro
            # (mismo criterio "reemplazar" que el resto del inventario, no
            # es un historial acumulativo) — cascade="all, delete-orphan"
            # borra las filas huérfanas al hacer flush.
            inventario.danos.clear()
        else:
            # Crear nuevo
            inventario = InventarioRecepcion(
                orden_id=orden_id,
                **data.model_dump(exclude={"danos"}),
            )
            db.add(inventario)

        for dano in data.danos:
            inventario.danos.append(InventarioDano(**dano.model_dump()))

        # WHY: RN pedida por el usuario — las 5 zonas del diagrama de daños
        # deben quedar siempre registradas, incluso sin daño que reportar.
        # Get-or-create idempotente: nunca se borran ni se recrean zonas ya
        # existentes, para no perder fotos ya subidas en un re-guardado.
        zonas_existentes = {z.zona for z in inventario.zonas}
        for zona in ZONAS_VEHICULO:
            if zona not in zonas_existentes:
                inventario.zonas.append(InventarioZona(zona=zona))

        await db.flush()
        # WHY: se re-consulta en vez de db.refresh() — refresh() con
        # attribute_names solo recarga el nivel superior de una relación, las
        # colecciones anidadas (zona.fotos) quedan expiradas y disparan un
        # lazy-load síncrono (MissingGreenlet) al serializar la respuesta
        # (ver feedback_selectinload_refresh_staleness).
        query = (
            select(InventarioRecepcion)
            .where(InventarioRecepcion.id == inventario.id)
            .options(*_CARGA_COMPLETA)
        )
        result = await db.execute(query)
        return result.scalar_one()

    @staticmethod
    async def get_inventario(
        db: AsyncSession,
        orden_id: uuid.UUID,
    ) -> InventarioRecepcion | None:
        """Obtener el inventario de recepción de una orden."""
        query = (
            select(InventarioRecepcion)
            .where(InventarioRecepcion.orden_id == orden_id)
            .options(*_CARGA_COMPLETA)
        )
        result = await db.execute(query)
        return result.scalar_one_or_none()

    @staticmethod
    async def finalizar_inventario(db: AsyncSession, orden_id: uuid.UUID) -> InventarioRecepcion:
        """
        WHY: RN-INV-001/005/006/008 (auditoría CTI v2) — sin esto no existía
        forma de saber si un inventario "obligatorio" ya se completó, así
        que el gate hacia inspección (ver DiagnosticoService.asignar_tecnico)
        no tenía nada que verificar. Exige firma de asesor Y cliente
        (RN-INV-005) antes de marcar finalizado=True; a partir de ahí el
        inventario queda inmutable (ver guard en registrar_inventario).

        Idempotente: volver a llamar sobre un inventario ya finalizado
        simplemente lo devuelve sin re-validar ni tocar fecha_finalizacion
        — no hay razón de negocio para tratarlo como error.

        NO genera/persiste el PDF (RN-INV-006) — a diferencia de firmas,
        el PDF de este sistema siempre se renderiza on-demand desde datos
        vivos (ver DocumentoService.generar_pdf_inventario), nunca se
        cachea a disco; "queda disponible" es automático una vez
        finalizado, no requiere un side-effect adicional aquí.
        """
        # WHY: import local — evita import circular (documentos.py ya
        # importa RecepcionService; recepcion.py no puede importar
        # DocumentoService de vuelta). Se consulta el modelo directamente.
        from src.models.documentos import DocumentoFirma

        inventario = await RecepcionService.get_inventario(db, orden_id)
        if not inventario:
            raise ValueError("No hay inventario de recepción registrado para esta orden")

        if inventario.finalizado:
            return inventario

        firmas_result = await db.execute(
            select(DocumentoFirma.rol_firmante).where(
                DocumentoFirma.orden_id == orden_id,
                DocumentoFirma.tipo_documento == "inventario",
            )
        )
        roles_firmados = {rol for (rol,) in firmas_result.all()}
        faltantes = {"asesor", "cliente"} - roles_firmados
        if faltantes:
            raise ValueError(
                f"Faltan firmas para finalizar el inventario: {', '.join(sorted(faltantes))} "
                f"(RN-INV-005)"
            )

        inventario.finalizado = True
        inventario.fecha_finalizacion = datetime.now(timezone.utc)
        await db.flush()
        await db.refresh(inventario)
        return inventario

    # ── Fotos por zona / generales / video ──────────────────────────────────

    @staticmethod
    async def _get_or_create_inventario(db: AsyncSession, orden_id: uuid.UUID) -> InventarioRecepcion:
        """WHY: subir una foto es el primer contacto con el inventario en
        muchos casos — se crea perezosamente (mismo criterio "creación al
        vuelo" ya usado para Marca/Línea/Color) en vez de exigir que el
        formulario general se guarde primero."""
        query = (
            select(InventarioRecepcion)
            .where(InventarioRecepcion.orden_id == orden_id)
            .options(*_CARGA_COMPLETA)
        )
        result = await db.execute(query)
        inventario = result.scalar_one_or_none()
        if inventario:
            return inventario

        inventario = InventarioRecepcion(orden_id=orden_id)
        # WHY: inicializar las colecciones explícitamente ANTES del flush las
        # marca como "cargadas" (vacías) en el estado del objeto. Si se dejan
        # sin tocar, tras el flush el objeto pasa a persistente y un acceso
        # posterior (ej. en _get_or_create_zona) dispara un lazy-load normal
        # —que en modo async revienta con MissingGreenlet aunque se sepa que
        # el resultado sería vacío (objeto recién creado). Ver
        # feedback_selectinload_refresh_staleness.
        inventario.zonas = []
        inventario.fotos_generales = []
        inventario.danos = []
        db.add(inventario)
        await db.flush()
        return inventario

    @staticmethod
    async def _get_or_create_zona(db: AsyncSession, inventario: InventarioRecepcion, zona: str) -> InventarioZona:
        for z in inventario.zonas:
            if z.zona == zona:
                return z
        nueva = InventarioZona(inventario_id=inventario.id, zona=zona)
        nueva.fotos = []  # WHY: mismo motivo que en _get_or_create_inventario — marcar "cargada" antes del flush.
        db.add(nueva)
        inventario.zonas.append(nueva)
        await db.flush()
        # WHY: mismo criterio que arriba — no refrescar para no expirar
        # "fotos" (queda vacía en memoria, correcto para una zona recién creada).
        return nueva

    @staticmethod
    def _validar_extension(archivo: UploadFile, permitidas: tuple[str, ...]) -> str:
        extension = Path(archivo.filename or "").suffix.lower()
        if extension not in permitidas:
            raise ValueError(f"Formato no permitido ('{extension}'). Use: {', '.join(permitidas)}")
        return extension

    @staticmethod
    async def _guardar_archivo(contenido: bytes, subcarpeta: str, extension: str) -> str:
        carpeta = _upload_root() / "inventario" / subcarpeta
        carpeta.mkdir(parents=True, exist_ok=True)
        nombre_archivo = f"{uuid.uuid4().hex}{extension}"
        (carpeta / nombre_archivo).write_bytes(contenido)
        return f"inventario/{subcarpeta}/{nombre_archivo}"

    @staticmethod
    async def agregar_foto_zona(
        db: AsyncSession, orden_id: uuid.UUID, zona: str, archivo: UploadFile
    ) -> InventarioZonaFoto:
        if zona not in ZONAS_VEHICULO:
            raise ValueError(f"zona debe ser una de: {', '.join(ZONAS_VEHICULO)}")

        extension = RecepcionService._validar_extension(archivo, EXTENSIONES_FOTO_PERMITIDAS)
        contenido = await archivo.read()
        max_bytes = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024
        if len(contenido) > max_bytes:
            raise ValueError(f"La foto supera el tamaño máximo de {settings.MAX_UPLOAD_SIZE_MB}MB")

        inventario = await RecepcionService._get_or_create_inventario(db, orden_id)
        zona_obj = await RecepcionService._get_or_create_zona(db, inventario, zona)

        if len(zona_obj.fotos) >= MAX_FOTOS_POR_ZONA:
            raise ValueError(
                f"La zona '{zona}' ya tiene el máximo de {MAX_FOTOS_POR_ZONA} fotos — "
                f"elimine una antes de agregar otra"
            )

        ruta_relativa = await RecepcionService._guardar_archivo(contenido, f"{inventario.id}/{zona}", extension)
        foto = InventarioZonaFoto(inventario_zona_id=zona_obj.id, ruta_archivo=ruta_relativa)
        db.add(foto)
        # WHY: mantener la colección en memoria consistente con la BD — si no
        # se agrega aquí, una relectura posterior de la misma zona_obj dentro
        # de la sesión (identity map) seguiría mostrando "fotos" desactualizada
        # (ver feedback_selectinload_refresh_staleness).
        zona_obj.fotos.append(foto)
        await db.flush()
        await db.refresh(foto)
        return foto

    @staticmethod
    async def eliminar_foto_zona(db: AsyncSession, foto_id: uuid.UUID) -> bool:
        result = await db.execute(select(InventarioZonaFoto).where(InventarioZonaFoto.id == foto_id))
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
    async def agregar_foto_general(
        db: AsyncSession, orden_id: uuid.UUID, categoria: str, archivo: UploadFile
    ) -> InventarioFotoGeneral:
        """WHY: grilla de slots fijos (CATEGORIAS_FOTO_GENERAL) — subir a una
        categoría ya ocupada REEMPLAZA la foto existente (upsert), mismo
        criterio que VehiculoFotoService.agregar_foto."""
        if categoria not in CATEGORIAS_FOTO_GENERAL:
            raise ValueError(
                f"categoria debe ser una de: {', '.join(CATEGORIAS_FOTO_GENERAL)}"
            )

        extension = RecepcionService._validar_extension(archivo, EXTENSIONES_FOTO_PERMITIDAS)
        contenido = await archivo.read()
        max_bytes = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024
        if len(contenido) > max_bytes:
            raise ValueError(f"La foto supera el tamaño máximo de {settings.MAX_UPLOAD_SIZE_MB}MB")

        inventario = await RecepcionService._get_or_create_inventario(db, orden_id)
        existente = next((f for f in inventario.fotos_generales if f.categoria == categoria), None)

        ruta_relativa = await RecepcionService._guardar_archivo(contenido, f"{inventario.id}/generales", extension)

        if existente:
            ruta_anterior = _upload_root() / existente.ruta_archivo
            if ruta_anterior.exists():
                ruta_anterior.unlink()
            existente.ruta_archivo = ruta_relativa
            await db.flush()
            await db.refresh(existente)
            return existente

        foto = InventarioFotoGeneral(inventario_id=inventario.id, categoria=categoria, ruta_archivo=ruta_relativa)
        db.add(foto)
        inventario.fotos_generales.append(foto)
        await db.flush()
        await db.refresh(foto)
        return foto

    @staticmethod
    async def eliminar_foto_general(db: AsyncSession, foto_id: uuid.UUID) -> bool:
        result = await db.execute(select(InventarioFotoGeneral).where(InventarioFotoGeneral.id == foto_id))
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
    async def subir_video(
        db: AsyncSession, orden_id: uuid.UUID, archivo: UploadFile
    ) -> InventarioRecepcion:
        extension = RecepcionService._validar_extension(archivo, EXTENSIONES_VIDEO_PERMITIDAS)
        contenido = await archivo.read()
        max_bytes = settings.MAX_VIDEO_SIZE_MB * 1024 * 1024
        if len(contenido) > max_bytes:
            raise ValueError(f"El video supera el tamaño máximo de {settings.MAX_VIDEO_SIZE_MB}MB")

        inventario = await RecepcionService._get_or_create_inventario(db, orden_id)

        if inventario.video_ruta:
            ruta_vieja = _upload_root() / inventario.video_ruta
            if ruta_vieja.exists():
                ruta_vieja.unlink()

        ruta_relativa = await RecepcionService._guardar_archivo(contenido, f"{inventario.id}/video", extension)
        inventario.video_ruta = ruta_relativa
        await db.flush()
        await db.refresh(inventario)
        return inventario

    @staticmethod
    async def eliminar_video(db: AsyncSession, orden_id: uuid.UUID) -> bool:
        inventario = await RecepcionService.get_inventario(db, orden_id)
        if not inventario or not inventario.video_ruta:
            return False

        ruta_completa = _upload_root() / inventario.video_ruta
        if ruta_completa.exists():
            ruta_completa.unlink()

        inventario.video_ruta = None
        await db.flush()
        return True
