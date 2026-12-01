"""
src/services/catalogos.py

WHY: Consultas y creación "al vuelo" de los catálogos transversales de
     Fase 1 (Cliente: TipoPersona, TipoIdentificacion, Departamento, Ciudad
     — son de referencia, no se crean al vuelo) y Fase 2 (Vehículo: Marca,
     Linea, Color — sí se crean al vuelo, RN-VEH-006 a 009).

Responsabilidad única: lectura de catálogos, su filtrado en cascada
(RN-CLI-001/005, RN-VEH-005) y get-or-create con deduplicación
case-insensitive para Marca/Linea/Color (RN-VEH-007).
"""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from pathlib import Path

from fastapi import UploadFile
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from src.models.catalogos import (
    Aseguradora,
    Ciudad,
    Color,
    Departamento,
    Importador,
    Linea,
    Marca,
    Pais,
    Perito,
    TipoIdentificacion,
    TipoPersona,
)
from src.models.terceros import TipoRelacion
from src.schemas.catalogos import MarcaUpdate
from src.services.configuracion_documentos import EXTENSIONES_LOGO_PERMITIDAS, _upload_root, settings


class CatalogoService:
    """WHY: Servicio de catálogos de Fase 1 (solo lectura) y Fase 2 (lectura + al vuelo)."""

    @staticmethod
    async def list_tipos_persona(db: AsyncSession) -> Sequence[TipoPersona]:
        result = await db.execute(select(TipoPersona).order_by(TipoPersona.nombre))
        return result.scalars().all()

    @staticmethod
    async def list_tipos_identificacion(
        db: AsyncSession, tipo_persona_id: uuid.UUID | None = None
    ) -> Sequence[TipoIdentificacion]:
        """
        WHY: RN-CLI-001 / CL009 / CL010 — filtrar los tipos de identificación
             válidos según el tipo de persona seleccionado (ej. Jurídica -> solo NIT).
        """
        query = select(TipoIdentificacion).options(
            selectinload(TipoIdentificacion.tipos_persona)
        )
        result = await db.execute(query)
        tipos = result.scalars().all()

        if tipo_persona_id is None:
            return tipos

        return [
            t for t in tipos
            if any(tp.id == tipo_persona_id for tp in t.tipos_persona)
        ]

    @staticmethod
    async def list_paises(db: AsyncSession, solo_activos: bool = True) -> Sequence[Pais]:
        query = select(Pais).order_by(Pais.nombre)
        if solo_activos:
            query = query.where(Pais.activo.is_(True))
        result = await db.execute(query)
        return result.scalars().all()

    @staticmethod
    async def get_pais(db: AsyncSession, pais_id: uuid.UUID) -> Pais | None:
        result = await db.execute(select(Pais).where(Pais.id == pais_id))
        return result.scalar_one_or_none()

    @staticmethod
    async def crear_pais(db: AsyncSession, nombre: str, codigo_iso: str | None = None) -> Pais:
        """WHY (QA Yasmin #3): mismo patrón que crear_departamento — unicidad
        case-insensitive por nombre, administrado desde Parametrización."""
        existente = await db.execute(
            select(Pais).where(func.lower(Pais.nombre) == nombre.strip().lower())
        )
        if existente.scalar_one_or_none():
            raise ValueError(f"'{nombre}' ya existe en este catálogo")

        pais = Pais(nombre=nombre.strip(), codigo_iso=codigo_iso)
        db.add(pais)
        await db.flush()
        await db.refresh(pais)
        return pais

    @staticmethod
    async def actualizar_pais(
        db: AsyncSession,
        pais_id: uuid.UUID,
        nombre: str | None = None,
        codigo_iso: str | None = None,
        activo: bool | None = None,
    ) -> Pais | None:
        pais = await CatalogoService.get_pais(db, pais_id)
        if not pais:
            return None

        if nombre is not None and nombre.strip().lower() != pais.nombre.lower():
            existente = await db.execute(
                select(Pais).where(
                    func.lower(Pais.nombre) == nombre.strip().lower(),
                    Pais.id != pais_id,
                )
            )
            if existente.scalar_one_or_none():
                raise ValueError(f"'{nombre}' ya existe en este catálogo")
            pais.nombre = nombre.strip()

        if codigo_iso is not None:
            pais.codigo_iso = codigo_iso

        if activo is not None:
            pais.activo = activo

        await db.flush()
        await db.refresh(pais)
        return pais

    @staticmethod
    async def list_departamentos(db: AsyncSession, solo_activos: bool = True) -> Sequence[Departamento]:
        query = select(Departamento).order_by(Departamento.nombre)
        if solo_activos:
            query = query.where(Departamento.activo.is_(True))
        result = await db.execute(query)
        return result.scalars().all()

    @staticmethod
    async def get_departamento(db: AsyncSession, departamento_id: uuid.UUID) -> Departamento | None:
        result = await db.execute(select(Departamento).where(Departamento.id == departamento_id))
        return result.scalar_one_or_none()

    @staticmethod
    async def crear_departamento(
        db: AsyncSession, nombre: str, codigo_dane: str | None = None
    ) -> Departamento:
        """WHY: administrado desde Parametrización (pedido explícito, ago
        2026) — unicidad case-insensitive por nombre, igual que Aseguradora.
        codigo_dane opcional hasta el import masivo desde DAVIPOLA."""
        existente = await db.execute(
            select(Departamento).where(func.lower(Departamento.nombre) == nombre.strip().lower())
        )
        if existente.scalar_one_or_none():
            raise ValueError(f"'{nombre}' ya existe en este catálogo")

        departamento = Departamento(nombre=nombre.strip(), codigo_dane=codigo_dane)
        db.add(departamento)
        await db.flush()
        await db.refresh(departamento)
        return departamento

    @staticmethod
    async def actualizar_departamento(
        db: AsyncSession,
        departamento_id: uuid.UUID,
        nombre: str | None = None,
        codigo_dane: str | None = None,
        activo: bool | None = None,
    ) -> Departamento | None:
        departamento = await CatalogoService.get_departamento(db, departamento_id)
        if not departamento:
            return None

        if nombre is not None and nombre.strip().lower() != departamento.nombre.lower():
            existente = await db.execute(
                select(Departamento).where(
                    func.lower(Departamento.nombre) == nombre.strip().lower(),
                    Departamento.id != departamento_id,
                )
            )
            if existente.scalar_one_or_none():
                raise ValueError(f"'{nombre}' ya existe en este catálogo")
            departamento.nombre = nombre.strip()

        if codigo_dane is not None:
            departamento.codigo_dane = codigo_dane

        if activo is not None:
            departamento.activo = activo

        await db.flush()
        await db.refresh(departamento)
        return departamento

    @staticmethod
    async def list_ciudades(
        db: AsyncSession, departamento_id: uuid.UUID, solo_activos: bool = True
    ) -> Sequence[Ciudad]:
        """WHY: RN-CLI-005 / CL019 — ciudades filtradas dinámicamente por departamento."""
        query = (
            select(Ciudad)
            .where(Ciudad.departamento_id == departamento_id)
            .order_by(Ciudad.nombre)
        )
        if solo_activos:
            query = query.where(Ciudad.activo.is_(True))
        result = await db.execute(query)
        return result.scalars().all()

    @staticmethod
    async def get_ciudad(db: AsyncSession, ciudad_id: uuid.UUID) -> Ciudad | None:
        result = await db.execute(select(Ciudad).where(Ciudad.id == ciudad_id))
        return result.scalar_one_or_none()

    @staticmethod
    async def crear_ciudad(
        db: AsyncSession, departamento_id: uuid.UUID, nombre: str, codigo_dane: str | None = None
    ) -> Ciudad:
        """WHY: ciudad siempre atada a un departamento (recurso "anidado" por
        campo, no por URL) — unicidad case-insensitive dentro del mismo
        departamento, respaldada por uq_ciudades_departamento_nombre."""
        existente = await db.execute(
            select(Ciudad).where(
                Ciudad.departamento_id == departamento_id,
                func.lower(Ciudad.nombre) == nombre.strip().lower(),
            )
        )
        if existente.scalar_one_or_none():
            raise ValueError(f"'{nombre}' ya existe en este departamento")

        ciudad = Ciudad(departamento_id=departamento_id, nombre=nombre.strip(), codigo_dane=codigo_dane)
        db.add(ciudad)
        await db.flush()
        await db.refresh(ciudad)
        return ciudad

    @staticmethod
    async def actualizar_ciudad(
        db: AsyncSession,
        ciudad_id: uuid.UUID,
        nombre: str | None = None,
        codigo_dane: str | None = None,
        activo: bool | None = None,
    ) -> Ciudad | None:
        ciudad = await CatalogoService.get_ciudad(db, ciudad_id)
        if not ciudad:
            return None

        if nombre is not None and nombre.strip().lower() != ciudad.nombre.lower():
            existente = await db.execute(
                select(Ciudad).where(
                    Ciudad.departamento_id == ciudad.departamento_id,
                    func.lower(Ciudad.nombre) == nombre.strip().lower(),
                    Ciudad.id != ciudad_id,
                )
            )
            if existente.scalar_one_or_none():
                raise ValueError(f"'{nombre}' ya existe en este departamento")
            ciudad.nombre = nombre.strip()

        if codigo_dane is not None:
            ciudad.codigo_dane = codigo_dane

        if activo is not None:
            ciudad.activo = activo

        await db.flush()
        await db.refresh(ciudad)
        return ciudad

    # ── Fase 2 (Vehículo): Marca / Línea / Color — creación "al vuelo" ──────

    @staticmethod
    async def list_importadores(db: AsyncSession, solo_activos: bool = True) -> Sequence[Importador]:
        """WHY (QA Yasmin #20): catálogo administrado desde Parametrización — Marca -> Importador."""
        query = select(Importador).order_by(Importador.nombre)
        if solo_activos:
            query = query.where(Importador.activo.is_(True))
        result = await db.execute(query)
        return result.scalars().all()

    @staticmethod
    async def get_importador(db: AsyncSession, importador_id: uuid.UUID) -> Importador | None:
        result = await db.execute(select(Importador).where(Importador.id == importador_id))
        return result.scalar_one_or_none()

    @staticmethod
    async def crear_importador(db: AsyncSession, nombre: str) -> Importador:
        """WHY: mismo patrón que crear_pais/crear_departamento — unicidad
        case-insensitive por nombre, no se crea "al vuelo" como Marca."""
        existente = await db.execute(
            select(Importador).where(func.lower(Importador.nombre) == nombre.strip().lower())
        )
        if existente.scalar_one_or_none():
            raise ValueError(f"'{nombre}' ya existe en este catálogo")

        importador = Importador(nombre=nombre.strip())
        db.add(importador)
        await db.flush()
        await db.refresh(importador)
        return importador

    @staticmethod
    async def actualizar_importador(
        db: AsyncSession,
        importador_id: uuid.UUID,
        nombre: str | None = None,
        activo: bool | None = None,
    ) -> Importador | None:
        importador = await CatalogoService.get_importador(db, importador_id)
        if not importador:
            return None

        if nombre is not None and nombre.strip().lower() != importador.nombre.lower():
            existente = await db.execute(
                select(Importador).where(
                    func.lower(Importador.nombre) == nombre.strip().lower(),
                    Importador.id != importador_id,
                )
            )
            if existente.scalar_one_or_none():
                raise ValueError(f"'{nombre}' ya existe en este catálogo")
            importador.nombre = nombre.strip()

        if activo is not None:
            importador.activo = activo

        await db.flush()
        await db.refresh(importador)
        return importador

    @staticmethod
    async def list_marcas(db: AsyncSession) -> Sequence[Marca]:
        result = await db.execute(select(Marca).order_by(Marca.nombre))
        return result.scalars().all()

    @staticmethod
    async def get_or_create_marca(db: AsyncSession, nombre: str) -> tuple[Marca, bool]:
        """
        WHY: RN-VEH-006/007 — crear marca "al vuelo" durante el registro del
             vehículo, reutilizando la existente si ya hay una con el mismo
             nombre ignorando mayúsculas/minúsculas y espacios (VEH019/VEH020).
        """
        nombre_normalizado = nombre.strip()
        query = select(Marca).where(func.lower(Marca.nombre) == nombre_normalizado.lower())
        result = await db.execute(query)
        existente = result.scalar_one_or_none()
        if existente:
            return existente, False

        marca = Marca(nombre=nombre_normalizado)
        db.add(marca)
        await db.flush()
        await db.refresh(marca)
        return marca, True

    @staticmethod
    async def update_marca(db: AsyncSession, marca_id: uuid.UUID, data: MarcaUpdate) -> Marca:
        """WHY: multimarcas — admin marca una marca como "propia" para habilitar
        su logo en los 7 formatos PDF (ver DocumentoService._contexto_base)."""
        marca = await db.get(Marca, marca_id)
        if not marca:
            raise ValueError(f"Marca '{marca_id}' no encontrada")
        for field, value in data.model_dump(exclude_unset=True).items():
            setattr(marca, field, value)
        await db.flush()
        await db.refresh(marca)
        return marca

    @staticmethod
    async def actualizar_logo_marca(db: AsyncSession, marca_id: uuid.UUID, archivo: UploadFile) -> Marca:
        """WHY: mismo patrón de disco que ConfiguracionDocumentosService.actualizar_logo
        (subir un logo nuevo reemplaza el anterior, no se acumulan versiones) — un
        logo por marca, en su propia carpeta para no colisionar nombres entre marcas."""
        marca = await db.get(Marca, marca_id)
        if not marca:
            raise ValueError(f"Marca '{marca_id}' no encontrada")

        extension = Path(archivo.filename or "").suffix.lower()
        if extension not in EXTENSIONES_LOGO_PERMITIDAS:
            raise ValueError(
                f"El logo debe ser uno de estos formatos: {', '.join(EXTENSIONES_LOGO_PERMITIDAS)}"
            )

        contenido = await archivo.read()
        max_bytes = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024
        if len(contenido) > max_bytes:
            raise ValueError(f"El logo supera el tamaño máximo de {settings.MAX_UPLOAD_SIZE_MB}MB")

        carpeta = _upload_root() / "marcas" / str(marca_id)
        carpeta.mkdir(parents=True, exist_ok=True)
        nombre_archivo = f"logo_{uuid.uuid4().hex}{extension}"
        ruta_completa = carpeta / nombre_archivo
        ruta_completa.write_bytes(contenido)
        ruta_relativa = f"marcas/{marca_id}/{nombre_archivo}"

        ruta_anterior = _upload_root() / marca.logo_ruta if marca.logo_ruta else None
        marca.logo_ruta = ruta_relativa
        await db.flush()
        await db.refresh(marca)

        if ruta_anterior and ruta_anterior.exists():
            ruta_anterior.unlink()

        return marca

    @staticmethod
    async def eliminar_logo_marca(db: AsyncSession, marca_id: uuid.UUID) -> Marca:
        marca = await db.get(Marca, marca_id)
        if not marca:
            raise ValueError(f"Marca '{marca_id}' no encontrada")
        if marca.logo_ruta:
            ruta_anterior = _upload_root() / marca.logo_ruta
            if ruta_anterior.exists():
                ruta_anterior.unlink()
            marca.logo_ruta = None
            await db.flush()
            await db.refresh(marca)
        return marca

    @staticmethod
    async def eliminar_marca(db: AsyncSession, marca_id: uuid.UUID) -> None:
        """
        WHY: hard-delete, no soft (a diferencia de Aseguradora/Producto, Marca
        de vehículo no tiene campo `activo`) — el FK RESTRICT en
        Vehiculo.marca_id impide borrar una marca con vehículos registrados
        (se traduce el IntegrityError a un mensaje legible); Linea.marca_id
        es CASCADE, así que sus líneas se eliminan junto con ella.
        """
        marca = await db.get(Marca, marca_id)
        if not marca:
            raise ValueError(f"Marca '{marca_id}' no encontrada")

        ruta_logo = _upload_root() / marca.logo_ruta if marca.logo_ruta else None
        nombre = marca.nombre
        await db.delete(marca)
        try:
            await db.flush()
        except IntegrityError:
            await db.rollback()
            raise ValueError(
                f'No se puede eliminar "{nombre}": hay vehículos registrados con esta marca.'
            )

        if ruta_logo and ruta_logo.exists():
            ruta_logo.unlink()

    @staticmethod
    async def list_lineas(db: AsyncSession, marca_id: uuid.UUID | None = None) -> Sequence[Linea]:
        """WHY: RN-CLI-005 (mismo patrón para Vehículo) — líneas filtradas por marca."""
        query = select(Linea)
        if marca_id is not None:
            query = query.where(Linea.marca_id == marca_id)
        query = query.order_by(Linea.nombre)
        result = await db.execute(query)
        return result.scalars().all()

    @staticmethod
    async def get_or_create_linea(db: AsyncSession, marca_id: uuid.UUID, nombre: str) -> tuple[Linea, bool]:
        """WHY: RN-VEH-006/007 — igual que marca, pero la deduplicación se limita a la misma marca."""
        nombre_normalizado = nombre.strip()
        query = select(Linea).where(
            Linea.marca_id == marca_id,
            func.lower(Linea.nombre) == nombre_normalizado.lower(),
        )
        result = await db.execute(query)
        existente = result.scalar_one_or_none()
        if existente:
            return existente, False

        linea = Linea(nombre=nombre_normalizado, marca_id=marca_id)
        db.add(linea)
        await db.flush()
        await db.refresh(linea)
        return linea, True

    @staticmethod
    async def list_colores(db: AsyncSession) -> Sequence[Color]:
        result = await db.execute(select(Color).order_by(Color.nombre))
        return result.scalars().all()

    @staticmethod
    async def get_or_create_color(db: AsyncSession, nombre: str) -> tuple[Color, bool]:
        """WHY: RN-VEH-008/009 — creación al vuelo con deduplicación case-insensitive."""
        nombre_normalizado = nombre.strip()
        query = select(Color).where(func.lower(Color.nombre) == nombre_normalizado.lower())
        result = await db.execute(query)
        existente = result.scalar_one_or_none()
        if existente:
            return existente, False

        color = Color(nombre=nombre_normalizado)
        db.add(color)
        await db.flush()
        await db.refresh(color)
        return color, True

    # ── Fase 3 (Recepción): Aseguradora / TipoRelacion ──────────────────────

    @staticmethod
    async def list_aseguradoras(db: AsyncSession, solo_activos: bool = True) -> Sequence[Aseguradora]:
        query = select(Aseguradora).order_by(Aseguradora.nombre)
        if solo_activos:
            query = query.where(Aseguradora.activo.is_(True))
        result = await db.execute(query)
        return result.scalars().all()

    @staticmethod
    async def get_aseguradora(db: AsyncSession, aseguradora_id: uuid.UUID) -> Aseguradora | None:
        result = await db.execute(select(Aseguradora).where(Aseguradora.id == aseguradora_id))
        return result.scalar_one_or_none()

    @staticmethod
    async def crear_aseguradora(
        db: AsyncSession, nombre: str, nit: str | None, tiene_convenio: bool
    ) -> Aseguradora:
        """WHY: catálogo administrado — unicidad case-insensitive por nombre, igual que Marca/Linea/Color."""
        existente = await db.execute(
            select(Aseguradora).where(func.lower(Aseguradora.nombre) == nombre.strip().lower())
        )
        if existente.scalar_one_or_none():
            raise ValueError(f"'{nombre}' ya existe en este catálogo")

        aseguradora = Aseguradora(nombre=nombre.strip(), nit=nit, tiene_convenio=tiene_convenio)
        db.add(aseguradora)
        await db.flush()
        await db.refresh(aseguradora)
        return aseguradora

    @staticmethod
    async def actualizar_aseguradora(
        db: AsyncSession,
        aseguradora_id: uuid.UUID,
        nombre: str | None = None,
        nit: str | None = None,
        tiene_convenio: bool | None = None,
        activo: bool | None = None,
    ) -> Aseguradora | None:
        aseguradora = await CatalogoService.get_aseguradora(db, aseguradora_id)
        if not aseguradora:
            return None

        if nombre is not None and nombre.strip().lower() != aseguradora.nombre.lower():
            existente = await db.execute(
                select(Aseguradora).where(
                    func.lower(Aseguradora.nombre) == nombre.strip().lower(),
                    Aseguradora.id != aseguradora_id,
                )
            )
            if existente.scalar_one_or_none():
                raise ValueError(f"'{nombre}' ya existe en este catálogo")
            aseguradora.nombre = nombre.strip()

        if nit is not None:
            aseguradora.nit = nit
        if tiene_convenio is not None:
            aseguradora.tiene_convenio = tiene_convenio
        if activo is not None:
            aseguradora.activo = activo

        await db.flush()
        await db.refresh(aseguradora)
        return aseguradora

    @staticmethod
    async def list_tipos_relacion(db: AsyncSession) -> Sequence[TipoRelacion]:
        result = await db.execute(select(TipoRelacion).order_by(TipoRelacion.nombre))
        return result.scalars().all()


class PeritoService:
    """WHY: cada perito pertenece a una aseguradora (recurso anidado) — se
    administra desde Parametrización junto con su aseguradora."""

    @staticmethod
    async def listar(db: AsyncSession, aseguradora_id: uuid.UUID, solo_activos: bool = False) -> Sequence[Perito]:
        query = select(Perito).where(Perito.aseguradora_id == aseguradora_id).order_by(Perito.nombre)
        if solo_activos:
            query = query.where(Perito.activo.is_(True))
        result = await db.execute(query)
        return result.scalars().all()

    @staticmethod
    async def get_by_id(db: AsyncSession, perito_id: uuid.UUID) -> Perito | None:
        result = await db.execute(select(Perito).where(Perito.id == perito_id))
        return result.scalar_one_or_none()

    @staticmethod
    async def crear(
        db: AsyncSession, aseguradora_id: uuid.UUID, nombre: str, email: str, telefono: str
    ) -> Perito:
        perito = Perito(
            aseguradora_id=aseguradora_id,
            nombre=nombre.strip(),
            email=email.strip(),
            telefono=telefono.strip(),
        )
        db.add(perito)
        await db.flush()
        await db.refresh(perito)
        return perito

    @staticmethod
    async def actualizar(
        db: AsyncSession,
        perito_id: uuid.UUID,
        nombre: str | None = None,
        email: str | None = None,
        telefono: str | None = None,
        activo: bool | None = None,
    ) -> Perito | None:
        perito = await PeritoService.get_by_id(db, perito_id)
        if not perito:
            return None

        if nombre is not None:
            perito.nombre = nombre.strip()
        if email is not None:
            perito.email = email.strip()
        if telefono is not None:
            perito.telefono = telefono.strip()
        if activo is not None:
            perito.activo = activo

        await db.flush()
        await db.refresh(perito)
        return perito
