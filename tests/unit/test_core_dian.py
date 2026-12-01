"""
tests/unit/test_core_dian.py

WHY: Tests de src/core/dian.py — cálculo del dígito de verificación de NIT
     (módulo 11) y validación de nomenclatura de dirección. Ambas son
     funciones puras, sin dependencias de BD.
"""

from __future__ import annotations

import pytest

from src.core.dian import calcular_digito_verificacion_nit, validar_direccion_dian


# ── calcular_digito_verificacion_nit ─────────────────────────────────────────

def test_calcular_dv_nit_caso_publico_dian():
    """WHY: único caso verificable contra un valor real publicado —
    800197268 es el NIT de la propia DIAN, DV 4 es de dominio público."""
    assert calcular_digito_verificacion_nit("800197268") == "4"


@pytest.mark.parametrize(
    "nit,dv_esperado",
    [
        ("900373115", "3"),
        ("890903938", "8"),
        ("860002964", "4"),
    ],
)
def test_calcular_dv_nit_regresion(nit: str, dv_esperado: str):
    """WHY: casos de regresión (no verificados contra un NIT real
    publicado) — fijan el comportamiento del algoritmo para detectar
    cualquier cambio accidental futuro, no reemplazan al caso público de arriba."""
    assert calcular_digito_verificacion_nit(nit) == dv_esperado


def test_calcular_dv_nit_numero_corto_se_rellena_a_15():
    """WHY: cédulas/NITs de pocos dígitos deben rellenarse con ceros a la
    izquierda antes de aplicar los pesos — no debe reventar ni dar un
    resultado distinto por longitud."""
    resultado = calcular_digito_verificacion_nit("123")
    assert resultado.isdigit()
    assert len(resultado) == 1


def test_calcular_dv_nit_no_numerico_falla():
    with pytest.raises(ValueError, match="inválido"):
        calcular_digito_verificacion_nit("ABC123")


def test_calcular_dv_nit_vacio_falla():
    with pytest.raises(ValueError):
        calcular_digito_verificacion_nit("")


# ── validar_direccion_dian ───────────────────────────────────────────────────

@pytest.mark.parametrize(
    "direccion",
    [
        "CL 26 # 68-35",
        "CALLE 26 # 68-35",
        "CR 15 # 93-07",
        "KR 15 # 93-07 APTO 301",
        "AV 68 # 22-15",
        "TV 24 BIS # 45-10",
        "DG 45 # 12-34",
        "cl 26 # 68-35",  # minúsculas: la función uppercasea internamente
    ],
)
def test_validar_direccion_dian_formatos_validos(direccion: str):
    assert validar_direccion_dian(direccion) is True


@pytest.mark.parametrize(
    "direccion",
    [
        "",
        "Solo texto libre sin formato",
        "68-35",
        "CL 26",
        "CL 26 68-35",  # falta el #
    ],
)
def test_validar_direccion_dian_formatos_invalidos(direccion: str):
    assert validar_direccion_dian(direccion) is False


# ── QA Yasmin #6 (extensión, ago 2026): espacios dobles, caracteres, complemento ─

@pytest.mark.parametrize(
    "direccion",
    [
        "CL 26 # 68-35 BLOQUE 2",
        "CL 26 # 68-35 TORRE A",
        "KR 15 # 93-07 INTERIOR 4 OFICINA 501",
        "CL 26 # 68-35 PISO 3",
        "CL 26 # 68-35 KM 5",
        "CL 26 # 68-35 SUR",
        "CL 26 # 68-35 NORTE",
    ],
)
def test_yasmin_6_complemento_lista_blanca_permitido(direccion: str):
    assert validar_direccion_dian(direccion) is True


@pytest.mark.parametrize(
    "direccion",
    [
        "CL 26 # 68-35 CERCA AL PARQUE",  # texto libre fuera de la lista blanca
        "CL 26 # 68-35 EDIFICIO CENTRAL",
    ],
)
def test_yasmin_6_complemento_fuera_de_lista_blanca_rechazado(direccion: str):
    assert validar_direccion_dian(direccion) is False


@pytest.mark.parametrize(
    "direccion",
    [
        "CL  26 # 68-35",  # doble espacio entre CL y 26
        "CL 26 #  68-35",  # doble espacio antes del 68
        "CL 26 # 68-35  BLOQUE 2",  # doble espacio antes del complemento
    ],
)
def test_yasmin_6_espacios_dobles_rechazados(direccion: str):
    assert validar_direccion_dian(direccion) is False


@pytest.mark.parametrize(
    "direccion",
    [
        "CL 26 # 68-35 @ APTO 301",
        "CL 26 # 68-35 / APTO 301",
        "CL 26 # 68-35 (APTO 301)",
    ],
)
def test_yasmin_6_caracteres_fuera_de_lista_permitida_rechazados(direccion: str):
    assert validar_direccion_dian(direccion) is False
