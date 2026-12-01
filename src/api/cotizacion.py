"""
src/api/cotizacion.py

WHY: Endpoint del asesor (autenticado) para compartir la cotización de una
     orden con el cliente — genera el link mágico y envía la notificación
     por WhatsApp directamente (no vía n8n: es una acción puntual iniciada
     por el asesor, no un flujo cron/webhook orquestado).

Responsabilidad única: endpoint HTTP de "compartir cotización".
NO hace: lógica de negocio (ver services/cotizacion.py), vista pública
(ver api/portal_cliente.py).
"""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.config import get_settings
from src.core.database import get_db
from src.core.security import get_current_user
from src.models.ordenes_trabajo import OrdenTrabajo
from src.schemas.cotizacion import (
    CompartirCotizacionResponse,
    CotizacionLineaManoObra,
    CotizacionLineaProducto,
    CotizacionLineaServicio,
    CotizacionResumenOrden,
)
from src.services.cotizacion import CotizacionService
from src.services.notifications import TallerNotificationService

router = APIRouter()
notification_service = TallerNotificationService()
settings = get_settings()


def _orden_a_resumen(
    orden: OrdenTrabajo,
    token_activo: str | None = None,
    url_activa: str | None = None,
    fecha_expiracion_activa=None,
) -> CotizacionResumenOrden:
    """WHY: reusada por ver_cotizacion_orden y generar_nueva_version_cotizacion
    — misma forma de armar el resumen, solo cambia si hay token vigente."""
    return CotizacionResumenOrden(
        numero_orden=orden.numero_orden,
        estado_orden=orden.estado,
        version_cotizacion=orden.version_cotizacion,
        mano_obra=[
            CotizacionLineaManoObra(
                id=m.id,
                descripcion=m.descripcion or "Mano de obra",
                valor_final_aplicado=m.valor_final_aplicado,
                aprobado_cliente=m.aprobado_cliente,
                version=m.version,
                ejecutor_id=m.ejecutor_id,
            )
            for m in orden.mano_obra_cotizada
        ],
        servicios=[
            CotizacionLineaServicio(
                id=s.id,
                descripcion=s.servicio.nombre,
                cantidad=s.cantidad,
                precio_unitario=s.precio_unitario,
                subtotal=s.subtotal.quantize(s.precio_unitario),
                aprobado_cliente=s.aprobado_cliente,
                version=s.version,
                ejecutor_id=s.ejecutor_id,
            )
            for s in orden.servicios
        ],
        productos=[
            CotizacionLineaProducto(
                id=p.id,
                descripcion=p.producto.descripcion,
                cantidad=p.cantidad,
                precio_unitario=p.precio_unitario,
                subtotal=(p.cantidad * p.precio_unitario * (1 - p.descuento_porcentaje / 100)).quantize(p.precio_unitario),
                aprobado_cliente=p.aprobado_cliente,
                version=p.version,
            )
            for p in orden.productos
        ],
        total_mano_obra=orden.total_mano_obra,
        total_repuestos=orden.total_repuestos,
        token_activo=token_activo,
        url_activa=url_activa,
        fecha_expiracion_activa=fecha_expiracion_activa,
    )


@router.get("/{orden_id}/cotizacion", response_model=CotizacionResumenOrden)
async def ver_cotizacion_orden(
    orden_id: uuid.UUID,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> CotizacionResumenOrden:
    """
    WHY: vista del asesor — mismas líneas y estado de aprobación que ve el
    cliente en el portal público, más el link vigente (si ya se compartió)
    para no tener que generar uno nuevo cada vez.
    """
    orden = await CotizacionService.get_orden_con_cotizacion(db, orden_id)
    if not orden:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Orden {orden_id} no encontrada")

    token_obj = await CotizacionService.get_token_vigente(db, orden_id)

    return _orden_a_resumen(
        orden,
        token_activo=token_obj.token if token_obj else None,
        url_activa=f"{settings.FRONTEND_URL}/cotizacion/{token_obj.token}" if token_obj else None,
        fecha_expiracion_activa=token_obj.fecha_expiracion if token_obj else None,
    )


@router.post("/{orden_id}/cotizacion/compartir", response_model=CompartirCotizacionResponse)
async def compartir_cotizacion(
    orden_id: uuid.UUID,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> CompartirCotizacionResponse:
    """
    WHY: genera el link mágico de la cotización y lo envía al cliente por
    WhatsApp de inmediato. Solo aplica a órdenes en 'pendiente_aprobacion'
    con al menos una línea digitada (ver CotizacionService.generar_token).
    """
    try:
        token_obj = await CotizacionService.generar_token(db, orden_id)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

    url = f"{settings.FRONTEND_URL}/cotizacion/{token_obj.token}"

    orden = await CotizacionService.get_orden_con_cotizacion(db, orden_id)
    cliente = orden.cliente
    mensaje = (
        f"Hola {cliente.razon_social.split(' ')[0]}, ya está lista la cotización de tu "
        f"orden {orden.numero_orden}. Revísala y confírmanos qué servicios/repuestos "
        f"autorizas aquí: {url}\n\nEste link vence en 7 días."
    )
    try:
        await notification_service.send_custom_notification(
            phone_number=cliente.telefono, message=mensaje, notification_type="cotizacion_compartida",
        )
    except Exception:
        # WHY: no bloquear la generación del link si WhatsApp falla (ej. sin
        # credenciales en dev) — el asesor puede copiar el link manualmente.
        pass

    return CompartirCotizacionResponse(
        token=token_obj.token, url=url, fecha_expiracion=token_obj.fecha_expiracion,
    )


@router.post("/{orden_id}/cotizacion/nueva-version", response_model=CotizacionResumenOrden)
async def generar_nueva_version_cotizacion(
    orden_id: uuid.UUID,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> CotizacionResumenOrden:
    """
    RN-PREV-001 (auditoría CTI v2, alcance incremental): solo sobre una
    orden 'rechazada' — reabre a 'pendiente_aprobacion' para renegociar.
    Las líneas rechazadas quedan pendientes de nuevo; las ya aprobadas se
    mantienen. Después de esto, agregar/quitar líneas y compartir un nuevo
    link funciona igual que en la primera ronda.
    """
    try:
        orden = await CotizacionService.generar_nueva_version(db, orden_id)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

    return _orden_a_resumen(orden)
