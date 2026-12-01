"""
src/services/diagnostico.py

WHY: Lógica de negocio del Módulo 2 — Diagnóstico Físico y Costeo de Taller.
     Centraliza asignación de técnico, consulta del tempario y registro de
     mano de obra cotizada, separadas del endpoint para testing y reutilización.

Responsabilidad única: operaciones transaccionales de diagnóstico y costeo.
NO hace: validación de schemas, definición de endpoints, presupuesto de repuestos.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.diagnostico import CatalogoTempario, ManoObraCotizada, PruebaRuta
from src.models.empleados import Empleado
from src.models.ordenes_trabajo import OrdenTrabajo
from src.schemas.diagnostico import (
    AsignacionTecnicoRequest,
    InspeccionRequest,
    ManoObraCotizadaCreate,
    PruebaRutaFinalizar,
    PruebaRutaIniciar,
)
from src.services.ordenes_trabajo import ESTADOS_COTIZACION_EDITABLE, OrdenTrabajoService
from src.services.recepcion import RecepcionService


class DiagnosticoService:
    """
    WHY: Servicio que encapsula las operaciones de diagnóstico y costeo (M2).
         Separar de endpoints facilita pruebas unitarias sin HTTP.
    """

    @staticmethod
    async def get_orden_activa(db: AsyncSession, orden_id: uuid.UUID) -> OrdenTrabajo | None:
        """Obtener orden verificando que exista y no esté eliminada."""
        query = select(OrdenTrabajo).where(
            OrdenTrabajo.id == orden_id,
            OrdenTrabajo.deleted_at.is_(None)
        )
        result = await db.execute(query)
        return result.scalar_one_or_none()

    # ── Inspección (Jefe Taller) ────────────────────────────────────────────

    @staticmethod
    async def inspeccionar(
        db: AsyncSession,
        orden_id: uuid.UUID,
        data: InspeccionRequest,
    ) -> OrdenTrabajo | None:
        """
        WHY (auditoría CTI v2, RN-INS/AST): separado de asignar_tecnico —
        antes fusionados en una sola llamada. La orden permanece 'abierta'
        tras inspeccionar; si requiere_prueba_ruta=True, debe registrarse
        una prueba de ruta finalizada antes de poder asignar técnico
        (RN-INS-007/008, ver asignar_tecnico).
        """
        orden = await DiagnosticoService.get_orden_activa(db, orden_id)
        if not orden:
            return None

        if orden.estado != "abierta":
            raise ValueError(
                f"RN-INS-001: solo se puede inspeccionar una orden en estado "
                f"'abierta' (estado actual: '{orden.estado}')"
            )
        if orden.fecha_inspeccion is not None:
            raise ValueError("Esta orden ya fue inspeccionada")

        # WHY (auditoría CTI v2, RN-INV-001/008): si la recepción marcó el
        # inventario de ingreso como obligatorio, no se puede avanzar a
        # inspección hasta que quede finalizado (firmas de asesor y
        # cliente, ver RecepcionService.finalizar_inventario).
        if orden.requiere_inventario_ingreso:
            inventario = await RecepcionService.get_inventario(db, orden_id)
            if not inventario or not inventario.finalizado:
                raise ValueError(
                    "Esta orden requiere finalizar el inventario de ingreso antes de "
                    "inspeccionar (RN-INV-008)"
                )

        if data.jefe_taller_id is not None:
            jefe_result = await db.execute(
                select(Empleado).where(
                    Empleado.id == data.jefe_taller_id,
                    Empleado.deleted_at.is_(None),
                )
            )
            jefe = jefe_result.scalar_one_or_none()
            if not jefe:
                raise ValueError(f"Jefe de taller con id '{data.jefe_taller_id}' no encontrado")
            if not jefe.activo:
                raise ValueError(
                    f"El jefe de taller '{jefe.nombre_completo}' está inactivo (RN-AST-003)"
                )
            orden.jefe_taller_id = data.jefe_taller_id

        orden.requiere_prueba_ruta = data.requiere_prueba_ruta
        orden.fecha_inspeccion = datetime.now(timezone.utc)
        if data.observaciones_inspeccion:
            # WHY: mismo criterio de acumulación que OrdenTrabajoService.cambiar_estado
            if orden.observaciones_tecnico:
                orden.observaciones_tecnico = f"{orden.observaciones_tecnico}\n{data.observaciones_inspeccion}"
            else:
                orden.observaciones_tecnico = data.observaciones_inspeccion

        await db.flush()
        await db.refresh(orden)
        return orden

    # ── Asignación de Técnico Responsable (RN-AST-001 a 011) ────────────────

    @staticmethod
    async def asignar_tecnico(
        db: AsyncSession,
        orden_id: uuid.UUID,
        data: AsignacionTecnicoRequest,
    ) -> OrdenTrabajo | None:
        """
        WHY: solo procede tras inspeccionar() — y si la inspección marcó
        requiere_prueba_ruta=True, exige que ya exista una prueba de ruta
        finalizada para esta orden (RN-INS-007/008/AST-002).
        """
        orden = await DiagnosticoService.get_orden_activa(db, orden_id)
        if not orden:
            return None

        if orden.estado != "abierta":
            raise ValueError(
                f"RN-AST-002: solo se puede asignar técnico a una orden en estado "
                f"'abierta' (estado actual: '{orden.estado}')"
            )
        if orden.fecha_inspeccion is None:
            raise ValueError(
                "Debe completarse la inspección antes de asignar técnico (RN-INS-001)"
            )
        if orden.requiere_prueba_ruta:
            pruebas = await DiagnosticoService.listar_pruebas_ruta(db, orden_id)
            if not any(p.finalizada for p in pruebas):
                raise ValueError(
                    "La inspección marcó que esta orden requiere prueba de ruta — debe "
                    "finalizarse antes de asignar técnico (RN-INS-007/008)"
                )

        tecnico_result = await db.execute(
            select(Empleado).where(
                Empleado.id == data.tecnico_id,
                Empleado.deleted_at.is_(None),
            )
        )
        tecnico = tecnico_result.scalar_one_or_none()
        if not tecnico:
            raise ValueError(f"Técnico con id '{data.tecnico_id}' no encontrado")
        # WHY (auditoría CTI v2, RN-AST-003/004): no se puede asignar como
        # responsable a un empleado dado de baja (activo=False) — antes solo
        # se validaba que no estuviera soft-deleted, un empleado inactivo
        # pero no eliminado igual podía quedar como técnico responsable.
        if not tecnico.activo:
            raise ValueError(
                f"El técnico '{tecnico.nombre_completo}' está inactivo — "
                f"no puede asignarse como responsable (RN-AST-003)"
            )

        orden.tecnico_id = data.tecnico_id
        await db.flush()

        # RN-AST-008: al confirmar la asignación, la orden transiciona a
        # en_diagnostico (tabla oficial CTI, sección 6).
        orden = await OrdenTrabajoService.cambiar_estado(db, orden_id, "en_diagnostico")
        return orden

    # ── Catálogo de Tempario ────────────────────────────────────────────────

    @staticmethod
    async def listar_tempario(
        db: AsyncSession,
        solo_activos: bool = True,
    ) -> list[CatalogoTempario]:
        """Listar operaciones del catálogo de tempario."""
        query = select(CatalogoTempario).where(CatalogoTempario.deleted_at.is_(None))
        if solo_activos:
            query = query.where(CatalogoTempario.activo.is_(True))
        query = query.order_by(CatalogoTempario.nombre_operacion)
        result = await db.execute(query)
        return list(result.scalars().all())

    # ── Mano de Obra Cotizada ───────────────────────────────────────────────

    @staticmethod
    async def agregar_mano_obra(
        db: AsyncSession,
        orden_id: uuid.UUID,
        data: ManoObraCotizadaCreate,
    ) -> ManoObraCotizada:
        """
        WHY: Registrar mano de obra costeada por el jefe de taller. Si viene
             de una operación del tempario, guarda el valor_sugerido original
             para trazabilidad aunque el jefe de taller lo sobrescriba.
        """
        orden = await DiagnosticoService.get_orden_activa(db, orden_id)
        if orden is not None and orden.estado not in ESTADOS_COTIZACION_EDITABLE:
            raise ValueError(
                f"No se puede modificar el presupuesto de una orden en estado "
                f"'{orden.estado}' — genere una nueva versión (RN-PRE-011/012)"
            )
        if orden is not None:
            await OrdenTrabajoService._validar_diagnostico_confirmado_si_aplica(db, orden)

        valor_sugerido = None
        if data.operacion_id is not None:
            operacion_query = select(CatalogoTempario).where(
                CatalogoTempario.id == data.operacion_id,
                CatalogoTempario.deleted_at.is_(None),
            )
            operacion_result = await db.execute(operacion_query)
            operacion = operacion_result.scalar_one_or_none()
            if not operacion:
                raise ValueError(
                    f"Operación de tempario '{data.operacion_id}' no encontrada"
                )
            valor_sugerido = operacion.valor_estandar

        mano_obra = ManoObraCotizada(
            orden_id=orden_id,
            operacion_id=data.operacion_id,
            descripcion=data.descripcion,
            valor_sugerido=valor_sugerido,
            valor_final_aplicado=data.valor_final_aplicado,
            tiempo_horas=data.tiempo_horas,
            cotizado_por=data.cotizado_por,
            version=orden.version_cotizacion if orden is not None else 1,
        )
        db.add(mano_obra)
        await db.flush()
        await db.refresh(mano_obra)

        # WHY: mantener orden.total_mano_obra consistente — sin esto, la
        # mano de obra libre (paquetes, diagnostico) no se reflejaba en el
        # total de la orden ni en la seccion "Servicios" del frontend.
        # db.expire evita que "orden.mano_obra_cotizada" quede congelado
        # vacio si algun caller (ej. aplicar_a_orden) ya la habia cargado
        # antes de este insert (ver feedback_selectinload_refresh_staleness).
        if orden is not None:
            db.expire(orden, ["mano_obra_cotizada"])
        await OrdenTrabajoService.calcular_totales(db, orden_id)
        return mano_obra

    @staticmethod
    async def listar_mano_obra(
        db: AsyncSession,
        orden_id: uuid.UUID,
    ) -> list[ManoObraCotizada]:
        """Listar mano de obra cotizada de una orden."""
        query = select(ManoObraCotizada).where(
            ManoObraCotizada.orden_id == orden_id
        ).order_by(ManoObraCotizada.created_at)
        result = await db.execute(query)
        return list(result.scalars().all())

    # ── Prueba de Ruta Inicial (Documento 5, RN-PRI-001 a 010) ───────────────

    @staticmethod
    async def iniciar_prueba_ruta(
        db: AsyncSession,
        orden_id: uuid.UUID,
        data: PruebaRutaIniciar,
    ) -> PruebaRuta:
        """
        WHY: a diferencia de InventarioRecepcion (1-a-1), una orden puede
        tener varias pruebas de ruta (ej. si hay que repetirla) — cada
        registro es append-only, no se reemplaza el anterior. RN-PRI-005:
        solo procede sobre una orden 'Abierta'.
        """
        orden = await DiagnosticoService.get_orden_activa(db, orden_id)
        if not orden:
            raise ValueError(f"Orden '{orden_id}' no encontrada")
        if orden.estado != "abierta":
            raise ValueError(
                f"RN-PRI-005: solo se puede iniciar una prueba de ruta sobre una orden "
                f"'Abierta' (estado actual: '{orden.estado}')"
            )

        prueba = PruebaRuta(
            orden_id=orden_id,
            tipo="inicial",
            fecha_hora_inicial=datetime.now(timezone.utc),
            km_inicial=data.km_inicial,
            combustible_inicial=data.combustible_inicial,
            realizado_por=data.realizado_por,
        )
        db.add(prueba)
        await db.flush()
        await db.refresh(prueba)
        return prueba

    @staticmethod
    async def finalizar_prueba_ruta(
        db: AsyncSession,
        orden_id: uuid.UUID,
        prueba_id: uuid.UUID,
        data: PruebaRutaFinalizar,
    ) -> PruebaRuta:
        """RN-PRI-009: una vez finalizada, la prueba queda inmutable."""
        result = await db.execute(
            select(PruebaRuta).where(PruebaRuta.id == prueba_id, PruebaRuta.orden_id == orden_id)
        )
        prueba = result.scalar_one_or_none()
        if not prueba:
            raise ValueError(f"Prueba de ruta '{prueba_id}' no encontrada para esta orden")
        if prueba.finalizada:
            raise ValueError("Esta prueba de ruta ya fue finalizada — no puede modificarse (RN-PRI-009)")

        prueba.fecha_hora_final = datetime.now(timezone.utc)
        prueba.km_final = data.km_final
        prueba.combustible_final = data.combustible_final
        prueba.terreno = data.terreno
        prueba.en_presencia_cliente = data.en_presencia_cliente
        prueba.nombre_acompanante = data.nombre_acompanante
        prueba.observaciones = data.observaciones
        prueba.finalizada = True
        await db.flush()
        await db.refresh(prueba)
        return prueba

    @staticmethod
    async def listar_pruebas_ruta(
        db: AsyncSession,
        orden_id: uuid.UUID,
    ) -> list[PruebaRuta]:
        """Listar pruebas de ruta de una orden (la más reciente al final)."""
        query = select(PruebaRuta).where(
            PruebaRuta.orden_id == orden_id
        ).order_by(PruebaRuta.created_at)
        result = await db.execute(query)
        return list(result.scalars().all())
