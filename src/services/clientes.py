"""
src/services/clientes.py

WHY: Servicio para operaciones CRUD de clientes — Fase 1 (Cliente) de
     docs/CTI_Implementacion_Escenarios.md. Centraliza las reglas de negocio
     (RN-CLI-001 a RN-CLI-011) que requieren resolver catálogos contra la BD,
     separadas de la validación de forma (schemas/) y de los endpoints (api/).

Responsabilidad única: operaciones de clientes y reglas de negocio RN-CLI-*.
NO hace: validación de formato (usa Pydantic), definición de endpoints.
"""

from __future__ import annotations

import uuid
from collections.abc import Sequence

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from src.core.dian import calcular_digito_verificacion_nit
from src.models.catalogos import (
    TIPO_IDENTIFICACION_NIT,
    TIPO_PERSONA_NATURAL,
    Ciudad,
    Pais,
    TipoIdentificacion,
    TipoPersona,
)
from src.models.clientes import Cliente
from src.schemas.clientes import ClienteCreate, ClienteRegistroRapido, ClienteUpdate
from src.schemas.common import PaginationParams


class ClienteService:
    """
    WHY: Servicio que encapsula operaciones de clientes y sus reglas RN-CLI-*.
         Separar de endpoints facilita testing y reutilización.
    """

    # ── Consultas base ──────────────────────────────────────────────────────

    @staticmethod
    async def get_by_id(db: AsyncSession, cliente_id: uuid.UUID) -> Cliente | None:
        """Obtener cliente por ID."""
        query = select(Cliente).where(
            Cliente.id == cliente_id,
            Cliente.deleted_at.is_(None)
        )
        result = await db.execute(query)
        return result.scalar_one_or_none()

    @staticmethod
    async def get_by_identificacion(
        db: AsyncSession,
        tipo_identificacion_id: uuid.UUID,
        numero_identificacion: str,
    ) -> Cliente | None:
        """
        WHY: Clave única de negocio (RN-CLI-002 / RN-CLI-009) — un cliente se
             identifica por el PAR (tipo_identificacion_id, numero_identificacion),
             no por numero_identificacion solo.
        """
        query = select(Cliente).where(
            Cliente.tipo_identificacion_id == tipo_identificacion_id,
            Cliente.numero_identificacion == numero_identificacion,
            Cliente.deleted_at.is_(None),
        )
        result = await db.execute(query)
        return result.scalar_one_or_none()

    @staticmethod
    async def list_clientes(
        db: AsyncSession,
        pagination: PaginationParams,
        datos_completos: bool | None = None,
    ) -> tuple[Sequence[Cliente], int]:
        """
        WHY: Listar clientes con paginación, opcionalmente filtrados por
        datos_completos (para que el asesor encuentre los registros creados
        por el agente de WhatsApp que faltan por completar).
        """
        conditions = [Cliente.deleted_at.is_(None)]
        if datos_completos is not None:
            conditions.append(Cliente.datos_completos.is_(datos_completos))

        count_query = select(func.count(Cliente.id)).where(*conditions)
        count_result = await db.execute(count_query)
        total = count_result.scalar_one()

        offset = (pagination.page - 1) * pagination.per_page
        query = (
            select(Cliente)
            .where(*conditions)
            .order_by(Cliente.razon_social)
            .offset(offset)
            .limit(pagination.per_page)
        )
        result = await db.execute(query)
        clientes = result.scalars().all()

        return clientes, total

    @staticmethod
    async def buscar(
        db: AsyncSession,
        identificacion: str | None = None,
        razon_social: str | None = None,
    ) -> Sequence[Cliente]:
        """
        WHY: RN-CLI-007/RN-CLI-008 — búsqueda por identificación o razón social.
             CL001: coincidencia única. CL002: razón social con múltiples
             coincidencias devuelve todas para que el usuario elija. CL003:
             sin resultados devuelve lista vacía (no error).
        """
        conditions = [Cliente.deleted_at.is_(None)]

        if identificacion:
            conditions.append(Cliente.numero_identificacion.like(f"%{identificacion.strip()}%"))
        if razon_social:
            # WHY: razon_social se guarda siempre en mayúsculas (pedido ago
            # 2026, validador en schemas/clientes.py) — comparar en Python
            # con .upper() en vez de func.lower()/func.upper() a nivel SQL,
            # porque el LOWER()/UPPER() nativo de SQLite (usado en dev) NO
            # es Unicode-aware (no lowercasea/uppercasea tildes como "É"),
            # lo que rompía la búsqueda para cualquier nombre con acentos.
            conditions.append(Cliente.razon_social.contains(razon_social.strip().upper()))

        if not identificacion and not razon_social:
            return []

        query = (
            select(Cliente)
            .where(*conditions)
            .order_by(Cliente.razon_social)
        )
        result = await db.execute(query)
        return result.scalars().all()

    @staticmethod
    async def buscar_por_telefono(db: AsyncSession, telefono: str) -> Cliente | None:
        """
        WHY: Fase 2 — identificar a un cliente que ya existe por su número de
             WhatsApp. Generaliza la query que antes vivía inline en
             webhooks.py (whatsapp_incoming) para que el agente de citas
             también la use.
        """
        query = select(Cliente).where(
            Cliente.telefono == telefono,
            Cliente.deleted_at.is_(None),
        )
        result = await db.execute(query)
        return result.scalar_one_or_none()

    # ── Validaciones de negocio (RN-CLI-*) ──────────────────────────────────

    @staticmethod
    async def _get_tipo_identificacion_o_error(
        db: AsyncSession, tipo_identificacion_id: uuid.UUID
    ) -> TipoIdentificacion:
        query = (
            select(TipoIdentificacion)
            .options(selectinload(TipoIdentificacion.tipos_persona))
            .where(TipoIdentificacion.id == tipo_identificacion_id)
        )
        result = await db.execute(query)
        tipo_identificacion = result.scalar_one_or_none()
        if not tipo_identificacion:
            raise ValueError(f"tipo_identificacion_id '{tipo_identificacion_id}' no existe")
        return tipo_identificacion

    @staticmethod
    async def _get_tipo_persona_o_error(db: AsyncSession, tipo_persona_id: uuid.UUID) -> TipoPersona:
        query = select(TipoPersona).where(TipoPersona.id == tipo_persona_id)
        result = await db.execute(query)
        tipo_persona = result.scalar_one_or_none()
        if not tipo_persona:
            raise ValueError(f"tipo_persona_id '{tipo_persona_id}' no existe")
        return tipo_persona

    @staticmethod
    async def _get_ciudad_o_error(db: AsyncSession, ciudad_id: uuid.UUID) -> Ciudad:
        query = select(Ciudad).where(Ciudad.id == ciudad_id)
        result = await db.execute(query)
        ciudad = result.scalar_one_or_none()
        if not ciudad:
            raise ValueError(f"ciudad_id '{ciudad_id}' no existe")
        return ciudad

    @staticmethod
    async def _validar_reglas_negocio(
        db: AsyncSession,
        tipo_persona_id: uuid.UUID,
        tipo_identificacion_id: uuid.UUID,
        numero_identificacion: str,
        departamento_id: uuid.UUID,
        ciudad_id: uuid.UUID,
        es_aseguradora: bool = False,
    ) -> str | None:
        """
        WHY: Agrupa las validaciones RN-CLI-001 y RN-CLI-005 que requieren
             resolver catálogos contra la BD — no se pueden validar a nivel
             de schema Pydantic porque solo se reciben UUIDs.

        RN-CLI-010 / CL012: ya NO se exige que el cliente mande
        digito_verificacion — se CALCULA acá con el algoritmo módulo-11 de
        la DIAN (src/core/dian.py) cuando tipo_identificacion es NIT, y se
        retorna para que el caller lo use como fuente de verdad única
        (ignora cualquier valor recibido en el request). Retorna None si el
        tipo de identificación no es NIT.

        QA Yasmin #18: es_aseguradora solo es válido si tipo_identificacion
        es NIT — mismo criterio que el DV, validado acá porque depende del
        catálogo tipo_identificacion, no se puede en el schema Pydantic.
        """
        tipo_persona = await ClienteService._get_tipo_persona_o_error(db, tipo_persona_id)

        # RN-CLI-001 / CL009 / CL010: tipo_identificacion debe ser válido para tipo_persona
        tipo_identificacion = await ClienteService._get_tipo_identificacion_o_error(
            db, tipo_identificacion_id
        )
        ids_tipo_persona_validos = {tp.id for tp in tipo_identificacion.tipos_persona}
        if tipo_persona_id not in ids_tipo_persona_validos:
            raise ValueError(
                f"tipo_identificacion '{tipo_identificacion.codigo}' no es válido "
                f"para tipo_persona '{tipo_persona.codigo}'"
            )

        digito_verificacion = None
        if tipo_identificacion.codigo == TIPO_IDENTIFICACION_NIT:
            digito_verificacion = calcular_digito_verificacion_nit(numero_identificacion)
        elif es_aseguradora:
            raise ValueError("es_aseguradora solo aplica si tipo_identificacion es NIT")

        # RN-CLI-005 / CL019: ciudad debe pertenecer al departamento seleccionado
        ciudad = await ClienteService._get_ciudad_o_error(db, ciudad_id)
        if ciudad.departamento_id != departamento_id:
            raise ValueError("ciudad_id no pertenece al departamento_id indicado")

        return digito_verificacion

    # ── Crear / Actualizar ──────────────────────────────────────────────────

    @staticmethod
    async def create_cliente(
        db: AsyncSession, cliente_data: ClienteCreate
    ) -> tuple[Cliente, bool]:
        """
        WHY: Crear cliente validando RN-CLI-001/005/010. CL013: si el par
             (tipo_identificacion_id, numero_identificacion) ya existe, RN-CLI-002/009
             exige recuperar y permitir actualizar en vez de rechazar — por eso
             retorna (cliente, creado) en lugar de lanzar error en ese caso.
        """
        existente = await ClienteService.get_by_identificacion(
            db, cliente_data.tipo_identificacion_id, cliente_data.numero_identificacion
        )
        if existente:
            return existente, False

        digito_verificacion = await ClienteService._validar_reglas_negocio(
            db,
            tipo_persona_id=cliente_data.tipo_persona_id,
            tipo_identificacion_id=cliente_data.tipo_identificacion_id,
            numero_identificacion=cliente_data.numero_identificacion,
            departamento_id=cliente_data.departamento_id,
            ciudad_id=cliente_data.ciudad_id,
            es_aseguradora=cliente_data.es_aseguradora,
        )

        datos = cliente_data.model_dump()
        datos["digito_verificacion"] = digito_verificacion
        cliente = Cliente(**datos)
        db.add(cliente)
        await db.flush()
        await db.refresh(cliente)
        return cliente, True

    @staticmethod
    async def crear_cliente_rapido(db: AsyncSession, data: ClienteRegistroRapido) -> Cliente:
        """
        WHY: Fase 2 (agente WhatsApp) — registro mínimo (nombre + celular)
             para un cliente nuevo que agenda cita sin estar registrado.
             tipo_persona se resuelve a "natural" (decisión de negocio: la
             mayoría de leads de WhatsApp son personas naturales, no
             empresas). El resto de campos que el flujo normal exige queda
             pendiente — datos_completos=False hasta que el asesor los
             complete en recepción.
        """
        existente = await ClienteService.buscar_por_telefono(db, data.telefono)
        if existente:
            return existente

        tipo_persona_query = select(TipoPersona).where(TipoPersona.codigo == TIPO_PERSONA_NATURAL)
        tipo_persona_result = await db.execute(tipo_persona_query)
        tipo_persona = tipo_persona_result.scalar_one_or_none()
        if not tipo_persona:
            raise ValueError(
                "No existe el catálogo tipo_persona 'natural' — no se puede crear el registro rápido"
            )

        # WHY (QA Yasmin #3): pais_id es NOT NULL en el modelo — el registro
        # rápido de WhatsApp no lo recolecta, así que se resuelve a Colombia
        # por defecto (mismo criterio que tipo_persona='natural' arriba: la
        # inmensa mayoría de leads de WhatsApp son clientes colombianos). El
        # asesor puede corregirlo después en recepción si de verdad aplica.
        pais_query = select(Pais).where(func.lower(Pais.nombre) == "colombia")
        pais_result = await db.execute(pais_query)
        pais = pais_result.scalar_one_or_none()
        if not pais:
            raise ValueError(
                "No existe 'Colombia' en el catálogo de países — no se puede crear el registro rápido"
            )

        cliente = Cliente(
            tipo_persona_id=tipo_persona.id,
            pais_id=pais.id,
            razon_social=data.razon_social,
            telefono=data.telefono,
            datos_completos=False,
        )
        db.add(cliente)
        await db.flush()
        await db.refresh(cliente)
        return cliente

    @staticmethod
    async def update_cliente(
        db: AsyncSession,
        cliente_id: uuid.UUID,
        cliente_data: ClienteUpdate
    ) -> Cliente | None:
        """
        WHY: Actualizar cliente (CL024) conservando el mismo identificador.
             Revalida RN-CLI-001/005/010 solo sobre los campos que cambian.
        """
        cliente = await ClienteService.get_by_id(db, cliente_id)
        if not cliente:
            return None

        datos = cliente_data.model_dump(exclude_unset=True)

        # Si cambia la identificación, verificar que no choque con otro cliente (RN-CLI-002)
        nuevo_tipo_identificacion_id = datos.get("tipo_identificacion_id", cliente.tipo_identificacion_id)
        nuevo_numero_identificacion = datos.get("numero_identificacion", cliente.numero_identificacion)
        if (
            nuevo_tipo_identificacion_id != cliente.tipo_identificacion_id
            or nuevo_numero_identificacion != cliente.numero_identificacion
        ):
            existente = await ClienteService.get_by_identificacion(
                db, nuevo_tipo_identificacion_id, nuevo_numero_identificacion
            )
            if existente and existente.id != cliente.id:
                raise ValueError(
                    f"Ya existe otro cliente con esa identificación "
                    f"('{nuevo_numero_identificacion}')"
                )

        # WHY: un cliente de registro rápido (Fase 2) puede tener
        # tipo_identificacion_id/departamento_id/ciudad_id en None todavía —
        # solo se valida RN-CLI-001/005/010 si los 3 quedan resueltos tras
        # este update (ya estaban completos, o este update los completa).
        # Si no, es una edición parcial legítima (ej. solo corregir el
        # nombre) y no hay nada que validar todavía.
        nuevo_departamento_id = datos.get("departamento_id", cliente.departamento_id)
        nuevo_ciudad_id = datos.get("ciudad_id", cliente.ciudad_id)
        if nuevo_tipo_identificacion_id and nuevo_departamento_id and nuevo_ciudad_id:
            datos["digito_verificacion"] = await ClienteService._validar_reglas_negocio(
                db,
                tipo_persona_id=datos.get("tipo_persona_id", cliente.tipo_persona_id),
                tipo_identificacion_id=nuevo_tipo_identificacion_id,
                numero_identificacion=nuevo_numero_identificacion,
                departamento_id=nuevo_departamento_id,
                ciudad_id=nuevo_ciudad_id,
                es_aseguradora=datos.get("es_aseguradora", cliente.es_aseguradora),
            )

        for field, value in datos.items():
            setattr(cliente, field, value)

        # WHY: recalcula datos_completos tras cada edición — cierra el ciclo
        # del registro rápido de Fase 2 (el asesor completa los datos del
        # cliente en recepción y el sistema detecta solo que ya está completo).
        cliente.datos_completos = cliente.esta_completo

        await db.flush()
        await db.refresh(cliente)
        return cliente

    # ── Eliminar / Reactivar (soft delete, fuera de alcance CTI Fase 1) ─────

    @staticmethod
    async def delete_cliente(db: AsyncSession, cliente_id: uuid.UUID) -> bool:
        """WHY: Soft delete — no elimina físicamente para mantener integridad referencial."""
        cliente = await ClienteService.get_by_id(db, cliente_id)
        if not cliente:
            return False

        # WHY (QA Yasmin #38, ago 2026): Vehiculo ya no tiene cliente_id
        # directo — se resuelve a través de Propietario (el enlace opcional
        # a Cliente vive ahí).
        from src.models.vehiculos import Propietario, Vehiculo
        vehiculos_activos = (
            select(func.count(Vehiculo.id))
            .join(Propietario, Vehiculo.propietario_id == Propietario.id)
            .where(
                Propietario.cliente_id == cliente_id,
                Vehiculo.deleted_at.is_(None),
            )
        )
        vehiculos_result = await db.execute(vehiculos_activos)
        if vehiculos_result.scalar_one() > 0:
            raise ValueError("No se puede eliminar el cliente porque tiene vehículos registrados")

        from datetime import datetime, timezone
        cliente.deleted_at = datetime.now(timezone.utc)
        await db.flush()
        return True

    @staticmethod
    async def reactivate_cliente(db: AsyncSession, cliente_id: uuid.UUID) -> bool:
        """Reactivar cliente eliminado (soft delete)."""
        query = select(Cliente).where(Cliente.id == cliente_id)
        result = await db.execute(query)
        cliente = result.scalar_one_or_none()

        if not cliente or not cliente.deleted_at:
            return False

        cliente.deleted_at = None
        await db.flush()
        return True
