"""
tests/unit/test_services_vehiculo_ocr.py

WHY: Tests de la extracción de datos de la tarjeta de propiedad (Claude
     Vision). No llama a la API real — mockea httpx.AsyncClient.post para
     no depender de credenciales ni de red en la suite de tests.
"""

from __future__ import annotations

import json
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from src.services.vehiculo_ocr import extraer_datos_tarjeta_propiedad


def _mock_response(status_code: int, texto: str | None = None):
    mock = AsyncMock()
    mock.status_code = status_code
    if texto is not None:
        # WHY: response.json() es sincrono en httpx — AsyncMock por defecto
        # vuelve async cualquier atributo, hay que forzarlo a MagicMock.
        mock.json = MagicMock(return_value={"content": [{"text": texto}]})
    return mock


@pytest.mark.asyncio
async def test_sin_api_key_lanza_error(monkeypatch):
    monkeypatch.setattr("src.services.vehiculo_ocr.settings.ANTHROPIC_API_KEY", None)
    with pytest.raises(ValueError, match="ANTHROPIC_API_KEY"):
        await extraer_datos_tarjeta_propiedad(b"fake-bytes", "image/jpeg")


@pytest.mark.asyncio
async def test_media_type_no_soportado_lanza_error(monkeypatch):
    monkeypatch.setattr("src.services.vehiculo_ocr.settings.ANTHROPIC_API_KEY", "sk-fake")
    with pytest.raises(ValueError, match="no soportado"):
        await extraer_datos_tarjeta_propiedad(b"fake-bytes", "application/pdf")


@pytest.mark.asyncio
async def test_extraccion_exitosa_parsea_json(monkeypatch):
    monkeypatch.setattr("src.services.vehiculo_ocr.settings.ANTHROPIC_API_KEY", "sk-fake")
    respuesta_claude = json.dumps({
        "placa": "ABC123", "vin": "1HGCM82633A004352", "motor": "MTR123",
        "marca": "Toyota", "linea": "Corolla", "color": "Blanco", "anio": 2020,
        "clase_vehiculo": "automovil", "tipo_carroceria": "sedan", "combustible": "gasolina",
        "cilindrada": "1800", "fecha_matricula": "2020-03-15", "campos_no_detectados": [],
    })

    with patch("httpx.AsyncClient.post", return_value=_mock_response(200, respuesta_claude)):
        resultado = await extraer_datos_tarjeta_propiedad(b"fake-bytes", "image/jpeg")

    assert resultado.placa == "ABC123"
    assert resultado.marca == "Toyota"
    assert resultado.anio == 2020
    assert resultado.campos_no_detectados == []


@pytest.mark.asyncio
async def test_extraccion_parcial_marca_campos_no_detectados(monkeypatch):
    monkeypatch.setattr("src.services.vehiculo_ocr.settings.ANTHROPIC_API_KEY", "sk-fake")
    respuesta_claude = json.dumps({
        "placa": "ABC123", "vin": None, "motor": None, "marca": "Toyota", "linea": None,
        "color": None, "anio": None, "clase_vehiculo": None, "tipo_carroceria": None,
        "combustible": None, "cilindrada": None, "fecha_matricula": None,
        "campos_no_detectados": ["vin", "motor", "linea"],
    })

    with patch("httpx.AsyncClient.post", return_value=_mock_response(200, respuesta_claude)):
        resultado = await extraer_datos_tarjeta_propiedad(b"fake-bytes", "image/jpeg")

    assert resultado.placa == "ABC123"
    assert resultado.vin is None
    assert "vin" in resultado.campos_no_detectados


@pytest.mark.asyncio
async def test_error_http_de_claude_lanza_value_error(monkeypatch):
    monkeypatch.setattr("src.services.vehiculo_ocr.settings.ANTHROPIC_API_KEY", "sk-fake")

    mock = AsyncMock()
    mock.status_code = 401
    mock.text = "unauthorized"

    with patch("httpx.AsyncClient.post", return_value=mock):
        with pytest.raises(ValueError, match="Error del servicio de IA"):
            await extraer_datos_tarjeta_propiedad(b"fake-bytes", "image/jpeg")


@pytest.mark.asyncio
async def test_respuesta_no_json_lanza_error_legible(monkeypatch):
    monkeypatch.setattr("src.services.vehiculo_ocr.settings.ANTHROPIC_API_KEY", "sk-fake")

    with patch("httpx.AsyncClient.post", return_value=_mock_response(200, "esto no es json")):
        with pytest.raises(ValueError, match="no se pudo interpretar|intente con otra foto"):
            await extraer_datos_tarjeta_propiedad(b"fake-bytes", "image/jpeg")
