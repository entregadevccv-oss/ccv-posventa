"""
tests/unit/test_importar_catalogo.py

WHY: Tests de las funciones de normalización del loader de catálogo
     (scripts/importar_catalogo_repuestos_mo.py), aisladas del archivo
     .xlsx real para que corran rápido y no dependan de un fixture pesado.
     Los casos cubren exactamente la calidad de datos real encontrada en
     docs/BD MANO DE OBRA_REPUESTOS_Draft_Yas_01072026.xlsx (§2.5 del
     documento del módulo).
"""

from __future__ import annotations

from decimal import Decimal

import pytest

from scripts.importar_catalogo_repuestos_mo import (
    clasificar_categoria_mo,
    es_consumible,
    normalizar_afecta_iva,
    normalizar_codigo,
    normalizar_precio,
)


class TestNormalizarPrecio:
    def test_precio_numerico_directo(self):
        precio, invalido = normalizar_precio(53000)
        assert precio == Decimal("53000")
        assert invalido is False

    def test_precio_texto_con_separador_de_miles(self):
        """1.197 filas reales de REPUESTOS tienen este formato."""
        precio, invalido = normalizar_precio("53,000.00")
        assert precio == Decimal("53000.00")
        assert invalido is False

    def test_precio_texto_grande_con_separador(self):
        precio, invalido = normalizar_precio("2,369,000.00")
        assert precio == Decimal("2369000.00")
        assert invalido is False

    def test_precio_nulo_marca_invalido(self):
        """2 filas reales de REPUESTOS tienen precio nulo."""
        precio, invalido = normalizar_precio(None)
        assert invalido is True

    def test_precio_no_parseable_marca_invalido(self):
        precio, invalido = normalizar_precio("no disponible")
        assert invalido is True


class TestNormalizarAfectaIva:
    def test_si_exacto(self):
        assert normalizar_afecta_iva("SI") is True

    def test_si_con_espacios(self):
        """La hoja MANO DE OBRA tiene 'SI ' con espacio final en el 100% de las filas."""
        assert normalizar_afecta_iva("SI ") is True

    def test_no(self):
        assert normalizar_afecta_iva("NO") is False

    def test_nulo_default_false(self):
        """1 fila real de REPUESTOS tiene Afecta IVA nulo."""
        assert normalizar_afecta_iva(None) is False


class TestNormalizarCodigo:
    def test_codigo_string_con_espacios(self):
        assert normalizar_codigo(" 5634130 ") == "5634130"

    def test_codigo_float_entero_sin_decimales(self):
        """openpyxl entrega algunos codigos numericos como float (4572534000.0)."""
        assert normalizar_codigo(4572534000.0) == "4572534000"

    def test_codigo_nulo(self):
        assert normalizar_codigo(None) is None

    def test_codigo_alfanumerico(self):
        assert normalizar_codigo("443020910B") == "443020910B"


class TestEsConsumible:
    @pytest.mark.parametrize("descripcion", [
        "ACEITE MOTOR NORMA MB 229.51 5W30 DSL Y GSL",
        "ACEITE CAJA VELOCIDADES 6 A/T TIVOLI (1 LITRO)",
        "aceite atf caja automatica 3353 5 a/t",
    ])
    def test_productos_de_aceite_son_consumibles(self, descripcion: str):
        assert es_consumible(descripcion) is True

    @pytest.mark.parametrize("descripcion", [
        "BOMBA ACEITE MOTOR",
        "FILTRO ACEITE MOTOR TIVOLI",
        "ABRAZADERA BARRA ESTABILIZADORA TRASERA",
    ])
    def test_partes_solidas_no_son_consumibles(self, descripcion: str):
        """Partes que MENCIONAN 'aceite' pero no son el producto en sí (bombas, filtros)."""
        assert es_consumible(descripcion) is False


class TestClasificarCategoriaMO:
    """Heurística de categoría de mano de obra — calibrada contra las 11.350 descripciones reales."""

    @pytest.mark.parametrize("descripcion", [
        "REEMPLAZAR SENSOR DE OXIGENO",
        "REEMPLAZAR CABLEADO, TECHO SOLAR",
        "REEMPLAZAR BATERÍA",
        "REEMPLAZAR ALTERNADOR",
        "REEMPLAZAR FARO DELANTERO DERECHO",
        "REPROGRAMAR ABS/ESP AIRBAG",
    ])
    def test_operaciones_electricas(self, descripcion: str):
        assert clasificar_categoria_mo(descripcion) == "electrica"

    @pytest.mark.parametrize("descripcion", [
        "PINTAR PARACHOQUES DELANTERO",
        "REEMPLAZAR MOLDURA DE PUERTA",
        "REEMPLAZAR FASCIA DELANTERA",
        "REEMPLAZAR TECHO",
    ])
    def test_operaciones_latoneria_y_pintura(self, descripcion: str):
        assert clasificar_categoria_mo(descripcion) == "latoneria_y_pintura"

    @pytest.mark.parametrize("descripcion", [
        "REEMPLAZAR 1RA VELOCIDAD Y/O COJINETE",
        "REEMPLAZAR ABRAZADERA DE BARRA ESTABILIZADORA",
        "REEMPLAZAR AMORTIGUADOR DELANTERO",
        "REEMPLAZAR ACEITE DE CARTER - 2WD",
    ])
    def test_operaciones_mecanicas_por_defecto(self, descripcion: str):
        assert clasificar_categoria_mo(descripcion) == "mecanica"

    def test_caso_ambiguo_cable_en_puerta_resuelve_electrica(self):
        """99 casos reales: CABLE(ADO) + PUERTA/CAPÓ/TECHO — el cableado es la acción real."""
        assert clasificar_categoria_mo("REEMPLAZAR CABLEADO, PUERTA DELANTERA (AMBAS)") == "electrica"
        assert clasificar_categoria_mo("REEMPLAZAR CABLE, PESTILLO DEL CAPÓ") == "electrica"
