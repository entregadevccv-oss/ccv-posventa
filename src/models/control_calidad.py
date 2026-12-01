"""
src/models/control_calidad.py

WHY: Modelo del Documento 6 — Control de Calidad en Reparación. Checklist
     grande (~62 ítems agrupados en instrumentos/luces/puertas/prueba de
     ruta) que se diligencia antes de pasar la orden a 'lista_entrega'.

Responsabilidad única: checklist de control de calidad de una orden.
NO hace: cambio de estado de la orden (eso lo decide el asesor/jefe de
taller vía OrdenTrabajoService, este módulo solo registra el diligenciado),
mano de obra/repuestos (eso ya existe en M2/M3).

NO confundir con `PruebaRuta` (src/models/diagnostico.py, Documento 5) —
ese es el control de ingreso/salida de LA prueba de ruta en sí (km/hora/
combustible inicial-final). Este módulo tiene su propio sub-checklist
"prueba_ruta" (uno de los 4 grupos) que son ítems OK/MAL de comportamiento
del vehículo durante esa prueba — son formatos y datos distintos.
"""

from __future__ import annotations

import uuid
from typing import Final

from sqlalchemy import Boolean, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.core.database import Base
from src.models.base import TimestampMixin, UUIDMixin

GRUPOS_CONTROL_CALIDAD = ("instrumentos", "luces", "puertas", "prueba_ruta")
RESULTADOS_CONTROL_CALIDAD = ("ok", "mal")

# WHY: lista canónica de ítems por grupo, tal como aparecen en el formato
# físico real (Documento 6) — un solo lugar (backend + PDF + frontend leen
# de aquí, ver schemas/control_calidad.py) para no desincronizar claves.
ITEMS_CONTROL_CALIDAD: Final[dict[str, tuple[str, ...]]] = {
    "instrumentos": (
        "facilidad_encendido", "velocimetro", "tacometro", "testigo_motor",
        "nivel_combustible", "otros_testigos", "reloj", "ventilacion_calefaccion",
        "aire_acondicionado", "pito", "plumillas_delanteras", "plumillas_traseras",
        "espejos_retrovisores", "alarma",
    ),
    "luces": (
        "internas", "luces_altas", "luces_medias", "freno", "reversa", "cocuyos",
        "direccionales", "placa", "antiniebla", "guantera_luz_techo_baul",
    ),
    "puertas": (
        "puertas_capot_baul", "cerraduras", "llaves", "debajo_capot",
        "nivel_aceite_motor", "nivel_frenos", "nivel_refrigerante", "nivel_hidraulico",
        "bateria", "tanque_limpiabrisas", "correas_tension", "caja_mecanica",
        "bajo_carroceria", "guardapolvos_direccion", "guardapolvos_rotulas",
        "guardapolvos_ejes", "pastillas_freno", "sistema_escape", "amortiguadores",
        "presion_llantas", "presion_llanta_repuesto", "desgaste_ruedas",
        "presentacion_general", "limpieza_interior", "limpieza_exterior",
    ),
    "prueba_ruta": (
        "cambios_marcha_vehiculo_parado", "cambios_marcha_vehiculo_movimiento",
        "rendimiento_poder_aceleracion", "temperatura_motor", "funcionamiento_en_caliente",
        "funcionamiento_velocidad_estable", "estabilidad_linea_recta",
        "estabilidad_aceleracion", "estabilidad_desaceleracion", "estabilidad_retroceso",
        "comportamiento_pedal_freno", "comportamiento_freno_parqueo", "especificacion_ruidos",
    ),
}


class ControlCalidad(Base, UUIDMixin, TimestampMixin):
    """
    WHY: encabezado del control de calidad — un registro por orden (1-a-1,
    igual que InventarioRecepcion). Se reemplaza completo al re-diligenciar
    (mismo criterio que Inventario, no acumula historial de versiones).
    """

    __tablename__ = "control_calidad"

    orden_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("ordenes_trabajo.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
        comment="Orden de trabajo — un control de calidad por orden"
    )
    numero_incidentes_reportados: Mapped[int | None] = mapped_column(Integer, nullable=True)
    numero_incidentes_resueltos: Mapped[int | None] = mapped_column(Integer, nullable=True)
    requiere_retrabajo: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    trabajos_pendientes_inmediato: Mapped[str | None] = mapped_column(Text, nullable=True)
    trabajos_pendientes_de_ser_posible: Mapped[str | None] = mapped_column(Text, nullable=True)
    trabajos_pendientes_a_prever: Mapped[str | None] = mapped_column(Text, nullable=True)

    orden: Mapped["OrdenTrabajo"] = relationship("OrdenTrabajo")
    items: Mapped[list["ControlCalidadItem"]] = relationship(
        "ControlCalidadItem",
        back_populates="control_calidad",
        cascade="all, delete-orphan",
    )

    def __repr__(self) -> str:
        return f"<ControlCalidad(orden_id='{self.orden_id}')>"


class ControlCalidadItem(Base, UUIDMixin, TimestampMixin):
    """
    WHY: fila por ítem del checklist (~62 en total) — tabla hija en vez de
    ~62 columnas booleanas explícitas (el patrón usado para los 22 ítems de
    Inventario ya era el límite razonable; a esta escala una tabla es más
    clara y no obliga a tocar el modelo si el formato agrega/quita ítems).
    """

    __tablename__ = "control_calidad_items"

    control_calidad_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("control_calidad.id", ondelete="CASCADE"),
        nullable=False,
    )
    grupo: Mapped[str] = mapped_column(
        String(20), nullable=False,
        comment="instrumentos | luces | puertas | prueba_ruta"
    )
    item: Mapped[str] = mapped_column(
        String(50), nullable=False,
        comment="Clave canónica del ítem — ver ITEMS_CONTROL_CALIDAD"
    )
    resultado: Mapped[str | None] = mapped_column(
        String(3), nullable=True,
        comment="ok | mal — None si no se revisó"
    )

    control_calidad: Mapped["ControlCalidad"] = relationship(
        "ControlCalidad",
        back_populates="items",
    )

    def __repr__(self) -> str:
        return f"<ControlCalidadItem(grupo='{self.grupo}', item='{self.item}', resultado='{self.resultado}')>"
