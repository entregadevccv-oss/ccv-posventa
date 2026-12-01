"""
src/services/citas.py

WHY: Servicio para operaciones de citas del taller.
     Centraliza la logica de negocio de citas separada de endpoints.

Responsabilidad unica: operaciones de citas, validaciones de negocio y disponibilidad.
NO hace: validacion de schemas (usa Pydantic), definicion de endpoints.
"""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from datetime import date, datetime, time, timedelta, timezone

from sqlalchemy import and_, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from src.models.citas import Cita
from src.models.clientes import Cliente
from src.models.servicios import Servicio
from src.models.vehiculos import Vehiculo
from src.schemas.citas import CitaCreate, CitaReprogramarRequest, CitaUpdate
from src.schemas.common import PaginationParams

# WHY: Franjas de atencion para recepcion de vehiculos con cita previa —
# confirmadas con el usuario (jul 2026). Lunes-viernes: manana y tarde.
# Sabado: solo manana. Domingo: cerrado (lista vacia = sin franjas).
# date.weekday(): lunes=0 ... domingo=6.
_FRANJA_MANANA = (time(8, 10), time(10, 40))
_FRANJA_TARDE = (time(13, 0), time(15, 0))
FRANJAS_HORARIO: dict[int, list[tuple[time, time]]] = {
    0: [_FRANJA_MANANA, _FRANJA_TARDE],
    1: [_FRANJA_MANANA, _FRANJA_TARDE],
    2: [_FRANJA_MANANA, _FRANJA_TARDE],
    3: [_FRANJA_MANANA, _FRANJA_TARDE],
    4: [_FRANJA_MANANA, _FRANJA_TARDE],
    5: [_FRANJA_MANANA],
    6: [],
}
SLOT_MINUTOS = 15  # Granularidad de slots en minutos


class CitaService:
    """
    WHY: Servicio que encapsula operaciones de citas del taller.
         Separar de endpoints facilita testing y reutilizacion.
    """

    @staticmethod
    async def get_by_id(db: AsyncSession, cita_id: uuid.UUID) -> Cita | None:
        """Obtener cita por ID con relaciones cargadas."""
        query = (
            select(Cita)
            .options(
                joinedload(Cita.cliente),
                joinedload(Cita.vehiculo).joinedload(Vehiculo.marca),
                joinedload(Cita.vehiculo).joinedload(Vehiculo.linea),
                joinedload(Cita.servicio),
                joinedload(Cita.tecnico),
            )
            .where(
                Cita.id == cita_id,
                Cita.deleted_at.is_(None),
            )
        )
        result = await db.execute(query)
        return result.unique().scalar_one_or_none()

    @staticmethod
    async def list_citas(
        db: AsyncSession,
        pagination: PaginationParams,
        estado: str | None = None,
        fecha_desde: datetime | None = None,
        fecha_hasta: datetime | None = None,
        cliente_id: uuid.UUID | None = None,
    ) -> tuple[Sequence[Cita], int]:
        """
        WHY: Listar citas con filtros y paginacion.
             Retorna (citas, total) para construir metadata de paginacion.
        """
        # Construir condiciones de filtro
        conditions = [Cita.deleted_at.is_(None)]
        if estado:
            conditions.append(Cita.estado == estado)
        if fecha_desde:
            conditions.append(Cita.fecha_hora >= fecha_desde)
        if fecha_hasta:
            conditions.append(Cita.fecha_hora <= fecha_hasta)
        if cliente_id:
            conditions.append(Cita.cliente_id == cliente_id)

        where_clause = and_(*conditions)

        # Query para contar total
        count_query = select(func.count(Cita.id)).where(where_clause)
        count_result = await db.execute(count_query)
        total = count_result.scalar_one()

        # Query para obtener citas paginadas
        offset = (pagination.page - 1) * pagination.per_page
        query = (
            select(Cita)
            .options(
                joinedload(Cita.cliente),
                joinedload(Cita.vehiculo).joinedload(Vehiculo.marca),
                joinedload(Cita.vehiculo).joinedload(Vehiculo.linea),
                joinedload(Cita.servicio),
                joinedload(Cita.tecnico),
            )
            .where(where_clause)
            .order_by(Cita.fecha_hora)
            .offset(offset)
            .limit(pagination.per_page)
        )
        result = await db.execute(query)
        citas = result.unique().scalars().all()

        return citas, total

    @staticmethod
    async def get_citas_hoy(db: AsyncSession) -> Sequence[Cita]:
        """
        WHY: Obtener citas del dia actual para la vista de agenda del taller.
        """
        ahora = datetime.now(timezone.utc)
        inicio_dia = ahora.replace(hour=0, minute=0, second=0, microsecond=0)
        fin_dia = inicio_dia + timedelta(days=1)

        query = (
            select(Cita)
            .options(
                joinedload(Cita.cliente),
                joinedload(Cita.vehiculo).joinedload(Vehiculo.marca),
                joinedload(Cita.vehiculo).joinedload(Vehiculo.linea),
                joinedload(Cita.servicio),
                joinedload(Cita.tecnico),
            )
            .where(
                Cita.deleted_at.is_(None),
                Cita.fecha_hora >= inicio_dia,
                Cita.fecha_hora < fin_dia,
                Cita.estado.notin_(["cancelada"]),
            )
            .order_by(Cita.fecha_hora)
        )
        result = await db.execute(query)
        return result.unique().scalars().all()

    @staticmethod
    async def create_cita(db: AsyncSession, cita_data: CitaCreate) -> Cita:
        """
        WHY: Crear cita validando que el vehiculo pertenece al cliente,
             que el servicio existe y esta activo, y que el horario
             solicitado sigue disponible (evita doble-reserva del mismo
             slot que muestra get_disponibilidad).
        """
        # Validar que el cliente existe
        cliente_query = select(Cliente).where(
            Cliente.id == cita_data.cliente_id,
            Cliente.deleted_at.is_(None),
        )
        cliente_result = await db.execute(cliente_query)
        if not cliente_result.scalar_one_or_none():
            raise ValueError(f"Cliente con id '{cita_data.cliente_id}' no encontrado")

        # WHY (QA Yasmin #38, ago 2026): ya no se exige que el vehiculo
        # pertenezca al mismo cliente que agenda la cita — el propietario
        # registrado en el vehiculo (ver Vehiculo.propietario) puede ser
        # distinto de quien la agenda (RN-CLI del BDD original asumia que
        # coincidian siempre; QA #38 confirma que no es asi).
        vehiculo_query = select(Vehiculo).where(
            Vehiculo.id == cita_data.vehiculo_id,
            Vehiculo.deleted_at.is_(None),
        )
        vehiculo_result = await db.execute(vehiculo_query)
        if not vehiculo_result.scalar_one_or_none():
            raise ValueError("El vehiculo no existe")

        # Validar que el servicio existe y esta activo
        servicio_query = select(Servicio).where(
            Servicio.id == cita_data.servicio_id,
            Servicio.deleted_at.is_(None),
            Servicio.activo.is_(True),
        )
        servicio_result = await db.execute(servicio_query)
        if not servicio_result.scalar_one_or_none():
            raise ValueError(
                f"Servicio con id '{cita_data.servicio_id}' no encontrado o no disponible"
            )

        if CitaService._fuera_de_horario_atencion(cita_data.fecha_hora):
            raise ValueError("El horario solicitado esta fuera de las franjas de atencion del taller")

        if await CitaService._slot_ocupado(db, cita_data.fecha_hora, cita_data.tecnico_id):
            raise ValueError("El horario solicitado ya no esta disponible — elige otro horario")

        cita = Cita(**cita_data.model_dump())
        db.add(cita)
        await db.flush()
        await db.refresh(cita)
        return cita

    @staticmethod
    async def _slot_ocupado(
        db: AsyncSession,
        fecha_hora: datetime,
        tecnico_id: uuid.UUID | None,
        excluir_cita_id: uuid.UUID | None = None,
    ) -> bool:
        """
        WHY: Verificacion de solapamiento reutilizada por create_cita y
             reprogramar_cita — debe usar exactamente la misma regla que
             get_disponibilidad para que el calendario nunca muestre un
             slot como libre y luego lo rechace (o viceversa).

        WHY solo SLOT_MINUTOS (no duracion_estimada_horas): la cita agenda
             la RECEPCION del vehiculo, no reserva al tecnico por toda la
             duracion del servicio — la duracion es informativa (pedido
             explicito del usuario, ago 2026). El slot que ocupa una cita
             en el calendario es siempre la franja fija de SLOT_MINUTOS que
             contiene su hora de inicio, sin importar cuanto dure el
             servicio despues.
        """
        # NOTE: SQLite no preserva timezone (mismo gotcha que Cita.esta_vencida)
        # — normalizar a naive antes de comparar para evitar
        # "can't compare offset-naive and offset-aware datetimes".
        inicio = fecha_hora.replace(tzinfo=None) if fecha_hora.tzinfo else fecha_hora
        fin = inicio + timedelta(minutes=SLOT_MINUTOS)
        conditions = [
            Cita.deleted_at.is_(None),
            Cita.estado.notin_(["cancelada"]),
        ]
        if tecnico_id:
            conditions.append(Cita.tecnico_id == tecnico_id)
        if excluir_cita_id:
            conditions.append(Cita.id != excluir_cita_id)

        query = select(Cita.fecha_hora).where(and_(*conditions))
        result = await db.execute(query)
        for (cita_hora,) in result.all():
            cita_hora = cita_hora.replace(tzinfo=None) if cita_hora.tzinfo else cita_hora
            cita_fin = cita_hora + timedelta(minutes=SLOT_MINUTOS)
            if inicio < cita_fin and fin > cita_hora:
                return True
        return False

    @staticmethod
    async def update_cita(
        db: AsyncSession,
        cita_id: uuid.UUID,
        cita_data: CitaUpdate,
    ) -> Cita | None:
        """Actualizar datos de una cita existente."""
        cita = await CitaService.get_by_id(db, cita_id)
        if not cita:
            return None

        for field, value in cita_data.model_dump(exclude_unset=True).items():
            setattr(cita, field, value)

        await db.flush()
        await db.refresh(cita)
        return cita

    @staticmethod
    async def confirmar_cita(db: AsyncSession, cita_id: uuid.UUID) -> Cita | None:
        """
        WHY: Confirmar cita cambiando estado a 'confirmada'.
             Aplica a citas 'agendada' o 'reprogramada' (una cita movida
             a un nuevo horario tambien necesita confirmarse).
        """
        cita = await CitaService.get_by_id(db, cita_id)
        if not cita:
            return None

        if cita.estado not in ("agendada", "reprogramada"):
            raise ValueError(
                f"Solo se pueden confirmar citas en estado 'agendada' o 'reprogramada'. "
                f"Estado actual: '{cita.estado}'"
            )

        cita.estado = "confirmada"
        cita.confirmada_cliente = True
        cita.fecha_confirmacion = datetime.now(timezone.utc)
        await db.flush()
        await db.refresh(cita)
        return cita

    @staticmethod
    async def cancelar_cita(
        db: AsyncSession,
        cita_id: uuid.UUID,
        motivo: str,
        cancelada_por: str,
    ) -> Cita | None:
        """
        WHY: Cancelar cita registrando el motivo y quien la cancela.
             Aplicable a citas en estados 'agendada', 'confirmada' o 'reprogramada'.
        """
        cita = await CitaService.get_by_id(db, cita_id)
        if not cita:
            return None

        if not cita.puede_cancelar:
            raise ValueError(
                f"La cita no puede cancelarse en su estado actual: '{cita.estado}'"
            )

        cita.estado = "cancelada"
        cita.motivo_cancelacion = motivo
        cita.cancelada_por = cancelada_por
        await db.flush()
        await db.refresh(cita)
        return cita

    @staticmethod
    async def completar_cita(db: AsyncSession, cita_id: uuid.UUID) -> Cita | None:
        """
        WHY: Marcar cita como completada.
             Solo se pueden completar citas en estado 'en_proceso'.
        """
        cita = await CitaService.get_by_id(db, cita_id)
        if not cita:
            return None

        estados_completables = {"agendada", "confirmada", "reprogramada", "en_proceso"}
        if cita.estado not in estados_completables:
            raise ValueError(
                f"La cita no puede completarse desde el estado '{cita.estado}'"
            )

        cita.estado = "completada"
        await db.flush()
        await db.refresh(cita)
        return cita

    @staticmethod
    async def reprogramar_cita(
        db: AsyncSession,
        cita_id: uuid.UUID,
        reprogramar_data: CitaReprogramarRequest,
    ) -> Cita | None:
        """
        WHY: Reprogramar una cita a un nuevo horario. Muta el mismo
             registro (mismo id, mismo historial) en vez de crear uno
             nuevo — decision confirmada con el usuario. Valida que el
             nuevo horario este disponible con la misma regla que
             get_disponibilidad/create_cita.
        """
        cita = await CitaService.get_by_id(db, cita_id)
        if not cita:
            return None

        if not cita.puede_cancelar:
            raise ValueError(
                f"La cita no puede reprogramarse en su estado actual: '{cita.estado}'"
            )

        if CitaService._fuera_de_horario_atencion(reprogramar_data.nueva_fecha_hora):
            raise ValueError("El nuevo horario esta fuera de las franjas de atencion del taller")

        tecnico_id = (
            reprogramar_data.nuevo_tecnico_id
            if reprogramar_data.nuevo_tecnico_id is not None
            else cita.tecnico_id
        )
        if await CitaService._slot_ocupado(
            db, reprogramar_data.nueva_fecha_hora, tecnico_id, excluir_cita_id=cita.id,
        ):
            raise ValueError("El nuevo horario solicitado no esta disponible — elige otro horario")

        cita.fecha_hora = reprogramar_data.nueva_fecha_hora
        if reprogramar_data.nuevo_tecnico_id is not None:
            cita.tecnico_id = reprogramar_data.nuevo_tecnico_id
        cita.estado = "reprogramada"
        if reprogramar_data.motivo:
            nota = f"[Reprogramada] {reprogramar_data.motivo}"
            cita.notas_especiales = (
                f"{cita.notas_especiales}\n{nota}" if cita.notas_especiales else nota
            )
        await db.flush()
        await db.refresh(cita)
        return cita

    @staticmethod
    async def get_disponibilidad(
        db: AsyncSession,
        fecha: date,
        tecnico_id: uuid.UUID | None = None,
    ) -> list[dict]:
        """
        WHY: Calcular slots disponibles para una fecha dada, respetando las
             franjas de atencion del dia (FRANJAS_HORARIO). Domingo (o
             cualquier dia sin franjas) devuelve lista vacia.
             Excluye los slots ocupados por citas existentes (no canceladas).

        WHY no usa duracion_estimada_horas: la cita agenda la RECEPCION del
             vehiculo, no bloquea al tecnico por toda la duracion del
             servicio — la duracion es puramente informativa (pedido
             explicito del usuario, ago 2026). Cada cita ocupa solo su
             franja fija de SLOT_MINUTOS, igual que _slot_ocupado.
        """
        franjas = FRANJAS_HORARIO.get(fecha.weekday(), [])
        if not franjas:
            return []

        # NOTE: SQLite no preserva timezone (mismo gotcha que Cita.esta_vencida
        # y CitaService._slot_ocupado) — trabajar en naive evita
        # "can't compare offset-naive and offset-aware datetimes" al comparar
        # contra los valores que vuelven de la BD en el loop de abajo.
        dia_inicio = datetime(fecha.year, fecha.month, fecha.day, 0, 0, 0)
        dia_fin = dia_inicio + timedelta(days=1)

        # Obtener citas existentes ese dia (sin canceladas)
        conditions = [
            Cita.deleted_at.is_(None),
            Cita.fecha_hora >= dia_inicio,
            Cita.fecha_hora < dia_fin,
            Cita.estado.notin_(["cancelada"]),
        ]
        if tecnico_id:
            conditions.append(Cita.tecnico_id == tecnico_id)

        query = select(Cita.fecha_hora).where(and_(*conditions))
        result = await db.execute(query)
        citas_existentes = [
            h.replace(tzinfo=None) if h.tzinfo else h for (h,) in result.all()
        ]

        # Construir slots de SLOT_MINUTOS minutos dentro de cada franja del dia
        slots = []
        slot_delta = timedelta(minutes=SLOT_MINUTOS)

        for hora_inicio_franja, hora_fin_franja in franjas:
            franja_inicio = datetime.combine(fecha, hora_inicio_franja)
            franja_fin = datetime.combine(fecha, hora_fin_franja)
            slot_actual = franja_inicio

            while slot_actual < franja_fin:
                slot_fin = slot_actual + slot_delta

                # Verificar si el slot esta ocupado por alguna cita
                ocupado = False
                for cita_hora in citas_existentes:
                    # WHY: el slot esta ocupado si contiene la hora de inicio
                    # de una cita existente — sin sumarle su duracion.
                    cita_fin = cita_hora + slot_delta
                    if slot_actual < cita_fin and slot_fin > cita_hora:
                        ocupado = True
                        break

                slots.append({
                    "hora_inicio": slot_actual.isoformat(),
                    "hora_fin": slot_fin.isoformat(),
                    "disponible": not ocupado,
                })
                slot_actual = slot_fin

        return slots

    @staticmethod
    def _fuera_de_horario_atencion(fecha_hora: datetime) -> bool:
        """
        WHY: create_cita/reprogramar_cita no validaban que el horario
             solicitado cayera dentro de una franja de atencion — se podia
             agendar a cualquier hora. Debe usar la misma fuente de verdad
             (FRANJAS_HORARIO) que get_disponibilidad.

        WHY solo el punto de inicio (no + duracion): la cita es un horario
             de RECEPCION del vehiculo, no reserva el taller por la
             duracion del servicio — ver WHY en get_disponibilidad.
        """
        inicio = fecha_hora.replace(tzinfo=None) if fecha_hora.tzinfo else fecha_hora
        for hora_inicio_franja, hora_fin_franja in FRANJAS_HORARIO.get(inicio.weekday(), []):
            franja_inicio = datetime.combine(inicio.date(), hora_inicio_franja)
            franja_fin = datetime.combine(inicio.date(), hora_fin_franja)
            if franja_inicio <= inicio < franja_fin:
                return False
        return True
