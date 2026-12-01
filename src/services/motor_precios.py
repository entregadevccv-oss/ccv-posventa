"""
src/services/motor_precios.py

WHY: Motor de precios del módulo Paquetes de Servicio
     (docs/INSTRUCCION_MODULO_PAQUETES_SERVICIO.md, §4). Funciones puras
     (sin acceso a BD/IO) para que el cálculo sea 100% testeable y
     reutilizable tanto por el backend (precio guardado) como por
     previews en vivo antes de persistir.

Responsabilidad única: calcular precio de línea y de paquete.
NO hace: leer/escribir catálogo, parametros globales o paquetes (eso es
services/paquetes.py, que llama a estas funciones puras).
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

# WHY: redondeo a peso colombiano (sin decimales), modo HALF_UP recomendado
# explícitamente por el documento (§4) — aplicado consistentemente por
# línea y en el total del paquete.
CENTAVO = Decimal("1")

CATEGORIAS_MO = ("mecanica", "latoneria_y_pintura", "electrica")


def redondear_cop(valor: Decimal) -> Decimal:
    """Redondea a peso colombiano entero, HALF_UP."""
    return valor.quantize(CENTAVO, rounding=ROUND_HALF_UP)


@dataclass(frozen=True)
class TarifasManoObra:
    """
    WHY: la mano de obra tiene costos distintos por especialidad (pedido
         explícito del usuario) — reemplaza la tarifa/hora única. mecanica
         es también el default para ítems sin categoria_mo asignada.
    """

    mecanica: Decimal
    latoneria_y_pintura: Decimal
    electrica: Decimal

    def para_categoria(self, categoria: str | None) -> Decimal:
        if categoria == "latoneria_y_pintura":
            return self.latoneria_y_pintura
        if categoria == "electrica":
            return self.electrica
        return self.mecanica


@dataclass(frozen=True)
class ItemPrecio:
    """WHY: vista mínima de CatalogoItem que el motor necesita — evita acoplar el motor al ORM."""

    tipo: str
    horas: Decimal | None
    precio_unitario: Decimal
    afecta_iva: bool
    categoria_mo: str | None = None


@dataclass(frozen=True)
class ComponentePrecio:
    """WHY: vista mínima de PaqueteComponente que el motor necesita."""

    cantidad: Decimal
    precio_override: Decimal | None = None
    afecta_iva_override: bool | None = None
    obligatorio: bool = True


@dataclass(frozen=True)
class LineaCalculada:
    precio_unit: Decimal
    base_linea: Decimal
    aplica_iva: bool
    iva_linea: Decimal
    total_linea: Decimal


@dataclass(frozen=True)
class PaqueteCalculado:
    subtotal: Decimal
    descuento: Decimal
    iva_total: Decimal
    total: Decimal
    lineas: tuple[LineaCalculada, ...]


def calcular_precio_unitario(
    item: ItemPrecio,
    componente: ComponentePrecio,
    tarifas_mo: TarifasManoObra,
) -> Decimal:
    """
    WHY: precio_unit = override ?? (horas x tarifa de su categoria si es MO
         con horas) ?? precio_unitario. Si horas es None (ej. tarifas fijas
         de M.O. como "cambio de aceite", que no se derivan de la
         tarifa/hora — ver informe de datos), cae a precio_unitario tal
         como está en el catálogo.
    """
    if componente.precio_override is not None:
        return componente.precio_override
    if item.tipo == "mano_de_obra" and item.horas is not None:
        return item.horas * tarifas_mo.para_categoria(item.categoria_mo)
    return item.precio_unitario


def calcular_linea(
    item: ItemPrecio,
    componente: ComponentePrecio,
    tarifas_mo: TarifasManoObra,
    iva_pct: Decimal,
) -> LineaCalculada:
    """Calcula precio unitario, base, IVA y total de una línea de paquete."""
    precio_unit = calcular_precio_unitario(item, componente, tarifas_mo)
    base_linea = redondear_cop(precio_unit * componente.cantidad)

    aplica_iva = (
        componente.afecta_iva_override
        if componente.afecta_iva_override is not None
        else item.afecta_iva
    )
    iva_linea = redondear_cop(base_linea * iva_pct) if aplica_iva else Decimal("0")
    total_linea = base_linea + iva_linea

    return LineaCalculada(
        precio_unit=precio_unit,
        base_linea=base_linea,
        aplica_iva=aplica_iva,
        iva_linea=iva_linea,
        total_linea=total_linea,
    )


def calcular_paquete(
    items_y_componentes: list[tuple[ItemPrecio, ComponentePrecio]],
    tarifas_mo: TarifasManoObra,
    iva_pct: Decimal,
    descuento_pct: Decimal = Decimal("0"),
    *,
    incluir_opcionales: bool = True,
) -> PaqueteCalculado:
    """
    WHY: Agrega líneas del paquete. El descuento global aplica sobre el
         subtotal (base sin IVA), antes de sumar el IVA — decisión
         confirmada con el usuario (estándar fiscal en Colombia para
         descuentos comerciales; ver informe de este módulo).

         incluir_opcionales=False permite previsualizar el paquete "mínimo"
         (solo componentes obligatorios) sin persistir nada.
    """
    lineas = [
        calcular_linea(item, componente, tarifas_mo, iva_pct)
        for item, componente in items_y_componentes
        if componente.obligatorio or incluir_opcionales
    ]

    subtotal = sum((linea.base_linea for linea in lineas), Decimal("0"))
    iva_total = sum((linea.iva_linea for linea in lineas), Decimal("0"))
    descuento = redondear_cop(subtotal * descuento_pct)
    total = (subtotal - descuento) + iva_total

    return PaqueteCalculado(
        subtotal=subtotal,
        descuento=descuento,
        iva_total=iva_total,
        total=total,
        lineas=tuple(lineas),
    )
