"""
src/services/planificacion.py

WHY: Fase 9 CTI v2 (RN-PLA) — Planificación y Asignación de la Reparación.
     Asigna el ejecutor (técnico interno o externo, ver
     Empleado.tipo_tecnico/especialidades) responsable de cada línea de
     mano de obra/servicio ya aprobada por el cliente. El gate que exige
     tenerlos todos asignados antes de "generar la Orden de Trabajo" vive
     en OrdenTrabajoService.cambiar_estado (transición 'aprobada' ->
     'en_reparacion', RN-PLA-014/022) — no aquí, para no duplicar la
     máquina de estados.

     Alcance incremental acordado con el usuario: reutiliza
     ManoObraCotizada/OrdenServicio en vez de una entidad "Orden de
     Trabajo" separada (mismo criterio que Fase 8, ver services/
     cotizacion.py) — no genera PDF de Orden de Trabajo ni maneja
     responsables de pago múltiples.

Responsabilidad única: asignación de ejecutor por línea aprobada.
NO hace: digitación de presupuesto, aprobación del cliente, cambios de
estado de la orden.
"""

from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from src.models.diagnostico import ManoObraCotizada
from src.models.empleados import Empleado
from src.models.ordenes_trabajo import OrdenServicio, OrdenTrabajo


class PlanificacionService:
    """WHY: separado de diagnostico.py/ordenes_trabajo.py — concern nuevo (Fase 9), no digitación de presupuesto."""

    @staticmethod
    async def _get_orden_aprobada(db: AsyncSession, orden_id: uuid.UUID) -> OrdenTrabajo:
        """RN-PLA-001: solo aplica cuando el presupuesto está 'aprobada'."""
        result = await db.execute(
            select(OrdenTrabajo).where(
                OrdenTrabajo.id == orden_id, OrdenTrabajo.deleted_at.is_(None)
            )
        )
        orden = result.scalar_one_or_none()
        if not orden:
            raise ValueError(f"Orden con id '{orden_id}' no encontrada")
        if orden.estado != "aprobada":
            raise ValueError(
                f"RN-PLA-001: solo se puede asignar ejecutor sobre una orden "
                f"'aprobada' (estado actual: '{orden.estado}')"
            )
        return orden

    @staticmethod
    async def _validar_ejecutor(db: AsyncSession, ejecutor_id: uuid.UUID) -> Empleado:
        result = await db.execute(
            select(Empleado).where(Empleado.id == ejecutor_id, Empleado.deleted_at.is_(None))
        )
        ejecutor = result.scalar_one_or_none()
        if not ejecutor:
            raise ValueError(f"Empleado con id '{ejecutor_id}' no encontrado")
        if not ejecutor.activo:
            raise ValueError(
                f"El empleado '{ejecutor.nombre_completo}' está inactivo — no puede "
                f"asignarse como ejecutor (RN-PLA-009)"
            )
        return ejecutor

    @staticmethod
    async def asignar_ejecutor_mano_obra(
        db: AsyncSession,
        orden_id: uuid.UUID,
        mano_obra_id: uuid.UUID,
        ejecutor_id: uuid.UUID,
    ) -> ManoObraCotizada:
        """RN-PLA-009/011: un único ejecutor por línea de mano de obra aprobada."""
        await PlanificacionService._get_orden_aprobada(db, orden_id)

        result = await db.execute(
            select(ManoObraCotizada).where(
                ManoObraCotizada.id == mano_obra_id, ManoObraCotizada.orden_id == orden_id
            )
        )
        mano_obra = result.scalar_one_or_none()
        if not mano_obra:
            raise ValueError(f"Mano de obra '{mano_obra_id}' no encontrada para esta orden")
        if not mano_obra.aprobado_cliente:
            raise ValueError(
                "RN-PLA-009: solo se asigna ejecutor a líneas ya aprobadas por el cliente"
            )

        await PlanificacionService._validar_ejecutor(db, ejecutor_id)
        mano_obra.ejecutor_id = ejecutor_id
        await db.flush()
        await db.refresh(mano_obra)
        return mano_obra

    @staticmethod
    async def asignar_ejecutor_servicio(
        db: AsyncSession,
        orden_id: uuid.UUID,
        servicio_id: uuid.UUID,
        ejecutor_id: uuid.UUID,
    ) -> OrdenServicio:
        """RN-PLA-009/011: un único ejecutor por línea de servicio aprobada."""
        await PlanificacionService._get_orden_aprobada(db, orden_id)

        result = await db.execute(
            select(OrdenServicio)
            .options(joinedload(OrdenServicio.servicio))
            .where(OrdenServicio.id == servicio_id, OrdenServicio.orden_id == orden_id)
        )
        servicio = result.scalar_one_or_none()
        if not servicio:
            raise ValueError(f"Servicio '{servicio_id}' no encontrado para esta orden")
        if not servicio.aprobado_cliente:
            raise ValueError(
                "RN-PLA-009: solo se asigna ejecutor a líneas ya aprobadas por el cliente"
            )

        await PlanificacionService._validar_ejecutor(db, ejecutor_id)
        servicio.ejecutor_id = ejecutor_id
        # WHY: sin refresh completo — expiraría la relación .servicio
        # (joinedload de arriba) y un acceso posterior a servicio.servicio
        # revienta con MissingGreenlet en contexto async (mismo riesgo
        # documentado en DiagnosticoService.agregar_mano_obra).
        await db.flush()
        return servicio
