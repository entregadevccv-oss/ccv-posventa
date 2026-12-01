"""
src/core/dian.py

WHY: Reglas normativas colombianas (DIAN) que no pertenecen a un módulo de
     negocio específico — hoy solo las usa Cliente, pero el validador de
     dirección se reutiliza también en Proveedor/Bodega, así que vive en
     core en vez de en services/clientes.py.

Responsabilidad única: cálculo del dígito de verificación de NIT (módulo 11)
y validación de formato de dirección según la nomenclatura urbana nacional.
NO hace: acceso a BD, validación de otros campos, lógica de negocio de Cliente.
"""

from __future__ import annotations

import re

# WHY: algoritmo módulo-11 de la DIAN — pesos aplicados de derecha a
# izquierda (posición 1 = último dígito/unidades) sobre el número
# rellenado a 15 dígitos. Verificado manualmente contra el NIT público de
# la propia DIAN: 800197268 -> DV 4.
_PESOS_DV_NIT = [3, 7, 13, 17, 19, 23, 29, 37, 41, 43, 47, 53, 59, 67, 71]

# WHY: estándar nacional de nomenclatura urbana (Calle/Carrera/Avenida +
# número(s) + placa) — mismo formato que usan las herramientas de
# facturación electrónica colombianas. No hay una resolución DIAN
# específica provista por el negocio; queda documentado como ajustable.
_TIPOS_VIA = (
    "CL|CALLE|CR|KR|CARRERA|AV|AVENIDA|AC|AK|TV|TRANSVERSAL|"
    "DG|DIAGONAL|CQ|CIRCUNVALAR|CI|CIRCULAR|VIA|MZ|MANZANA"
)
DIRECCION_DIAN_REGEX = re.compile(
    rf"^({_TIPOS_VIA})\s+\d+[A-Z]?\s*(BIS)?\s*[A-Z]?\s*#\s*\d+[A-Z]?\s*-\s*\d+(?P<complemento>.*)$"
)

# WHY (QA Yasmin #6, extensión ago 2026 — confirmada con el usuario:
# "extender ahora con una lista blanca razonable"): lo que sigue del número
# principal (ej. "APTO 301", "BLOQUE 2 TORRE A") solo puede combinar
# palabras de esta lista con números o letras sueltas (ej. bloque "A") —
# evita aceptar texto libre arbitrario después del número de la dirección.
_COMPLEMENTO_PALABRAS = {
    "APTO", "BLOQUE", "TORRE", "INTERIOR", "OFICINA", "LOCAL", "PISO",
    "SUR", "NORTE", "BIS", "KM",
}

# WHY: restringe el set de caracteres de la dirección completa a lo que la
# nomenclatura urbana necesita — letras, dígitos, espacio simple, '#', '-'
# y '.' (ej. abreviaturas). Rechaza símbolos ajenos (@, /, *, etc.) y
# espacios dobles (ver la validación explícita en validar_direccion_dian,
# porque un regex con \s+ normal no distingue "un espacio" de "varios").
_CARACTERES_PERMITIDOS_REGEX = re.compile(r"^[A-Z0-9#\-\.\s]+$")


def _complemento_valido(complemento: str) -> bool:
    tokens = complemento.replace("-", " ").replace("#", " ").split()
    for token in tokens:
        if token in _COMPLEMENTO_PALABRAS:
            continue
        if token.isdigit():
            continue
        if len(token) == 1 and token.isalpha():
            continue
        return False
    return True


def calcular_digito_verificacion_nit(numero: str) -> str:
    """
    WHY: implementa el algoritmo módulo-11 de la DIAN para el dígito de
    verificación de un NIT — mismo cálculo sin importar si el NIT
    pertenece a una persona natural o jurídica (la DIAN lo calcula sobre
    el número en sí, no sobre el tipo de persona).

    Sin validación de formato del input: se asume que `numero` ya pasó la
    normalización de ClienteBase.validate_numero_identificacion (solo
    dígitos, sin puntos/guiones/espacios) — llamar con un valor no
    numérico lanza ValueError explícito en vez de fallar en silencio.
    """
    if not numero or not numero.isdigit():
        raise ValueError(f"numero_identificacion inválido para calcular DV: '{numero}'")

    numero_rellenado = numero.zfill(15)
    total = sum(int(digito) * peso for digito, peso in zip(reversed(numero_rellenado), _PESOS_DV_NIT))
    residuo = total % 11
    return str(residuo) if residuo in (0, 1) else str(11 - residuo)


def validar_direccion_dian(direccion: str) -> bool:
    """
    WHY: valida que la dirección siga la nomenclatura urbana nacional
    (ej. "CL 26 # 68-35") — ver DIRECCION_DIAN_REGEX arriba para el
    detalle de tipos de vía aceptados. QA Yasmin #6 (extensión): además
    rechaza espacios dobles, caracteres fuera del set permitido, y un
    complemento (lo que sigue del número principal) que no esté armado con
    la lista blanca de _COMPLEMENTO_PALABRAS.
    """
    if not direccion:
        return False
    direccion = direccion.strip().upper()
    if "  " in direccion:
        return False
    if not _CARACTERES_PERMITIDOS_REGEX.match(direccion):
        return False
    match = DIRECCION_DIAN_REGEX.match(direccion)
    if not match:
        return False
    return _complemento_valido(match.group("complemento"))
