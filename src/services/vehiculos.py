"""
src/services/vehiculos.py

WHY: Servicio para operaciones CRUD de vehículos del taller — Fase 2
     (Vehículo) de docs/CTI_Implementacion_Escenarios.md. Centraliza las
     reglas de negocio RN-VEH-* que requieren resolver catálogos contra la
     BD, separadas de la validación de forma (schemas/) y de los endpoints (api/).

Responsabilidad única: operaciones de vehículos y reglas de negocio RN-VEH-*.
NO hace: validación de schemas (usa Pydantic), definición de endpoints.
"""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from datetime import date

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from src.models.catalogos import ClaseVehiculo, Color, Combustible, Linea, Marca, TipoCarroceria
from src.models.clientes import Cliente
from src.models.vehiculos import Propietario, Vehiculo
from src.schemas.common import PaginationParams
from src.schemas.vehiculos import (
    VehiculoCreate,
    VehiculoMantenimiento,
    VehiculoRegistroRapido,
    VehiculoUpdate,
)

# WHY: Relaciones que descripcion_completa y color_nombre necesitan resueltas
#      en memoria — evita N+1 y errores de lazy-load fuera de contexto async.
_EAGER_LOAD = (
    joinedload(Vehiculo.propietario).joinedload(Propietario.cliente),
    joinedload(Vehiculo.marca),
    joinedload(Vehiculo.linea),
    joinedload(Vehiculo.color),
    joinedload(Vehiculo.clase_vehiculo),
    joinedload(Vehiculo.tipo_carroceria),
    joinedload(Vehiculo.combustible),
)


class VehiculoService:
    """
    WHY: Servicio que encapsula operaciones de vehículos y sus reglas RN-VEH-*.
         Separar de endpoints facilita testing y reutilización.
    """

    @staticmethod
    async def get_by_id(db: AsyncSession, vehiculo_id: uuid.UUID) -> Vehiculo | None:
        """Obtener vehículo por ID con catálogos y propietario resueltos."""
        query = select(Vehiculo).options(*_EAGER_LOAD).where(
            Vehiculo.id == vehiculo_id,
            Vehiculo.deleted_at.is_(None)
        )
        result = await db.execute(query)
        return result.unique().scalar_one_or_none()

    @staticmethod
    async def get_by_patente(db: AsyncSession, patente: str) -> Vehiculo | None:
        """
        WHY: RN-VEH-010 — la placa es también el criterio de consulta,
             actualización y recepción.
        """
        patente_normalizada = patente.strip().upper().replace('-', '').replace(' ', '')
        query = select(Vehiculo).options(*_EAGER_LOAD).where(
            Vehiculo.patente == patente_normalizada,
            Vehiculo.deleted_at.is_(None)
        )
        result = await db.execute(query)
        return result.unique().scalar_one_or_none()

    @staticmethod
    async def get_by_vin(db: AsyncSession, vin: str) -> Vehiculo | None:
        """Obtener vehículo por VIN."""
        vin_normalizado = vin.strip().upper()
        query = select(Vehiculo).where(
            Vehiculo.vin == vin_normalizado,
            Vehiculo.deleted_at.is_(None)
        )
        result = await db.execute(query)
        return result.scalar_one_or_none()

    @staticmethod
    async def get_by_motor(db: AsyncSession, motor: str) -> Vehiculo | None:
        """Obtener vehículo por número de motor (RN-VEH-003)."""
        motor_normalizado = motor.strip().upper()
        query = select(Vehiculo).where(
            Vehiculo.motor == motor_normalizado,
            Vehiculo.deleted_at.is_(None)
        )
        result = await db.execute(query)
        return result.scalar_one_or_none()

    @staticmethod
    async def list_vehiculos(
        db: AsyncSession,
        pagination: PaginationParams,
        cliente_id: uuid.UUID | None = None,
        datos_completos: bool | None = None,
    ) -> tuple[Sequence[Vehiculo], int]:
        """
        WHY: Listar vehículos con paginación, opcionalmente filtrados por
        cliente propietario y/o por datos_completos (para que el asesor
        encuentre los registros creados por el agente de WhatsApp que
        faltan por completar). El filtro por cliente resuelve a través de
        Propietario (QA Yasmin #38 — ya no es una FK directa de Vehiculo).
        """
        conditions = [Vehiculo.deleted_at.is_(None)]
        base_query = select(Vehiculo)
        if cliente_id:
            base_query = base_query.join(Propietario, Vehiculo.propietario_id == Propietario.id)
            conditions.append(Propietario.cliente_id == cliente_id)
        if datos_completos is not None:
            conditions.append(Vehiculo.datos_completos.is_(datos_completos))

        count_query = base_query.with_only_columns(func.count(Vehiculo.id)).where(*conditions)
        count_result = await db.execute(count_query)
        total = count_result.scalar_one()

        offset = (pagination.page - 1) * pagination.per_page
        query = (
            base_query
            .options(*_EAGER_LOAD)
            .where(*conditions)
            .order_by(Vehiculo.patente)
            .offset(offset)
            .limit(pagination.per_page)
        )
        result = await db.execute(query)
        vehiculos = result.scalars().unique().all()

        return vehiculos, total

    @staticmethod
    async def search_vehiculos(
        db: AsyncSession,
        termino_busqueda: str,
        campo_busqueda: str = "patente",
        cliente_id: uuid.UUID | None = None,
        pagination: PaginationParams | None = None
    ) -> tuple[Sequence[Vehiculo], int]:
        """WHY: Buscar vehículos por diferentes campos."""
        termino = f"%{termino_busqueda.lower()}%"

        if campo_busqueda == "patente":
            search_condition = func.lower(Vehiculo.patente).like(termino)
        elif campo_busqueda == "vin":
            search_condition = func.lower(Vehiculo.vin).like(termino)
        elif campo_busqueda == "motor":
            search_condition = func.lower(Vehiculo.motor).like(termino)
        elif campo_busqueda == "cliente":
            search_condition = or_(
                func.lower(Propietario.nombre).like(termino),
                func.lower(Cliente.razon_social).like(termino),
                func.lower(Cliente.numero_identificacion).like(termino)
            )
        else:
            search_condition = or_(
                func.lower(Vehiculo.patente).like(termino),
                func.lower(Vehiculo.vin).like(termino),
                func.lower(Vehiculo.motor).like(termino),
                func.lower(Propietario.nombre).like(termino)
            )

        conditions = [Vehiculo.deleted_at.is_(None)]

        # WHY: "cliente"/"all" necesitan Propietario resuelto (nombre del
        # propietario siempre existe) — "cliente" además hace outerjoin a
        # Cliente porque el propietario puede no estar vinculado a uno.
        if campo_busqueda in ("cliente", "all"):
            base_query = select(Vehiculo).join(
                Propietario, Vehiculo.propietario_id == Propietario.id
            ).outerjoin(Cliente, Propietario.cliente_id == Cliente.id)
        else:
            base_query = select(Vehiculo)

        if cliente_id:
            if campo_busqueda not in ("cliente", "all"):
                base_query = base_query.join(Propietario, Vehiculo.propietario_id == Propietario.id)
            conditions.append(Propietario.cliente_id == cliente_id)

        conditions.append(search_condition)

        count_query = base_query.with_only_columns(func.count(Vehiculo.id)).where(*conditions)
        count_result = await db.execute(count_query)
        total = count_result.scalar_one()

        query = (
            base_query
            .options(*_EAGER_LOAD)
            .where(*conditions)
            .order_by(Vehiculo.patente)
        )

        if pagination:
            offset = (pagination.page - 1) * pagination.per_page
            query = query.offset(offset).limit(pagination.per_page)

        result = await db.execute(query)
        vehiculos = result.scalars().unique().all()

        return vehiculos, total

    # ── Propietario (QA Yasmin #38) ─────────────────────────────────────────

    @staticmethod
    async def _crear_propietario(
        db: AsyncSession, nombre: str, cliente_id: uuid.UUID | None,
    ) -> Propietario:
        """
        WHY: el propietario del vehículo ya no es obligatoriamente un
        Cliente registrado — se guarda el nombre/razón social (tarjeta de
        propiedad) con un enlace opcional a Cliente cuando el asesor lo
        encuentra/selecciona en la búsqueda.
        """
        if cliente_id is not None:
            cliente_result = await db.execute(
                select(Cliente).where(Cliente.id == cliente_id, Cliente.deleted_at.is_(None))
            )
            if not cliente_result.scalar_one_or_none():
                raise ValueError("El cliente especificado para el propietario no existe o está inactivo")

        propietario = Propietario(nombre=nombre, cliente_id=cliente_id)
        db.add(propietario)
        await db.flush()
        return propietario

    # ── Validaciones de negocio (RN-VEH-*) ──────────────────────────────────

    @staticmethod
    async def _get_marca_o_error(db: AsyncSession, marca_id: uuid.UUID) -> Marca:
        result = await db.execute(select(Marca).where(Marca.id == marca_id))
        marca = result.scalar_one_or_none()
        if not marca:
            raise ValueError(f"marca_id '{marca_id}' no existe")
        return marca

    @staticmethod
    async def _get_linea_o_error(db: AsyncSession, linea_id: uuid.UUID) -> Linea:
        result = await db.execute(select(Linea).where(Linea.id == linea_id))
        linea = result.scalar_one_or_none()
        if not linea:
            raise ValueError(f"linea_id '{linea_id}' no existe")
        return linea

    @staticmethod
    async def _get_color_o_error(db: AsyncSession, color_id: uuid.UUID) -> Color:
        result = await db.execute(select(Color).where(Color.id == color_id))
        color = result.scalar_one_or_none()
        if not color:
            raise ValueError(f"color_id '{color_id}' no existe")
        return color

    @staticmethod
    async def _get_clase_vehiculo_o_error(db: AsyncSession, clase_vehiculo_id: uuid.UUID) -> ClaseVehiculo:
        result = await db.execute(select(ClaseVehiculo).where(ClaseVehiculo.id == clase_vehiculo_id))
        clase = result.scalar_one_or_none()
        if not clase:
            raise ValueError(f"clase_vehiculo_id '{clase_vehiculo_id}' no existe")
        return clase

    @staticmethod
    async def _get_tipo_carroceria_o_error(db: AsyncSession, tipo_carroceria_id: uuid.UUID) -> TipoCarroceria:
        result = await db.execute(select(TipoCarroceria).where(TipoCarroceria.id == tipo_carroceria_id))
        tipo = result.scalar_one_or_none()
        if not tipo:
            raise ValueError(f"tipo_carroceria_id '{tipo_carroceria_id}' no existe")
        return tipo

    @staticmethod
    async def _get_combustible_o_error(db: AsyncSession, combustible_id: uuid.UUID) -> Combustible:
        result = await db.execute(select(Combustible).where(Combustible.id == combustible_id))
        combustible = result.scalar_one_or_none()
        if not combustible:
            raise ValueError(f"combustible_id '{combustible_id}' no existe")
        return combustible

    @staticmethod
    async def _validar_reglas_negocio(
        db: AsyncSession,
        marca_id: uuid.UUID,
        linea_id: uuid.UUID,
        color_id: uuid.UUID,
    ) -> None:
        """
        WHY: RN-VEH-005 / VEH009 — la línea debe pertenecer a la marca elegida.
             marca_id/color_id solo se valida que existan (no hay regla de
             pertenencia adicional para color).
        """
        await VehiculoService._get_marca_o_error(db, marca_id)
        linea = await VehiculoService._get_linea_o_error(db, linea_id)
        await VehiculoService._get_color_o_error(db, color_id)

        if linea.marca_id != marca_id:
            raise ValueError("linea_id no pertenece a la marca_id indicada")

    @staticmethod
    async def _validar_catalogos_clasificacion(
        db: AsyncSession,
        clase_vehiculo_id: uuid.UUID,
        tipo_carroceria_id: uuid.UUID,
        combustible_id: uuid.UUID,
    ) -> None:
        """WHY: clase/tipo/combustible son catálogos administrados desde
        Parametrización — solo se valida que existan, sin regla de
        pertenencia cruzada (a diferencia de línea-pertenece-a-marca)."""
        await VehiculoService._get_clase_vehiculo_o_error(db, clase_vehiculo_id)
        await VehiculoService._get_tipo_carroceria_o_error(db, tipo_carroceria_id)
        await VehiculoService._get_combustible_o_error(db, combustible_id)

    @staticmethod
    async def _tiene_ordenes_asociadas(db: AsyncSession, vehiculo_id: uuid.UUID) -> bool:
        """
        WHY (QA Yasmin #32 — resuelve VEH005): la placa solo es editable si
        el vehículo no tiene ninguna orden de trabajo asociada (activa o
        no) — si la placa quedó mal digitada y ya tiene órdenes, la salida
        es inactivar el vehículo (rol Administrador), no editar la placa.
        """
        from src.models.ordenes_trabajo import OrdenTrabajo
        count_query = select(func.count(OrdenTrabajo.id)).where(OrdenTrabajo.vehiculo_id == vehiculo_id)
        result = await db.execute(count_query)
        return result.scalar_one() > 0

    # ── Crear / Actualizar ──────────────────────────────────────────────────

    @staticmethod
    async def create_vehiculo(
        db: AsyncSession, vehiculo_data: VehiculoCreate
    ) -> tuple[Vehiculo, bool]:
        """
        WHY: Crear vehículo validando RN-VEH-001/002/003/005. VEH002: si la
             placa ya existe, RN-VEH-010 exige recuperar y permitir
             actualizar en vez de rechazar — por eso retorna (vehiculo, creado)
             en lugar de lanzar error en ese caso, análogo a Cliente (CL013).
        """
        existente = await VehiculoService.get_by_patente(db, vehiculo_data.patente)
        if existente:
            return existente, False

        await VehiculoService._validar_reglas_negocio(
            db, vehiculo_data.marca_id, vehiculo_data.linea_id, vehiculo_data.color_id
        )
        await VehiculoService._validar_catalogos_clasificacion(
            db, vehiculo_data.clase_vehiculo_id, vehiculo_data.tipo_carroceria_id,
            vehiculo_data.combustible_id,
        )

        # RN-VEH-002 / VEH017: VIN único (solo aplica a vehículo genuinamente nuevo)
        existing_vin = await VehiculoService.get_by_vin(db, vehiculo_data.vin)
        if existing_vin:
            raise ValueError(f"El VIN '{vehiculo_data.vin}' ya está registrado")

        # RN-VEH-003 / VEH018: motor único (solo aplica a vehículo genuinamente nuevo)
        existing_motor = await VehiculoService.get_by_motor(db, vehiculo_data.motor)
        if existing_motor:
            raise ValueError(f"El número de motor '{vehiculo_data.motor}' ya está registrado")

        propietario = await VehiculoService._crear_propietario(
            db, vehiculo_data.propietario_nombre, vehiculo_data.propietario_cliente_id
        )

        datos = vehiculo_data.model_dump(exclude={"propietario_nombre", "propietario_cliente_id"})
        vehiculo = Vehiculo(propietario_id=propietario.id, **datos)
        db.add(vehiculo)
        await db.flush()
        await db.refresh(vehiculo)
        vehiculo_completo = await VehiculoService.get_by_id(db, vehiculo.id)
        return vehiculo_completo, True

    @staticmethod
    async def crear_vehiculo_rapido(
        db: AsyncSession, data: VehiculoRegistroRapido
    ) -> tuple[Vehiculo, bool]:
        """
        WHY: Fase 2 (agente WhatsApp) — registro mínimo (solo placa) para un
             vehículo nuevo al agendar cita. vin/motor/marca/línea/color/año
             quedan pendientes (datos_completos=False) hasta que el asesor
             los complete en recepción — igual que Cliente.crear_cliente_rapido.
             Mismo patrón VEH002 que create_vehiculo: si la placa ya existe,
             se reutiliza en vez de fallar. El propietario se crea enlazado
             al cliente ya resuelto por el flujo de WhatsApp.
        """
        existente = await VehiculoService.get_by_patente(db, data.patente)
        if existente:
            return existente, False

        cliente_query = select(Cliente).where(
            Cliente.id == data.cliente_id,
            Cliente.deleted_at.is_(None)
        )
        cliente_result = await db.execute(cliente_query)
        cliente = cliente_result.scalar_one_or_none()
        if not cliente:
            raise ValueError("El cliente especificado no existe o está inactivo")

        propietario = await VehiculoService._crear_propietario(db, cliente.razon_social, cliente.id)

        vehiculo = Vehiculo(
            propietario_id=propietario.id,
            patente=data.patente,
            estado="activo",
            datos_completos=False,
        )
        db.add(vehiculo)
        await db.flush()
        await db.refresh(vehiculo)
        vehiculo_completo = await VehiculoService.get_by_id(db, vehiculo.id)
        return vehiculo_completo, True

    @staticmethod
    async def update_vehiculo(
        db: AsyncSession,
        vehiculo_id: uuid.UUID,
        vehiculo_data: VehiculoUpdate
    ) -> Vehiculo | None:
        """
        WHY: Actualizar vehículo (VEH005). vin/motor son editables
             libremente (decisión confirmada) — se revalida su unicidad si
             cambian. patente (QA Yasmin #32) solo es editable si el
             vehículo no tiene órdenes de trabajo asociadas.
        """
        vehiculo = await VehiculoService.get_by_id(db, vehiculo_id)
        if not vehiculo:
            return None

        datos = vehiculo_data.model_dump(exclude_unset=True, exclude={"propietario_nombre", "propietario_cliente_id"})

        if "patente" in datos and datos["patente"] != vehiculo.patente:
            if await VehiculoService._tiene_ordenes_asociadas(db, vehiculo_id):
                raise ValueError(
                    "No se puede editar la placa de un vehículo con órdenes de trabajo asociadas — "
                    "inactiva el vehículo en su lugar (rol Administrador)"
                )
            if await VehiculoService.get_by_patente(db, datos["patente"]):
                raise ValueError(f"La patente '{datos['patente']}' ya está registrada")

        if "vin" in datos and datos["vin"] != vehiculo.vin:
            if await VehiculoService.get_by_vin(db, datos["vin"]):
                raise ValueError(f"El VIN '{datos['vin']}' ya está registrado")

        if "motor" in datos and datos["motor"] != vehiculo.motor:
            if await VehiculoService.get_by_motor(db, datos["motor"]):
                raise ValueError(f"El número de motor '{datos['motor']}' ya está registrado")

        if "marca_id" in datos or "linea_id" in datos or "color_id" in datos:
            await VehiculoService._validar_reglas_negocio(
                db,
                marca_id=datos.get("marca_id", vehiculo.marca_id),
                linea_id=datos.get("linea_id", vehiculo.linea_id),
                color_id=datos.get("color_id", vehiculo.color_id),
            )

        if "clase_vehiculo_id" in datos or "tipo_carroceria_id" in datos or "combustible_id" in datos:
            await VehiculoService._validar_catalogos_clasificacion(
                db,
                clase_vehiculo_id=datos.get("clase_vehiculo_id", vehiculo.clase_vehiculo_id),
                tipo_carroceria_id=datos.get("tipo_carroceria_id", vehiculo.tipo_carroceria_id),
                combustible_id=datos.get("combustible_id", vehiculo.combustible_id),
            )

        for field, value in datos.items():
            setattr(vehiculo, field, value)

        # WHY (QA Yasmin #38/#36): el propietario se edita en el mismo
        # registro (Propietario) en vez de crear uno nuevo cada vez —
        # mantiene la mutación de "cambié el nombre del propietario" en
        # lugar de acumular filas huérfanas por cada edición.
        propietario_datos = vehiculo_data.model_dump(
            exclude_unset=True, include={"propietario_nombre", "propietario_cliente_id"}
        )
        if propietario_datos:
            if "propietario_cliente_id" in propietario_datos and propietario_datos["propietario_cliente_id"] is not None:
                cliente_result = await db.execute(
                    select(Cliente).where(
                        Cliente.id == propietario_datos["propietario_cliente_id"],
                        Cliente.deleted_at.is_(None),
                    )
                )
                if not cliente_result.scalar_one_or_none():
                    raise ValueError("El cliente especificado para el propietario no existe o está inactivo")
            if "propietario_nombre" in propietario_datos:
                vehiculo.propietario.nombre = propietario_datos["propietario_nombre"]
            if "propietario_cliente_id" in propietario_datos:
                vehiculo.propietario.cliente_id = propietario_datos["propietario_cliente_id"]

        # WHY: recalcula datos_completos tras cada edición — cierra el ciclo
        # del registro rápido de Fase 2 (el asesor completa los datos del
        # vehículo en recepción y el sistema detecta solo que ya está completo).
        vehiculo.datos_completos = vehiculo.esta_completo

        await db.flush()
        await db.refresh(vehiculo)
        return await VehiculoService.get_by_id(db, vehiculo.id)

    @staticmethod
    async def update_mantenimiento(
        db: AsyncSession,
        vehiculo_id: uuid.UUID,
        mantenimiento_data: VehiculoMantenimiento
    ) -> Vehiculo | None:
        """
        WHY: Actualizar información específica de mantenimiento.
             Método especializado para operaciones comunes del taller.
        """
        vehiculo = await VehiculoService.get_by_id(db, vehiculo_id)
        if not vehiculo:
            return None

        vehiculo.kilometraje = mantenimiento_data.kilometraje
        vehiculo.fecha_ultimo_servicio = mantenimiento_data.fecha_ultimo_servicio
        if mantenimiento_data.proximo_servicio_km:
            vehiculo.proximo_servicio_km = mantenimiento_data.proximo_servicio_km

        if mantenimiento_data.observaciones_servicio:
            observacion_nueva = (
                f"[{date.today().isoformat()}] {mantenimiento_data.observaciones_servicio}"
            )
            if vehiculo.observaciones:
                vehiculo.observaciones = f"{vehiculo.observaciones}\n{observacion_nueva}"
            else:
                vehiculo.observaciones = observacion_nueva

        await db.flush()
        await db.refresh(vehiculo)
        return vehiculo

    @staticmethod
    async def get_vehiculos_pendientes_servicio(
        db: AsyncSession,
        pagination: PaginationParams | None = None
    ) -> tuple[Sequence[Vehiculo], int]:
        """WHY: Vehículos que necesitan servicio según kilometraje — alertas del taller."""
        conditions = [
            Vehiculo.deleted_at.is_(None),
            Vehiculo.estado == "activo",
            Vehiculo.kilometraje.is_not(None),
            Vehiculo.proximo_servicio_km.is_not(None),
            Vehiculo.kilometraje >= Vehiculo.proximo_servicio_km
        ]

        count_query = select(func.count(Vehiculo.id)).where(*conditions)
        count_result = await db.execute(count_query)
        total = count_result.scalar_one()

        query = (
            select(Vehiculo)
            .options(*_EAGER_LOAD)
            .where(*conditions)
            .order_by(
                (Vehiculo.kilometraje - Vehiculo.proximo_servicio_km).desc()
            )
        )

        if pagination:
            offset = (pagination.page - 1) * pagination.per_page
            query = query.offset(offset).limit(pagination.per_page)

        result = await db.execute(query)
        vehiculos = result.scalars().unique().all()

        return vehiculos, total

    @staticmethod
    async def delete_vehiculo(db: AsyncSession, vehiculo_id: uuid.UUID) -> bool:
        """WHY: Soft delete — no elimina físicamente para mantener historial."""
        vehiculo = await VehiculoService.get_by_id(db, vehiculo_id)
        if not vehiculo:
            return False

        from src.models.ordenes_trabajo import OrdenTrabajo
        ordenes_activas = select(func.count(OrdenTrabajo.id)).where(
            OrdenTrabajo.vehiculo_id == vehiculo_id,
            OrdenTrabajo.deleted_at.is_(None),
            OrdenTrabajo.estado.notin_(["cerrada", "cancelada"]),
        )
        ordenes_result = await db.execute(ordenes_activas)
        if ordenes_result.scalar_one() > 0:
            raise ValueError("No se puede eliminar el vehículo porque tiene órdenes de trabajo activas")

        from datetime import datetime, timezone
        vehiculo.deleted_at = datetime.now(timezone.utc)
        await db.flush()
        return True

    @staticmethod
    async def reactivate_vehiculo(db: AsyncSession, vehiculo_id: uuid.UUID) -> bool:
        """Reactivar vehículo eliminado (soft delete)."""
        query = select(Vehiculo).where(Vehiculo.id == vehiculo_id)
        result = await db.execute(query)
        vehiculo = result.scalar_one_or_none()
        if not vehiculo or not vehiculo.deleted_at:
            return False
        vehiculo.deleted_at = None
        await db.flush()
        return True
