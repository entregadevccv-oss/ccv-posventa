"""
tests/unit/test_services_diagnostico.py

WHY: Tests para el servicio de diagnóstico (M2) — asignación de técnico,
     catálogo de tempario y mano de obra cotizada.
"""

from __future__ import annotations

import uuid
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.catalogos import (
    ClaseVehiculo, Combustible, Ciudad, Color, Linea, Marca, Pais, TipoCarroceria,
    TipoIdentificacion, TipoPersona,
)
from src.models.clientes import Cliente
from src.models.diagnostico import CatalogoTempario
from src.models.empleados import Empleado
from src.models.ordenes_trabajo import OrdenTrabajo
from src.models.vehiculos import Vehiculo
from src.schemas.clientes import ClienteCreate
from src.schemas.diagnostico import (
    AsignacionTecnicoRequest,
    InspeccionRequest,
    ManoObraCotizadaCreate,
    PruebaRutaFinalizar,
    PruebaRutaIniciar,
)
from src.schemas.empleados import EmpleadoCreate
from src.schemas.ordenes_trabajo import OrdenCreate
from src.schemas.recepcion import InventarioRecepcionCreate, SintomaSolicitudCreate, SintomaSolicitudUpdate
from src.schemas.vehiculos import VehiculoCreate
from src.services.clientes import ClienteService
from src.services.diagnostico import DiagnosticoService
from src.services.empleados import EmpleadoService
from src.services.ordenes_trabajo import OrdenTrabajoService
from src.services.recepcion import RecepcionService
from src.services.vehiculos import VehiculoService


@pytest_asyncio.fixture
async def cliente(
    test_session: AsyncSession,
    tipo_persona_natural: TipoPersona,
    tipo_identificacion_cc: TipoIdentificacion,
    ciudad_test: Ciudad,
    pais_test: Pais,
) -> Cliente:
    data = ClienteCreate(
        tipo_persona_id=tipo_persona_natural.id,
        tipo_identificacion_id=tipo_identificacion_cc.id,
        numero_identificacion="33333333",
        razon_social="Cliente Test Diagnóstico",
        direccion="Calle 1 #2-3",
        pais_id=pais_test.id,
        departamento_id=ciudad_test.departamento_id,
        ciudad_id=ciudad_test.id,
        telefono="3002222222",
        email="diagnostico@test.com",
    )
    cliente, _ = await ClienteService.create_cliente(test_session, data)
    return cliente


@pytest_asyncio.fixture
async def vehiculo(
    test_session: AsyncSession,
    cliente: Cliente,
    marca_test: Marca,
    linea_test: Linea,
    color_test: Color,
    clase_vehiculo_test: ClaseVehiculo, tipo_carroceria_test: TipoCarroceria,
    combustible_test: Combustible,
) -> Vehiculo:
    data = VehiculoCreate(
        propietario_nombre=cliente.razon_social,
        propietario_cliente_id=cliente.id,
        patente="DIA123",
        vin="1HGCM82633A000002",
        motor="MTR-DIAG-001",
        marca_id=marca_test.id,
        linea_id=linea_test.id,
        color_id=color_test.id,
        año=2021,
        clase_vehiculo_id=clase_vehiculo_test.id,

        tipo_carroceria_id=tipo_carroceria_test.id,

        combustible_id=combustible_test.id,
        kilometraje=15000,
    )
    vehiculo, _ = await VehiculoService.create_vehiculo(test_session, data)
    return vehiculo


@pytest_asyncio.fixture
async def asesor(test_session: AsyncSession) -> Empleado:
    data = EmpleadoCreate(
        codigo_empleado="EMP-ASESOR-DIAG",
        cedula="98765433",
        nombre_completo="Asesor Test Diagnóstico",
        cargo="asesor posventa",
        fecha_ingreso=date(2024, 1, 1),
    )
    return await EmpleadoService.create_empleado(test_session, data)


@pytest_asyncio.fixture
async def orden(
    test_session: AsyncSession, cliente: Cliente, vehiculo: Vehiculo, asesor: Empleado
) -> OrdenTrabajo:
    data = OrdenCreate(
        cliente_id=cliente.id,
        vehiculo_id=vehiculo.id,
        asesor_posventa_id=asesor.id,
        motivo_ingreso="Ruido en suspensión delantera",
        kilometraje_ingreso=15000,
        fecha_vencimiento_soat=datetime.now(timezone.utc) + timedelta(days=180),
        fecha_vencimiento_tecnomecanica=datetime.now(timezone.utc) + timedelta(days=90),
        sintomas=[{"descripcion": "Ruido en suspensión delantera"}],
    )
    return await OrdenTrabajoService.create_orden(test_session, data)


@pytest_asyncio.fixture
async def tecnico(test_session: AsyncSession) -> Empleado:
    data = EmpleadoCreate(
        codigo_empleado="EMP-DIAG",
        cedula="99999999",
        nombre_completo="Técnico Test",
        cargo="tecnico mecanico",
        fecha_ingreso=date(2024, 1, 1),
    )
    return await EmpleadoService.create_empleado(test_session, data)


@pytest_asyncio.fixture
async def operacion_tempario(test_session: AsyncSession) -> CatalogoTempario:
    operacion = CatalogoTempario(
        codigo_operacion="OP-001",
        nombre_operacion="Cambio de amortiguadores",
        categoria="mecanica",
        valor_estandar=Decimal("150000"),
        tiempo_estandar_horas=Decimal("2.5"),
    )
    test_session.add(operacion)
    await test_session.flush()
    await test_session.refresh(operacion)
    return operacion


# ── Fase 5.1/5.3 CTI — Inspección y Asignación de Técnico (auditoría v2) ────
# WHY: separadas desde la auditoría CTI v2 (antes fusionadas en una sola
# llamada) — inspeccionar() deja la orden 'abierta'; asignar_tecnico() es un
# paso posterior que bloquea si requiere_prueba_ruta=True y no hay una
# prueba de ruta finalizada (RN-INS-007/008/AST-002).

async def _inspeccionar(
    test_session: AsyncSession, orden: OrdenTrabajo, *,
    requiere_prueba_ruta: bool = False, jefe_taller_id=None, observaciones=None,
) -> OrdenTrabajo:
    return await DiagnosticoService.inspeccionar(
        test_session, orden.id,
        InspeccionRequest(
            requiere_prueba_ruta=requiere_prueba_ruta, jefe_taller_id=jefe_taller_id,
            observaciones_inspeccion=observaciones,
        ),
    )


async def _inspeccionar_y_asignar(
    test_session: AsyncSession, orden: OrdenTrabajo, tecnico: Empleado, *,
    requiere_prueba_ruta: bool = False,
) -> OrdenTrabajo:
    await _inspeccionar(test_session, orden, requiere_prueba_ruta=requiere_prueba_ruta)
    return await DiagnosticoService.asignar_tecnico(
        test_session, orden.id, AsignacionTecnicoRequest(tecnico_id=tecnico.id)
    )


@pytest.mark.asyncio
async def test_ins001_inspeccion_completa_asigna_tecnico(
    test_session: AsyncSession, orden: OrdenTrabajo, tecnico: Empleado
):
    """Happy path: inspecciona (requiere_prueba_ruta + observaciones) y luego asigna técnico; transiciona a en_diagnostico."""
    assert orden.estado == "abierta"

    inspeccionada = await _inspeccionar(
        test_session, orden, requiere_prueba_ruta=False,
        observaciones="Se detecta holgura en rótula delantera derecha",
    )
    assert inspeccionada.estado == "abierta"  # inspeccionar NO transiciona
    assert inspeccionada.fecha_inspeccion is not None
    assert "holgura en rótula" in inspeccionada.observaciones_tecnico

    actualizada = await DiagnosticoService.asignar_tecnico(
        test_session, orden.id, AsignacionTecnicoRequest(tecnico_id=tecnico.id)
    )
    assert actualizada is not None
    assert actualizada.tecnico_id == tecnico.id
    assert actualizada.estado == "en_diagnostico"


@pytest.mark.asyncio
async def test_ins002_sin_requerir_prueba_de_ruta(
    test_session: AsyncSession, orden: OrdenTrabajo, tecnico: Empleado
):
    """Alterno: RN-INS-005 exige indicarlo explícitamente, pero puede ser False."""
    actualizada = await _inspeccionar_y_asignar(test_session, orden, tecnico, requiere_prueba_ruta=False)

    assert actualizada.requiere_prueba_ruta is False
    assert actualizada.estado == "en_diagnostico"


@pytest.mark.asyncio
async def test_ins003_sin_sintomas_adicionales_conserva_los_de_recepcion(
    test_session: AsyncSession, orden: OrdenTrabajo, tecnico: Empleado
):
    """Alterno: no agregar síntomas de inspección no afecta los de recepción."""
    sintomas_antes = await RecepcionService.listar_sintomas(test_session, orden.id)
    assert len(sintomas_antes) == 1
    assert sintomas_antes[0].origen == "recepcion"

    await _inspeccionar_y_asignar(test_session, orden, tecnico)

    sintomas_despues = await RecepcionService.listar_sintomas(test_session, orden.id)
    assert len(sintomas_despues) == 1
    assert sintomas_despues[0].descripcion_problema == sintomas_antes[0].descripcion_problema


@pytest.mark.asyncio
async def test_ins004_agrega_sintoma_de_inspeccion_sin_tocar_recepcion(
    test_session: AsyncSession, orden: OrdenTrabajo
):
    """RN-INS-003/004: se agrega un síntoma de inspección; el de recepción queda intacto."""
    sintoma_recepcion = (await RecepcionService.listar_sintomas(test_session, orden.id))[0]

    nuevo = await RecepcionService.agregar_sintoma(
        test_session,
        orden.id,
        SintomaSolicitudCreate(
            descripcion_problema="Fuga de aceite detectada en la inspección",
            origen="inspeccion",
        ),
    )

    assert nuevo.origen == "inspeccion"
    assert nuevo.tipo_registro == "sintoma"

    sintomas = await RecepcionService.listar_sintomas(test_session, orden.id)
    assert len(sintomas) == 2
    recepcion_intacto = next(s for s in sintomas if s.id == sintoma_recepcion.id)
    assert recepcion_intacto.descripcion_problema == sintoma_recepcion.descripcion_problema
    assert recepcion_intacto.origen == "recepcion"


@pytest.mark.asyncio
async def test_ins005_registrar_observaciones_de_inspeccion(
    test_session: AsyncSession, orden: OrdenTrabajo,
):
    """Alterno: observaciones de inspección quedan registradas."""
    actualizada = await _inspeccionar(
        test_session, orden, observaciones="Vehículo con buen estado general de frenos"
    )

    assert "buen estado general de frenos" in actualizada.observaciones_tecnico


@pytest.mark.asyncio
async def test_ins006_orden_ya_inspeccionada_rechaza_reintento(
    test_session: AsyncSession, orden: OrdenTrabajo,
):
    """Validación: una orden ya inspeccionada no puede volver a inspeccionarse
    (inspeccionar() no transiciona el estado, así que el guard es
    fecha_inspeccion, no el estado 'abierta')."""
    await _inspeccionar(test_session, orden)

    with pytest.raises(ValueError, match="ya fue inspeccionada"):
        await _inspeccionar(test_session, orden, requiere_prueba_ruta=True)


@pytest.mark.asyncio
async def test_asignar_tecnico_sin_inspeccionar_rechaza(
    test_session: AsyncSession, orden: OrdenTrabajo, tecnico: Empleado,
):
    """RN-INS-001: no se puede asignar técnico sin haber inspeccionado primero."""
    with pytest.raises(ValueError, match="inspección"):
        await DiagnosticoService.asignar_tecnico(
            test_session, orden.id, AsignacionTecnicoRequest(tecnico_id=tecnico.id)
        )


@pytest.mark.asyncio
async def test_asignar_tecnico_requiere_prueba_ruta_sin_finalizar_rechaza(
    test_session: AsyncSession, orden: OrdenTrabajo, tecnico: Empleado,
):
    """RN-INS-007/008: si la inspección marcó requiere_prueba_ruta=True, no se
    puede asignar técnico sin una prueba de ruta finalizada."""
    await _inspeccionar(test_session, orden, requiere_prueba_ruta=True)

    with pytest.raises(ValueError, match="RN-INS-007/008"):
        await DiagnosticoService.asignar_tecnico(
            test_session, orden.id, AsignacionTecnicoRequest(tecnico_id=tecnico.id)
        )


@pytest.mark.asyncio
async def test_asignar_tecnico_prueba_ruta_iniciada_pero_no_finalizada_rechaza(
    test_session: AsyncSession, orden: OrdenTrabajo, tecnico: Empleado,
):
    """Una prueba de ruta INICIADA (no finalizada) no es suficiente."""
    await _inspeccionar(test_session, orden, requiere_prueba_ruta=True)
    await DiagnosticoService.iniciar_prueba_ruta(
        test_session, orden.id, PruebaRutaIniciar(km_inicial=1000, combustible_inicial=80)
    )

    with pytest.raises(ValueError, match="RN-INS-007/008"):
        await DiagnosticoService.asignar_tecnico(
            test_session, orden.id, AsignacionTecnicoRequest(tecnico_id=tecnico.id)
        )


@pytest.mark.asyncio
async def test_asignar_tecnico_con_prueba_ruta_finalizada_permite(
    test_session: AsyncSession, orden: OrdenTrabajo, tecnico: Empleado,
):
    await _inspeccionar(test_session, orden, requiere_prueba_ruta=True)
    prueba = await DiagnosticoService.iniciar_prueba_ruta(
        test_session, orden.id, PruebaRutaIniciar(km_inicial=1000, combustible_inicial=80)
    )
    await DiagnosticoService.finalizar_prueba_ruta(
        test_session, orden.id, prueba.id,
        PruebaRutaFinalizar(km_final=1015, combustible_final=75, en_presencia_cliente=False),
    )

    actualizada = await DiagnosticoService.asignar_tecnico(
        test_session, orden.id, AsignacionTecnicoRequest(tecnico_id=tecnico.id)
    )

    assert actualizada.estado == "en_diagnostico"


@pytest.mark.asyncio
async def test_ins007_modificar_sintoma_de_recepcion_rechazado(
    test_session: AsyncSession, orden: OrdenTrabajo
):
    """Validación: RN-INS-002, no se expone descripcion_problema en el update — rechazado."""
    sintoma = (await RecepcionService.listar_sintomas(test_session, orden.id))[0]

    with pytest.raises(Exception):
        SintomaSolicitudUpdate(descripcion_problema="Intento de modificar el síntoma original")

    # Confirmar que el update legítimo (estado/notas) no toca la descripción
    actualizado = await RecepcionService.actualizar_sintoma(
        test_session, sintoma.id, SintomaSolicitudUpdate(estado="verificado")
    )
    assert actualizado.descripcion_problema == sintoma.descripcion_problema


@pytest.mark.asyncio
async def test_ins008_eliminar_sintoma_de_recepcion_no_disponible(
    test_session: AsyncSession, orden: OrdenTrabajo
):
    """Validación: RN-INS-002, no existe operación de servicio para eliminar un síntoma."""
    assert not hasattr(RecepcionService, "eliminar_sintoma")


@pytest.mark.asyncio
async def test_ins009_modificar_operacion_de_recepcion_rechazado(
    test_session: AsyncSession, orden: OrdenTrabajo
):
    """Validación: RN-INS-002 aplica igual a operaciones solicitadas, no solo síntomas."""
    with pytest.raises(Exception):
        SintomaSolicitudUpdate(tipo_registro="operacion_solicitada")


@pytest.mark.asyncio
async def test_ins010_eliminar_operacion_de_recepcion_no_disponible(
    test_session: AsyncSession, orden: OrdenTrabajo
):
    """Validación: RN-INS-002, igual que INS008 pero para operaciones solicitadas."""
    assert not hasattr(RecepcionService, "eliminar_operacion")


@pytest.mark.asyncio
async def test_ins011_sin_tecnico_no_permite_asignar(test_session: AsyncSession):
    """Validación: RN-AST-002, técnico responsable es obligatorio."""
    with pytest.raises(Exception):
        AsignacionTecnicoRequest()


@pytest.mark.asyncio
async def test_inspeccion_sin_requiere_prueba_ruta_no_permite(test_session: AsyncSession):
    """Validación: RN-INS-005, requiere_prueba_ruta es obligatorio en la inspección."""
    with pytest.raises(Exception):
        InspeccionRequest()


@pytest.mark.asyncio
async def test_asignar_tecnico_orden_inexistente(test_session: AsyncSession, tecnico: Empleado):
    data = AsignacionTecnicoRequest(tecnico_id=tecnico.id)

    resultado = await DiagnosticoService.asignar_tecnico(test_session, uuid.uuid4(), data)

    assert resultado is None


@pytest.mark.asyncio
async def test_asignar_tecnico_inexistente_raises(test_session: AsyncSession, orden: OrdenTrabajo):
    await _inspeccionar(test_session, orden)
    data = AsignacionTecnicoRequest(tecnico_id=uuid.uuid4())

    with pytest.raises(ValueError, match="no encontrado"):
        await DiagnosticoService.asignar_tecnico(test_session, orden.id, data)


@pytest.mark.asyncio
async def test_asignar_tecnico_inactivo_rechaza(
    test_session: AsyncSession, orden: OrdenTrabajo, tecnico: Empleado
):
    """RN-AST-003 (auditoría CTI v2): un empleado dado de baja (activo=False,
    pero no soft-deleted) no puede asignarse como técnico responsable."""
    from src.schemas.empleados import EmpleadoUpdate

    await _inspeccionar(test_session, orden)
    await EmpleadoService.update_empleado(test_session, tecnico.id, EmpleadoUpdate(activo=False))
    data = AsignacionTecnicoRequest(tecnico_id=tecnico.id)

    with pytest.raises(ValueError, match="inactivo"):
        await DiagnosticoService.asignar_tecnico(test_session, orden.id, data)

    assert orden.estado == "abierta"  # no debe haber transicionado


@pytest.mark.asyncio
async def test_inspeccionar_con_jefe_taller_inactivo_rechaza(
    test_session: AsyncSession, orden: OrdenTrabajo, asesor: Empleado
):
    """Mismo criterio que el técnico responsable, aplicado a jefe_taller_id
    — ahora parte de InspeccionRequest, no de la asignación de técnico."""
    from src.schemas.empleados import EmpleadoUpdate

    await EmpleadoService.update_empleado(test_session, asesor.id, EmpleadoUpdate(activo=False))

    with pytest.raises(ValueError, match="inactivo"):
        await _inspeccionar(test_session, orden, jefe_taller_id=asesor.id)


# ── Gate de inventario de ingreso obligatorio (RN-INV-008, auditoría CTI v2) ─

async def _crear_orden_con_inventario_obligatorio(
    test_session: AsyncSession, cliente: Cliente, vehiculo: Vehiculo, asesor: Empleado,
) -> OrdenTrabajo:
    data = OrdenCreate(
        cliente_id=cliente.id, vehiculo_id=vehiculo.id, asesor_posventa_id=asesor.id,
        motivo_ingreso="Requiere inventario completo antes de inspección", kilometraje_ingreso=20000,
        fecha_vencimiento_soat=datetime.now(timezone.utc) + timedelta(days=180),
        fecha_vencimiento_tecnomecanica=datetime.now(timezone.utc) + timedelta(days=90),
        sintomas=[{"descripcion": "Golpe lateral"}],
        requiere_inventario_ingreso=True,
    )
    return await OrdenTrabajoService.create_orden(test_session, data)


@pytest.mark.asyncio
async def test_inspeccionar_bloqueado_sin_inventario_registrado(
    test_session: AsyncSession, cliente: Cliente, vehiculo: Vehiculo, asesor: Empleado,
):
    """WHY: el gate RN-INV-008 vive en inspeccionar() (auditoría CTI v2) —
    inspeccionar es ahora el primer paso del flujo de Fase 5, así que es el
    punto real donde 'avanzar a inspección' debe bloquearse."""
    orden_req = await _crear_orden_con_inventario_obligatorio(test_session, cliente, vehiculo, asesor)

    with pytest.raises(ValueError, match="RN-INV-008"):
        await _inspeccionar(test_session, orden_req)


@pytest.mark.asyncio
async def test_inspeccionar_bloqueado_si_inventario_no_finalizado(
    test_session: AsyncSession, cliente: Cliente, vehiculo: Vehiculo, asesor: Empleado,
):
    orden_req = await _crear_orden_con_inventario_obligatorio(test_session, cliente, vehiculo, asesor)
    await RecepcionService.registrar_inventario(test_session, orden_req.id, InventarioRecepcionCreate())

    with pytest.raises(ValueError, match="RN-INV-008"):
        await _inspeccionar(test_session, orden_req)


@pytest.mark.asyncio
async def test_inspeccionar_permite_con_inventario_finalizado(
    test_session: AsyncSession, cliente: Cliente, vehiculo: Vehiculo, asesor: Empleado, tecnico: Empleado,
):
    orden_req = await _crear_orden_con_inventario_obligatorio(test_session, cliente, vehiculo, asesor)
    inventario = await RecepcionService.registrar_inventario(
        test_session, orden_req.id, InventarioRecepcionCreate()
    )
    # WHY: se marca finalizado directo (sin pasar por firmas/upload) porque
    # lo que se prueba acá es el gate en inspeccionar, no el flujo de
    # finalizar_inventario en sí (ya cubierto en test_services_documentos.py).
    inventario.finalizado = True
    await test_session.flush()

    await _inspeccionar(test_session, orden_req)
    actualizada = await DiagnosticoService.asignar_tecnico(
        test_session, orden_req.id, AsignacionTecnicoRequest(tecnico_id=tecnico.id)
    )

    assert actualizada.estado == "en_diagnostico"


@pytest.mark.asyncio
async def test_inspeccionar_no_bloqueado_si_inventario_no_es_obligatorio(
    test_session: AsyncSession, orden: OrdenTrabajo, tecnico: Empleado,
):
    """orden (fixture) tiene requiere_inventario_ingreso=False por default."""
    actualizada = await _inspeccionar_y_asignar(test_session, orden, tecnico)

    assert actualizada.estado == "en_diagnostico"


# ── Catálogo de Tempario ─────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_listar_tempario(test_session: AsyncSession, operacion_tempario: CatalogoTempario):
    operaciones = await DiagnosticoService.listar_tempario(test_session)

    assert len(operaciones) == 1
    assert operaciones[0].codigo_operacion == "OP-001"


@pytest.mark.asyncio
async def test_listar_tempario_excluye_inactivos(test_session: AsyncSession, operacion_tempario: CatalogoTempario):
    operacion_tempario.activo = False
    await test_session.flush()

    operaciones = await DiagnosticoService.listar_tempario(test_session)

    assert len(operaciones) == 0


# ── Mano de Obra Cotizada ────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_agregar_mano_obra_desde_tempario(
    test_session: AsyncSession, orden: OrdenTrabajo, operacion_tempario: CatalogoTempario
):
    data = ManoObraCotizadaCreate(
        operacion_id=operacion_tempario.id,
        valor_final_aplicado=Decimal("140000"),
        tiempo_horas=Decimal("2.0"),
        cotizado_por="Jefe Taller Test",
    )

    mano_obra = await DiagnosticoService.agregar_mano_obra(test_session, orden.id, data)

    assert mano_obra.id is not None
    assert mano_obra.orden_id == orden.id
    assert mano_obra.valor_sugerido == operacion_tempario.valor_estandar
    assert mano_obra.valor_final_aplicado == Decimal("140000")


@pytest.mark.asyncio
async def test_agregar_mano_obra_libre_sin_tempario(test_session: AsyncSession, orden: OrdenTrabajo):
    data = ManoObraCotizadaCreate(
        descripcion="Ajuste manual no catalogado",
        valor_final_aplicado=Decimal("50000"),
    )

    mano_obra = await DiagnosticoService.agregar_mano_obra(test_session, orden.id, data)

    assert mano_obra.valor_sugerido is None
    assert mano_obra.descripcion == "Ajuste manual no catalogado"


@pytest.mark.asyncio
async def test_agregar_mano_obra_operacion_inexistente_raises(test_session: AsyncSession, orden: OrdenTrabajo):
    data = ManoObraCotizadaCreate(
        operacion_id=uuid.uuid4(),
        valor_final_aplicado=Decimal("50000"),
    )

    with pytest.raises(ValueError, match="no encontrada"):
        await DiagnosticoService.agregar_mano_obra(test_session, orden.id, data)


@pytest.mark.asyncio
async def test_listar_mano_obra(
    test_session: AsyncSession, orden: OrdenTrabajo, operacion_tempario: CatalogoTempario
):
    data = ManoObraCotizadaCreate(
        operacion_id=operacion_tempario.id,
        valor_final_aplicado=Decimal("140000"),
    )
    await DiagnosticoService.agregar_mano_obra(test_session, orden.id, data)

    items = await DiagnosticoService.listar_mano_obra(test_session, orden.id)

    assert len(items) == 1
    assert items[0].orden_id == orden.id


# ── Prueba de Ruta Inicial (Documento 5, RN-PRI-001 a 010) ───────────────────
# WHY: iniciar/finalizar en 2 pasos + inmutabilidad tras finalizar
# (RN-PRI-009), desde la auditoría CTI v2 — antes un solo POST sin gates.

@pytest.mark.asyncio
async def test_iniciar_prueba_ruta(test_session: AsyncSession, orden: OrdenTrabajo):
    prueba = await DiagnosticoService.iniciar_prueba_ruta(
        test_session, orden.id,
        PruebaRutaIniciar(km_inicial=15000, combustible_inicial=70, realizado_por="Técnico Test"),
    )

    assert prueba.orden_id == orden.id
    assert prueba.tipo == "inicial"
    assert prueba.finalizada is False
    assert prueba.km_inicial == 15000
    assert prueba.fecha_hora_inicial is not None
    assert prueba.km_final is None


@pytest.mark.asyncio
async def test_iniciar_prueba_ruta_orden_no_abierta_rechaza(
    test_session: AsyncSession, orden: OrdenTrabajo, tecnico: Empleado,
):
    """RN-PRI-005: solo procede sobre una orden 'Abierta'."""
    await _inspeccionar_y_asignar(test_session, orden, tecnico)
    assert orden.estado == "en_diagnostico"

    with pytest.raises(ValueError, match="RN-PRI-005"):
        await DiagnosticoService.iniciar_prueba_ruta(
            test_session, orden.id, PruebaRutaIniciar(km_inicial=15000, combustible_inicial=70)
        )


@pytest.mark.asyncio
async def test_finalizar_prueba_ruta(test_session: AsyncSession, orden: OrdenTrabajo):
    prueba = await DiagnosticoService.iniciar_prueba_ruta(
        test_session, orden.id, PruebaRutaIniciar(km_inicial=15000, combustible_inicial=70),
    )

    finalizada = await DiagnosticoService.finalizar_prueba_ruta(
        test_session, orden.id, prueba.id,
        PruebaRutaFinalizar(
            km_final=15012, combustible_final=65, terreno="urbano",
            en_presencia_cliente=True, nombre_acompanante="María Cliente",
            observaciones="Sin novedades relevantes durante la prueba",
        ),
    )

    assert finalizada.finalizada is True
    assert finalizada.km_final == 15012
    assert finalizada.fecha_hora_final is not None
    assert finalizada.en_presencia_cliente is True


@pytest.mark.asyncio
async def test_finalizar_prueba_ruta_en_presencia_cliente_sin_acompanante_rechaza(
    test_session: AsyncSession,
):
    """RN-PRI-006: en_presencia_cliente=True exige nombre_acompanante."""
    with pytest.raises(ValueError, match="RN-PRI-006"):
        PruebaRutaFinalizar(km_final=100, combustible_final=50, en_presencia_cliente=True)


@pytest.mark.asyncio
async def test_finalizar_prueba_ruta_inexistente_rechaza(test_session: AsyncSession, orden: OrdenTrabajo):
    with pytest.raises(ValueError, match="no encontrada"):
        await DiagnosticoService.finalizar_prueba_ruta(
            test_session, orden.id, uuid.uuid4(),
            PruebaRutaFinalizar(km_final=100, combustible_final=50, en_presencia_cliente=False),
        )


@pytest.mark.asyncio
async def test_finalizar_prueba_ruta_ya_finalizada_rechaza(test_session: AsyncSession, orden: OrdenTrabajo):
    """RN-PRI-009: inmutable tras finalizar."""
    prueba = await DiagnosticoService.iniciar_prueba_ruta(
        test_session, orden.id, PruebaRutaIniciar(km_inicial=15000, combustible_inicial=70),
    )
    finalizar_data = PruebaRutaFinalizar(km_final=15012, combustible_final=65, en_presencia_cliente=False)
    await DiagnosticoService.finalizar_prueba_ruta(test_session, orden.id, prueba.id, finalizar_data)

    with pytest.raises(ValueError, match="RN-PRI-009"):
        await DiagnosticoService.finalizar_prueba_ruta(test_session, orden.id, prueba.id, finalizar_data)


@pytest.mark.asyncio
async def test_listar_pruebas_ruta_permite_varias(test_session: AsyncSession, orden: OrdenTrabajo):
    """WHY: a diferencia del inventario (1-a-1), una orden puede tener varias
    pruebas de ruta — ej. si hay que repetirla."""
    await DiagnosticoService.iniciar_prueba_ruta(
        test_session, orden.id, PruebaRutaIniciar(km_inicial=15000, combustible_inicial=70),
    )
    await DiagnosticoService.iniciar_prueba_ruta(
        test_session, orden.id, PruebaRutaIniciar(km_inicial=15010, combustible_inicial=65),
    )

    items = await DiagnosticoService.listar_pruebas_ruta(test_session, orden.id)

    assert len(items) == 2
    assert all(p.orden_id == orden.id for p in items)
