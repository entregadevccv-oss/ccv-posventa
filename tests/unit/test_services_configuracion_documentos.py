"""
tests/unit/test_services_configuracion_documentos.py

WHY: Tests de ConfiguracionDocumentosService — fila única (singleton) que
     reemplaza settings.EMPRESA_* (hardcodeado en .env) como fuente de
     encabezado/pie de página/logo de los 7 formatos CCV en PDF. Mockea el
     UPLOAD_DIR con un directorio temporal, mismo patrón que
     test_services_documentos.py (upload_dir_temporal).
"""

from __future__ import annotations

import io

import pytest
import pytest_asyncio
from fastapi import UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from src.schemas.configuracion_documentos import ConfiguracionDocumentosUpdate
from src.services import configuracion_documentos as configuracion_documentos_module
from src.services.configuracion_documentos import ConfiguracionDocumentosService


@pytest.fixture(autouse=True)
def upload_dir_temporal(tmp_path, monkeypatch: pytest.MonkeyPatch):
    """WHY: nunca escribir el logo de prueba en el UPLOAD_DIR real del proyecto."""
    monkeypatch.setattr(configuracion_documentos_module, "_upload_root", lambda: tmp_path)
    return tmp_path


def _archivo_falso(nombre: str = "logo.png") -> UploadFile:
    return UploadFile(filename=nombre, file=io.BytesIO(b"contenido-imagen-de-prueba"))


@pytest.mark.asyncio
async def test_get_or_create_devuelve_defaults_la_primera_vez(test_session: AsyncSession):
    config = await ConfiguracionDocumentosService.get_or_create(test_session)

    assert config.nombre_empresa == "Compañía Colombiana de Vehículos"
    assert config.nit is None
    assert config.logo_ruta is None


@pytest.mark.asyncio
async def test_get_or_create_no_duplica_la_fila(test_session: AsyncSession):
    primera = await ConfiguracionDocumentosService.get_or_create(test_session)
    segunda = await ConfiguracionDocumentosService.get_or_create(test_session)

    assert primera.id == segunda.id


@pytest.mark.asyncio
async def test_update_modifica_solo_los_campos_enviados(test_session: AsyncSession):
    await ConfiguracionDocumentosService.update(
        test_session, ConfiguracionDocumentosUpdate(nombre_empresa="Taller de Prueba", nit="900123456-1")
    )

    config = await ConfiguracionDocumentosService.get_or_create(test_session)
    assert config.nombre_empresa == "Taller de Prueba"
    assert config.nit == "900123456-1"
    assert config.direccion is None


@pytest.mark.asyncio
async def test_actualizar_logo_guarda_archivo_y_referencia(test_session: AsyncSession, upload_dir_temporal):
    config = await ConfiguracionDocumentosService.actualizar_logo(test_session, _archivo_falso())

    assert config.logo_ruta is not None
    ruta_completa = upload_dir_temporal / config.logo_ruta
    assert ruta_completa.exists()
    assert ruta_completa.read_bytes() == b"contenido-imagen-de-prueba"


@pytest.mark.asyncio
async def test_actualizar_logo_reemplaza_el_anterior(test_session: AsyncSession, upload_dir_temporal):
    primero = await ConfiguracionDocumentosService.actualizar_logo(test_session, _archivo_falso("a.png"))
    ruta_primera = upload_dir_temporal / primero.logo_ruta

    segundo = await ConfiguracionDocumentosService.actualizar_logo(test_session, _archivo_falso("b.png"))

    assert not ruta_primera.exists()  # archivo viejo se borró
    assert (upload_dir_temporal / segundo.logo_ruta).exists()


@pytest.mark.asyncio
async def test_actualizar_logo_extension_invalida_rechaza(test_session: AsyncSession):
    with pytest.raises(ValueError, match="formatos"):
        await ConfiguracionDocumentosService.actualizar_logo(test_session, _archivo_falso("logo.gif"))


@pytest.mark.asyncio
async def test_eliminar_logo_borra_archivo_y_referencia(test_session: AsyncSession, upload_dir_temporal):
    config = await ConfiguracionDocumentosService.actualizar_logo(test_session, _archivo_falso())
    ruta = upload_dir_temporal / config.logo_ruta

    actualizado = await ConfiguracionDocumentosService.eliminar_logo(test_session)

    assert actualizado.logo_ruta is None
    assert not ruta.exists()


@pytest.mark.asyncio
async def test_eliminar_logo_sin_logo_no_falla(test_session: AsyncSession):
    config = await ConfiguracionDocumentosService.eliminar_logo(test_session)
    assert config.logo_ruta is None
