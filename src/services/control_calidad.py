"""
src/services/control_calidad.py

WHY: Lógica de negocio del Documento 6 — Control de Calidad en Reparación.
     Registra/reemplaza el checklist completo de una orden, mismo criterio
     "reemplazar" que RecepcionService.registrar_inventario (no acumula
     historial de versiones — el control de calidad se hace una vez, antes
     de pasar la orden a 'lista_entrega').

Responsabilidad única: operaciones transaccionales de control de calidad.
NO hace: validación de schemas, definición de endpoints, cambio de estado
de la orden (eso lo decide el asesor/jefe de taller aparte).
"""

from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from src.models.control_calidad import ControlCalidad, ControlCalidadItem
from src.schemas.control_calidad import ControlCalidadCreate


class ControlCalidadService:
    """WHY: separado de OrdenTrabajoService — el checklist es un concern propio (Documento 6)."""

    @staticmethod
    async def registrar(
        db: AsyncSession,
        orden_id: uuid.UUID,
        data: ControlCalidadCreate,
    ) -> ControlCalidad:
        """
        WHY: un control de calidad por orden (1-a-1) — si ya existe, se
        actualiza (incluyendo reemplazo completo del checklist de ítems).
        """
        query = (
            select(ControlCalidad)
            .where(ControlCalidad.orden_id == orden_id)
            .options(selectinload(ControlCalidad.items))
        )
        result = await db.execute(query)
        control = result.scalar_one_or_none()

        campos = data.model_dump(exclude={"items"})
        if control:
            for field, value in campos.items():
                setattr(control, field, value)
            control.items.clear()
        else:
            control = ControlCalidad(orden_id=orden_id, **campos)
            db.add(control)

        for item in data.items:
            control.items.append(
                ControlCalidadItem(grupo=item.grupo, item=item.item, resultado=item.resultado)
            )

        await db.flush()
        # WHY: refresh() expira TODOS los atributos del objeto aunque se pase
        # attribute_names — solo los nombrados se recargan de inmediato, los
        # demás quedan expirados y disparan un lazy-load síncrono (MissingGreenlet)
        # en cuanto Pydantic los lea al serializar la respuesta. "items" debe
        # estar en la lista para recargarse aquí (con await) en vez de quedar
        # expirado (ver feedback_selectinload_refresh_staleness).
        await db.refresh(control, attribute_names=["created_at", "updated_at", "items"])
        return control

    @staticmethod
    async def get_control_calidad(
        db: AsyncSession,
        orden_id: uuid.UUID,
    ) -> ControlCalidad | None:
        """Obtener el control de calidad de una orden, con sus ítems."""
        query = (
            select(ControlCalidad)
            .where(ControlCalidad.orden_id == orden_id)
            .options(selectinload(ControlCalidad.items))
        )
        result = await db.execute(query)
        return result.scalar_one_or_none()
