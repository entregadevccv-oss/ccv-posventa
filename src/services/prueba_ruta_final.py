"""
src/services/prueba_ruta_final.py

WHY: Prueba de Ruta Final (Fase 11 CTI v2, RN-PRF-001 a 013) — control
     post-reparación, opcional, que decide si la orden pasa a
     'control_calidad' (aprobada) o permanece 'en_reparacion' para seguir
     trabajándola (no_aprobada). Reutiliza el modelo PruebaRuta con
     tipo='final' (ver src/models/diagnostico.py) — mismo criterio de
     inmutabilidad tras finalizar que la Prueba de Ruta Inicial (Fase 5),
     pero es un servicio separado porque las reglas de negocio (gate de
     estado, resultado binario, transición automática) son distintas.

Responsabilidad única: ciclo de vida de la prueba de ruta final. NO hace:
diagnóstico (ver services/diagnostico.py), control de calidad (ver
services/control_calidad.py, Fase 12 — aún sin implementar).
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.diagnostico import PruebaRuta
from src.models.ordenes_trabajo import OrdenTrabajo
from src.schemas.prueba_ruta_final import PruebaRutaFinalFinalizar, PruebaRutaFinalIniciar
from src.services.ordenes_trabajo import OrdenTrabajoService


class PruebaRutaFinalService:
    """WHY: separado de DiagnosticoService — mismo modelo, reglas de negocio distintas (Fase 11 vs Fase 5)."""

    @staticmethod
    async def listar(db: AsyncSession, orden_id: uuid.UUID) -> list[PruebaRuta]:
        query = (
            select(PruebaRuta)
            .where(PruebaRuta.orden_id == orden_id, PruebaRuta.tipo == "final")
            .order_by(PruebaRuta.created_at)
        )
        result = await db.execute(query)
        return list(result.scalars().all())

    @staticmethod
    async def iniciar(
        db: AsyncSession, orden_id: uuid.UUID, data: PruebaRutaFinalIniciar,
    ) -> PruebaRuta:
        orden_result = await db.execute(
            select(OrdenTrabajo).where(OrdenTrabajo.id == orden_id, OrdenTrabajo.deleted_at.is_(None))
        )
        orden = orden_result.scalar_one_or_none()
        if not orden:
            raise ValueError(f"Orden '{orden_id}' no encontrada")
        if orden.estado != "en_reparacion":
            raise ValueError(
                f"RN-PRF-001/003: solo se puede iniciar la prueba de ruta final sobre una "
                f"orden 'en_reparacion' (estado actual: '{orden.estado}')"
            )

        pruebas = await PruebaRutaFinalService.listar(db, orden_id)
        # RN-PRF-011/013: una vez hay una aprobada, no se permiten más.
        if any(p.resultado == "aprobada" for p in pruebas):
            raise ValueError(
                "RN-PRF-013: esta orden ya tiene una prueba de ruta final aprobada — "
                "no se permiten más"
            )

        prueba = PruebaRuta(
            orden_id=orden_id, tipo="final",
            fecha_hora_inicial=datetime.now(timezone.utc),
            km_inicial=data.km_inicial, combustible_inicial=data.combustible_inicial,
            realizado_por=data.realizado_por,
        )
        db.add(prueba)
        await db.flush()
        await db.refresh(prueba)
        return prueba

    @staticmethod
    async def finalizar(
        db: AsyncSession, orden_id: uuid.UUID, prueba_id: uuid.UUID, data: PruebaRutaFinalFinalizar,
    ) -> PruebaRuta:
        result = await db.execute(
            select(PruebaRuta).where(
                PruebaRuta.id == prueba_id, PruebaRuta.orden_id == orden_id, PruebaRuta.tipo == "final",
            )
        )
        prueba = result.scalar_one_or_none()
        if not prueba:
            raise ValueError(f"Prueba de ruta final '{prueba_id}' no encontrada para esta orden")
        if prueba.finalizada:
            raise ValueError("Esta prueba de ruta final ya fue finalizada — no puede modificarse")

        prueba.fecha_hora_final = datetime.now(timezone.utc)
        prueba.km_final = data.km_final
        prueba.combustible_final = data.combustible_final
        prueba.terreno = data.terreno
        prueba.en_presencia_cliente = data.en_presencia_cliente
        prueba.nombre_acompanante = data.nombre_acompanante
        prueba.resultado = data.resultado
        prueba.observaciones = data.observaciones
        prueba.finalizada = True
        await db.flush()

        # RN-PRF-009/010: aprobada -> pasa a 'control_calidad'; no_aprobada
        # -> permanece 'en_reparacion' (no se toca el estado).
        if data.resultado == "aprobada":
            await OrdenTrabajoService.cambiar_estado(db, orden_id, "control_calidad")

        await db.refresh(prueba)
        return prueba
