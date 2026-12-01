"""
tests/unit/test_services_citas.py

WHY: Tests para el servicio de citas — máquina de estados (agendada →
     confirmada/cancelada/reprogramada/completada) y el motor de
     disponibilidad/anti-doble-reserva que usa el nuevo calendario.
"""

from __future__ import annotations

from datetime import date, datetime, time, timedelta
from decimal import Decimal

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession

from src.api.citas import _cita_to_response
from src.models.catalogos import (
    ClaseVehiculo, Combustible, Ciudad, Color, Linea, Marca, Pais, TipoCarroceria,
    TipoIdentificacion, TipoPersona,
)
from src.models.citas import Cita
from src.models.clientes import Cliente
from src.models.empleados import Empleado
from src.models.servicios import Servicio
from src.models.vehiculos import Vehiculo
from src.schemas.citas import CitaCreate, CitaReprogramarRequest
from src.schemas.clientes import ClienteCreate
from src.schemas.common import PaginationParams
from src.schemas.empleados import EmpleadoCreate
from src.schemas.vehiculos import VehiculoCreate
from src.services.citas import CitaService
from src.services.clientes import ClienteService
from src.services.empleados import EmpleadoService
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
        razon_social="Cliente Test Citas",
        direccion="Calle 1 #2-3",
        pais_id=pais_test.id,
        departamento_id=ciudad_test.departamento_id,
        ciudad_id=ciudad_test.id,
        telefono="3001113333",
        email="citas@test.com",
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
        patente="CIT123",
        vin="1HGCM82633A000002",
        motor="MTR-CIT-001",
        marca_id=marca_test.id,
        linea_id=linea_test.id,
        color_id=color_test.id,
        año=2020,
        clase_vehiculo_id=clase_vehiculo_test.id,

        tipo_carroceria_id=tipo_carroceria_test.id,

        combustible_id=combustible_test.id,
        kilometraje=30000,
    )
    vehiculo, _ = await VehiculoService.create_vehiculo(test_session, data)
    return vehiculo


@pytest_asyncio.fixture
async def servicio(test_session: AsyncSession) -> Servicio:
    servicio = Servicio(
        codigo_servicio="SRV-CIT-001",
        nombre="Cambio de aceite",
        descripcion="Cambio de aceite y filtro",
        categoria="mantenimiento",
        precio_mano_obra=Decimal("50000"),
        tiempo_estimado_horas=Decimal("1.0"),
    )
    test_session.add(servicio)
    await test_session.flush()
    await test_session.refresh(servicio)
    return servicio


@pytest_asyncio.fixture
async def tecnico(test_session: AsyncSession) -> Empleado:
    data = EmpleadoCreate(
        codigo_empleado="EMP-TEC-CIT",
        cedula="88888887",
        nombre_completo="Técnico Test Citas",
        cargo="tecnico mecanico",
        fecha_ingreso=date(2024, 1, 1),
    )
    return await EmpleadoService.create_empleado(test_session, data)


def _proximo_lunes() -> date:
    """WHY: base determinista — evita que un test corra un domingo y falle
    por franjas vacías solo por casualidad de la fecha del sistema."""
    hoy = datetime.now().date()
    dias_hasta_lunes = (7 - hoy.weekday()) % 7 or 7
    return hoy + timedelta(days=dias_hasta_lunes)


def _fecha_semana(semanas: int, dia_semana: int, hora: int, minuto: int = 0) -> datetime:
    """dia_semana: 0=lunes ... 5=sabado. Cae siempre dentro de una franja
    de atencion real (llamador debe elegir hora/minuto/duracion que quepan)."""
    lunes = _proximo_lunes() + timedelta(weeks=semanas)
    dia = lunes + timedelta(days=dia_semana)
    return datetime.combine(dia, time(hora, minuto))


@pytest_asyncio.fixture
async def cita_creada(
    test_session: AsyncSession, cliente: Cliente, vehiculo: Vehiculo, servicio: Servicio, tecnico: Empleado,
) -> object:
    # WHY: lunes 9:00-10:00 — dentro de la franja de mañana (8:10-10:40).
    data = CitaCreate(
        cliente_id=cliente.id,
        vehiculo_id=vehiculo.id,
        servicio_id=servicio.id,
        tecnico_id=tecnico.id,
        fecha_hora=_fecha_semana(0, 0, 9, 0),
        duracion_estimada_horas=1.0,
    )
    return await CitaService.create_cita(test_session, data)


# ── Crear cita ────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_crear_cita_exitosa_queda_agendada(
    test_session: AsyncSession, cliente: Cliente, vehiculo: Vehiculo, servicio: Servicio,
):
    data = CitaCreate(
        cliente_id=cliente.id, vehiculo_id=vehiculo.id, servicio_id=servicio.id,
        fecha_hora=_fecha_semana(0, 0, 8, 15), duracion_estimada_horas=1.0,
    )
    cita = await CitaService.create_cita(test_session, data)
    assert cita.estado == "agendada"


@pytest.mark.asyncio
async def test_crear_cita_en_slot_ocupado_por_mismo_tecnico_falla(
    test_session: AsyncSession, cliente: Cliente, vehiculo: Vehiculo, servicio: Servicio,
    tecnico: Empleado, cita_creada,
):
    # WHY: cita_creada ocupa el técnico lunes 9:00 — la duracion (1h) es
    # informativa y no bloquea el horario (pedido explicito del usuario,
    # ago 2026): pedir el mismo horario exacto sigue siendo un doble-agendamiento.
    data = CitaCreate(
        cliente_id=cliente.id, vehiculo_id=vehiculo.id, servicio_id=servicio.id,
        tecnico_id=tecnico.id, fecha_hora=_fecha_semana(0, 0, 9, 0),
        duracion_estimada_horas=1.0,
    )
    with pytest.raises(ValueError, match="no esta disponible"):
        await CitaService.create_cita(test_session, data)


@pytest.mark.asyncio
async def test_crear_cita_mismo_horario_otro_tecnico_ok(
    test_session: AsyncSession, cliente: Cliente, vehiculo: Vehiculo, servicio: Servicio, cita_creada,
):
    otro_tecnico = await EmpleadoService.create_empleado(
        test_session,
        EmpleadoCreate(
            codigo_empleado="EMP-TEC-CIT-2", cedula="88888886",
            nombre_completo="Técnico Test Citas 2", cargo="tecnico mecanico",
            fecha_ingreso=date(2024, 1, 1),
        ),
    )
    data = CitaCreate(
        cliente_id=cliente.id, vehiculo_id=vehiculo.id, servicio_id=servicio.id,
        tecnico_id=otro_tecnico.id, fecha_hora=_fecha_semana(0, 0, 9, 0), duracion_estimada_horas=1.0,
    )
    cita = await CitaService.create_cita(test_session, data)
    assert cita.estado == "agendada"


# ── Confirmar ─────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_confirmar_cita_agendada_ok(test_session: AsyncSession, cita_creada):
    cita = await CitaService.confirmar_cita(test_session, cita_creada.id)
    assert cita.estado == "confirmada"
    assert cita.confirmada_cliente is True


@pytest.mark.asyncio
async def test_confirmar_cita_ya_confirmada_falla(test_session: AsyncSession, cita_creada):
    await CitaService.confirmar_cita(test_session, cita_creada.id)
    with pytest.raises(ValueError, match="agendada"):
        await CitaService.confirmar_cita(test_session, cita_creada.id)


# ── Cancelar ──────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_cancelar_cita_agendada_ok(test_session: AsyncSession, cita_creada):
    cita = await CitaService.cancelar_cita(
        test_session, cita_creada.id, motivo="Cliente no puede asistir", cancelada_por="cliente",
    )
    assert cita.estado == "cancelada"
    assert cita.motivo_cancelacion == "Cliente no puede asistir"


@pytest.mark.asyncio
async def test_cancelar_libera_el_slot(
    test_session: AsyncSession, cliente: Cliente, vehiculo: Vehiculo, servicio: Servicio,
    tecnico: Empleado, cita_creada,
):
    await CitaService.cancelar_cita(
        test_session, cita_creada.id, motivo="Cliente no puede asistir", cancelada_por="cliente",
    )
    # WHY: mismo horario/técnico que cita_creada — debe poder reservarse de
    # nuevo porque la anterior quedó cancelada.
    data = CitaCreate(
        cliente_id=cliente.id, vehiculo_id=vehiculo.id, servicio_id=servicio.id,
        tecnico_id=tecnico.id, fecha_hora=_fecha_semana(0, 0, 9, 0), duracion_estimada_horas=1.0,
    )
    nueva = await CitaService.create_cita(test_session, data)
    assert nueva.estado == "agendada"


# ── Reprogramar ───────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_reprogramar_cita_agendada_ok(test_session: AsyncSession, cita_creada):
    # WHY: martes 14:00-15:00 — dentro de la franja de tarde (13:00-15:00),
    # termina justo en el límite (inclusive).
    nueva_fecha = _fecha_semana(0, 1, 14, 0)
    req = CitaReprogramarRequest(nueva_fecha_hora=nueva_fecha, motivo="Cliente pidió otro día")
    cita = await CitaService.reprogramar_cita(test_session, cita_creada.id, req)
    assert cita.estado == "reprogramada"
    assert cita.fecha_hora == nueva_fecha
    assert "Cliente pidió otro día" in cita.notas_especiales


@pytest.mark.asyncio
async def test_reprogramar_a_slot_ocupado_falla(
    test_session: AsyncSession, cliente: Cliente, vehiculo: Vehiculo, servicio: Servicio,
    tecnico: Empleado, cita_creada,
):
    otra = await CitaService.create_cita(
        test_session,
        CitaCreate(
            cliente_id=cliente.id, vehiculo_id=vehiculo.id, servicio_id=servicio.id,
            tecnico_id=tecnico.id, fecha_hora=_fecha_semana(0, 2, 9, 0), duracion_estimada_horas=1.0,
        ),
    )
    # WHY: intentar mover "otra" al horario que ya ocupa cita_creada (lunes 9am).
    req = CitaReprogramarRequest(nueva_fecha_hora=_fecha_semana(0, 0, 9, 0))
    with pytest.raises(ValueError, match="no esta disponible"):
        await CitaService.reprogramar_cita(test_session, otra.id, req)


@pytest.mark.asyncio
async def test_reprogramar_cita_cancelada_falla(test_session: AsyncSession, cita_creada):
    await CitaService.cancelar_cita(test_session, cita_creada.id, motivo="No puede", cancelada_por="cliente")
    req = CitaReprogramarRequest(nueva_fecha_hora=_fecha_semana(0, 1, 14, 0))
    with pytest.raises(ValueError, match="no puede reprogramarse"):
        await CitaService.reprogramar_cita(test_session, cita_creada.id, req)


@pytest.mark.asyncio
async def test_confirmar_tras_reprogramar_ok(test_session: AsyncSession, cita_creada):
    req = CitaReprogramarRequest(nueva_fecha_hora=_fecha_semana(0, 1, 14, 0))
    await CitaService.reprogramar_cita(test_session, cita_creada.id, req)
    cita = await CitaService.confirmar_cita(test_session, cita_creada.id)
    assert cita.estado == "confirmada"


# ── Completar ─────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_completar_cita_agendada_ok(test_session: AsyncSession, cita_creada):
    cita = await CitaService.completar_cita(test_session, cita_creada.id)
    assert cita.estado == "completada"


@pytest.mark.asyncio
async def test_completar_cita_cancelada_falla(test_session: AsyncSession, cita_creada):
    await CitaService.cancelar_cita(test_session, cita_creada.id, motivo="No puede", cancelada_por="cliente")
    with pytest.raises(ValueError, match="no puede completarse"):
        await CitaService.completar_cita(test_session, cita_creada.id)


# ── Disponibilidad ────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_disponibilidad_marca_slot_ocupado(test_session: AsyncSession, cita_creada):
    # WHY: cita_creada tiene duracion_estimada_horas=1.0 pero eso ya no
    # bloquea el calendario (es informativa) — solo ocupa su franja fija de
    # 15 min. La franja arranca 8:10, no 9:00, así que el grid no está
    # alineado a la hora de la cita: su ventana [9:00,9:15) cae repartida
    # entre los slots 8:55-9:10 y 9:10-9:25, así que se marcan 2 ocupados.
    fecha = cita_creada.fecha_hora.date()
    slots = await CitaService.get_disponibilidad(test_session, fecha, tecnico_id=cita_creada.tecnico_id)
    ocupados = [s for s in slots if not s["disponible"]]
    assert len(ocupados) == 2


@pytest.mark.asyncio
async def test_disponibilidad_otro_dia_todo_libre(test_session: AsyncSession, cita_creada):
    otra_fecha = _fecha_semana(1, 2, 0, 0).date()  # semana siguiente, miércoles
    slots = await CitaService.get_disponibilidad(test_session, otra_fecha, tecnico_id=cita_creada.tecnico_id)
    assert len(slots) > 0
    assert all(s["disponible"] for s in slots)


@pytest.mark.asyncio
async def test_crear_cita_duracion_larga_cerca_del_cierre_no_falla(
    test_session: AsyncSession, cliente: Cliente, vehiculo: Vehiculo, servicio: Servicio,
):
    # WHY: pedido explicito del usuario (ago 2026) — la duracion estimada es
    # solo informativa, la cita agenda la RECEPCION del vehiculo, no reserva
    # el taller por toda la duracion del servicio. Una cita a las 10:25
    # (15 min antes del cierre de la franja manana, 10:40) con duracion de
    # 3 horas NO debe rechazarse por "fuera de las franjas" — antes del
    # cambio de regla, 10:25 + 3h se saldria muy fuera de la franja.
    data = CitaCreate(
        cliente_id=cliente.id, vehiculo_id=vehiculo.id, servicio_id=servicio.id,
        fecha_hora=_fecha_semana(0, 0, 10, 25), duracion_estimada_horas=3.0,
    )
    cita = await CitaService.create_cita(test_session, data)
    assert cita.estado == "agendada"


@pytest.mark.asyncio
async def test_disponibilidad_no_bloquea_por_duracion_larga(
    test_session: AsyncSession, cliente: Cliente, vehiculo: Vehiculo, servicio: Servicio,
):
    # WHY: una cita con duracion larga (3h) solo debe ocupar su franja fija
    # de 15 min en el calendario — el resto del dia debe seguir disponible.
    data = CitaCreate(
        cliente_id=cliente.id, vehiculo_id=vehiculo.id, servicio_id=servicio.id,
        fecha_hora=_fecha_semana(0, 0, 9, 0), duracion_estimada_horas=3.0,
    )
    cita = await CitaService.create_cita(test_session, data)
    slots = await CitaService.get_disponibilidad(test_session, cita.fecha_hora.date())
    ocupados = [s for s in slots if not s["disponible"]]
    assert len(ocupados) == 2  # mismo caso de grid desalineado que test_disponibilidad_marca_slot_ocupado


@pytest.mark.asyncio
async def test_disponibilidad_domingo_sin_slots(test_session: AsyncSession, cita_creada):
    domingo = _fecha_semana(0, 6, 0, 0).date()
    slots = await CitaService.get_disponibilidad(test_session, domingo, tecnico_id=cita_creada.tecnico_id)
    assert slots == []


@pytest.mark.asyncio
async def test_crear_cita_fuera_de_franja_falla(
    test_session: AsyncSession, cliente: Cliente, vehiculo: Vehiculo, servicio: Servicio,
):
    # WHY: 11:00am cae en el hueco entre la franja de mañana (termina 10:40)
    # y la de tarde (empieza 13:00) — debe rechazarse.
    data = CitaCreate(
        cliente_id=cliente.id, vehiculo_id=vehiculo.id, servicio_id=servicio.id,
        fecha_hora=_fecha_semana(0, 0, 11, 0), duracion_estimada_horas=1.0,
    )
    with pytest.raises(ValueError, match="fuera de las franjas"):
        await CitaService.create_cita(test_session, data)


@pytest.mark.asyncio
async def test_crear_cita_domingo_falla(
    test_session: AsyncSession, cliente: Cliente, vehiculo: Vehiculo, servicio: Servicio,
):
    data = CitaCreate(
        cliente_id=cliente.id, vehiculo_id=vehiculo.id, servicio_id=servicio.id,
        fecha_hora=_fecha_semana(0, 6, 9, 0), duracion_estimada_horas=1.0,
    )
    with pytest.raises(ValueError, match="fuera de las franjas"):
        await CitaService.create_cita(test_session, data)


@pytest.mark.asyncio
async def test_crear_cita_sabado_manana_ok(
    test_session: AsyncSession, cliente: Cliente, vehiculo: Vehiculo, servicio: Servicio,
):
    data = CitaCreate(
        cliente_id=cliente.id, vehiculo_id=vehiculo.id, servicio_id=servicio.id,
        fecha_hora=_fecha_semana(0, 5, 9, 0), duracion_estimada_horas=0.5,
    )
    cita = await CitaService.create_cita(test_session, data)
    assert cita.estado == "agendada"


# ── Regresión: serialización Pydantic tras cada mutación ────────────────
# WHY: ver memoria feedback_selectinload_refresh_staleness.md — un refresh()
# sin attribute_names puede dejar columnas con onupdate=func.now() expiradas
# y volar MissingGreenlet solo al serializar, no en el service test solo.

@pytest.mark.asyncio
async def test_serializar_tras_confirmar_no_falla(test_session: AsyncSession, cita_creada):
    cita = await CitaService.confirmar_cita(test_session, cita_creada.id)
    _cita_to_response(cita)


@pytest.mark.asyncio
async def test_serializar_tras_reprogramar_no_falla(test_session: AsyncSession, cita_creada):
    req = CitaReprogramarRequest(nueva_fecha_hora=_fecha_semana(0, 1, 14, 0))
    cita = await CitaService.reprogramar_cita(test_session, cita_creada.id, req)
    _cita_to_response(cita)


# ── Regresión: campos denormalizados (cliente_nombre/vehiculo_descripcion/etc.)
# requieren eager-load de marca/línea en vehiculo — list_citas y get_citas_hoy
# deben traerlos o _cita_to_response revienta con MissingGreenlet al tocar
# vehiculo.descripcion_completa fuera del contexto async original.

@pytest.mark.asyncio
async def test_list_citas_serializa_con_nombres(test_session: AsyncSession, cita_creada):
    citas, total = await CitaService.list_citas(test_session, PaginationParams(page=1, per_page=10))
    assert total >= 1
    respuestas = [_cita_to_response(c) for c in citas]
    encontrada = next(r for r in respuestas if r.id == cita_creada.id)
    assert encontrada.vehiculo_descripcion  # no vacío, no crashea
    assert encontrada.cliente_nombre


@pytest.mark.asyncio
async def test_get_citas_hoy_serializa_con_nombres(test_session: AsyncSession, cliente: Cliente, vehiculo: Vehiculo, servicio: Servicio, tecnico: Empleado):
    # WHY: insercion ORM directa (no CitaService.create_cita) — este test
    # solo verifica que get_citas_hoy serializa sin crashear, no las reglas
    # de franjas horarias; "ahora mismo" casi nunca cae dentro de una franja
    # real y el dia de hoy puede ser domingo, así que create_cita la
    # rechazaría por una razón ajena a lo que este test cubre.
    cita = Cita(
        cliente_id=cliente.id, vehiculo_id=vehiculo.id, servicio_id=servicio.id,
        tecnico_id=tecnico.id, fecha_hora=datetime.now().replace(microsecond=0),
        duracion_estimada_horas=1.0, estado="agendada",
    )
    test_session.add(cita)
    await test_session.flush()
    citas = await CitaService.get_citas_hoy(test_session)
    respuestas = [_cita_to_response(c) for c in citas]
    assert any(r.vehiculo_descripcion for r in respuestas)
