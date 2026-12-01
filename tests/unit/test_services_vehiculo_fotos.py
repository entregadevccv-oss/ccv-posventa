"""
tests/unit/test_services_vehiculo_fotos.py

WHY: Tests del registro fotográfico de vehículos — grilla de slots fijos
     (CATEGORIAS_FOTO_VEHICULO). Usa tmp_path + monkeypatch para no escribir
     en el UPLOAD_DIR real del proyecto.
"""

from __future__ import annotations

import io
from pathlib import Path

import pytest
import pytest_asyncio
from fastapi import UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.catalogos import (
    ClaseVehiculo, Combustible, Ciudad, Color, Linea, Marca, Pais, TipoCarroceria,
    TipoIdentificacion, TipoPersona,
)
from src.models.clientes import Cliente
from src.models.vehiculos import CATEGORIAS_FOTO_VEHICULO, Vehiculo
from src.schemas.clientes import ClienteCreate
from src.schemas.vehiculos import VehiculoCreate
from src.services import vehiculo_fotos as vehiculo_fotos_module
from src.services.clientes import ClienteService
from src.services.vehiculo_fotos import VehiculoFotoService
from src.services.vehiculos import VehiculoService


@pytest.fixture(autouse=True)
def upload_dir_temporal(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """WHY: nunca escribir fotos de test en el UPLOAD_DIR real del proyecto."""
    monkeypatch.setattr(vehiculo_fotos_module, "_upload_root", lambda: tmp_path)
    return tmp_path


def _foto_falsa(nombre: str = "foto.jpg") -> UploadFile:
    return UploadFile(filename=nombre, file=io.BytesIO(b"contenido-de-prueba-jpg"))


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
        numero_identificacion="44444444",
        razon_social="Cliente Test Fotos",
        direccion="Calle 1 #2-3",
        pais_id=pais_test.id,
        departamento_id=ciudad_test.departamento_id,
        ciudad_id=ciudad_test.id,
        telefono="3004444444",
        email="fotos@test.com",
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
        propietario_nombre=cliente.razon_social, propietario_cliente_id=cliente.id, patente="FOT123", vin="1HGCM82633A000099", motor="MTR-FOTO-001",
        marca_id=marca_test.id, linea_id=linea_test.id, color_id=color_test.id, año=2022,
        clase_vehiculo_id=clase_vehiculo_test.id, tipo_carroceria_id=tipo_carroceria_test.id, combustible_id=combustible_test.id,
    )
    vehiculo, _ = await VehiculoService.create_vehiculo(test_session, data)
    return vehiculo


@pytest.mark.asyncio
async def test_agregar_foto_guarda_archivo_y_registro(
    test_session: AsyncSession, vehiculo: Vehiculo, upload_dir_temporal: Path
):
    foto = await VehiculoFotoService.agregar_foto(test_session, vehiculo.id, "frontal", _foto_falsa())

    assert foto.categoria == "frontal"
    assert foto.vehiculo_id == vehiculo.id
    ruta_completa = upload_dir_temporal / foto.ruta_archivo
    assert ruta_completa.exists()
    assert ruta_completa.read_bytes() == b"contenido-de-prueba-jpg"


@pytest.mark.asyncio
async def test_reemplaza_foto_en_mismo_slot(
    test_session: AsyncSession, vehiculo: Vehiculo, upload_dir_temporal: Path
):
    """WHY: subir a una categoría ya ocupada es un upsert (reemplazo), no un
    agregado — mismo id de fila, archivo viejo borrado del disco."""
    f1 = await VehiculoFotoService.agregar_foto(test_session, vehiculo.id, "frontal", _foto_falsa("a.jpg"))
    ruta_vieja = upload_dir_temporal / f1.ruta_archivo
    assert ruta_vieja.exists()

    f2 = await VehiculoFotoService.agregar_foto(test_session, vehiculo.id, "frontal", _foto_falsa("b.jpg"))

    assert f2.id == f1.id
    assert not ruta_vieja.exists()
    assert (upload_dir_temporal / f2.ruta_archivo).exists()


@pytest.mark.asyncio
async def test_rechaza_extension_no_permitida(test_session: AsyncSession, vehiculo: Vehiculo):
    with pytest.raises(ValueError, match="Formato no permitido"):
        await VehiculoFotoService.agregar_foto(test_session, vehiculo.id, "frontal", _foto_falsa("documento.pdf"))


@pytest.mark.asyncio
async def test_rechaza_categoria_invalida(test_session: AsyncSession, vehiculo: Vehiculo):
    with pytest.raises(ValueError, match="categoria debe ser una de"):
        await VehiculoFotoService.agregar_foto(test_session, vehiculo.id, "portada", _foto_falsa())


@pytest.mark.asyncio
async def test_llena_las_categorias_sin_error(test_session: AsyncSession, vehiculo: Vehiculo):
    for categoria in CATEGORIAS_FOTO_VEHICULO:
        foto = await VehiculoFotoService.agregar_foto(test_session, vehiculo.id, categoria, _foto_falsa(f"{categoria}.jpg"))
        assert foto.categoria == categoria

    fotos = await VehiculoFotoService.listar_fotos(test_session, vehiculo.id)
    assert len(fotos) == len(CATEGORIAS_FOTO_VEHICULO)


@pytest.mark.asyncio
async def test_listar_fotos_ordenadas_por_categoria(test_session: AsyncSession, vehiculo: Vehiculo):
    await VehiculoFotoService.agregar_foto(test_session, vehiculo.id, "trasera", _foto_falsa("a.jpg"))
    await VehiculoFotoService.agregar_foto(test_session, vehiculo.id, "frontal", _foto_falsa("b.jpg"))

    fotos = await VehiculoFotoService.listar_fotos(test_session, vehiculo.id)

    assert [f.categoria for f in fotos] == ["frontal", "trasera"]


@pytest.mark.asyncio
async def test_eliminar_foto_borra_archivo_y_registro(
    test_session: AsyncSession, vehiculo: Vehiculo, upload_dir_temporal: Path
):
    foto = await VehiculoFotoService.agregar_foto(test_session, vehiculo.id, "frontal", _foto_falsa())
    ruta_completa = upload_dir_temporal / foto.ruta_archivo
    assert ruta_completa.exists()

    eliminado = await VehiculoFotoService.eliminar_foto(test_session, foto.id)

    assert eliminado is True
    assert not ruta_completa.exists()


@pytest.mark.asyncio
async def test_eliminar_foto_inexistente(test_session: AsyncSession):
    import uuid
    eliminado = await VehiculoFotoService.eliminar_foto(test_session, uuid.uuid4())
    assert eliminado is False


class TestConstruirUrl:
    def test_url_relativa(self):
        assert VehiculoFotoService.construir_url("vehiculos/abc/foto.jpg") == "/uploads/vehiculos/abc/foto.jpg"
