"""
src/services/constancia.py

WHY: Lógica de negocio del Documento 4 — Constancia de Reparación. Registra/
     reemplaza el registro de entrega (1-a-1 por orden, mismo criterio que
     Inventario y Control de Calidad — no acumula historial de versiones).

Responsabilidad única: operaciones transaccionales de la constancia de
entrega. NO hace: validación de schemas, definición de endpoints, ni la
lógica de operaciones/repuestos autorizados (eso ya existe en
CotizacionService vía aprobado_cliente).
"""

from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.constancia import ConstanciaReparacion
from src.schemas.constancia import ConstanciaReparacionCreate


class ConstanciaService:
    """WHY: separado de OrdenTrabajoService — la constancia es un concern propio (Documento 4)."""

    @staticmethod
    async def registrar(
        db: AsyncSession,
        orden_id: uuid.UUID,
        data: ConstanciaReparacionCreate,
    ) -> ConstanciaReparacion:
        query = select(ConstanciaReparacion).where(ConstanciaReparacion.orden_id == orden_id)
        result = await db.execute(query)
        constancia = result.scalar_one_or_none()

        if constancia:
            for field, value in data.model_dump().items():
                setattr(constancia, field, value)
        else:
            constancia = ConstanciaReparacion(orden_id=orden_id, **data.model_dump())
            db.add(constancia)

        await db.flush()
        await db.refresh(constancia)
        return constancia

    @staticmethod
    async def get_constancia(
        db: AsyncSession,
        orden_id: uuid.UUID,
    ) -> ConstanciaReparacion | None:
        query = select(ConstanciaReparacion).where(ConstanciaReparacion.orden_id == orden_id)
        result = await db.execute(query)
        return result.scalar_one_or_none()
