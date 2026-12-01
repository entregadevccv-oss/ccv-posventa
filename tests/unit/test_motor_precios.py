"""
tests/unit/test_motor_precios.py

WHY: Tests del motor de precios puro (src/services/motor_precios.py).
     Reconstruye el paquete "Cambio de Aceite" (docs/INSTRUCCION_MODULO_PAQUETES_SERVICIO.md,
     §8) con precios REALES de la BD maestra (docs/BD MANO DE OBRA_REPUESTOS_Draft_Yas_01072026.xlsx),
     no con las cifras literales del ejemplo ACEITE de referencia — decisión
     confirmada con el usuario: la BD es la fuente de verdad, el ejemplo
     valida estructura, no cifras exactas (ver informe del módulo).
"""

from __future__ import annotations

from decimal import Decimal

from src.services.motor_precios import (
    ComponentePrecio,
    ItemPrecio,
    TarifasManoObra,
    calcular_linea,
    calcular_paquete,
    calcular_precio_unitario,
    redondear_cop,
)

TARIFAS = TarifasManoObra(
    mecanica=Decimal("160000"), latoneria_y_pintura=Decimal("160000"), electrica=Decimal("160000")
)
IVA_PCT = Decimal("0.19")

# Ítems reales de la BD maestra (verificados directamente contra el .xlsx)
MO_CAMBIO_ACEITE = ItemPrecio(  # tarifa fija, no sale de horas x tarifa (ver informe)
    tipo="mano_de_obra", horas=None, precio_unitario=Decimal("18000"), afecta_iva=True,
    categoria_mo="mecanica",
)
FILTRO_ACEITE_TIVOLI = ItemPrecio(  # codigo 1731840025
    tipo="repuesto", horas=None, precio_unitario=Decimal("44000"), afecta_iva=True
)
FILTRO_AIRE_TIVOLI = ItemPrecio(  # codigo 2315035300
    tipo="repuesto", horas=None, precio_unitario=Decimal("54000"), afecta_iva=True
)
ACEITE_MOTOR_5W30 = ItemPrecio(  # codigo 4, precio por litro
    tipo="consumible", horas=None, precio_unitario=Decimal("56000"), afecta_iva=True
)
MO_REEMPLAZAR_CARTER = ItemPrecio(  # operacion real del catalogo de 11.350, horas=1.1
    tipo="mano_de_obra", horas=Decimal("1.1"), precio_unitario=Decimal("176000"), afecta_iva=True,
    categoria_mo="mecanica",
)
MO_REPARAR_CABLEADO_PUERTA = ItemPrecio(  # categoria_mo='electrica', horas=1.5 (ejemplo)
    tipo="mano_de_obra", horas=Decimal("1.5"), precio_unitario=Decimal("240000"), afecta_iva=True,
    categoria_mo="electrica",
)
MO_PINTAR_PARACHOQUES = ItemPrecio(  # categoria_mo='latoneria_y_pintura', horas=2 (ejemplo)
    tipo="mano_de_obra", horas=Decimal("2"), precio_unitario=Decimal("320000"), afecta_iva=True,
    categoria_mo="latoneria_y_pintura",
)


class TestTarifasManoObra:
    def test_resuelve_por_categoria(self):
        tarifas = TarifasManoObra(
            mecanica=Decimal("150000"), latoneria_y_pintura=Decimal("180000"), electrica=Decimal("200000")
        )
        assert tarifas.para_categoria("mecanica") == Decimal("150000")
        assert tarifas.para_categoria("latoneria_y_pintura") == Decimal("180000")
        assert tarifas.para_categoria("electrica") == Decimal("200000")

    def test_categoria_none_usa_mecanica_como_default(self):
        tarifas = TarifasManoObra(
            mecanica=Decimal("150000"), latoneria_y_pintura=Decimal("180000"), electrica=Decimal("200000")
        )
        assert tarifas.para_categoria(None) == Decimal("150000")


class TestCalcularPrecioUnitario:
    def test_override_gana_siempre(self):
        comp = ComponentePrecio(cantidad=Decimal("1"), precio_override=Decimal("99999"))
        assert calcular_precio_unitario(MO_REEMPLAZAR_CARTER, comp, TARIFAS) == Decimal("99999")

    def test_mano_de_obra_con_horas_usa_tarifa_actual_no_el_snapshot(self):
        """Si cambia la tarifa global, la MO con horas se recalcula (no usa precio_unitario guardado)."""
        comp = ComponentePrecio(cantidad=Decimal("1"))
        nueva_tarifa = TarifasManoObra(
            mecanica=Decimal("170000"), latoneria_y_pintura=Decimal("170000"), electrica=Decimal("170000")
        )
        assert calcular_precio_unitario(MO_REEMPLAZAR_CARTER, comp, nueva_tarifa) == Decimal("187000")

    def test_mano_de_obra_sin_horas_usa_precio_unitario_fijo(self):
        """M.O. de tarifa fija (ej. cambio de aceite) no depende de la tarifa/hora global."""
        comp = ComponentePrecio(cantidad=Decimal("1"))
        tarifas_absurdas = TarifasManoObra(
            mecanica=Decimal("999999"), latoneria_y_pintura=Decimal("999999"), electrica=Decimal("999999")
        )
        assert calcular_precio_unitario(MO_CAMBIO_ACEITE, comp, tarifas_absurdas) == Decimal("18000")

    def test_repuesto_usa_precio_unitario_del_catalogo(self):
        comp = ComponentePrecio(cantidad=Decimal("1"))
        assert calcular_precio_unitario(FILTRO_ACEITE_TIVOLI, comp, TARIFAS) == Decimal("44000")

    def test_mano_de_obra_electrica_usa_su_propia_tarifa(self):
        comp = ComponentePrecio(cantidad=Decimal("1"))
        tarifas = TarifasManoObra(
            mecanica=Decimal("160000"), latoneria_y_pintura=Decimal("170000"), electrica=Decimal("200000")
        )
        assert calcular_precio_unitario(MO_REPARAR_CABLEADO_PUERTA, comp, tarifas) == Decimal("300000")  # 1.5*200000

    def test_mano_de_obra_latoneria_usa_su_propia_tarifa(self):
        comp = ComponentePrecio(cantidad=Decimal("1"))
        tarifas = TarifasManoObra(
            mecanica=Decimal("160000"), latoneria_y_pintura=Decimal("170000"), electrica=Decimal("200000")
        )
        assert calcular_precio_unitario(MO_PINTAR_PARACHOQUES, comp, tarifas) == Decimal("340000")  # 2*170000


class TestCalcularLinea:
    def test_linea_repuesto_estandar(self):
        comp = ComponentePrecio(cantidad=Decimal("1"))
        linea = calcular_linea(FILTRO_ACEITE_TIVOLI, comp, TARIFAS, IVA_PCT)

        assert linea.precio_unit == Decimal("44000")
        assert linea.base_linea == Decimal("44000")
        assert linea.aplica_iva is True
        assert linea.iva_linea == Decimal("8360")
        assert linea.total_linea == Decimal("52360")

    def test_aceite_por_litros(self):
        """RN aceite: total_linea = precio_unitario_litro x litros."""
        comp = ComponentePrecio(cantidad=Decimal("5"))
        linea = calcular_linea(ACEITE_MOTOR_5W30, comp, TARIFAS, IVA_PCT)

        assert linea.base_linea == Decimal("280000")  # 56000 * 5
        assert linea.iva_linea == Decimal("53200")

    def test_override_iva_fuerza_cero_sin_tocar_base(self):
        """Escenario BDD §8: override de IVA en linea de aceite."""
        comp = ComponentePrecio(cantidad=Decimal("5"), afecta_iva_override=False)
        linea = calcular_linea(ACEITE_MOTOR_5W30, comp, TARIFAS, IVA_PCT)

        assert linea.base_linea == Decimal("280000")
        assert linea.aplica_iva is False
        assert linea.iva_linea == Decimal("0")
        assert linea.total_linea == Decimal("280000")

    def test_redondeo_half_up_a_peso_entero(self):
        item = ItemPrecio(tipo="repuesto", horas=None, precio_unitario=Decimal("333.335"), afecta_iva=False)
        comp = ComponentePrecio(cantidad=Decimal("1"))
        linea = calcular_linea(item, comp, TARIFAS, IVA_PCT)

        assert linea.base_linea == redondear_cop(Decimal("333.335")) == Decimal("333")


class TestCalcularPaquete:
    def _lineas_cambio_aceite_tivoli(self) -> list[tuple[ItemPrecio, ComponentePrecio]]:
        return [
            (MO_CAMBIO_ACEITE, ComponentePrecio(cantidad=Decimal("1"))),
            (FILTRO_ACEITE_TIVOLI, ComponentePrecio(cantidad=Decimal("1"))),
            (FILTRO_AIRE_TIVOLI, ComponentePrecio(cantidad=Decimal("1"))),
            (ACEITE_MOTOR_5W30, ComponentePrecio(cantidad=Decimal("5"), afecta_iva_override=False)),
        ]

    def test_reconstruir_cambio_de_aceite_tivoli_desde_bd(self):
        """
        Escenario BDD §8: 'Reconstruir el paquete Cambio de Aceite para un modelo',
        con precios reales de la BD maestra (TIVOLI Y XLV, 5 litros).
        """
        pkg = calcular_paquete(self._lineas_cambio_aceite_tivoli(), TARIFAS, IVA_PCT)

        assert len(pkg.lineas) == 4
        assert pkg.subtotal == Decimal("18000") + Decimal("44000") + Decimal("54000") + Decimal("280000")
        assert pkg.subtotal == Decimal("396000")
        assert pkg.iva_total == Decimal("3420") + Decimal("8360") + Decimal("10260") + Decimal("0")
        assert pkg.iva_total == Decimal("22040")
        assert pkg.descuento == Decimal("0")
        assert pkg.total == Decimal("418040")

    def test_cambiar_litros_por_modelo_recalcula_en_vivo(self):
        """Escenario BDD §8: cambiar aplicabilidad a un modelo con default distinto de litros."""
        lineas_actyon = [
            (MO_CAMBIO_ACEITE, ComponentePrecio(cantidad=Decimal("1"))),
            (ACEITE_MOTOR_5W30, ComponentePrecio(cantidad=Decimal("9"), afecta_iva_override=False)),
        ]
        pkg = calcular_paquete(lineas_actyon, TARIFAS, IVA_PCT)

        assert pkg.subtotal == Decimal("18000") + Decimal("504000")  # 56000 * 9

    def test_descuento_global_aplica_sobre_subtotal_antes_de_iva(self):
        """Decision confirmada: descuento sobre subtotal (base sin IVA), no sobre el total con IVA."""
        pkg = calcular_paquete(
            self._lineas_cambio_aceite_tivoli(), TARIFAS, IVA_PCT, descuento_pct=Decimal("0.10")
        )

        assert pkg.descuento == Decimal("39600")  # 10% de 396000
        assert pkg.iva_total == Decimal("22040")  # el IVA no se recalcula sobre el descuento
        assert pkg.total == Decimal("396000") - Decimal("39600") + Decimal("22040")
        assert pkg.total == Decimal("378440")

    def test_recalculo_global_al_cambiar_tarifa_hora(self):
        """Escenario BDD §8: recálculo global al cambiar la tarifa/hora de MO."""
        lineas = [(MO_REEMPLAZAR_CARTER, ComponentePrecio(cantidad=Decimal("1")))]

        pkg_original = calcular_paquete(lineas, TARIFAS, IVA_PCT)
        nueva_tarifa = TarifasManoObra(
            mecanica=Decimal("170000"), latoneria_y_pintura=Decimal("170000"), electrica=Decimal("170000")
        )
        pkg_nueva_tarifa = calcular_paquete(lineas, nueva_tarifa, IVA_PCT)

        assert pkg_original.subtotal == Decimal("176000")  # 1.1 * 160000
        assert pkg_nueva_tarifa.subtotal == Decimal("187000")  # 1.1 * 170000

    def test_paquete_con_mano_de_obra_mixta_usa_tarifa_de_cada_categoria(self):
        """Un paquete puede combinar MO de distintas especialidades, cada una con su propia tarifa."""
        tarifas = TarifasManoObra(
            mecanica=Decimal("160000"), latoneria_y_pintura=Decimal("170000"), electrica=Decimal("200000")
        )
        lineas = [
            (MO_REEMPLAZAR_CARTER, ComponentePrecio(cantidad=Decimal("1"))),  # mecanica: 1.1*160000=176000
            (MO_REPARAR_CABLEADO_PUERTA, ComponentePrecio(cantidad=Decimal("1"))),  # electrica: 1.5*200000=300000
            (MO_PINTAR_PARACHOQUES, ComponentePrecio(cantidad=Decimal("1"))),  # latoneria: 2*170000=340000
        ]
        pkg = calcular_paquete(lineas, tarifas, IVA_PCT)

        assert pkg.subtotal == Decimal("176000") + Decimal("300000") + Decimal("340000")
        assert pkg.subtotal == Decimal("816000")

    def test_componente_opcional_excluido_por_defecto_en_preview_minimo(self):
        lineas = [
            (MO_CAMBIO_ACEITE, ComponentePrecio(cantidad=Decimal("1"), obligatorio=True)),
            (FILTRO_AIRE_TIVOLI, ComponentePrecio(cantidad=Decimal("1"), obligatorio=False)),
        ]
        pkg_minimo = calcular_paquete(lineas, TARIFAS, IVA_PCT, incluir_opcionales=False)
        pkg_completo = calcular_paquete(lineas, TARIFAS, IVA_PCT, incluir_opcionales=True)

        assert len(pkg_minimo.lineas) == 1
        assert len(pkg_completo.lineas) == 2
        assert pkg_minimo.subtotal == Decimal("18000")
