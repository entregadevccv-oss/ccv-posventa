"""
tests/unit/test_services_clientes.py

WHY: Tests para el servicio de clientes — Fase 1 (Cliente) de
     docs/CTI_Implementacion_Escenarios.md. Cada test lleva el ID del
     escenario Gherkin original (CLxxx) para trazabilidad con QA.

NOTE: CL025 y CL026 (cancelar registro/edición con confirmación) son
      comportamiento puramente de frontend (modal de confirmación antes de
      descartar cambios sin guardar) — no hay lógica de backend que probar,
      así que no tienen test unitario aquí. Ver frontend/src/pages/Clientes.tsx
      (ConfirmDescartar).
"""

from __future__ import annotations

import uuid

import pydantic
import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.catalogos import Ciudad, Departamento, Pais, TipoIdentificacion, TipoPersona
from src.schemas.clientes import ClienteCreate, ClienteRegistroRapido, ClienteUpdate
from src.schemas.common import PaginationParams
from src.services.catalogos import CatalogoService
from src.services.clientes import ClienteService

# ── Fixtures adicionales (CE natural, segundo departamento/ciudad) ──────────

@pytest_asyncio.fixture
async def tipo_identificacion_ce(
    test_session: AsyncSession, tipo_persona_natural: TipoPersona
) -> TipoIdentificacion:
    ti = TipoIdentificacion(codigo="CE", nombre="Cédula de Extranjería")
    ti.tipos_persona.append(tipo_persona_natural)
    test_session.add(ti)
    await test_session.flush()
    await test_session.refresh(ti)
    return ti


@pytest_asyncio.fixture
async def departamento_2(test_session: AsyncSession) -> Departamento:
    dep = Departamento(nombre="Antioquia")
    test_session.add(dep)
    await test_session.flush()
    await test_session.refresh(dep)
    return dep


@pytest_asyncio.fixture
async def ciudad_2(test_session: AsyncSession, departamento_2: Departamento) -> Ciudad:
    ciudad = Ciudad(nombre="Medellín", departamento_id=departamento_2.id)
    test_session.add(ciudad)
    await test_session.flush()
    await test_session.refresh(ciudad)
    return ciudad


def _cliente_data(
    tipo_persona: TipoPersona,
    tipo_identificacion: TipoIdentificacion,
    ciudad: Ciudad,
    numero_identificacion: str = "12345678",
    razon_social: str = "Cliente Test",
    digito_verificacion: str | None = None,
    *,
    pais: Pais,
    **overrides,
) -> ClienteCreate:
    data = dict(
        tipo_persona_id=tipo_persona.id,
        tipo_identificacion_id=tipo_identificacion.id,
        numero_identificacion=numero_identificacion,
        digito_verificacion=digito_verificacion,
        razon_social=razon_social,
        direccion="Calle 123 #45-67",
        pais_id=pais.id,
        departamento_id=ciudad.departamento_id,
        ciudad_id=ciudad.id,
        telefono="3001234567",
        email="cliente@test.com",
    )
    data.update(overrides)
    return ClienteCreate(**data)


# ── CL001-CL003: Consultar Cliente ──────────────────────────────────────────


@pytest.mark.asyncio
async def test_cl001_consultar_por_identificacion_o_razon_social(
    test_session: AsyncSession, tipo_persona_natural: TipoPersona,
    tipo_identificacion_cc: TipoIdentificacion, ciudad_test: Ciudad, pais_test: Pais,
):
    data = _cliente_data(tipo_persona_natural, tipo_identificacion_cc, ciudad_test, "11111111", "Juan Pérez", pais=pais_test)
    await ClienteService.create_cliente(test_session, data)

    por_id = await ClienteService.buscar(test_session, identificacion="11111111")
    assert len(por_id) == 1
    assert por_id[0].razon_social == "JUAN PÉREZ"  # mayúsculas obligatorias (pedido ago 2026)

    por_razon = await ClienteService.buscar(test_session, razon_social="Juan Pérez")
    assert len(por_razon) == 1
    assert por_razon[0].numero_identificacion == "11111111"


@pytest.mark.asyncio
async def test_cl002_multiples_coincidencias_por_razon_social(
    test_session: AsyncSession, tipo_persona_natural: TipoPersona,
    tipo_identificacion_cc: TipoIdentificacion, ciudad_test: Ciudad, pais_test: Pais,
):
    await ClienteService.create_cliente(
        test_session, _cliente_data(tipo_persona_natural, tipo_identificacion_cc, ciudad_test, "22222222", "Constructora ABC", pais=pais_test)
    )
    await ClienteService.create_cliente(
        test_session, _cliente_data(tipo_persona_natural, tipo_identificacion_cc, ciudad_test, "33333333", "Constructora ABC Norte", pais=pais_test)
    )

    resultados = await ClienteService.buscar(test_session, razon_social="Constructora")
    assert len(resultados) == 2


@pytest.mark.asyncio
async def test_cl003_cliente_no_existe_sin_resultados(test_session: AsyncSession):
    resultados = await ClienteService.buscar(test_session, identificacion="99999999")
    assert resultados == []


# ── CL004-CL006: Happy path registrar ───────────────────────────────────────


@pytest.mark.asyncio
async def test_cl004_registrar_persona_natural_cc(
    test_session: AsyncSession, tipo_persona_natural: TipoPersona,
    tipo_identificacion_cc: TipoIdentificacion, ciudad_test: Ciudad, pais_test: Pais,
):
    data = _cliente_data(tipo_persona_natural, tipo_identificacion_cc, ciudad_test, "44444444", pais=pais_test)
    cliente, creado = await ClienteService.create_cliente(test_session, data)

    assert creado is True
    assert cliente.tipo_identificacion_id == tipo_identificacion_cc.id
    # RN-CLI-006: todo cliente nace "Activo" (representado como deleted_at IS NULL)
    assert cliente.deleted_at is None


@pytest.mark.asyncio
async def test_cl005_registrar_persona_natural_ce(
    test_session: AsyncSession, tipo_persona_natural: TipoPersona,
    tipo_identificacion_ce: TipoIdentificacion, ciudad_test: Ciudad, pais_test: Pais,
):
    data = _cliente_data(tipo_persona_natural, tipo_identificacion_ce, ciudad_test, "55555555", pais=pais_test)
    cliente, creado = await ClienteService.create_cliente(test_session, data)

    assert creado is True
    assert cliente.tipo_identificacion_id == tipo_identificacion_ce.id


@pytest.mark.asyncio
async def test_cl006_registrar_persona_juridica_nit(
    test_session: AsyncSession, tipo_persona_juridica: TipoPersona,
    tipo_identificacion_nit: TipoIdentificacion, ciudad_test: Ciudad, pais_test: Pais,
):
    """WHY: digito_verificacion ahora se CALCULA server-side (algoritmo
    módulo-11 de la DIAN, ver src/core/dian.py) — lo que se envíe en el
    request se ignora para NIT, así que "7" (valor enviado) es distinto
    del "8" real calculado para 900123456."""
    data = _cliente_data(
        tipo_persona_juridica, tipo_identificacion_nit, ciudad_test,
        "900123456", "Autopartes SAS", digito_verificacion="7", pais=pais_test,
    )
    cliente, creado = await ClienteService.create_cliente(test_session, data)

    assert creado is True
    assert cliente.digito_verificacion == "8"


# ── CL007-CL011, CL014, CL016-CL018, CL020-CL023: validaciones de forma ─────


@pytest.mark.asyncio
async def test_cl007_tipo_persona_obligatorio():
    with pytest.raises(pydantic.ValidationError):
        ClienteCreate(
            tipo_identificacion_id=uuid.uuid4(), numero_identificacion="1",
            razon_social="X", direccion="CL 1 # 2-3", pais_id=uuid.uuid4(), departamento_id=uuid.uuid4(),
            ciudad_id=uuid.uuid4(), telefono="3001234567", email="a@b.com",
        )


@pytest.mark.asyncio
async def test_cl008_tipo_identificacion_obligatorio():
    with pytest.raises(pydantic.ValidationError):
        ClienteCreate(
            tipo_persona_id=uuid.uuid4(), numero_identificacion="1",
            razon_social="X", direccion="CL 1 # 2-3", pais_id=uuid.uuid4(), departamento_id=uuid.uuid4(),
            ciudad_id=uuid.uuid4(), telefono="3001234567", email="a@b.com",
        )


@pytest.mark.asyncio
async def test_cl009_solo_nit_valido_para_juridica(
    test_session: AsyncSession, tipo_persona_juridica: TipoPersona,
    tipo_identificacion_cc: TipoIdentificacion, ciudad_test: Ciudad, pais_test: Pais,
):
    """RN-CLI-001: CC no es válido para Persona Jurídica."""
    data = _cliente_data(tipo_persona_juridica, tipo_identificacion_cc, ciudad_test, "66666666", pais=pais_test)
    with pytest.raises(ValueError, match="no es válido"):
        await ClienteService.create_cliente(test_session, data)


@pytest.mark.asyncio
async def test_cl010_solo_tipos_validos_para_natural(
    test_session: AsyncSession, tipo_persona_natural: TipoPersona,
    tipo_identificacion_nit: TipoIdentificacion, ciudad_test: Ciudad, pais_test: Pais,
):
    """RN-CLI-001: NIT no es válido para Persona Natural."""
    data = _cliente_data(tipo_persona_natural, tipo_identificacion_nit, ciudad_test, "77777777", pais=pais_test)
    with pytest.raises(ValueError, match="no es válido"):
        await ClienteService.create_cliente(test_session, data)


@pytest.mark.asyncio
async def test_cl011_numero_identificacion_obligatorio():
    with pytest.raises(pydantic.ValidationError):
        ClienteCreate(
            tipo_persona_id=uuid.uuid4(), tipo_identificacion_id=uuid.uuid4(),
            numero_identificacion="", razon_social="X", direccion="CL 1 # 2-3",
            pais_id=uuid.uuid4(), departamento_id=uuid.uuid4(), ciudad_id=uuid.uuid4(),
            telefono="3001234567", email="a@b.com",
        )


@pytest.mark.asyncio
async def test_cl012_nit_sin_digito_verificacion_se_calcula_solo(
    test_session: AsyncSession, tipo_persona_juridica: TipoPersona,
    tipo_identificacion_nit: TipoIdentificacion, ciudad_test: Ciudad, pais_test: Pais,
):
    """
    RN-CLI-010 / CL012 (resuelto ago 2026): ya no se exige que el cliente
    mande digito_verificacion — se calcula server-side con el algoritmo
    módulo-11 de la DIAN (src/core/dian.py) aunque el request no lo incluya.
    """
    data = _cliente_data(
        tipo_persona_juridica, tipo_identificacion_nit, ciudad_test,
        "900654321", "Otra SAS", digito_verificacion=None, pais=pais_test,
    )
    cliente, creado = await ClienteService.create_cliente(test_session, data)

    assert creado is True
    assert cliente.digito_verificacion == "0"


@pytest.mark.asyncio
async def test_cl014_razon_social_obligatoria():
    with pytest.raises(pydantic.ValidationError):
        ClienteCreate(
            tipo_persona_id=uuid.uuid4(), tipo_identificacion_id=uuid.uuid4(),
            numero_identificacion="1", razon_social="", direccion="CL 1 # 2-3",
            pais_id=uuid.uuid4(), departamento_id=uuid.uuid4(), ciudad_id=uuid.uuid4(),
            telefono="3001234567", email="a@b.com",
        )


@pytest.mark.asyncio
async def test_cl016_direccion_obligatoria():
    with pytest.raises(pydantic.ValidationError):
        ClienteCreate(
            tipo_persona_id=uuid.uuid4(), tipo_identificacion_id=uuid.uuid4(),
            numero_identificacion="1", razon_social="X", direccion="",
            pais_id=uuid.uuid4(), departamento_id=uuid.uuid4(), ciudad_id=uuid.uuid4(),
            telefono="3001234567", email="a@b.com",
        )


@pytest.mark.asyncio
async def test_cl017_departamento_obligatorio():
    with pytest.raises(pydantic.ValidationError):
        ClienteCreate(
            tipo_persona_id=uuid.uuid4(), tipo_identificacion_id=uuid.uuid4(),
            numero_identificacion="1", razon_social="X", direccion="CL 1 # 2-3",
            pais_id=uuid.uuid4(), ciudad_id=uuid.uuid4(),
            telefono="3001234567", email="a@b.com",
        )


@pytest.mark.asyncio
async def test_cl018_ciudad_obligatoria():
    with pytest.raises(pydantic.ValidationError):
        ClienteCreate(
            tipo_persona_id=uuid.uuid4(), tipo_identificacion_id=uuid.uuid4(),
            numero_identificacion="1", razon_social="X", direccion="CL 1 # 2-3",
            pais_id=uuid.uuid4(), departamento_id=uuid.uuid4(), telefono="3001234567", email="a@b.com",
        )


@pytest.mark.asyncio
async def test_cl020_email_obligatorio():
    with pytest.raises(pydantic.ValidationError):
        ClienteCreate(
            tipo_persona_id=uuid.uuid4(), tipo_identificacion_id=uuid.uuid4(),
            numero_identificacion="1", razon_social="X", direccion="CL 1 # 2-3",
            pais_id=uuid.uuid4(), departamento_id=uuid.uuid4(), ciudad_id=uuid.uuid4(),
            telefono="3001234567",
        )


@pytest.mark.asyncio
async def test_cl021_email_formato_invalido():
    with pytest.raises(pydantic.ValidationError):
        ClienteCreate(
            tipo_persona_id=uuid.uuid4(), tipo_identificacion_id=uuid.uuid4(),
            numero_identificacion="1", razon_social="X", direccion="CL 1 # 2-3",
            pais_id=uuid.uuid4(), departamento_id=uuid.uuid4(), ciudad_id=uuid.uuid4(),
            telefono="3001234567", email="no-es-un-email",
        )


@pytest.mark.asyncio
async def test_cl022_movil_obligatorio():
    with pytest.raises(pydantic.ValidationError):
        ClienteCreate(
            tipo_persona_id=uuid.uuid4(), tipo_identificacion_id=uuid.uuid4(),
            numero_identificacion="1", razon_social="X", direccion="CL 1 # 2-3",
            pais_id=uuid.uuid4(), departamento_id=uuid.uuid4(), ciudad_id=uuid.uuid4(),
            email="a@b.com",
        )


@pytest.mark.asyncio
async def test_cl023_movil_formato_invalido():
    with pytest.raises(pydantic.ValidationError):
        ClienteCreate(
            tipo_persona_id=uuid.uuid4(), tipo_identificacion_id=uuid.uuid4(),
            numero_identificacion="1", razon_social="X", direccion="CL 1 # 2-3",
            pais_id=uuid.uuid4(), departamento_id=uuid.uuid4(), ciudad_id=uuid.uuid4(),
            telefono="12345", email="a@b.com",
        )


# ── CL012 (variante): RN-CLI-005 ciudad debe pertenecer al departamento ────


@pytest.mark.asyncio
async def test_cl019_ciudad_debe_pertenecer_a_departamento(
    test_session: AsyncSession, tipo_persona_natural: TipoPersona,
    tipo_identificacion_cc: TipoIdentificacion, ciudad_test: Ciudad, departamento_2: Departamento,
    pais_test: Pais,
):
    """RN-CLI-005: ciudad_id (de un departamento) no puede usarse con otro departamento_id."""
    data = _cliente_data(
        tipo_persona_natural, tipo_identificacion_cc, ciudad_test,
        "88888888", departamento_id=departamento_2.id,  # departamento distinto al de ciudad_test
        pais=pais_test,
    )
    with pytest.raises(ValueError, match="no pertenece"):
        await ClienteService.create_cliente(test_session, data)


@pytest.mark.asyncio
async def test_cl019_ciudades_filtradas_por_departamento(
    test_session: AsyncSession, ciudad_test: Ciudad, ciudad_2: Ciudad,
):
    ciudades_dep1 = await CatalogoService.list_ciudades(test_session, ciudad_test.departamento_id)
    assert len(ciudades_dep1) == 1
    assert ciudades_dep1[0].id == ciudad_test.id


# ── CL013: upsert sin duplicar ───────────────────────────────────────────────


@pytest.mark.asyncio
async def test_cl013_id_existente_carga_sin_duplicar(
    test_session: AsyncSession, tipo_persona_natural: TipoPersona,
    tipo_identificacion_cc: TipoIdentificacion, ciudad_test: Ciudad, pais_test: Pais,
):
    data = _cliente_data(tipo_persona_natural, tipo_identificacion_cc, ciudad_test, "10101010", "Primer Registro", pais=pais_test)
    original, creado_1 = await ClienteService.create_cliente(test_session, data)
    assert creado_1 is True

    duplicado = _cliente_data(tipo_persona_natural, tipo_identificacion_cc, ciudad_test, "10101010", "Intento Duplicado", pais=pais_test)
    existente, creado_2 = await ClienteService.create_cliente(test_session, duplicado)

    assert creado_2 is False
    assert existente.id == original.id
    assert existente.razon_social == "PRIMER REGISTRO"  # no se sobrescribió con el intento duplicado

    pagination = PaginationParams(page=1, per_page=10)
    _, total = await ClienteService.list_clientes(test_session, pagination)
    assert total == 1  # no se creó un segundo registro


# ── CL015: misma razón social, distinto ID ──────────────────────────────────


@pytest.mark.asyncio
async def test_cl015_misma_razon_social_distinto_id_permitido(
    test_session: AsyncSession, tipo_persona_natural: TipoPersona,
    tipo_identificacion_cc: TipoIdentificacion, ciudad_test: Ciudad, pais_test: Pais,
):
    data1 = _cliente_data(tipo_persona_natural, tipo_identificacion_cc, ciudad_test, "20202020", "Homónimo", pais=pais_test)
    data2 = _cliente_data(tipo_persona_natural, tipo_identificacion_cc, ciudad_test, "30303030", "Homónimo", pais=pais_test)

    _, creado1 = await ClienteService.create_cliente(test_session, data1)
    _, creado2 = await ClienteService.create_cliente(test_session, data2)

    assert creado1 is True
    assert creado2 is True


@pytest.mark.asyncio
async def test_rn_cli_003_email_no_es_unico(
    test_session: AsyncSession, tipo_persona_natural: TipoPersona,
    tipo_identificacion_cc: TipoIdentificacion, ciudad_test: Ciudad, pais_test: Pais,
):
    """RN-CLI-003: el email no es único — dos clientes distintos pueden compartirlo."""
    data1 = _cliente_data(
        tipo_persona_natural, tipo_identificacion_cc, ciudad_test,
        "50505050", "Cliente Uno", email="compartido@test.com", pais=pais_test,
    )
    data2 = _cliente_data(
        tipo_persona_natural, tipo_identificacion_cc, ciudad_test,
        "60606060", "Cliente Dos", email="compartido@test.com", pais=pais_test,
    )

    _, creado1 = await ClienteService.create_cliente(test_session, data1)
    _, creado2 = await ClienteService.create_cliente(test_session, data2)

    assert creado1 is True
    assert creado2 is True


# ── CL024: actualizar conservando el mismo identificador ────────────────────


@pytest.mark.asyncio
async def test_cl024_actualizar_conservando_identificador(
    test_session: AsyncSession, tipo_persona_natural: TipoPersona,
    tipo_identificacion_cc: TipoIdentificacion, ciudad_test: Ciudad, pais_test: Pais,
):
    data = _cliente_data(tipo_persona_natural, tipo_identificacion_cc, ciudad_test, "40404040", "Nombre Original", pais=pais_test)
    cliente, _ = await ClienteService.create_cliente(test_session, data)

    actualizado = await ClienteService.update_cliente(
        test_session, cliente.id, ClienteUpdate(razon_social="Nombre Actualizado")
    )

    assert actualizado is not None
    assert actualizado.razon_social == "NOMBRE ACTUALIZADO"
    assert actualizado.numero_identificacion == "40404040"  # conserva el mismo identificador
    assert actualizado.tipo_identificacion_id == tipo_identificacion_cc.id


# ── Fase 2 (agente WhatsApp): registro rápido ────────────────────────────────


@pytest.mark.asyncio
async def test_crear_cliente_rapido_queda_incompleto(
    test_session: AsyncSession, tipo_persona_natural: TipoPersona, pais_test: Pais,
):
    data = ClienteRegistroRapido(razon_social="Lead WhatsApp", telefono="3009998877")
    cliente = await ClienteService.crear_cliente_rapido(test_session, data)

    assert cliente.razon_social == "LEAD WHATSAPP"
    assert cliente.telefono == "3009998877"
    assert cliente.datos_completos is False
    assert cliente.tipo_persona_id == tipo_persona_natural.id
    assert cliente.numero_identificacion is None
    assert cliente.direccion is None


@pytest.mark.asyncio
async def test_crear_cliente_rapido_reusa_si_ya_existe_por_telefono(
    test_session: AsyncSession, tipo_persona_natural: TipoPersona, pais_test: Pais,
):
    data = ClienteRegistroRapido(razon_social="Lead WhatsApp", telefono="3009998877")
    primero = await ClienteService.crear_cliente_rapido(test_session, data)

    data2 = ClienteRegistroRapido(razon_social="Nombre distinto", telefono="3009998877")
    segundo = await ClienteService.crear_cliente_rapido(test_session, data2)

    assert segundo.id == primero.id
    assert segundo.razon_social == "LEAD WHATSAPP"  # no se sobreescribe


@pytest.mark.asyncio
async def test_buscar_por_telefono_encuentra_cliente_existente(
    test_session: AsyncSession, tipo_persona_natural: TipoPersona,
    tipo_identificacion_cc: TipoIdentificacion, ciudad_test: Ciudad, pais_test: Pais,
):
    data = _cliente_data(
        tipo_persona_natural, tipo_identificacion_cc, ciudad_test,
        "70707070", "Cliente Registrado", telefono="3011112222", pais=pais_test,
    )
    creado, _ = await ClienteService.create_cliente(test_session, data)

    encontrado = await ClienteService.buscar_por_telefono(test_session, "3011112222")
    assert encontrado is not None
    assert encontrado.id == creado.id


@pytest.mark.asyncio
async def test_buscar_por_telefono_sin_match_devuelve_none(test_session: AsyncSession):
    encontrado = await ClienteService.buscar_por_telefono(test_session, "3000000000")
    assert encontrado is None


@pytest.mark.asyncio
async def test_completar_cliente_rapido_marca_datos_completos(
    test_session: AsyncSession, tipo_persona_natural: TipoPersona,
    tipo_identificacion_cc: TipoIdentificacion, ciudad_test: Ciudad, pais_test: Pais,
):
    """WHY: cierra el ciclo del registro rápido — cuando el asesor completa
    los campos que faltaban, datos_completos debe pasar solo a True."""
    data = ClienteRegistroRapido(razon_social="Lead WhatsApp", telefono="3008887766")
    cliente = await ClienteService.crear_cliente_rapido(test_session, data)
    assert cliente.datos_completos is False

    completo = await ClienteService.update_cliente(
        test_session, cliente.id,
        ClienteUpdate(
            tipo_persona_id=tipo_persona_natural.id,
            tipo_identificacion_id=tipo_identificacion_cc.id,
            numero_identificacion="90909090",
            direccion="Calle 1 #2-3",
            departamento_id=ciudad_test.departamento_id,
            ciudad_id=ciudad_test.id,
            email="lead@test.com",
        ),
    )
    assert completo.datos_completos is True


@pytest.mark.asyncio
async def test_list_clientes_filtra_por_datos_completos(
    test_session: AsyncSession, tipo_persona_natural: TipoPersona,
    tipo_identificacion_cc: TipoIdentificacion, ciudad_test: Ciudad, pais_test: Pais,
):
    data = _cliente_data(
        tipo_persona_natural, tipo_identificacion_cc, ciudad_test,
        "80808080", "Cliente Completo", telefono="3006665544", pais=pais_test,
    )
    await ClienteService.create_cliente(test_session, data)
    await ClienteService.crear_cliente_rapido(
        test_session, ClienteRegistroRapido(razon_social="Lead WhatsApp", telefono="3006665543"),
    )

    pagination = PaginationParams(page=1, per_page=50)
    _, total_incompletos = await ClienteService.list_clientes(test_session, pagination, datos_completos=False)
    _, total_completos = await ClienteService.list_clientes(test_session, pagination, datos_completos=True)

    assert total_incompletos == 1
    assert total_completos == 1


@pytest.mark.asyncio
async def test_actualizar_cliente_incompleto_sigue_incompleto(
    test_session: AsyncSession, tipo_persona_natural: TipoPersona, pais_test: Pais,
):
    """WHY: si el asesor solo alcanza a llenar parte de los datos, el
    registro sigue marcado como incompleto en vez de mentir."""
    data = ClienteRegistroRapido(razon_social="Lead WhatsApp", telefono="3007776655")
    cliente = await ClienteService.crear_cliente_rapido(test_session, data)

    actualizado = await ClienteService.update_cliente(
        test_session, cliente.id, ClienteUpdate(razon_social="Nombre Actualizado"),
    )
    assert actualizado.datos_completos is False


# ── QA Yasmin (docs/CTI_Fixes_QA_Yasmin.md, 13-15 ago 2026) — Módulo Cliente ─
#
# WHY: tests con ID trazable al número de hallazgo de Yasmin (no al CLxxx del
# BDD) para que QA pueda verificar puntualmente cada ítem reportado. Algunos
# duplican en espíritu a un test CLxxx ya existente (ítems 16/34 ya estaban
# cubiertos por CL013/CL015) — se agregan igual como regresión explícita
# porque el hallazgo de Yasmin es la referencia vigente para QA, no el BDD.

@pytest.mark.asyncio
async def test_yasmin_16_homonimos_permitidos(
    test_session: AsyncSession, tipo_persona_natural: TipoPersona,
    tipo_identificacion_cc: TipoIdentificacion, ciudad_test: Ciudad, pais_test: Pais,
):
    """
    Ítem 16: "Mismo nombre + CC diferente no permite guardar — es un bug,
    RN-CLI-004 del BDD explícitamente permite homónimos". La unicidad es
    solo sobre (tipo_identificacion_id, numero_identificacion) — nunca sobre
    razon_social — así que dos clientes con el mismo nombre y distinta
    identificación deben poder guardarse ambos sin error.
    """
    data1 = _cliente_data(
        tipo_persona_natural, tipo_identificacion_cc, ciudad_test, "90111222", "Juan Pérez López", pais=pais_test,
    )
    data2 = _cliente_data(
        tipo_persona_natural, tipo_identificacion_cc, ciudad_test, "90333444", "Juan Pérez López", pais=pais_test,
    )

    cliente1, creado1 = await ClienteService.create_cliente(test_session, data1)
    cliente2, creado2 = await ClienteService.create_cliente(test_session, data2)

    assert creado1 is True
    assert creado2 is True
    assert cliente1.id != cliente2.id
    assert cliente1.razon_social == cliente2.razon_social == "JUAN PÉREZ LÓPEZ"


@pytest.mark.asyncio
async def test_yasmin_34_identificacion_duplicada_no_crea_duplicado(
    test_session: AsyncSession, tipo_persona_natural: TipoPersona,
    tipo_identificacion_cc: TipoIdentificacion, ciudad_test: Ciudad, pais_test: Pais,
):
    """
    Ítem 34 (equivalente en Cliente al bug de VIN duplicado en Vehículo):
    confirmar que la unicidad de (tipo_identificacion_id, numero_identificacion)
    SÍ se aplica de verdad — un segundo intento con la misma identificación
    no debe crear una fila nueva, debe devolver la existente (CL013).
    """
    data = _cliente_data(
        tipo_persona_natural, tipo_identificacion_cc, ciudad_test, "90555666", "Cliente Original", pais=pais_test,
    )
    original, creado1 = await ClienteService.create_cliente(test_session, data)
    assert creado1 is True

    intento_duplicado = _cliente_data(
        tipo_persona_natural, tipo_identificacion_cc, ciudad_test, "90555666", "Otro Nombre", pais=pais_test,
    )
    existente, creado2 = await ClienteService.create_cliente(test_session, intento_duplicado)

    assert creado2 is False
    assert existente.id == original.id

    pagination = PaginationParams(page=1, per_page=50)
    coincidencias = await ClienteService.buscar(test_session, identificacion="90555666")
    assert len(coincidencias) == 1


@pytest.mark.asyncio
async def test_yasmin_15_alerta_visible_id_existente(
    test_session: AsyncSession, tipo_persona_natural: TipoPersona,
    tipo_identificacion_cc: TipoIdentificacion, ciudad_test: Ciudad, pais_test: Pais,
):
    """
    Ítem 15: al digitar una identificación que ya existe, el sistema debe
    poder detectarlo ANTES de intentar guardar (no solo al hacer submit) —
    para que el frontend muestre la alerta/confirmación apenas se pierde el
    foco del campo. Prueba el método que respalda GET /clientes/
    verificar-existente (src/api/clientes.py) — la alerta visible en sí es
    UI (ver ConfirmDescartar/modal "Cliente existente" en Clientes.tsx).
    """
    data = _cliente_data(
        tipo_persona_natural, tipo_identificacion_cc, ciudad_test, "90777888", "Cliente Existente", pais=pais_test,
    )
    await ClienteService.create_cliente(test_session, data)

    encontrado = await ClienteService.get_by_identificacion(
        test_session, tipo_identificacion_cc.id, "90777888",
    )
    assert encontrado is not None
    assert encontrado.razon_social == "CLIENTE EXISTENTE"

    no_encontrado = await ClienteService.get_by_identificacion(
        test_session, tipo_identificacion_cc.id, "00000000",
    )
    assert no_encontrado is None
