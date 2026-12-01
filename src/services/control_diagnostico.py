"""
src/services/control_diagnostico.py

WHY: Control del Diagnóstico — SLA (Fase 5.4 CTI v2, RN-CDG-001 a 016).
     iniciar_control() lo llama OrdenTrabajoService.cambiar_estado al
     entrar a 'en_diagnostico' (RN-CDG-001) — import diferido dentro de
     la función para evitar un ciclo de imports entre ambos módulos.
     confirmar_finalizacion() es el gate que
     DiagnosticoService.agregar_mano_obra / OrdenTrabajoService.
     agregar_servicio/agregar_producto/quitar_producto consultan antes de
     permitir tocar el presupuesto (RN-CDG-016, alcance acordado con el
     usuario: se aplica la regla literal aunque cambie el flujo actual
     del taller).

Responsabilidad única: control de tiempo del diagnóstico, prórrogas,
confirmación y reasignación de técnico. NO hace: digitación de
presupuesto, notificaciones proactivas de vencimiento (ver WHY en
models/control_diagnostico.py — alcance incremental sin scheduler).
"""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from src.models.control_diagnostico import ControlDiagnosticoSLA, ProrrogaDiagnostico, ReasignacionTecnico
from src.models.empleados import Empleado
from src.models.ordenes_trabajo import OrdenTrabajo

TIEMPO_MAXIMO_MINUTOS = 60
DURACION_PRORROGA_MINUTOS = 15
MAX_PRORROGAS = 2


class ControlDiagnosticoService:
    """WHY: encapsula el temporizador del diagnóstico — separado de
    DiagnosticoService/OrdenTrabajoService porque es un concern propio
    (control de tiempo), aunque ambos lo consultan como gate."""

    @staticmethod
    async def _validar_empleado_activo(db: AsyncSession, empleado_id: uuid.UUID) -> Empleado:
        result = await db.execute(
            select(Empleado).where(Empleado.id == empleado_id, Empleado.deleted_at.is_(None))
        )
        empleado = result.scalar_one_or_none()
        if not empleado:
            raise ValueError(f"Empleado '{empleado_id}' no encontrado")
        if not empleado.activo:
            raise ValueError(f"El empleado '{empleado.nombre_completo}' está inactivo")
        return empleado

    @staticmethod
    async def iniciar_control(db: AsyncSession, orden_id: uuid.UUID) -> ControlDiagnosticoSLA:
        """RN-CDG-001: se llama automáticamente al pasar a 'en_diagnostico'."""
        control = ControlDiagnosticoSLA(orden_id=orden_id, fecha_inicio=datetime.now(timezone.utc))
        db.add(control)
        await db.flush()
        await db.refresh(control)
        return control

    @staticmethod
    async def get_por_orden(db: AsyncSession, orden_id: uuid.UUID) -> ControlDiagnosticoSLA | None:
        query = (
            select(ControlDiagnosticoSLA)
            .options(selectinload(ControlDiagnosticoSLA.prorrogas))
            .where(ControlDiagnosticoSLA.orden_id == orden_id)
        )
        result = await db.execute(query)
        return result.unique().scalar_one_or_none()

    @staticmethod
    def calcular_estado(control: ControlDiagnosticoSLA) -> dict:
        """
        WHY: campos calculados on-demand (fecha_limite, vencido,
        minutos_restantes, prorrogas_disponibles) — decisión acordada con
        el usuario de no meter un scheduler nuevo al backend. Cualquier
        pantalla o workflow externo (n8n) puede consultar esto para
        decidir si notifica.
        """
        # WHY: SQLite no conserva tzinfo en columnas DateTime(timezone=True) —
        # mismo ajuste que CotizacionService._token_expirado.
        fecha_inicio = (
            control.fecha_inicio.replace(tzinfo=timezone.utc)
            if control.fecha_inicio.tzinfo is None
            else control.fecha_inicio
        )
        fecha_limite = fecha_inicio + timedelta(
            minutes=TIEMPO_MAXIMO_MINUTOS + control.prorrogas_autorizadas * DURACION_PRORROGA_MINUTOS
        )
        ahora = datetime.now(timezone.utc)
        vencido = (not control.confirmado) and ahora > fecha_limite
        minutos_restantes = None if control.confirmado else max(0, int((fecha_limite - ahora).total_seconds() // 60))
        return {
            "fecha_limite": fecha_limite,
            "vencido": vencido,
            "minutos_restantes": minutos_restantes,
            "prorrogas_disponibles": MAX_PRORROGAS - control.prorrogas_autorizadas,
        }

    @staticmethod
    async def autorizar_prorroga(
        db: AsyncSession, orden_id: uuid.UUID, jefe_taller_id: uuid.UUID,
    ) -> ControlDiagnosticoSLA:
        control = await ControlDiagnosticoService.get_por_orden(db, orden_id)
        if not control:
            raise ValueError("Esta orden no tiene control de diagnóstico activo")
        if control.confirmado:
            raise ValueError("El diagnóstico ya fue confirmado — no aplica prórroga")
        if control.prorrogas_autorizadas >= MAX_PRORROGAS:
            raise ValueError(f"RN-CDG-004/005: ya se autorizaron las {MAX_PRORROGAS} prórrogas máximas")

        await ControlDiagnosticoService._validar_empleado_activo(db, jefe_taller_id)

        control.prorrogas_autorizadas += 1
        # WHY: .append() (no db.add() directo) mantiene sincronizada la
        # colección control.prorrogas ya cargada en memoria (selectinload
        # de get_por_orden) — con db.add() la fila queda en la sesión pero
        # el caller que ya tiene `control` en mano seguiría viendo la
        # colección vieja hasta un refresh/requery.
        control.prorrogas.append(
            ProrrogaDiagnostico(
                control_id=control.id, numero=control.prorrogas_autorizadas,
                duracion_minutos=DURACION_PRORROGA_MINUTOS, autorizada_por_id=jefe_taller_id,
            )
        )
        await db.flush()
        return control

    @staticmethod
    async def confirmar_finalizacion(
        db: AsyncSession, orden_id: uuid.UUID, jefe_taller_id: uuid.UUID,
    ) -> ControlDiagnosticoSLA:
        """RN-CDG-009/016: detiene el control y habilita agregar conceptos al presupuesto."""
        control = await ControlDiagnosticoService.get_por_orden(db, orden_id)
        if not control:
            raise ValueError("Esta orden no tiene control de diagnóstico activo")
        if control.confirmado:
            raise ValueError("El diagnóstico de esta orden ya fue confirmado")

        await ControlDiagnosticoService._validar_empleado_activo(db, jefe_taller_id)

        control.confirmado = True
        control.fecha_confirmacion = datetime.now(timezone.utc)
        control.confirmado_por_id = jefe_taller_id
        await db.flush()
        await db.refresh(control)
        return control

    @staticmethod
    async def esta_confirmado(db: AsyncSession, orden_id: uuid.UUID) -> bool:
        """WHY: helper usado como gate por DiagnosticoService/OrdenTrabajoService — no
        existir control (orden nunca llegó a en_diagnostico) cuenta como no confirmado."""
        control = await ControlDiagnosticoService.get_por_orden(db, orden_id)
        return control is not None and control.confirmado

    @staticmethod
    async def reasignar_tecnico(
        db: AsyncSession, orden_id: uuid.UUID, tecnico_nuevo_id: uuid.UUID, motivo: str | None,
    ) -> OrdenTrabajo:
        """RN-CDG-014/015: reasignar mientras el diagnóstico está en curso (no confirmado)."""
        orden_result = await db.execute(
            select(OrdenTrabajo).where(OrdenTrabajo.id == orden_id, OrdenTrabajo.deleted_at.is_(None))
        )
        orden = orden_result.scalar_one_or_none()
        if not orden:
            raise ValueError(f"Orden '{orden_id}' no encontrada")
        if orden.estado != "en_diagnostico":
            raise ValueError(
                f"RN-CDG-014: solo se puede reasignar técnico con la orden 'en_diagnostico' "
                f"(estado actual: '{orden.estado}')"
            )

        control = await ControlDiagnosticoService.get_por_orden(db, orden_id)
        if control and control.confirmado:
            raise ValueError("El diagnóstico ya fue confirmado — no se puede reasignar técnico")

        nuevo_tecnico = await ControlDiagnosticoService._validar_empleado_activo(db, tecnico_nuevo_id)

        db.add(
            ReasignacionTecnico(
                orden_id=orden_id, tecnico_anterior_id=orden.tecnico_id,
                tecnico_nuevo_id=nuevo_tecnico.id, motivo=motivo,
            )
        )
        orden.tecnico_id = nuevo_tecnico.id
        await db.flush()
        await db.refresh(orden)
        return orden

    @staticmethod
    async def listar_reasignaciones(db: AsyncSession, orden_id: uuid.UUID) -> list[ReasignacionTecnico]:
        query = (
            select(ReasignacionTecnico)
            .where(ReasignacionTecnico.orden_id == orden_id)
            .order_by(ReasignacionTecnico.created_at)
        )
        result = await db.execute(query)
        return list(result.scalars().all())
