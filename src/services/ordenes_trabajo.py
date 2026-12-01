"""
src/services/ordenes_trabajo.py

WHY: Servicio para operaciones de ordenes de trabajo del taller.
     Centraliza la logica de negocio de ordenes, lineas de detalle y totales.

Responsabilidad unica: operaciones de ordenes, estados y calculos de totales.
NO hace: validacion de schemas (usa Pydantic), definicion de endpoints.
"""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import and_, extract, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload, selectinload

from src.models.catalogos import Aseguradora, Perito
from src.models.clientes import Cliente
from src.models.diagnostico import ManoObraCotizada
from src.models.empleados import Empleado
from src.models.ordenes_trabajo import OrdenProducto, OrdenServicio, OrdenTrabajo
from src.models.productos import Producto
from src.models.recepcion import SintomaSolicitud
from src.models.servicios import Servicio
from src.models.terceros import Tercero, TipoRelacion, VehiculoTerceroRelacion
from src.models.vehiculos import Vehiculo
from src.schemas.common import PaginationParams
from src.schemas.ordenes_trabajo import (
    OrdenCreate,
    OrdenProductoAdd,
    OrdenServicioAdd,
    OrdenUpdate,
)
from src.services.constancia import ConstanciaService
from src.services.control_calidad import ControlCalidadService
from src.services.control_diagnostico import ControlDiagnosticoService

# WHY: Estados en los que una OS ya no cuenta como "activa" para RN-REC-017
#      (máx. 1 OS activa por vehículo) — coincide con los estados terminales.
ESTADOS_OS_INACTIVOS = {"cerrada", "cancelada"}

# WHY (auditoría CTI v2, RN-PRE-011/012): una vez que el cliente respondió
# (aprobada/rechazada) el presupuesto queda inmutable — cualquier cambio
# requiere una nueva versión (RN-PREV, ver CotizacionService.
# generar_nueva_version). Sin este guard, "nueva versión" no significaría
# nada: cualquiera podría seguir editando líneas directamente en cualquier
# estado.
ESTADOS_COTIZACION_EDITABLE = {"abierta", "en_diagnostico", "pendiente_aprobacion"}

# WHY: Transiciones validas de la maquina de estados para ordenes de trabajo,
#      siguiendo la tabla oficial de docs/CTI_Implementacion_Escenarios.md
#      (seccion 6 — responsables y transiciones permitidas por estado).
# NOTE (auditoría CTI v2, RN-PREV): "rechazada" -> "pendiente_aprobacion" es
#      nueva — reabre la orden para una nueva ronda de cotización cuando el
#      cliente rechazó y hay que renegociar (alcance incremental acordado:
#      NO se soporta reabrir desde 'aprobada'/'en_reparacion' — eso cubriría
#      el caso "el diagnóstico cambia de alcance a mitad de reparación",
#      fuera de este bloque).
TRANSICIONES_VALIDAS: dict[str, set[str]] = {
    "abierta": {"en_diagnostico", "cancelada"},
    "en_diagnostico": {"pendiente_aprobacion"},
    "pendiente_aprobacion": {"aprobada", "rechazada"},
    "aprobada": {"en_reparacion"},
    "rechazada": {"cerrada", "pendiente_aprobacion"},
    "en_reparacion": {"pendiente_repuestos", "control_calidad"},
    "pendiente_repuestos": {"en_reparacion"},
    "control_calidad": {"lista_entrega", "en_reparacion"},
    "lista_entrega": {"entregada"},
    "entregada": {"cerrada"},
    "cerrada": set(),  # Estado terminal
    "cancelada": set(),  # Estado terminal
}

# WHY: Estados en los que la orden aun requiere atencion del taller (excluye terminal).
ESTADOS_ACTIVOS = {
    "abierta",
    "en_diagnostico",
    "pendiente_aprobacion",
    "aprobada",
    "rechazada",
    "en_reparacion",
    "pendiente_repuestos",
    "control_calidad",
    "lista_entrega",
    "entregada",
}

# WHY: Tasa de impuesto por defecto (19% IVA Colombia)
TASA_IMPUESTO_DEFAULT = Decimal("0.19")


class OrdenTrabajoService:
    """
    WHY: Servicio que encapsula operaciones de ordenes de trabajo.
         Separar de endpoints facilita testing y reutilizacion.
    """

    @staticmethod
    async def _validar_diagnostico_confirmado_si_aplica(db: AsyncSession, orden: OrdenTrabajo) -> None:
        """
        WHY (Fase 5.4 CTI v2, RN-CDG-016 — alcance acordado con el usuario:
        se aplica la regla literal aunque cambie el flujo actual del
        taller): mientras la orden está 'en_diagnostico', no se puede
        tocar el presupuesto hasta que el Jefe de Taller confirme que el
        diagnóstico terminó (ver ControlDiagnosticoService.
        confirmar_finalizacion). No aplica en 'abierta' ni
        'pendiente_aprobacion' — ahí el gate ya lo cubre
        ESTADOS_COTIZACION_EDITABLE por otras razones.
        """
        if orden.estado != "en_diagnostico":
            return
        if not await ControlDiagnosticoService.esta_confirmado(db, orden.id):
            raise ValueError(
                "RN-CDG-016: el Jefe de Taller debe confirmar la finalización del "
                "diagnóstico antes de poder agregar conceptos al presupuesto"
            )

    @staticmethod
    async def get_by_id(db: AsyncSession, orden_id: uuid.UUID) -> OrdenTrabajo | None:
        """Obtener orden de trabajo por ID con todas las relaciones cargadas."""
        query = (
            select(OrdenTrabajo)
            .options(
                joinedload(OrdenTrabajo.cliente),
                joinedload(OrdenTrabajo.vehiculo).joinedload(Vehiculo.marca),
                joinedload(OrdenTrabajo.vehiculo).joinedload(Vehiculo.linea),
                joinedload(OrdenTrabajo.tecnico_asignado),
                joinedload(OrdenTrabajo.cita),
                selectinload(OrdenTrabajo.servicios).joinedload(OrdenServicio.servicio),
                selectinload(OrdenTrabajo.productos).joinedload(OrdenProducto.producto),
                selectinload(OrdenTrabajo.mano_obra_cotizada),
            )
            .where(
                OrdenTrabajo.id == orden_id,
                OrdenTrabajo.deleted_at.is_(None),
            )
        )
        result = await db.execute(query)
        return result.unique().scalar_one_or_none()

    @staticmethod
    async def get_by_numero(
        db: AsyncSession, numero_orden: str
    ) -> OrdenTrabajo | None:
        """Obtener orden de trabajo por numero de orden."""
        query = (
            select(OrdenTrabajo)
            .options(
                joinedload(OrdenTrabajo.cliente),
                joinedload(OrdenTrabajo.vehiculo).joinedload(Vehiculo.marca),
                joinedload(OrdenTrabajo.vehiculo).joinedload(Vehiculo.linea),
                joinedload(OrdenTrabajo.tecnico_asignado),
                selectinload(OrdenTrabajo.servicios).joinedload(OrdenServicio.servicio),
                selectinload(OrdenTrabajo.productos).joinedload(OrdenProducto.producto),
                selectinload(OrdenTrabajo.mano_obra_cotizada),
            )
            .where(
                OrdenTrabajo.numero_orden == numero_orden.upper(),
                OrdenTrabajo.deleted_at.is_(None),
            )
        )
        result = await db.execute(query)
        return result.unique().scalar_one_or_none()

    @staticmethod
    async def list_ordenes(
        db: AsyncSession,
        pagination: PaginationParams,
        estado: str | None = None,
        cliente_id: uuid.UUID | None = None,
        tecnico_id: uuid.UUID | None = None,
        vehiculo_id: uuid.UUID | None = None,
        q: str | None = None,
    ) -> tuple[Sequence[OrdenTrabajo], int]:
        """
        WHY: Listar ordenes de trabajo con filtros y paginacion.
             Retorna (ordenes, total) para construir metadata de paginacion.
             vehiculo_id: usado por la "hoja de vida" del vehiculo (historial).
             q: busqueda rapida por numero de orden, placa o nombre del
                cliente — mismo patron que VehiculoService.search_vehiculos
                (src/services/vehiculos.py), requiere join con Vehiculo/Cliente.
        """
        conditions = [OrdenTrabajo.deleted_at.is_(None)]
        if estado:
            conditions.append(OrdenTrabajo.estado == estado)
        if cliente_id:
            conditions.append(OrdenTrabajo.cliente_id == cliente_id)
        if tecnico_id:
            conditions.append(OrdenTrabajo.tecnico_id == tecnico_id)
        if vehiculo_id:
            conditions.append(OrdenTrabajo.vehiculo_id == vehiculo_id)
        if q:
            termino = f"%{q.strip().lower()}%"
            conditions.append(or_(
                func.lower(OrdenTrabajo.numero_orden).like(termino),
                func.lower(Vehiculo.patente).like(termino),
                func.lower(Cliente.razon_social).like(termino),
            ))

        where_clause = and_(*conditions)
        base = select(OrdenTrabajo)
        if q:
            base = base.join(Vehiculo, OrdenTrabajo.vehiculo_id == Vehiculo.id).join(
                Cliente, OrdenTrabajo.cliente_id == Cliente.id
            )

        count_query = select(func.count(OrdenTrabajo.id))
        if q:
            count_query = count_query.join(Vehiculo, OrdenTrabajo.vehiculo_id == Vehiculo.id).join(
                Cliente, OrdenTrabajo.cliente_id == Cliente.id
            )
        count_result = await db.execute(count_query.where(where_clause))
        total = count_result.scalar_one()

        offset = (pagination.page - 1) * pagination.per_page
        query = (
            base
            .options(joinedload(OrdenTrabajo.cliente), joinedload(OrdenTrabajo.vehiculo))
            .where(where_clause)
            .order_by(OrdenTrabajo.created_at.desc())
            .offset(offset)
            .limit(pagination.per_page)
        )
        result = await db.execute(query)
        ordenes = result.unique().scalars().all()

        return ordenes, total

    @staticmethod
    async def get_ordenes_activas(db: AsyncSession) -> Sequence[OrdenTrabajo]:
        """
        WHY: Obtener ordenes activas para la vista de trabajo del taller.
             Se consideran activas las que aun no llegan a cerrada ni cancelada.
        """
        query = (
            select(OrdenTrabajo)
            .options(
                joinedload(OrdenTrabajo.cliente),
                joinedload(OrdenTrabajo.vehiculo),
                joinedload(OrdenTrabajo.tecnico_asignado),
            )
            .where(
                OrdenTrabajo.deleted_at.is_(None),
                OrdenTrabajo.estado.in_(ESTADOS_ACTIVOS),
            )
            .order_by(OrdenTrabajo.created_at)
        )
        result = await db.execute(query)
        return result.unique().scalars().all()

    @staticmethod
    async def _generar_numero_orden(db: AsyncSession) -> str:
        """
        WHY: Generar numero de orden correlativo por ano.
             Formato: ORD-{anio}-{secuencial:04d}, por ejemplo ORD-2026-0001.
        """
        anio_actual = datetime.now(timezone.utc).year

        # Contar ordenes del ano actual para determinar el siguiente numero
        count_query = select(func.count(OrdenTrabajo.id)).where(
            extract("year", OrdenTrabajo.created_at) == anio_actual
        )
        count_result = await db.execute(count_query)
        total_anio = count_result.scalar_one()

        # WHY: +1 porque contamos las existentes y necesitamos el siguiente numero
        siguiente = total_anio + 1
        return f"ORD-{anio_actual}-{siguiente:04d}"

    @staticmethod
    async def create_orden(db: AsyncSession, orden_data: OrdenCreate) -> OrdenTrabajo:
        """
        WHY: Crear orden de trabajo (recepción — Fase 3 CTI). Valida cliente,
             vehiculo, asesor, aseguradora/terceros, RN-REC-017 (máx. 1 OS
             activa por vehículo) y crea atómicamente síntomas/operaciones
             solicitadas (RN-REC-013) y terceros asociados.
        """
        # RN-REC-001 a 007: cliente y vehiculo deben existir antes de continuar
        cliente_query = select(Cliente).where(
            Cliente.id == orden_data.cliente_id,
            Cliente.deleted_at.is_(None),
        )
        cliente_result = await db.execute(cliente_query)
        if not cliente_result.scalar_one_or_none():
            raise ValueError(f"Cliente con id '{orden_data.cliente_id}' no encontrado")

        # WHY (QA Yasmin #38, ago 2026): ya no se exige que el vehiculo
        # pertenezca al mismo cliente de la orden — el propietario
        # registrado en el vehiculo (ver Vehiculo.propietario) puede ser
        # distinto de quien responde por el presupuesto (RN-REC del BDD
        # original asumia que coincidian siempre; QA #38 confirma que no).
        vehiculo_query = select(Vehiculo).where(
            Vehiculo.id == orden_data.vehiculo_id,
            Vehiculo.deleted_at.is_(None),
        )
        vehiculo_result = await db.execute(vehiculo_query)
        if not vehiculo_result.scalar_one_or_none():
            raise ValueError("El vehiculo no existe")

        asesor_query = select(Empleado).where(
            Empleado.id == orden_data.asesor_posventa_id,
            Empleado.deleted_at.is_(None),
        )
        asesor_result = await db.execute(asesor_query)
        if not asesor_result.scalar_one_or_none():
            raise ValueError(f"Asesor de posventa con id '{orden_data.asesor_posventa_id}' no encontrado")

        if orden_data.aseguradora_id is not None:
            aseguradora_result = await db.execute(
                select(Aseguradora).where(Aseguradora.id == orden_data.aseguradora_id)
            )
            if not aseguradora_result.scalar_one_or_none():
                raise ValueError(f"Aseguradora con id '{orden_data.aseguradora_id}' no encontrada")

        if orden_data.perito_id is not None:
            perito_result = await db.execute(
                select(Perito).where(Perito.id == orden_data.perito_id)
            )
            perito = perito_result.scalar_one_or_none()
            if not perito:
                raise ValueError(f"Perito con id '{orden_data.perito_id}' no encontrado")
            if perito.aseguradora_id != orden_data.aseguradora_id:
                raise ValueError("El perito seleccionado no pertenece a la aseguradora indicada")

        # RN-REC-017: no puede existir mas de una OS activa por vehiculo
        activa_query = select(func.count(OrdenTrabajo.id)).where(
            OrdenTrabajo.vehiculo_id == orden_data.vehiculo_id,
            OrdenTrabajo.deleted_at.is_(None),
            OrdenTrabajo.estado.notin_(ESTADOS_OS_INACTIVOS),
        )
        activa_result = await db.execute(activa_query)
        if activa_result.scalar_one() > 0:
            raise ValueError(
                "El vehiculo ya tiene una orden de servicio activa (RN-REC-017)"
            )

        numero_orden = await OrdenTrabajoService._generar_numero_orden(db)

        datos = orden_data.model_dump(exclude={"sintomas", "operaciones_solicitadas", "terceros"})
        orden = OrdenTrabajo(
            numero_orden=numero_orden,
            **datos,
        )
        db.add(orden)
        await db.flush()

        # RN-REC-013/014: crear sintomas y operaciones solicitadas atomicamente
        for item in orden_data.sintomas:
            db.add(SintomaSolicitud(
                orden_id=orden.id,
                descripcion_problema=item.descripcion,
                categoria=item.categoria,
                tipo_registro="sintoma",
            ))
        for item in orden_data.operaciones_solicitadas:
            db.add(SintomaSolicitud(
                orden_id=orden.id,
                descripcion_problema=item.descripcion,
                categoria=item.categoria,
                tipo_registro="operacion_solicitada",
            ))

        # Terceros — solo aplica si tipo_ingreso='siniestro' (validado en el schema)
        for tercero_data in orden_data.terceros:
            tipo_relacion_result = await db.execute(
                select(TipoRelacion).where(TipoRelacion.id == tercero_data.tipo_relacion_id)
            )
            if not tipo_relacion_result.scalar_one_or_none():
                raise ValueError(f"tipo_relacion_id '{tercero_data.tipo_relacion_id}' no existe")

            tercero = Tercero(
                nombre=tercero_data.nombre,
                documento_identidad=tercero_data.documento_identidad,
                telefono=tercero_data.telefono,
            )
            db.add(tercero)
            await db.flush()
            db.add(VehiculoTerceroRelacion(
                vehiculo_id=orden_data.vehiculo_id,
                tercero_id=tercero.id,
                tipo_relacion_id=tercero_data.tipo_relacion_id,
            ))

        await db.flush()
        await db.refresh(orden)
        return orden

    @staticmethod
    async def update_orden(
        db: AsyncSession,
        orden_id: uuid.UUID,
        orden_data: OrdenUpdate,
    ) -> OrdenTrabajo | None:
        """Actualizar datos generales de una orden de trabajo."""
        orden = await OrdenTrabajoService.get_by_id(db, orden_id)
        if not orden:
            return None

        for field, value in orden_data.model_dump(exclude_unset=True).items():
            setattr(orden, field, value)

        await db.flush()
        await db.refresh(orden)
        return orden

    @staticmethod
    async def cambiar_estado(
        db: AsyncSession,
        orden_id: uuid.UUID,
        nuevo_estado: str,
        observaciones: str | None = None,
    ) -> OrdenTrabajo | None:
        """
        WHY: Maquina de estados para ordenes de trabajo.
             Solo permite transiciones validas segun TRANSICIONES_VALIDAS.
        """
        orden = await OrdenTrabajoService.get_by_id(db, orden_id)
        if not orden:
            return None

        estados_destino = TRANSICIONES_VALIDAS.get(orden.estado, set())
        if nuevo_estado not in estados_destino:
            raise ValueError(
                f"No se puede cambiar de '{orden.estado}' a '{nuevo_estado}'. "
                f"Transiciones validas: {sorted(estados_destino) or 'ninguna (estado terminal)'}"
            )

        # WHY: RN-INS-001/005/007 (Fase 4 CTI) exigen tecnico asignado y prueba
        #      de ruta declarada antes de pasar a en_diagnostico. tecnico_id
        #      solo se asigna via DiagnosticoService.asignar_tecnico, asi que
        #      exigirlo aqui bloquea el atajo de saltar la inspeccion
        #      llamando directamente a este cambio de estado generico.
        if nuevo_estado == "en_diagnostico" and orden.tecnico_id is None:
            raise ValueError(
                "RN-INS-007: no se puede pasar a 'en_diagnostico' sin tecnico "
                "asignado. Use PUT /ordenes/{orden_id}/asignar (Inspeccion y Asignacion)."
            )

        # WHY (auditoría CTI v2, RN-PLA-014 — Fase 9, alcance incremental):
        # gate antes de "generar la Orden de Trabajo" — aquí modelada como
        # la transición 'aprobada' -> 'en_reparacion' (RN-PLA-022) — exige
        # que toda línea de mano de obra/servicio ya aprobada por el cliente
        # tenga ejecutor asignado. Solo aplica en esa transición puntual:
        # 'pendiente_repuestos' -> 'en_reparacion' no re-valida porque los
        # ejecutores ya quedaron fijos al pasar por 'aprobada' una vez
        # (líneas inmutables tras respuesta del cliente, ver
        # ESTADOS_COTIZACION_EDITABLE).
        if orden.estado == "aprobada" and nuevo_estado == "en_reparacion":
            lineas_sin_ejecutor = [
                m for m in orden.mano_obra_cotizada
                if m.aprobado_cliente and m.ejecutor_id is None
            ] + [
                s for s in orden.servicios
                if s.aprobado_cliente and s.ejecutor_id is None
            ]
            if lineas_sin_ejecutor:
                raise ValueError(
                    "RN-PLA-014: todos los conceptos aprobados (mano de obra/servicios) "
                    "deben tener ejecutor asignado antes de generar la Orden de Trabajo"
                )

        # WHY (Fase 12 CTI v2 — alcance acordado con el usuario, el insumo NO
        # define criterios de aprobación de Control de Calidad todavía):
        # reutiliza el campo `requiere_retrabajo` que ya existía sin efecto
        # en el formulario — exige que exista un registro de Control de
        # Calidad para la orden y que requiere_retrabajo sea explícitamente
        # False (None/sin evaluar también bloquea) antes de poder avanzar a
        # 'lista_entrega'. No valida ítem por ítem los ~62 conceptos del
        # checklist — ese nivel de detalle no tiene regla de negocio definida.
        if orden.estado == "control_calidad" and nuevo_estado == "lista_entrega":
            control_calidad = await ControlCalidadService.get_control_calidad(db, orden_id)
            if not control_calidad or control_calidad.requiere_retrabajo is not False:
                raise ValueError(
                    "No se puede pasar a 'lista_entrega' sin un Control de Calidad "
                    "registrado con 'requiere_retrabajo' en No (Fase 12, alcance acordado)"
                )

        # WHY (Fase 12 CTI v2 — alcance acordado con el usuario): exige que
        # exista una Constancia de Reparación registrada antes de marcar la
        # orden como entregada — ya existía el documento (firmable, con
        # checklist de inspección e información de retiro), solo faltaba
        # este gate.
        if nuevo_estado == "entregada":
            constancia = await ConstanciaService.get_constancia(db, orden_id)
            if not constancia:
                raise ValueError(
                    "No se puede marcar la orden como 'entregada' sin una Constancia de "
                    "Reparación registrada (Fase 12, alcance acordado)"
                )

        orden.estado = nuevo_estado

        # WHY: Registrar fechas especiales segun el estado al que se transiciona
        #      (tabla de estados oficial, seccion 6 del CTI).
        ahora = datetime.now(timezone.utc)
        if nuevo_estado == "en_reparacion" and not orden.fecha_inicio:
            orden.fecha_inicio = ahora
        elif nuevo_estado == "lista_entrega":
            orden.fecha_completada = ahora
        elif nuevo_estado == "entregada":
            orden.fecha_entrega = ahora

        # WHY: bloqueo_trabajo (M7) congela movimientos fisicos mientras faltan
        #      repuestos; se libera automaticamente al retomar la reparacion.
        if nuevo_estado == "pendiente_repuestos":
            orden.bloqueo_trabajo = True
        elif nuevo_estado == "en_reparacion":
            orden.bloqueo_trabajo = False

        # WHY (Fase 5.4 CTI v2, RN-CDG-001): el control de tiempo del
        # diagnóstico arranca automáticamente al entrar a 'en_diagnostico'.
        if nuevo_estado == "en_diagnostico":
            await ControlDiagnosticoService.iniciar_control(db, orden_id)

        if observaciones:
            # WHY: Agregar las observaciones al campo de observaciones del tecnico
            if orden.observaciones_tecnico:
                orden.observaciones_tecnico = f"{orden.observaciones_tecnico}\n{observaciones}"
            else:
                orden.observaciones_tecnico = observaciones

        await db.flush()
        await db.refresh(orden)
        return orden

    @staticmethod
    async def agregar_servicio(
        db: AsyncSession,
        orden_id: uuid.UUID,
        servicio_data: OrdenServicioAdd,
    ) -> OrdenTrabajo | None:
        """
        WHY: Agregar un servicio a la orden y recalcular el total de mano de obra.
        """
        orden = await OrdenTrabajoService.get_by_id(db, orden_id)
        if not orden:
            return None
        if orden.estado not in ESTADOS_COTIZACION_EDITABLE:
            raise ValueError(
                f"No se puede modificar el presupuesto de una orden en estado "
                f"'{orden.estado}' — genere una nueva versión (RN-PRE-011/012)"
            )
        await OrdenTrabajoService._validar_diagnostico_confirmado_si_aplica(db, orden)

        # Obtener el servicio para conocer su precio
        servicio_query = select(Servicio).where(
            Servicio.id == servicio_data.servicio_id,
            Servicio.deleted_at.is_(None),
            Servicio.activo.is_(True),
        )
        servicio_result = await db.execute(servicio_query)
        servicio = servicio_result.scalar_one_or_none()
        if not servicio:
            raise ValueError(
                f"Servicio con id '{servicio_data.servicio_id}' no encontrado o no disponible"
            )

        orden_servicio = OrdenServicio(
            orden_id=orden_id,
            servicio_id=servicio_data.servicio_id,
            cantidad=servicio_data.cantidad,
            precio_unitario=servicio.precio_mano_obra,
            descuento_porcentaje=servicio_data.descuento_porcentaje,
            tiempo_estimado=servicio.tiempo_estimado_horas,
            version=orden.version_cotizacion,
        )
        db.add(orden_servicio)
        await db.flush()
        # WHY: sin esto, "orden.servicios" queda congelado en el estado
        # (vacio) con el que se cargo arriba — selectinload no recarga una
        # coleccion ya poblada en el identity map (ver
        # feedback_selectinload_refresh_staleness).
        db.expire(orden, ["servicios"])

        # Recalcular totales de la orden
        await OrdenTrabajoService.calcular_totales(db, orden_id)
        return await OrdenTrabajoService.get_by_id(db, orden_id)

    @staticmethod
    async def agregar_producto(
        db: AsyncSession,
        orden_id: uuid.UUID,
        producto_data: OrdenProductoAdd,
    ) -> OrdenTrabajo | None:
        """
        WHY: Agregar un repuesto al presupuesto de la orden (M3 — Presupuesto y
             Repuestos). Reserva stock logicamente (stock_reservado) en vez de
             descontar stock_actual: la salida fisica real queda para el
             despacho de inventario (M5, aun no construido). Controla que haya
             stock_disponible (= stock_actual - stock_reservado) suficiente.
        """
        orden = await OrdenTrabajoService.get_by_id(db, orden_id)
        if not orden:
            return None
        if orden.estado not in ESTADOS_COTIZACION_EDITABLE:
            raise ValueError(
                f"No se puede modificar el presupuesto de una orden en estado "
                f"'{orden.estado}' — genere una nueva versión (RN-PRE-011/012)"
            )
        await OrdenTrabajoService._validar_diagnostico_confirmado_si_aplica(db, orden)

        # Obtener el producto para conocer su precio y stock
        producto_query = select(Producto).where(
            Producto.id == producto_data.producto_id,
            Producto.deleted_at.is_(None),
        )
        producto_result = await db.execute(producto_query)
        producto = producto_result.scalar_one_or_none()
        if not producto:
            raise ValueError(
                f"Producto con id '{producto_data.producto_id}' no encontrado"
            )

        # WHY: Verificar stock disponible solo si el producto controla stock
        if producto.control_stock:
            cantidad_int = int(producto_data.cantidad)
            if producto.stock_disponible < cantidad_int:
                raise ValueError(
                    f"Stock insuficiente para '{producto.descripcion}'. "
                    f"Disponible: {producto.stock_disponible}, solicitado: {cantidad_int}"
                )
            # Reservar stock (no descuenta stock_actual; eso ocurre en el despacho, M5)
            producto.stock_reservado += cantidad_int

        orden_producto = OrdenProducto(
            orden_id=orden_id,
            producto_id=producto_data.producto_id,
            cantidad=producto_data.cantidad,
            precio_unitario=producto.precio_venta,
            costo_unitario=producto.precio_compra,
            descuento_porcentaje=producto_data.descuento_porcentaje,
            reservado=True,
            version=orden.version_cotizacion,
        )
        db.add(orden_producto)
        await db.flush()
        # WHY: ver nota equivalente en agregar_servicio — evita que
        # "orden.productos" quede congelado vacio en el identity map.
        db.expire(orden, ["productos"])

        # Recalcular totales de la orden
        await OrdenTrabajoService.calcular_totales(db, orden_id)
        return await OrdenTrabajoService.get_by_id(db, orden_id)

    @staticmethod
    async def quitar_producto(
        db: AsyncSession,
        orden_id: uuid.UUID,
        orden_producto_id: uuid.UUID,
    ) -> OrdenTrabajo | None:
        """
        WHY: Quitar un repuesto del presupuesto de la orden, sin importar si
             se agregó manualmente o vino de aplicar un paquete de servicio
             (OrdenProducto no distingue origen — un paquete solo agrega la
             misma fila que "Agregar repuesto" manual). Libera stock_reservado
             si estaba reservado (espejo de agregar_producto).
        """
        orden = await OrdenTrabajoService.get_by_id(db, orden_id)
        if not orden:
            return None
        if orden.estado not in ESTADOS_COTIZACION_EDITABLE:
            raise ValueError(
                f"No se puede modificar el presupuesto de una orden en estado "
                f"'{orden.estado}' — genere una nueva versión (RN-PRE-011/012)"
            )
        await OrdenTrabajoService._validar_diagnostico_confirmado_si_aplica(db, orden)

        producto_query = select(OrdenProducto).where(
            OrdenProducto.id == orden_producto_id,
            OrdenProducto.orden_id == orden_id,
        )
        producto_result = await db.execute(producto_query)
        orden_producto = producto_result.scalar_one_or_none()
        if not orden_producto:
            raise ValueError(f"Repuesto '{orden_producto_id}' no encontrado en esta orden")

        if orden_producto.despachado:
            raise ValueError(
                "No se puede quitar un repuesto ya despachado del inventario"
            )

        if orden_producto.reservado:
            producto_result = await db.execute(
                select(Producto).where(Producto.id == orden_producto.producto_id)
            )
            producto = producto_result.scalar_one_or_none()
            if producto and producto.control_stock:
                cantidad_int = int(orden_producto.cantidad)
                producto.stock_reservado = max(0, producto.stock_reservado - cantidad_int)

        await db.delete(orden_producto)
        await db.flush()
        db.expire(orden, ["productos"])

        await OrdenTrabajoService.calcular_totales(db, orden_id)
        return await OrdenTrabajoService.get_by_id(db, orden_id)

    @staticmethod
    async def calcular_totales(db: AsyncSession, orden_id: uuid.UUID) -> OrdenTrabajo | None:
        """
        WHY: Recalcular totales de la orden sumando subtotales de servicios y productos.
             Se llama despues de agregar o modificar cualquier linea de detalle.
        """
        orden = await OrdenTrabajoService.get_by_id(db, orden_id)
        if not orden:
            return None

        # Calcular total de mano de obra desde servicios (catalogo Servicio, M1)
        # + mano de obra cotizada libre (M2 diagnostico / paquetes de servicio,
        # que no pasa por el catalogo Servicio y por eso no aparecia en el total)
        total_mano_obra = sum(
            (s.cantidad * s.precio_unitario * (1 - s.descuento_porcentaje / 100))
            for s in orden.servicios
        ) + sum(m.valor_final_aplicado for m in orden.mano_obra_cotizada)

        # Calcular total de repuestos desde productos
        total_repuestos = sum(
            (p.cantidad * p.precio_unitario * (1 - p.descuento_porcentaje / 100))
            for p in orden.productos
        )

        # WHY: Impuestos se aplican sobre el total de repuestos (mano de obra normalmente exenta)
        total_impuestos = total_repuestos * TASA_IMPUESTO_DEFAULT

        orden.total_mano_obra = Decimal(str(total_mano_obra)).quantize(Decimal("0.01"))
        orden.total_repuestos = Decimal(str(total_repuestos)).quantize(Decimal("0.01"))
        orden.total_impuestos = Decimal(str(total_impuestos)).quantize(Decimal("0.01"))

        await db.flush()
        # WHY: refresh dirigido solo a las columnas mutadas — un db.refresh(orden)
        # sin attribute_names expira las relaciones eager-cargadas (servicios,
        # productos, mano_obra_cotizada) y provoca MissingGreenlet o colecciones
        # vacías en el próximo acceso async (ver feedback_selectinload_refresh_staleness).
        await db.refresh(
            orden, attribute_names=["total_mano_obra", "total_repuestos", "total_impuestos", "updated_at"]
        )
        return orden

    @staticmethod
    async def autorizar_orden(db: AsyncSession, orden_id: uuid.UUID) -> OrdenTrabajo | None:
        """
        WHY: Registrar que el cliente autorizo el trabajo a realizar.
             Cambia requiere_autorizacion a autorizada_cliente=True.
        """
        orden = await OrdenTrabajoService.get_by_id(db, orden_id)
        if not orden:
            return None

        orden.autorizada_cliente = True
        orden.fecha_autorizacion = datetime.now(timezone.utc)

        # WHY: Si estaba pendiente de aprobacion, el cliente aprobo la cotizacion
        if orden.estado == "pendiente_aprobacion":
            orden.estado = "aprobada"

        await db.flush()
        await db.refresh(orden)
        return orden

    @staticmethod
    async def consolidar_presupuesto(db: AsyncSession, orden_id: uuid.UUID) -> OrdenTrabajo | None:
        """
        WHY: M3 — marca que el presupuesto (mano de obra digitada por el asesor
             + repuestos validados por el jefe de repuestos) esta listo para
             presentar al cliente. No es un estado nuevo de la maquina oficial
             CTI: la orden sigue en 'en_diagnostico' hasta que el tecnico
             finalice el diagnostico y la transicione a 'pendiente_aprobacion'.
        """
        orden = await OrdenTrabajoService.get_by_id(db, orden_id)
        if not orden:
            return None

        if orden.estado != "en_diagnostico":
            raise ValueError(
                f"Solo se puede consolidar el presupuesto en 'en_diagnostico' "
                f"(estado actual: '{orden.estado}')"
            )

        mano_obra_result = await db.execute(
            select(func.count(ManoObraCotizada.id)).where(ManoObraCotizada.orden_id == orden_id)
        )
        productos_result = await db.execute(
            select(func.count(OrdenProducto.id)).where(OrdenProducto.orden_id == orden_id)
        )
        if mano_obra_result.scalar_one() == 0 and productos_result.scalar_one() == 0:
            raise ValueError(
                "No se puede consolidar un presupuesto vacio: agregue mano de "
                "obra o repuestos antes de consolidar"
            )

        orden.presupuesto_consolidado = True
        await db.flush()
        await db.refresh(orden)
        return orden

    @staticmethod
    async def delete_orden(db: AsyncSession, orden_id: uuid.UUID) -> bool:
        """
        WHY: Soft delete de orden de trabajo.
             No eliminar físicamente para mantener historial financiero.
        """
        orden = await OrdenTrabajoService.get_by_id(db, orden_id)
        if not orden:
            return False
        from datetime import datetime, timezone
        orden.deleted_at = datetime.now(timezone.utc)
        await db.flush()
        return True
