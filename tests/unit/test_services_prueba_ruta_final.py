"""
tests/unit/test_services_prueba_ruta_final.py

WHY: Tests de Prueba de Ruta Final (Fase 11 CTI v2, RN-PRF) — gate de
     estado 'en_reparacion', resultado binario obligatorio, transición
     automática a 'control_calidad' cuando es aprobada, inmutabilidad
     post-finalización y el límite de una sola prueba aprobada por orden.
"""

from __future__ import annotations

import uuid
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

import pytest
import pytest_asyncio
from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.catalogos import (
    ClaseVehiculo, Combustible, Ciudad, Color, Linea, Marca, Pais, TipoCarroceria,
    TipoIdentificacion, TipoPersona,
)
from src.models.clientes import Cliente
from src.models.empleados import Empleado
from src.models.vehiculos import Vehiculo
from src.schemas.clientes import ClienteCreate
from src.schemas.cotizacion import LineaAprobacion
from src.schemas.diagnostico import ManoObraCotizadaCreate
from src.schemas.empleados import EmpleadoCreate
from src.schemas.ordenes_trabajo import OrdenCreate
from src.schemas.prueba_ruta_final import PruebaRutaFinalFinalizar, PruebaRutaFinalIniciar
from src.schemas.vehiculos import VehiculoCreate
from src.services.clientes import ClienteService
from src.services.control_diagnostico import ControlDiagnosticoService
from src.services.cotizacion import CotizacionService
from src.services.diagnostico import DiagnosticoService
from src.services.empleados import EmpleadoService
from src.services.ordenes_trabajo import OrdenTrabajoService
from src.services.planificacion import PlanificacionService
from src.services.prueba_ruta_final import PruebaRutaFinalService
from src.services.vehiculos import VehiculoService


@pytest_asyncio.fixture
async def cliente(
    test_session: AsyncSession, tipo_persona_natural: TipoPersona,
    tipo_identificacion_cc: TipoIdentificacion, ciudad_test: Ciudad,
    pais_test: Pais,
) -> Cliente:
    data = ClienteCreate(
        tipo_persona_id=tipo_persona_natural.id, tipo_identificacion_id=tipo_identificacion_cc.id,
        numero_identificacion="55811166", razon_social="Cliente Test PRF",
        direccion="Calle 1 #2-3", pais_id=pais_test.id, departamento_id=ciudad_test.departamento_id, ciudad_id=ciudad_test.id,
        telefono="3005556711", email="prf@test.com",
    )
    cliente, _ = await ClienteService.create_cliente(test_session, data)
    return cliente


@pytest_asyncio.fixture
async def vehiculo(
    test_session: AsyncSession, cliente: Cliente, marca_test: Marca, linea_test: Linea, color_test: Color,
    clase_vehiculo_test: ClaseVehiculo, tipo_carroceria_test: TipoCarroceria,
    combustible_test: Combustible,
) -> Vehiculo:
    data = VehiculoCreate(
        propietario_nombre=cliente.razon_social, propietario_cliente_id=cliente.id, patente="PRF123", vin="1HGCM82633A000499", motor="MTR-PRF-001",
        marca_id=marca_test.id, linea_id=linea_test.id, color_id=color_test.id, año=2020,
        clase_vehiculo_id=clase_vehiculo_test.id, tipo_carroceria_id=tipo_carroceria_test.id,
        combustible_id=combustible_test.id, kilometraje=40000,
    )
    vehiculo, _ = await VehiculoService.create_vehiculo(test_session, data)
    return vehiculo


@pytest_asyncio.fixture
async def asesor(test_session: AsyncSession) -> Empleado:
    data = EmpleadoCreate(
        codigo_empleado="EMP-ASESOR-PRF", cedula="98522333", nombre_completo="Asesor PRF",
        cargo="asesor posventa", fecha_ingreso=date(2024, 1, 1),
    )
    return await EmpleadoService.create_empleado(test_session, data)


@pytest_asyncio.fixture
async def tecnico(test_session: AsyncSession) -> Empleado:
    data = EmpleadoCreate(
        codigo_empleado="EMP-TEC-PRF", cedula="99522333", nombre_completo="Tecnico PRF",
        cargo="tecnico mecanico", fecha_ingreso=date(2024, 1, 1),
    )
    return await EmpleadoService.create_empleado(test_session, data)


async def _asignar_tecnico_directo(session: AsyncSession, orden_id: uuid.UUID, tecnico_id: uuid.UUID) -> None:
    orden = await OrdenTrabajoService.get_by_id(session, orden_id)
    orden.tecnico_id = tecnico_id
    await session.flush()


@pytest_asyncio.fixture
async def orden_en_reparacion(
    test_session: AsyncSession, cliente: Cliente, vehiculo: Vehiculo, asesor: Empleado, tecnico: Empleado,
):
    """WHY: orden con mano de obra aprobada y ejecutor asignado, ya en
    'en_reparacion' — el punto de partida real para la prueba de ruta
    final (RN-PRF-001/003)."""
    orden_data = OrdenCreate(
        cliente_id=cliente.id, vehiculo_id=vehiculo.id, asesor_posventa_id=asesor.id,
        motivo_ingreso="Revision de frenos", kilometraje_ingreso=40000,
        fecha_vencimiento_soat=datetime.now(timezone.utc) + timedelta(days=180),
        fecha_vencimiento_tecnomecanica=datetime.now(timezone.utc) + timedelta(days=90),
        sintomas=[{"descripcion": "Frenos chillan"}],
    )
    orden = await OrdenTrabajoService.create_orden(test_session, orden_data)
    await _asignar_tecnico_directo(test_session, orden.id, tecnico.id)
    await OrdenTrabajoService.cambiar_estado(test_session, orden.id, "en_diagnostico")
    # WHY (Fase 5.4, RN-CDG-016): agregar mano de obra/servicios/repuestos
    # ahora exige que el diagnóstico esté confirmado.
    await ControlDiagnosticoService.confirmar_finalizacion(test_session, orden.id, tecnico.id)

    await DiagnosticoService.agregar_mano_obra(
        test_session, orden.id,
        ManoObraCotizadaCreate(descripcion="Revision de frenos", valor_final_aplicado=Decimal("40000")),
    )
    await OrdenTrabajoService.consolidar_presupuesto(test_session, orden.id)
    await OrdenTrabajoService.cambiar_estado(test_session, orden.id, "pendiente_aprobacion")

    orden = await OrdenTrabajoService.get_by_id(test_session, orden.id)
    token_obj = await CotizacionService.generar_token(test_session, orden.id)
    await CotizacionService.confirmar_cotizacion(
        test_session, token_obj.token,
        [LineaAprobacion(tipo="mano_obra", id=orden.mano_obra_cotizada[0].id, aprobado=True)],
    )

    orden = await OrdenTrabajoService.get_by_id(test_session, orden.id)
    await PlanificacionService.asignar_ejecutor_mano_obra(
        test_session, orden.id, orden.mano_obra_cotizada[0].id, tecnico.id,
    )
    await OrdenTrabajoService.cambiar_estado(test_session, orden.id, "en_reparacion")
    return await OrdenTrabajoService.get_by_id(test_session, orden.id)


# ── Schemas — validación (RN-PRF-006/008) ───────────────────────────────────

def test_finalizar_no_aprobada_sin_observaciones_falla():
    with pytest.raises(ValidationError, match="RN-PRF-008"):
        PruebaRutaFinalFinalizar(
            km_final=100, combustible_final=80, en_presencia_cliente=False, resultado="no_aprobada",
        )


def test_finalizar_en_presencia_cliente_sin_acompanante_falla():
    with pytest.raises(ValidationError, match="nombre_acompanante"):
        PruebaRutaFinalFinalizar(
            km_final=100, combustible_final=80, en_presencia_cliente=True, resultado="aprobada",
        )


# ── iniciar ──────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_iniciar_ok(test_session: AsyncSession, orden_en_reparacion):
    prueba = await PruebaRutaFinalService.iniciar(
        test_session, orden_en_reparacion.id,
        PruebaRutaFinalIniciar(km_inicial=1000, combustible_inicial=80),
    )
    assert prueba.tipo == "final"
    assert prueba.finalizada is False


@pytest.mark.asyncio
async def test_iniciar_fuera_de_en_reparacion_falla(test_session: AsyncSession, cliente, vehiculo, asesor):
    orden_data = OrdenCreate(
        cliente_id=cliente.id, vehiculo_id=vehiculo.id, asesor_posventa_id=asesor.id,
        motivo_ingreso="Revision", kilometraje_ingreso=40000,
        fecha_vencimiento_soat=datetime.now(timezone.utc) + timedelta(days=180),
        fecha_vencimiento_tecnomecanica=datetime.now(timezone.utc) + timedelta(days=90),
        sintomas=[{"descripcion": "Ruido"}],
    )
    orden = await OrdenTrabajoService.create_orden(test_session, orden_data)
    with pytest.raises(ValueError, match="RN-PRF-001/003"):
        await PruebaRutaFinalService.iniciar(
            test_session, orden.id, PruebaRutaFinalIniciar(km_inicial=1000, combustible_inicial=80),
        )


@pytest.mark.asyncio
async def test_iniciar_con_aprobada_previa_falla(test_session: AsyncSession, orden_en_reparacion):
    """WHY: RN-PRF-013 se prueba tras un rebote control_calidad -> en_reparacion
    (transición válida existente) — es el único caso real donde la orden
    vuelve a 'en_reparacion' con una prueba final ya aprobada en su
    historial; sin el rebote, finalizar(aprobada) ya movió la orden fuera
    de 'en_reparacion' y el gate de estado (RN-PRF-001/003) dispara primero."""
    prueba = await PruebaRutaFinalService.iniciar(
        test_session, orden_en_reparacion.id, PruebaRutaFinalIniciar(km_inicial=1000, combustible_inicial=80),
    )
    await PruebaRutaFinalService.finalizar(
        test_session, orden_en_reparacion.id, prueba.id,
        PruebaRutaFinalFinalizar(km_final=1020, combustible_final=70, en_presencia_cliente=False, resultado="aprobada"),
    )
    await OrdenTrabajoService.cambiar_estado(test_session, orden_en_reparacion.id, "en_reparacion")

    with pytest.raises(ValueError, match="RN-PRF-013"):
        await PruebaRutaFinalService.iniciar(
            test_session, orden_en_reparacion.id, PruebaRutaFinalIniciar(km_inicial=1030, combustible_inicial=70),
        )


@pytest.mark.asyncio
async def test_iniciar_permite_multiples_mientras_no_aprobada(test_session: AsyncSession, orden_en_reparacion):
    prueba1 = await PruebaRutaFinalService.iniciar(
        test_session, orden_en_reparacion.id, PruebaRutaFinalIniciar(km_inicial=1000, combustible_inicial=80),
    )
    await PruebaRutaFinalService.finalizar(
        test_session, orden_en_reparacion.id, prueba1.id,
        PruebaRutaFinalFinalizar(
            km_final=1020, combustible_final=70, en_presencia_cliente=False,
            resultado="no_aprobada", observaciones="Persiste el ruido en frenos",
        ),
    )
    prueba2 = await PruebaRutaFinalService.iniciar(
        test_session, orden_en_reparacion.id, PruebaRutaFinalIniciar(km_inicial=1020, combustible_inicial=70),
    )
    assert prueba2.id != prueba1.id


# ── finalizar ────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_finalizar_aprobada_transiciona_a_control_calidad(test_session: AsyncSession, orden_en_reparacion):
    prueba = await PruebaRutaFinalService.iniciar(
        test_session, orden_en_reparacion.id, PruebaRutaFinalIniciar(km_inicial=1000, combustible_inicial=80),
    )
    await PruebaRutaFinalService.finalizar(
        test_session, orden_en_reparacion.id, prueba.id,
        PruebaRutaFinalFinalizar(km_final=1020, combustible_final=70, en_presencia_cliente=False, resultado="aprobada"),
    )
    orden = await OrdenTrabajoService.get_by_id(test_session, orden_en_reparacion.id)
    assert orden.estado == "control_calidad"


@pytest.mark.asyncio
async def test_finalizar_no_aprobada_mantiene_en_reparacion(test_session: AsyncSession, orden_en_reparacion):
    prueba = await PruebaRutaFinalService.iniciar(
        test_session, orden_en_reparacion.id, PruebaRutaFinalIniciar(km_inicial=1000, combustible_inicial=80),
    )
    await PruebaRutaFinalService.finalizar(
        test_session, orden_en_reparacion.id, prueba.id,
        PruebaRutaFinalFinalizar(
            km_final=1020, combustible_final=70, en_presencia_cliente=False,
            resultado="no_aprobada", observaciones="Sigue el ruido",
        ),
    )
    orden = await OrdenTrabajoService.get_by_id(test_session, orden_en_reparacion.id)
    assert orden.estado == "en_reparacion"


@pytest.mark.asyncio
async def test_finalizar_ya_finalizada_falla(test_session: AsyncSession, orden_en_reparacion):
    prueba = await PruebaRutaFinalService.iniciar(
        test_session, orden_en_reparacion.id, PruebaRutaFinalIniciar(km_inicial=1000, combustible_inicial=80),
    )
    data = PruebaRutaFinalFinalizar(km_final=1020, combustible_final=70, en_presencia_cliente=False, resultado="aprobada")
    await PruebaRutaFinalService.finalizar(test_session, orden_en_reparacion.id, prueba.id, data)
    with pytest.raises(ValueError, match="ya fue finalizada"):
        await PruebaRutaFinalService.finalizar(test_session, orden_en_reparacion.id, prueba.id, data)


@pytest.mark.asyncio
async def test_finalizar_prueba_inexistente_falla(test_session: AsyncSession, orden_en_reparacion):
    with pytest.raises(ValueError, match="no encontrada"):
        await PruebaRutaFinalService.finalizar(
            test_session, orden_en_reparacion.id, uuid.uuid4(),
            PruebaRutaFinalFinalizar(km_final=1020, combustible_final=70, en_presencia_cliente=False, resultado="aprobada"),
        )


@pytest.mark.asyncio
async def test_listar_solo_tipo_final(test_session: AsyncSession, orden_en_reparacion):
    """WHY: la orden puede tener pruebas de ruta 'inicial' (Fase 5, de
    cuando estaba 'abierta') — listar() no debe mezclarlas con las
    finales. Se inserta directo por ORM porque el servicio de Fase 5 solo
    admite iniciar sobre una orden 'abierta', y acá ya está en_reparacion."""
    from src.models.diagnostico import PruebaRuta
    inicial = PruebaRuta(orden_id=orden_en_reparacion.id, tipo="inicial", km_inicial=500, combustible_inicial=90)
    test_session.add(inicial)
    await test_session.flush()

    await PruebaRutaFinalService.iniciar(
        test_session, orden_en_reparacion.id, PruebaRutaFinalIniciar(km_inicial=1000, combustible_inicial=80),
    )
    pruebas_finales = await PruebaRutaFinalService.listar(test_session, orden_en_reparacion.id)
    assert len(pruebas_finales) == 1
    assert all(p.tipo == "final" for p in pruebas_finales)
