"""
tests/conftest.py

WHY: Fixtures compartidos entre todos los tests del proyecto.
      Centralizar aquí evita duplicación y asegura consistencia.
      Si un fixture se usa en un solo archivo de test, va en ese archivo.
"""

from __future__ import annotations

import os
from collections.abc import AsyncGenerator

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from src.core.database import Base

# WHY (ecosistema CCV): Base.metadata usa schema="taller" contra Postgres
# (ver src/core/database.py::TALLER_SCHEMA) — un schema por módulo en un
# Postgres compartido, para no colisionar con tablas del mismo nombre en
# repos hermanos (ventas, etc.). SQLite (motor de estos tests, en memoria)
# no soporta ese namespacing sin ATTACH DATABASE manual, así que se limpia
# el schema del metadata compartido para todo el proceso de pytest — los
# FKs sin prefijo (la inmensa mayoría) resuelven igual dentro del mismo
# metadata sin importar el schema.
Base.metadata.schema = None
for _table in Base.metadata.tables.values():
    _table.schema = None
from src.models.catalogos import (
    Ciudad,
    ClaseVehiculo,
    Color,
    Combustible,
    Departamento,
    Linea,
    Marca,
    Pais,
    TipoCarroceria,
    TipoIdentificacion,
    TipoPersona,
)
from src.models.inventario_catalogos import (
    CategoriaProducto,
    LineaProducto,
    MarcaProducto,
    TipoProducto,
    UnidadMedida,
)

# ---------------------------------------------------------------------------
# Fixtures de configuración
# ---------------------------------------------------------------------------

@pytest.fixture(scope="session", autouse=True)
def set_test_env():
    """
    WHY: Garantiza que los tests siempre corren en entorno 'test',
          nunca apuntando a staging o prod por error.
    """
    os.environ["ENV"] = "test"
    os.environ["LOG_LEVEL"] = "DEBUG"
    yield
    # NOTE: No hay cleanup de ENV — pytest reinicia el proceso de todas formas


# ---------------------------------------------------------------------------
# Fixtures de base de datos en memoria (tests unitarios)
# ---------------------------------------------------------------------------

@pytest_asyncio.fixture
async def test_engine():
    """
    WHY: SQLite en memoria para tests unitarios — sin dependencia de PostgreSQL.
         StaticPool asegura una sola conexión compartida durante el test.
    """
    engine = create_async_engine(
        "sqlite+aiosqlite://",
        poolclass=StaticPool,
        connect_args={"check_same_thread": False},
    )
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield engine
    await engine.dispose()


@pytest_asyncio.fixture
async def test_session(test_engine) -> AsyncGenerator[AsyncSession, None]:
    """
    NOTE: Cada test recibe una sesión limpia con rollback automático.
          Los tests unitarios no deben tocar base de datos real.
    """
    session_factory = async_sessionmaker(
        test_engine, class_=AsyncSession, expire_on_commit=False
    )
    async with session_factory() as session:
        async with session.begin():
            yield session
            await session.rollback()


# ---------------------------------------------------------------------------
# Fixtures de datos
# ---------------------------------------------------------------------------

# WHY: Catálogos de Fase 1 CTI (Cliente) — compartidos por varios archivos
#      de test (clientes, vehículos, órdenes, diagnóstico) que necesitan un
#      Cliente válido, así que viven aquí en vez de duplicarse.

@pytest_asyncio.fixture
async def tipo_persona_natural(test_session: AsyncSession) -> TipoPersona:
    tp = TipoPersona(codigo="natural", nombre="Persona Natural")
    test_session.add(tp)
    await test_session.flush()
    await test_session.refresh(tp)
    return tp


@pytest_asyncio.fixture
async def tipo_persona_juridica(test_session: AsyncSession) -> TipoPersona:
    tp = TipoPersona(codigo="juridica", nombre="Persona Jurídica")
    test_session.add(tp)
    await test_session.flush()
    await test_session.refresh(tp)
    return tp


@pytest_asyncio.fixture
async def tipo_identificacion_cc(
    test_session: AsyncSession, tipo_persona_natural: TipoPersona
) -> TipoIdentificacion:
    ti = TipoIdentificacion(codigo="CC", nombre="Cédula de Ciudadanía")
    ti.tipos_persona.append(tipo_persona_natural)
    test_session.add(ti)
    await test_session.flush()
    await test_session.refresh(ti)
    return ti


@pytest_asyncio.fixture
async def tipo_identificacion_nit(
    test_session: AsyncSession, tipo_persona_juridica: TipoPersona
) -> TipoIdentificacion:
    ti = TipoIdentificacion(codigo="NIT", nombre="NIT")
    ti.tipos_persona.append(tipo_persona_juridica)
    test_session.add(ti)
    await test_session.flush()
    await test_session.refresh(ti)
    return ti


@pytest_asyncio.fixture
async def pais_test(test_session: AsyncSession) -> Pais:
    pais = Pais(nombre="Colombia")
    test_session.add(pais)
    await test_session.flush()
    await test_session.refresh(pais)
    return pais


@pytest_asyncio.fixture
async def departamento_test(test_session: AsyncSession) -> Departamento:
    dep = Departamento(nombre="Bogotá D.C.")
    test_session.add(dep)
    await test_session.flush()
    await test_session.refresh(dep)
    return dep


@pytest_asyncio.fixture
async def ciudad_test(test_session: AsyncSession, departamento_test: Departamento) -> Ciudad:
    ciudad = Ciudad(nombre="Bogotá", departamento_id=departamento_test.id)
    test_session.add(ciudad)
    await test_session.flush()
    await test_session.refresh(ciudad)
    return ciudad


# WHY: Catálogos de Fase 2 CTI (Vehículo) — compartidos por los mismos
#      archivos de test que necesitan un Vehiculo válido.

@pytest_asyncio.fixture
async def marca_test(test_session: AsyncSession) -> Marca:
    marca = Marca(nombre="Toyota")
    test_session.add(marca)
    await test_session.flush()
    await test_session.refresh(marca)
    return marca


@pytest_asyncio.fixture
async def linea_test(test_session: AsyncSession, marca_test: Marca) -> Linea:
    linea = Linea(nombre="Corolla", marca_id=marca_test.id)
    test_session.add(linea)
    await test_session.flush()
    await test_session.refresh(linea)
    return linea


@pytest_asyncio.fixture
async def color_test(test_session: AsyncSession) -> Color:
    color = Color(nombre="Blanco")
    test_session.add(color)
    await test_session.flush()
    await test_session.refresh(color)
    return color


@pytest_asyncio.fixture
async def clase_vehiculo_test(test_session: AsyncSession) -> ClaseVehiculo:
    clase = ClaseVehiculo(nombre="Automóvil")
    test_session.add(clase)
    await test_session.flush()
    await test_session.refresh(clase)
    return clase


@pytest_asyncio.fixture
async def tipo_carroceria_test(test_session: AsyncSession) -> TipoCarroceria:
    tipo = TipoCarroceria(nombre="Sedán")
    test_session.add(tipo)
    await test_session.flush()
    await test_session.refresh(tipo)
    return tipo


@pytest_asyncio.fixture
async def combustible_test(test_session: AsyncSession) -> Combustible:
    combustible = Combustible(nombre="Gasolina")
    test_session.add(combustible)
    await test_session.flush()
    await test_session.refresh(combustible)
    return combustible


# WHY: Maestros de inventario (Parametrización) — Producto los referencia
#      por FK (linea_producto_id/tipo_producto_id/unidad_medida_id
#      obligatorios; categoria_id/marca_id opcionales), compartidos por los
#      mismos archivos de test que crean un Producto de prueba.

@pytest_asyncio.fixture
async def linea_producto_test(test_session: AsyncSession) -> LineaProducto:
    item = LineaProducto(nombre="Repuestos")
    test_session.add(item)
    await test_session.flush()
    await test_session.refresh(item)
    return item


@pytest_asyncio.fixture
async def tipo_producto_test(test_session: AsyncSession) -> TipoProducto:
    item = TipoProducto(nombre="Frenos")
    test_session.add(item)
    await test_session.flush()
    await test_session.refresh(item)
    return item


@pytest_asyncio.fixture
async def unidad_medida_test(test_session: AsyncSession) -> UnidadMedida:
    item = UnidadMedida(nombre="unidades")
    test_session.add(item)
    await test_session.flush()
    await test_session.refresh(item)
    return item


@pytest_asyncio.fixture
async def categoria_producto_test(test_session: AsyncSession) -> CategoriaProducto:
    item = CategoriaProducto(nombre="Frenos")
    test_session.add(item)
    await test_session.flush()
    await test_session.refresh(item)
    return item


@pytest_asyncio.fixture
async def marca_producto_test(test_session: AsyncSession) -> MarcaProducto:
    item = MarcaProducto(nombre="Bosch")
    test_session.add(item)
    await test_session.flush()
    await test_session.refresh(item)
    return item
