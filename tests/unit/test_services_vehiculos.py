"""
tests/unit/test_services_vehiculos.py

WHY: Tests para el servicio de vehículos — Fase 2 (Vehículo) de
     docs/CTI_Implementacion_Escenarios.md. Cada test de escenario Gherkin
     lleva el ID original (VEHxxx) para trazabilidad con QA.

NOTE: VEH003 (cancelar registro con confirmación) y VEH021 (cambiar marca
      limpia línea) son comportamiento de frontend puro (VehiculoForm en
      Vehiculos.tsx) — no hay lógica de backend que probar, así que no
      tienen test unitario aquí.
"""

from __future__ import annotations

import uuid

import pydantic
import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.catalogos import (
    Ciudad, ClaseVehiculo, Color, Combustible, Linea, Marca, Pais, TipoCarroceria,
    TipoIdentificacion, TipoPersona,
)
from src.models.clientes import Cliente
from src.schemas.clientes import ClienteCreate
from src.schemas.common import PaginationParams
from src.schemas.vehiculos import VehiculoCreate, VehiculoRegistroRapido, VehiculoUpdate
from src.services.catalogos import CatalogoService
from src.services.clientes import ClienteService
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
        numero_identificacion="11111111",
        razon_social="Cliente Test Vehículos",
        direccion="Calle 1 #2-3",
        pais_id=pais_test.id,
        departamento_id=ciudad_test.departamento_id,
        ciudad_id=ciudad_test.id,
        telefono="3001112222",
        email="vehiculos@test.com",
    )
    cliente, _ = await ClienteService.create_cliente(test_session, data)
    return cliente


@pytest_asyncio.fixture
async def marca_2(test_session: AsyncSession) -> Marca:
    marca = Marca(nombre="Honda")
    test_session.add(marca)
    await test_session.flush()
    await test_session.refresh(marca)
    return marca


@pytest_asyncio.fixture
async def linea_2(test_session: AsyncSession, marca_2: Marca) -> Linea:
    linea = Linea(nombre="Civic", marca_id=marca_2.id)
    test_session.add(linea)
    await test_session.flush()
    await test_session.refresh(linea)
    return linea


def _vehiculo_data(
    cliente: Cliente,
    marca: Marca,
    linea: Linea,
    color: Color,
    clase_vehiculo: ClaseVehiculo,
    tipo_carroceria: TipoCarroceria,
    combustible: Combustible,
    patente: str = "ABC123",
    vin: str = "1HGCM82633A123456",
    motor: str = "MTR-0001",
    **overrides,
) -> VehiculoCreate:
    # WHY (QA Yasmin #38): el propietario ya no es un cliente_id obligatorio
    # — se deriva del Cliente de test (nombre + enlace opcional), mismo
    # patrón que usaría el asesor al encontrar un match en la búsqueda.
    data = dict(
        propietario_nombre=cliente.razon_social,
        propietario_cliente_id=cliente.id,
        patente=patente,
        vin=vin,
        motor=motor,
        marca_id=marca.id,
        linea_id=linea.id,
        color_id=color.id,
        año=2020,
        clase_vehiculo_id=clase_vehiculo.id,
        tipo_carroceria_id=tipo_carroceria.id,
        combustible_id=combustible.id,
        kilometraje=45000,
    )
    data.update(overrides)
    return VehiculoCreate(**data)


# ── VEH001, VEH004: Happy path registrar y consultar ────────────────────────


@pytest.mark.asyncio
async def test_veh001_registrar_vehiculo_completo(
    test_session: AsyncSession, cliente: Cliente, marca_test: Marca, linea_test: Linea, color_test: Color,
    clase_vehiculo_test: ClaseVehiculo, tipo_carroceria_test: TipoCarroceria, combustible_test: Combustible
):
    data = _vehiculo_data(cliente, marca_test, linea_test, color_test, clase_vehiculo_test, tipo_carroceria_test, combustible_test)
    vehiculo, creado = await VehiculoService.create_vehiculo(test_session, data)

    assert creado is True
    assert vehiculo.patente == "ABC123"
    assert vehiculo.marca_id == marca_test.id
    assert vehiculo.linea_id == linea_test.id
    assert vehiculo.color_id == color_test.id
    assert vehiculo.estado == "activo"  # RN-VEH-004


@pytest.mark.asyncio
async def test_veh004_consultar_por_placa(
    test_session: AsyncSession, cliente: Cliente, marca_test: Marca, linea_test: Linea, color_test: Color,
    clase_vehiculo_test: ClaseVehiculo, tipo_carroceria_test: TipoCarroceria, combustible_test: Combustible
):
    data = _vehiculo_data(cliente, marca_test, linea_test, color_test, clase_vehiculo_test, tipo_carroceria_test, combustible_test)
    await VehiculoService.create_vehiculo(test_session, data)

    found = await VehiculoService.get_by_patente(test_session, "abc123")  # RN-VEH-010, case-insensitive
    assert found is not None
    assert found.vin == "1HGCM82633A123456"


# ── VEH002: placa ya existente → carga sin duplicar ─────────────────────────


@pytest.mark.asyncio
async def test_veh002_placa_existente_carga_sin_duplicar(
    test_session: AsyncSession, cliente: Cliente, marca_test: Marca, linea_test: Linea, color_test: Color,
    clase_vehiculo_test: ClaseVehiculo, tipo_carroceria_test: TipoCarroceria, combustible_test: Combustible
):
    original = _vehiculo_data(cliente, marca_test, linea_test, color_test, clase_vehiculo_test, tipo_carroceria_test, combustible_test, patente="ABC123")
    vehiculo_1, creado_1 = await VehiculoService.create_vehiculo(test_session, original)
    assert creado_1 is True

    intento_duplicado = _vehiculo_data(
        cliente, marca_test, linea_test, color_test, clase_vehiculo_test, tipo_carroceria_test, combustible_test,
        patente="ABC123", vin="DIFFERENTVIN12345", motor="OTRO-MOTOR",
    )
    vehiculo_2, creado_2 = await VehiculoService.create_vehiculo(test_session, intento_duplicado)

    assert creado_2 is False
    assert vehiculo_2.id == vehiculo_1.id
    assert vehiculo_2.vin == "1HGCM82633A123456"  # no se sobrescribió con el intento duplicado

    pagination = PaginationParams(page=1, per_page=10)
    _, total = await VehiculoService.list_vehiculos(test_session, pagination)
    assert total == 1  # no se creó un segundo registro


# ── VEH006-VEH016: validaciones de forma (obligatorios) ─────────────────────


@pytest.mark.asyncio
async def test_veh006_placa_obligatoria():
    with pytest.raises(pydantic.ValidationError):
        VehiculoCreate(
            propietario_nombre="PROPIETARIO TEST", patente="", vin="1" * 17, motor="M1",
            marca_id=uuid.uuid4(), linea_id=uuid.uuid4(), color_id=uuid.uuid4(),
            año=2020, clase_vehiculo_id=uuid.uuid4(), tipo_carroceria_id=uuid.uuid4(), combustible_id=uuid.uuid4(),
        )


@pytest.mark.asyncio
async def test_veh007_marca_obligatoria():
    with pytest.raises(pydantic.ValidationError):
        VehiculoCreate(
            propietario_nombre="PROPIETARIO TEST", patente="ABC123", vin="1" * 17, motor="M1",
            linea_id=uuid.uuid4(), color_id=uuid.uuid4(),
            año=2020, clase_vehiculo_id=uuid.uuid4(), tipo_carroceria_id=uuid.uuid4(), combustible_id=uuid.uuid4(),
        )


@pytest.mark.asyncio
async def test_veh008_linea_obligatoria():
    with pytest.raises(pydantic.ValidationError):
        VehiculoCreate(
            propietario_nombre="PROPIETARIO TEST", patente="ABC123", vin="1" * 17, motor="M1",
            marca_id=uuid.uuid4(), color_id=uuid.uuid4(),
            año=2020, clase_vehiculo_id=uuid.uuid4(), tipo_carroceria_id=uuid.uuid4(), combustible_id=uuid.uuid4(),
        )


@pytest.mark.asyncio
async def test_veh009_lineas_filtradas_por_marca(
    test_session: AsyncSession, marca_test: Marca, linea_test: Linea, marca_2: Marca, linea_2: Linea
):
    lineas_marca_1 = await CatalogoService.list_lineas(test_session, marca_test.id)
    assert len(lineas_marca_1) == 1
    assert lineas_marca_1[0].id == linea_test.id

    lineas_marca_2 = await CatalogoService.list_lineas(test_session, marca_2.id)
    assert len(lineas_marca_2) == 1
    assert lineas_marca_2[0].id == linea_2.id


@pytest.mark.asyncio
async def test_veh010_anio_obligatorio():
    with pytest.raises(pydantic.ValidationError):
        VehiculoCreate(
            propietario_nombre="PROPIETARIO TEST", patente="ABC123", vin="1" * 17, motor="M1",
            marca_id=uuid.uuid4(), linea_id=uuid.uuid4(), color_id=uuid.uuid4(),
            clase_vehiculo_id=uuid.uuid4(), tipo_carroceria_id=uuid.uuid4(), combustible_id=uuid.uuid4(),
        )


@pytest.mark.asyncio
async def test_veh011_color_obligatorio():
    with pytest.raises(pydantic.ValidationError):
        VehiculoCreate(
            propietario_nombre="PROPIETARIO TEST", patente="ABC123", vin="1" * 17, motor="M1",
            marca_id=uuid.uuid4(), linea_id=uuid.uuid4(),
            año=2020, clase_vehiculo_id=uuid.uuid4(), tipo_carroceria_id=uuid.uuid4(), combustible_id=uuid.uuid4(),
        )


@pytest.mark.asyncio
async def test_veh012_clase_vehiculo_obligatoria():
    with pytest.raises(pydantic.ValidationError):
        VehiculoCreate(
            propietario_nombre="PROPIETARIO TEST", patente="ABC123", vin="1" * 17, motor="M1",
            marca_id=uuid.uuid4(), linea_id=uuid.uuid4(), color_id=uuid.uuid4(),
            año=2020, tipo_carroceria_id=uuid.uuid4(), combustible_id=uuid.uuid4(),
        )


@pytest.mark.asyncio
async def test_veh013_tipo_carroceria_obligatorio():
    with pytest.raises(pydantic.ValidationError):
        VehiculoCreate(
            propietario_nombre="PROPIETARIO TEST", patente="ABC123", vin="1" * 17, motor="M1",
            marca_id=uuid.uuid4(), linea_id=uuid.uuid4(), color_id=uuid.uuid4(),
            año=2020, clase_vehiculo_id=uuid.uuid4(), combustible_id=uuid.uuid4(),
        )


@pytest.mark.asyncio
async def test_veh014_combustible_obligatorio():
    with pytest.raises(pydantic.ValidationError):
        VehiculoCreate(
            propietario_nombre="PROPIETARIO TEST", patente="ABC123", vin="1" * 17, motor="M1",
            marca_id=uuid.uuid4(), linea_id=uuid.uuid4(), color_id=uuid.uuid4(),
            año=2020, clase_vehiculo_id=uuid.uuid4(), tipo_carroceria_id=uuid.uuid4(),
        )


@pytest.mark.asyncio
async def test_veh015_vin_obligatorio():
    with pytest.raises(pydantic.ValidationError):
        VehiculoCreate(
            propietario_nombre="PROPIETARIO TEST", patente="ABC123", motor="M1",
            marca_id=uuid.uuid4(), linea_id=uuid.uuid4(), color_id=uuid.uuid4(),
            año=2020, clase_vehiculo_id=uuid.uuid4(), tipo_carroceria_id=uuid.uuid4(), combustible_id=uuid.uuid4(),
        )


@pytest.mark.asyncio
async def test_veh016_motor_obligatorio():
    with pytest.raises(pydantic.ValidationError):
        VehiculoCreate(
            propietario_nombre="PROPIETARIO TEST", patente="ABC123", vin="1" * 17,
            marca_id=uuid.uuid4(), linea_id=uuid.uuid4(), color_id=uuid.uuid4(),
            año=2020, clase_vehiculo_id=uuid.uuid4(), tipo_carroceria_id=uuid.uuid4(), combustible_id=uuid.uuid4(),
        )


# ── VEH017/VEH018: VIN y motor únicos (vehículo genuinamente nuevo) ─────────


@pytest.mark.asyncio
async def test_veh017_vin_duplicado_rechaza(
    test_session: AsyncSession, cliente: Cliente, marca_test: Marca, linea_test: Linea, color_test: Color,
    clase_vehiculo_test: ClaseVehiculo, tipo_carroceria_test: TipoCarroceria, combustible_test: Combustible
):
    await VehiculoService.create_vehiculo(
        test_session, _vehiculo_data(cliente, marca_test, linea_test, color_test, clase_vehiculo_test, tipo_carroceria_test, combustible_test, patente="ABC123", vin="VINTEST0000000001")
    )

    duplicado = _vehiculo_data(
        cliente, marca_test, linea_test, color_test, clase_vehiculo_test, tipo_carroceria_test, combustible_test,
        patente="DEF456", vin="VINTEST0000000001", motor="OTRO-MOTOR",
    )
    with pytest.raises(ValueError, match="VIN"):
        await VehiculoService.create_vehiculo(test_session, duplicado)


@pytest.mark.asyncio
async def test_veh018_motor_duplicado_rechaza(
    test_session: AsyncSession, cliente: Cliente, marca_test: Marca, linea_test: Linea, color_test: Color,
    clase_vehiculo_test: ClaseVehiculo, tipo_carroceria_test: TipoCarroceria, combustible_test: Combustible
):
    await VehiculoService.create_vehiculo(
        test_session, _vehiculo_data(cliente, marca_test, linea_test, color_test, clase_vehiculo_test, tipo_carroceria_test, combustible_test, patente="ABC123", motor="MOTOR-UNICO")
    )

    duplicado = _vehiculo_data(
        cliente, marca_test, linea_test, color_test, clase_vehiculo_test, tipo_carroceria_test, combustible_test,
        patente="DEF456", vin="VINTEST0000000002", motor="MOTOR-UNICO",
    )
    with pytest.raises(ValueError, match="motor"):
        await VehiculoService.create_vehiculo(test_session, duplicado)


# ── VEH019/VEH020: creación "al vuelo" de marca/línea/color ─────────────────


@pytest.mark.asyncio
async def test_veh019_crear_marca_linea_color_al_vuelo(test_session: AsyncSession):
    marca, creada = await CatalogoService.get_or_create_marca(test_session, "Renault")
    assert creada is True

    linea, creada = await CatalogoService.get_or_create_linea(test_session, marca.id, "Duster")
    assert creada is True

    color, creado = await CatalogoService.get_or_create_color(test_session, "Naranja")
    assert creado is True


@pytest.mark.asyncio
async def test_veh020_reutiliza_marca_linea_color_existente(test_session: AsyncSession):
    marca_1, creada_1 = await CatalogoService.get_or_create_marca(test_session, "Renault")
    marca_2, creada_2 = await CatalogoService.get_or_create_marca(test_session, "  renault  ")  # espacios + minúsculas

    assert creada_1 is True
    assert creada_2 is False
    assert marca_1.id == marca_2.id

    linea_1, _ = await CatalogoService.get_or_create_linea(test_session, marca_1.id, "Duster")
    linea_2, creada_linea_2 = await CatalogoService.get_or_create_linea(test_session, marca_1.id, "DUSTER")
    assert creada_linea_2 is False
    assert linea_1.id == linea_2.id

    color_1, _ = await CatalogoService.get_or_create_color(test_session, "Naranja")
    color_2, creado_color_2 = await CatalogoService.get_or_create_color(test_session, "naranja")
    assert creado_color_2 is False
    assert color_1.id == color_2.id


# ── RN-VEH-005: línea debe pertenecer a la marca indicada ───────────────────


@pytest.mark.asyncio
async def test_linea_no_pertenece_a_marca_rechaza(
    test_session: AsyncSession, cliente: Cliente, marca_test: Marca, linea_2: Linea, color_test: Color,
    clase_vehiculo_test: ClaseVehiculo, tipo_carroceria_test: TipoCarroceria, combustible_test: Combustible,
):
    """linea_2 pertenece a marca_2, no a marca_test — debe rechazar (RN-VEH-005)."""
    data = _vehiculo_data(cliente, marca_test, linea_2, color_test, clase_vehiculo_test, tipo_carroceria_test, combustible_test)
    with pytest.raises(ValueError, match="no pertenece"):
        await VehiculoService.create_vehiculo(test_session, data)


# ── VEH005: actualizar conservando el mismo identificador (VIN/motor editable) ──


@pytest.mark.asyncio
async def test_veh005_actualizar_conservando_placa(
    test_session: AsyncSession, cliente: Cliente, marca_test: Marca, linea_test: Linea, color_test: Color,
    clase_vehiculo_test: ClaseVehiculo, tipo_carroceria_test: TipoCarroceria, combustible_test: Combustible
):
    data = _vehiculo_data(cliente, marca_test, linea_test, color_test, clase_vehiculo_test, tipo_carroceria_test, combustible_test)
    vehiculo, _ = await VehiculoService.create_vehiculo(test_session, data)

    actualizado = await VehiculoService.update_vehiculo(
        test_session, vehiculo.id, VehiculoUpdate(kilometraje=50000, vin="VINNUEVO000000001")
    )

    assert actualizado is not None
    assert actualizado.kilometraje == 50000
    assert actualizado.vin == "VINNUEVO000000001"  # VIN editable libremente (decisión confirmada)
    assert actualizado.patente == "ABC123"  # conserva el mismo identificador


@pytest.mark.asyncio
async def test_actualizar_vin_duplicado_rechaza(
    test_session: AsyncSession, cliente: Cliente, marca_test: Marca, linea_test: Linea, color_test: Color,
    clase_vehiculo_test: ClaseVehiculo, tipo_carroceria_test: TipoCarroceria, combustible_test: Combustible
):
    await VehiculoService.create_vehiculo(
        test_session, _vehiculo_data(cliente, marca_test, linea_test, color_test, clase_vehiculo_test, tipo_carroceria_test, combustible_test, patente="ABC123", vin="VINTEST0000000003")
    )
    otro, _ = await VehiculoService.create_vehiculo(
        test_session, _vehiculo_data(cliente, marca_test, linea_test, color_test, clase_vehiculo_test, tipo_carroceria_test, combustible_test, patente="DEF456", vin="VINTEST0000000004", motor="MOTOR-B")
    )

    with pytest.raises(ValueError, match="VIN"):
        await VehiculoService.update_vehiculo(test_session, otro.id, VehiculoUpdate(vin="VINTEST0000000003"))


# ── CRUD básico / listar / buscar / soft delete ─────────────────────────────


@pytest.mark.asyncio
async def test_list_vehiculos_by_cliente(
    test_session: AsyncSession, cliente: Cliente, marca_test: Marca, linea_test: Linea, color_test: Color,
    clase_vehiculo_test: ClaseVehiculo, tipo_carroceria_test: TipoCarroceria, combustible_test: Combustible
):
    data = _vehiculo_data(cliente, marca_test, linea_test, color_test, clase_vehiculo_test, tipo_carroceria_test, combustible_test)
    await VehiculoService.create_vehiculo(test_session, data)

    pagination = PaginationParams(page=1, per_page=10)
    vehiculos, total = await VehiculoService.list_vehiculos(test_session, pagination, cliente_id=cliente.id)
    assert total == 1

    vehiculos, total = await VehiculoService.list_vehiculos(test_session, pagination, cliente_id=uuid.uuid4())
    assert total == 0


@pytest.mark.asyncio
async def test_search_by_patente(
    test_session: AsyncSession, cliente: Cliente, marca_test: Marca, linea_test: Linea, color_test: Color,
    clase_vehiculo_test: ClaseVehiculo, tipo_carroceria_test: TipoCarroceria, combustible_test: Combustible
):
    data = _vehiculo_data(cliente, marca_test, linea_test, color_test, clase_vehiculo_test, tipo_carroceria_test, combustible_test)
    await VehiculoService.create_vehiculo(test_session, data)

    pagination = PaginationParams(page=1, per_page=10)
    vehiculos, total = await VehiculoService.search_vehiculos(test_session, "ABC", "patente", pagination=pagination)

    assert total == 1
    assert vehiculos[0].patente == "ABC123"


@pytest.mark.asyncio
async def test_search_by_vin(
    test_session: AsyncSession, cliente: Cliente, marca_test: Marca, linea_test: Linea, color_test: Color,
    clase_vehiculo_test: ClaseVehiculo, tipo_carroceria_test: TipoCarroceria, combustible_test: Combustible
):
    data = _vehiculo_data(cliente, marca_test, linea_test, color_test, clase_vehiculo_test, tipo_carroceria_test, combustible_test)
    await VehiculoService.create_vehiculo(test_session, data)

    pagination = PaginationParams(page=1, per_page=10)
    vehiculos, total = await VehiculoService.search_vehiculos(test_session, "1hgcm826", "vin", pagination=pagination)
    assert total == 1


@pytest.mark.asyncio
async def test_delete_vehiculo(
    test_session: AsyncSession, cliente: Cliente, marca_test: Marca, linea_test: Linea, color_test: Color,
    clase_vehiculo_test: ClaseVehiculo, tipo_carroceria_test: TipoCarroceria, combustible_test: Combustible
):
    data = _vehiculo_data(cliente, marca_test, linea_test, color_test, clase_vehiculo_test, tipo_carroceria_test, combustible_test)
    vehiculo, _ = await VehiculoService.create_vehiculo(test_session, data)

    result = await VehiculoService.delete_vehiculo(test_session, vehiculo.id)
    assert result is True

    found = await VehiculoService.get_by_id(test_session, vehiculo.id)
    assert found is None


@pytest.mark.asyncio
async def test_delete_nonexistent_returns_false(test_session: AsyncSession):
    result = await VehiculoService.delete_vehiculo(test_session, uuid.uuid4())
    assert result is False


@pytest.mark.asyncio
async def test_invalid_propietario_cliente_raises(
    test_session: AsyncSession, marca_test: Marca, linea_test: Linea, color_test: Color
):
    """WHY (QA Yasmin #38): propietario_cliente_id ya no es obligatorio,
    pero si se manda uno, debe existir — mismo criterio que antes con
    cliente_id, ahora aplicado a la FK opcional del Propietario."""
    data = VehiculoCreate(
        propietario_nombre="PROPIETARIO INEXISTENTE",
        propietario_cliente_id=uuid.uuid4(),  # Cliente inexistente
        patente="XYZ789", vin="1" * 17, motor="M-XYZ",
        marca_id=marca_test.id, linea_id=linea_test.id, color_id=color_test.id,
        año=2021, clase_vehiculo_id=uuid.uuid4(), tipo_carroceria_id=uuid.uuid4(), combustible_id=uuid.uuid4(),
    )
    with pytest.raises(ValueError, match="no existe"):
        await VehiculoService.create_vehiculo(test_session, data)


# ── Fase 2 (agente WhatsApp): registro rápido ────────────────────────────────


@pytest.mark.asyncio
async def test_crear_vehiculo_rapido_queda_incompleto(test_session: AsyncSession, cliente: Cliente):
    data = VehiculoRegistroRapido(cliente_id=cliente.id, patente="WSP001")
    vehiculo, creado = await VehiculoService.crear_vehiculo_rapido(test_session, data)

    assert creado is True
    assert vehiculo.patente == "WSP001"
    assert vehiculo.datos_completos is False
    assert vehiculo.marca_id is None
    assert vehiculo.vin is None
    assert vehiculo.descripcion_completa == "WSP001 (datos pendientes)"


@pytest.mark.asyncio
async def test_crear_vehiculo_rapido_reusa_si_placa_ya_existe(
    test_session: AsyncSession, cliente: Cliente, marca_test: Marca, linea_test: Linea, color_test: Color,
    clase_vehiculo_test: ClaseVehiculo, tipo_carroceria_test: TipoCarroceria, combustible_test: Combustible,
):
    completo = _vehiculo_data(cliente, marca_test, linea_test, color_test, clase_vehiculo_test, tipo_carroceria_test, combustible_test, patente="WSP002")
    original, _ = await VehiculoService.create_vehiculo(test_session, completo)

    data = VehiculoRegistroRapido(cliente_id=cliente.id, patente="WSP002")
    encontrado, creado = await VehiculoService.crear_vehiculo_rapido(test_session, data)

    assert creado is False
    assert encontrado.id == original.id
    assert encontrado.datos_completos is True  # no se degrada un registro ya completo


@pytest.mark.asyncio
async def test_crear_vehiculo_rapido_cliente_inexistente_falla(test_session: AsyncSession):
    data = VehiculoRegistroRapido(cliente_id=uuid.uuid4(), patente="WSP003")
    with pytest.raises(ValueError, match="no existe"):
        await VehiculoService.crear_vehiculo_rapido(test_session, data)


@pytest.mark.asyncio
async def test_list_vehiculos_filtra_por_datos_completos(
    test_session: AsyncSession, cliente: Cliente, marca_test: Marca, linea_test: Linea, color_test: Color,
    clase_vehiculo_test: ClaseVehiculo, tipo_carroceria_test: TipoCarroceria, combustible_test: Combustible,
):
    await VehiculoService.create_vehiculo(test_session, _vehiculo_data(cliente, marca_test, linea_test, color_test, clase_vehiculo_test, tipo_carroceria_test, combustible_test, patente="COM001"))
    await VehiculoService.crear_vehiculo_rapido(test_session, VehiculoRegistroRapido(cliente_id=cliente.id, patente="INCOMP01"))

    pagination = PaginationParams(page=1, per_page=50)
    _, total_incompletos = await VehiculoService.list_vehiculos(test_session, pagination, datos_completos=False)
    _, total_completos = await VehiculoService.list_vehiculos(test_session, pagination, datos_completos=True)

    assert total_incompletos == 1
    assert total_completos == 1


@pytest.mark.asyncio
async def test_serializar_list_item_vehiculo_rapido_no_falla(test_session: AsyncSession, cliente: Cliente):
    """
    WHY: regresión — _to_list_item (src/api/vehiculos.py) construye
    VehiculoListItem campo por campo (no model_validate), así que agregar un
    campo al schema sin agregarlo también ahí pasa los tests de servicio
    (que no tocan la capa API) pero revienta 500 en /vehiculos/ real. Pasó
    con datos_completos — este test lo cubre para el futuro.
    """
    from src.api.vehiculos import _to_list_item

    data = VehiculoRegistroRapido(cliente_id=cliente.id, patente="WSP004")
    vehiculo, _ = await VehiculoService.crear_vehiculo_rapido(test_session, data)
    vehiculo_completo = await VehiculoService.get_by_id(test_session, vehiculo.id)

    item = _to_list_item(vehiculo_completo)
    assert item.datos_completos is False
    assert item.color_nombre is None


@pytest.mark.asyncio
async def test_completar_vehiculo_rapido_marca_datos_completos(
    test_session: AsyncSession, cliente: Cliente, marca_test: Marca, linea_test: Linea, color_test: Color,
    clase_vehiculo_test: ClaseVehiculo, tipo_carroceria_test: TipoCarroceria, combustible_test: Combustible,
):
    """WHY: cierra el ciclo del registro rápido — cuando el asesor completa
    los campos que faltaban, datos_completos debe pasar solo a True."""
    data = VehiculoRegistroRapido(cliente_id=cliente.id, patente="WSP005")
    vehiculo, _ = await VehiculoService.crear_vehiculo_rapido(test_session, data)
    assert vehiculo.datos_completos is False

    completo = await VehiculoService.update_vehiculo(
        test_session, vehiculo.id,
        VehiculoUpdate(
            vin="1HGCM82633A999999", motor="MTR-WSP-005",
            marca_id=marca_test.id, linea_id=linea_test.id, color_id=color_test.id,
            año=2021, clase_vehiculo_id=clase_vehiculo_test.id, tipo_carroceria_id=tipo_carroceria_test.id,
            combustible_id=combustible_test.id,
        ),
    )
    assert completo.datos_completos is True


@pytest.mark.asyncio
async def test_editar_vehiculo_incompleto_sin_tocar_catalogos_no_falla(
    test_session: AsyncSession, cliente: Cliente,
):
    """WHY: una edición parcial (ej. solo agregar kilometraje) sobre un
    vehículo de registro rápido no debe intentar validar marca/línea/color
    si el update no los toca — quedan en None y sigue incompleto."""
    data = VehiculoRegistroRapido(cliente_id=cliente.id, patente="WSP006")
    vehiculo, _ = await VehiculoService.crear_vehiculo_rapido(test_session, data)

    actualizado = await VehiculoService.update_vehiculo(
        test_session, vehiculo.id, VehiculoUpdate(kilometraje=15000),
    )
    assert actualizado.datos_completos is False
    assert actualizado.kilometraje == 15000


# ── QA Yasmin (docs/CTI_Fixes_QA_Yasmin.md, ago 2026) — Módulo Vehículo ──────


@pytest.mark.asyncio
async def test_yasmin_38_propietario_sin_cliente_no_obliga_crear_cliente(
    test_session: AsyncSession, marca_test: Marca, linea_test: Linea, color_test: Color,
    clase_vehiculo_test: ClaseVehiculo, tipo_carroceria_test: TipoCarroceria, combustible_test: Combustible,
):
    """
    Ítem 38: el propietario del vehículo no necesariamente es un Cliente
    registrado — debe poder guardarse solo el nombre de la tarjeta de
    propiedad, sin enlazar ni obligar a crear un Cliente.
    """
    data = VehiculoCreate(
        propietario_nombre="Dueño Sin Registrar",
        patente="PSC001", vin="1" * 17, motor="M-PSC-001",
        marca_id=marca_test.id, linea_id=linea_test.id, color_id=color_test.id,
        año=2020, clase_vehiculo_id=clase_vehiculo_test.id,
        tipo_carroceria_id=tipo_carroceria_test.id, combustible_id=combustible_test.id,
    )
    vehiculo, creado = await VehiculoService.create_vehiculo(test_session, data)

    assert creado is True
    assert vehiculo.propietario.nombre == "DUEÑO SIN REGISTRAR"  # mayúsculas obligatorias
    assert vehiculo.propietario.cliente_id is None


@pytest.mark.asyncio
async def test_yasmin_38_propietario_enlazado_a_cliente(
    test_session: AsyncSession, cliente: Cliente, marca_test: Marca, linea_test: Linea, color_test: Color,
    clase_vehiculo_test: ClaseVehiculo, tipo_carroceria_test: TipoCarroceria, combustible_test: Combustible,
):
    """Ítem 38 (caso inverso): si el propietario sí coincide con un Cliente
    registrado, queda enlazado vía Propietario.cliente_id."""
    data = _vehiculo_data(cliente, marca_test, linea_test, color_test, clase_vehiculo_test, tipo_carroceria_test, combustible_test, patente="PEC001")
    vehiculo, _ = await VehiculoService.create_vehiculo(test_session, data)

    assert vehiculo.propietario.cliente_id == cliente.id


@pytest.mark.asyncio
async def test_yasmin_36_editar_propietario_muta_registro_existente(
    test_session: AsyncSession, cliente: Cliente, marca_test: Marca, linea_test: Linea, color_test: Color,
    clase_vehiculo_test: ClaseVehiculo, tipo_carroceria_test: TipoCarroceria, combustible_test: Combustible,
):
    """Ítem 36: editar el propietario debe reflejarse en el vehículo (antes
    el campo ni siquiera se mostraba/enviaba en edición)."""
    data = _vehiculo_data(cliente, marca_test, linea_test, color_test, clase_vehiculo_test, tipo_carroceria_test, combustible_test, patente="EDP001")
    vehiculo, _ = await VehiculoService.create_vehiculo(test_session, data)
    propietario_original_id = vehiculo.propietario_id

    actualizado = await VehiculoService.update_vehiculo(
        test_session, vehiculo.id,
        VehiculoUpdate(propietario_nombre="Nuevo Propietario", propietario_cliente_id=None),
    )

    assert actualizado.propietario_id == propietario_original_id  # muta el mismo registro, no crea uno nuevo
    assert actualizado.propietario.nombre == "NUEVO PROPIETARIO"
    assert actualizado.propietario.cliente_id is None


@pytest.mark.asyncio
async def test_yasmin_23_placa_formato_invalido_rechaza():
    with pytest.raises(pydantic.ValidationError, match="formato"):
        VehiculoCreate(
            propietario_nombre="X", patente="AB1234", vin="1" * 17, motor="M1",
            marca_id=uuid.uuid4(), linea_id=uuid.uuid4(), color_id=uuid.uuid4(),
            año=2020, clase_vehiculo_id=uuid.uuid4(), tipo_carroceria_id=uuid.uuid4(), combustible_id=uuid.uuid4(),
        )


@pytest.mark.asyncio
async def test_yasmin_37_año_mayor_al_actual_rechaza():
    from datetime import date
    with pytest.raises(pydantic.ValidationError):
        VehiculoCreate(
            propietario_nombre="X", patente="ABC123", vin="1" * 17, motor="M1",
            marca_id=uuid.uuid4(), linea_id=uuid.uuid4(), color_id=uuid.uuid4(),
            año=date.today().year + 1,
            clase_vehiculo_id=uuid.uuid4(), tipo_carroceria_id=uuid.uuid4(), combustible_id=uuid.uuid4(),
        )


@pytest.mark.asyncio
async def test_yasmin_32_placa_no_editable_con_ordenes_asociadas(
    test_session: AsyncSession, cliente: Cliente, marca_test: Marca, linea_test: Linea, color_test: Color,
    clase_vehiculo_test: ClaseVehiculo, tipo_carroceria_test: TipoCarroceria, combustible_test: Combustible,
):
    """
    Ítem 32 (resuelve VEH005): la placa solo es editable si el vehículo no
    tiene órdenes de trabajo asociadas — se inserta una orden mínima
    directamente para probar el gate, sin pasar por todo el flujo de
    creación de OS (fuera de alcance de este módulo).
    """
    from datetime import datetime, timezone

    from src.models.ordenes_trabajo import OrdenTrabajo

    data = _vehiculo_data(cliente, marca_test, linea_test, color_test, clase_vehiculo_test, tipo_carroceria_test, combustible_test, patente="LCK001")
    vehiculo, _ = await VehiculoService.create_vehiculo(test_session, data)

    orden = OrdenTrabajo(
        numero_orden="ORD-TEST-0001",
        cliente_id=cliente.id,
        vehiculo_id=vehiculo.id,
        asesor_posventa_id=uuid.uuid4(),
        fecha_vencimiento_soat=datetime.now(timezone.utc),
        fecha_vencimiento_tecnomecanica=datetime.now(timezone.utc),
        motivo_ingreso="Prueba de bloqueo de placa",
    )
    test_session.add(orden)
    await test_session.flush()

    with pytest.raises(ValueError, match="órdenes de trabajo"):
        await VehiculoService.update_vehiculo(test_session, vehiculo.id, VehiculoUpdate(patente="NEW999"))

    # Otros campos sí se pueden editar aunque la placa esté bloqueada.
    actualizado = await VehiculoService.update_vehiculo(test_session, vehiculo.id, VehiculoUpdate(kilometraje=1000))
    assert actualizado.kilometraje == 1000


@pytest.mark.asyncio
async def test_yasmin_20_marca_asociada_a_importador(test_session: AsyncSession):
    """Ítem 20: Marca debe poder asociarse a un Importador (catálogo nuevo)."""
    from src.schemas.catalogos import MarcaUpdate

    importador = await CatalogoService.crear_importador(test_session, "Importador Test SAS")
    marca, _ = await CatalogoService.get_or_create_marca(test_session, "MarcaConImportador")

    actualizada = await CatalogoService.update_marca(
        test_session, marca.id, MarcaUpdate(importador_id=importador.id)
    )
    assert actualizada.importador_id == importador.id
