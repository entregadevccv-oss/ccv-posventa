"""
src/services/cotizacion.py

WHY: Módulo de cotización — genera el link mágico de acceso, arma la vista
     pública (sin datos internos) y aplica las aprobaciones por línea que
     el cliente envía. Reutiliza ManoObraCotizada/OrdenProducto (M3) en vez
     de duplicar el presupuesto en tablas nuevas — decisión confirmada.

Responsabilidad única: ciclo de vida del token de acceso y aplicación de
aprobaciones. NO hace: digitación de presupuesto (eso es
OrdenTrabajoService.agregar_producto / diagnóstico.py agregar mano de
obra), envío de notificaciones (ver services/notifications.py).
"""

from __future__ import annotations

import secrets
import uuid
from collections.abc import Sequence
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload, selectinload

from src.models.cotizacion import TokenAccesoCliente
from src.models.ordenes_trabajo import OrdenProducto, OrdenServicio, OrdenTrabajo
from src.models.vehiculos import Vehiculo
from src.schemas.cotizacion import (
    CotizacionLineaManoObra,
    CotizacionLineaProducto,
    CotizacionLineaServicio,
    CotizacionPublica,
    LineaAprobacion,
)
from src.services.ordenes_trabajo import OrdenTrabajoService

TOKEN_DIAS_VALIDEZ_DEFAULT = 7


class CotizacionService:
    """WHY: encapsula el ciclo de vida del link mágico y la aprobación por línea."""

    @staticmethod
    async def get_orden_con_cotizacion(db: AsyncSession, orden_id: uuid.UUID) -> OrdenTrabajo | None:
        """
        WHY: OrdenTrabajoService.get_by_id NO trae mano_obra_cotizada
        eager-loaded (no lo necesitaba hasta ahora) — tocarla tras ese
        get_by_id revienta con MissingGreenlet en contexto async. Query
        dedicada con exactamente lo que este módulo necesita.
        """
        query = (
            select(OrdenTrabajo)
            .options(
                joinedload(OrdenTrabajo.cliente),
                joinedload(OrdenTrabajo.vehiculo).joinedload(Vehiculo.marca),
                joinedload(OrdenTrabajo.vehiculo).joinedload(Vehiculo.linea),
                selectinload(OrdenTrabajo.mano_obra_cotizada),
                selectinload(OrdenTrabajo.servicios).joinedload(OrdenServicio.servicio),
                selectinload(OrdenTrabajo.productos).joinedload(OrdenProducto.producto),
            )
            .where(OrdenTrabajo.id == orden_id, OrdenTrabajo.deleted_at.is_(None))
        )
        result = await db.execute(query)
        return result.unique().scalar_one_or_none()

    @staticmethod
    async def generar_token(
        db: AsyncSession, orden_id: uuid.UUID, dias_validez: int = TOKEN_DIAS_VALIDEZ_DEFAULT,
    ) -> TokenAccesoCliente:
        """
        WHY: crea el link mágico para compartir la cotización. Solo aplica
        a órdenes en 'pendiente_aprobacion' (el estado oficial CTI donde el
        cliente debe decidir) con al menos una línea digitada.
        """
        orden = await CotizacionService.get_orden_con_cotizacion(db, orden_id)
        if not orden:
            raise ValueError(f"Orden con id '{orden_id}' no encontrada")
        if orden.estado != "pendiente_aprobacion":
            raise ValueError(
                f"Solo se puede compartir la cotización de una orden en "
                f"'pendiente_aprobacion' (estado actual: '{orden.estado}')"
            )
        if not orden.mano_obra_cotizada and not orden.servicios and not orden.productos:
            raise ValueError("No se puede compartir una cotización vacía")

        token_obj = TokenAccesoCliente(
            token=secrets.token_urlsafe(32),
            orden_id=orden_id,
            fecha_expiracion=datetime.now(timezone.utc) + timedelta(days=dias_validez),
        )
        db.add(token_obj)
        await db.flush()
        await db.refresh(token_obj)
        return token_obj

    @staticmethod
    async def _get_token_por_string(db: AsyncSession, token: str) -> TokenAccesoCliente | None:
        query = select(TokenAccesoCliente).where(TokenAccesoCliente.token == token)
        result = await db.execute(query)
        return result.scalar_one_or_none()

    @staticmethod
    async def get_token_vigente(db: AsyncSession, orden_id: uuid.UUID) -> TokenAccesoCliente | None:
        """
        WHY: para que la UI del asesor pueda mostrar el link ya compartido
        en vez de obligar a generar uno nuevo cada vez que se abre la
        orden — solo cuenta un token no confirmado y no expirado.
        """
        query = (
            select(TokenAccesoCliente)
            .where(
                TokenAccesoCliente.orden_id == orden_id,
                TokenAccesoCliente.fecha_confirmacion.is_(None),
            )
            .order_by(TokenAccesoCliente.created_at.desc())
        )
        result = await db.execute(query)
        for token_obj in result.scalars():
            if not CotizacionService._token_expirado(token_obj):
                return token_obj
        return None

    @staticmethod
    def _token_expirado(token_obj: TokenAccesoCliente) -> bool:
        ahora = datetime.now(timezone.utc)
        expiracion = (
            token_obj.fecha_expiracion.replace(tzinfo=timezone.utc)
            if token_obj.fecha_expiracion.tzinfo is None
            else token_obj.fecha_expiracion
        )
        return ahora >= expiracion

    @staticmethod
    async def obtener_cotizacion_publica(db: AsyncSession, token: str) -> CotizacionPublica:
        """
        WHY: vista de solo lectura para el portal público — sigue
        disponible aunque el cliente ya haya confirmado (para que pueda
        ver qué decidió), pero no si el link expiró por fecha.
        """
        token_obj = await CotizacionService._get_token_por_string(db, token)
        if not token_obj:
            raise ValueError("Este link no es válido")
        if CotizacionService._token_expirado(token_obj):
            raise ValueError("Este link ya expiró — contacta al taller para uno nuevo")

        orden = await CotizacionService.get_orden_con_cotizacion(db, token_obj.orden_id)
        if not orden:
            raise ValueError("Orden no encontrada")

        return CotizacionPublica(
            numero_orden=orden.numero_orden,
            cliente_nombre=orden.cliente.razon_social,
            vehiculo_descripcion=orden.vehiculo.descripcion_completa,
            motivo_ingreso=orden.motivo_ingreso,
            mano_obra=[
                CotizacionLineaManoObra(
                    id=m.id,
                    descripcion=m.descripcion or "Mano de obra",
                    valor_final_aplicado=m.valor_final_aplicado,
                    aprobado_cliente=m.aprobado_cliente,
                    version=m.version,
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
            ya_confirmada=token_obj.fecha_confirmacion is not None,
            fecha_expiracion=token_obj.fecha_expiracion,
        )

    @staticmethod
    async def confirmar_cotizacion(
        db: AsyncSession, token: str, aprobaciones: Sequence[LineaAprobacion],
    ) -> OrdenTrabajo:
        """
        WHY: aplica la decisión del cliente línea por línea. Si rechaza un
        repuesto, libera el stock_reservado (M3) de esa línea. Si aprueba
        al menos una línea, la orden pasa a 'aprobada' (reutiliza
        OrdenTrabajoService.autorizar_orden); si rechaza todo, pasa a
        'rechazada'. El token queda inutilizado tras esta llamada.
        """
        token_obj = await CotizacionService._get_token_por_string(db, token)
        if not token_obj:
            raise ValueError("Este link no es válido")
        if CotizacionService._token_expirado(token_obj):
            raise ValueError("Este link ya expiró — contacta al taller para uno nuevo")
        if token_obj.fecha_confirmacion is not None:
            raise ValueError("Esta cotización ya fue confirmada — contacta al taller si necesitas cambiar algo")

        orden = await CotizacionService.get_orden_con_cotizacion(db, token_obj.orden_id)
        if not orden:
            raise ValueError("Orden no encontrada")

        mano_obra_por_id = {m.id: m for m in orden.mano_obra_cotizada}
        servicios_por_id = {s.id: s for s in orden.servicios}
        productos_por_id = {p.id: p for p in orden.productos}

        # WHY: validar que la cotización cubra TODAS las líneas antes de
        # aplicar nada — evita dejar la orden a medio confirmar si el
        # cliente (o un bug del portal) manda una lista incompleta.
        ids_esperados = (
            {("mano_obra", m_id) for m_id in mano_obra_por_id}
            | {("servicio", s_id) for s_id in servicios_por_id}
            | {("producto", p_id) for p_id in productos_por_id}
        )
        ids_recibidos = {(a.tipo, a.id) for a in aprobaciones}
        if ids_recibidos != ids_esperados:
            raise ValueError("Debes responder por todas las líneas de la cotización, ni más ni menos")

        aprobados = 0
        rechazados = 0
        for linea in aprobaciones:
            if linea.tipo == "mano_obra":
                mano_obra_por_id[linea.id].aprobado_cliente = linea.aprobado
            elif linea.tipo == "servicio":
                servicios_por_id[linea.id].aprobado_cliente = linea.aprobado
            else:
                prod = productos_por_id[linea.id]
                prod.aprobado_cliente = linea.aprobado
                if not linea.aprobado and prod.reservado:
                    producto = prod.producto
                    if producto.control_stock:
                        cantidad_int = int(prod.cantidad)
                        producto.stock_reservado = max(0, producto.stock_reservado - cantidad_int)
                    prod.reservado = False

            if linea.aprobado:
                aprobados += 1
            else:
                rechazados += 1

        token_obj.fecha_confirmacion = datetime.now(timezone.utc)
        await db.flush()

        if aprobados > 0:
            await OrdenTrabajoService.autorizar_orden(db, orden.id)
        else:
            await OrdenTrabajoService.cambiar_estado(
                db, orden.id, "rechazada", observaciones="Cliente rechazó toda la cotización vía portal público"
            )

        return await CotizacionService.get_orden_con_cotizacion(db, orden.id)

    @staticmethod
    async def generar_nueva_version(db: AsyncSession, orden_id: uuid.UUID) -> OrdenTrabajo:
        """
        WHY (auditoría CTI v2, RN-PREV — Fase 8, alcance incremental):
        cubre el caso "el cliente rechazó y hay que renegociar" — la
        variante de mayor valor de Fase 8 sin reconstruir el módulo de
        cotización completo (responsables de pago múltiples quedó fuera de
        alcance, ver docs/CTI_Implementacion_Escenarios.md).

        NO cubre reabrir una orden ya 'aprobada'/'en_reparación' (ej. el
        diagnóstico cambia de alcance a mitad de reparación) — RN-PREV-001
        exige "siempre desde la última versión", pero ese caso requeriría
        tocar la máquina de estados de forma más profunda; queda fuera de
        este bloque incremental.

        RN-PREV-009/010: las líneas ya aprobadas se mantienen aprobadas
        (no se re-evalúan). RN-PREV-031: las rechazadas que se reincorporan
        quedan "Pendiente de Revisión" (aprobado_cliente=None) y se
        etiquetan con la nueva versión — el asesor puede seguir editando
        (agregar/quitar líneas) una vez la orden vuelve a
        'pendiente_aprobacion'.
        """
        orden = await CotizacionService.get_orden_con_cotizacion(db, orden_id)
        if not orden:
            raise ValueError(f"Orden con id '{orden_id}' no encontrada")
        if orden.estado != "rechazada":
            raise ValueError(
                f"Solo se puede generar una nueva versión de cotización sobre una "
                f"orden 'rechazada' (estado actual: '{orden.estado}') — RN-PREV-001"
            )

        nueva_version = orden.version_cotizacion + 1
        for mano_obra in orden.mano_obra_cotizada:
            if mano_obra.aprobado_cliente is False:
                mano_obra.aprobado_cliente = None
                mano_obra.version = nueva_version
        for servicio in orden.servicios:
            if servicio.aprobado_cliente is False:
                servicio.aprobado_cliente = None
                servicio.version = nueva_version
        for producto in orden.productos:
            if producto.aprobado_cliente is False:
                producto.aprobado_cliente = None
                producto.version = nueva_version

        orden.version_cotizacion = nueva_version
        await db.flush()

        await OrdenTrabajoService.cambiar_estado(db, orden_id, "pendiente_aprobacion")
        return await CotizacionService.get_orden_con_cotizacion(db, orden_id)
