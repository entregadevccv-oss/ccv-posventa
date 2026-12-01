"""
src/models/ordenes_trabajo.py

WHY: Modelo central de órdenes de trabajo del taller.
     Registra servicios realizados, productos utilizados, y facturación.

Responsabilidad única: órdenes de trabajo y su ejecución.
NO hace: programación de citas, gestión de inventario.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import DateTime, ForeignKey, Integer, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.core.database import Base
from src.models.base import SoftDeleteMixin, TimestampMixin, UUIDMixin


class OrdenTrabajo(Base, UUIDMixin, TimestampMixin, SoftDeleteMixin):
    """
    WHY: Orden de trabajo que documenta servicios realizados y productos usados.
         Núcleo de la operación del taller para tracking y facturación.
    """

    __tablename__ = "ordenes_trabajo"

    # Identificación
    numero_orden: Mapped[str] = mapped_column(
        String(20),
        unique=True,
        nullable=False,
        comment="Número único de orden de trabajo"
    )

    # Relaciones principales
    cliente_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("clientes.id", ondelete="CASCADE"),
        nullable=False,
        comment="Cliente propietario del vehículo"
    )
    vehiculo_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("vehiculos.id", ondelete="CASCADE"),
        nullable=False,
        comment="Vehículo a reparar"
    )
    tecnico_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("empleados.id", ondelete="SET NULL"),
        nullable=True,
        comment="Técnico principal asignado"
    )
    cita_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("citas.id", ondelete="SET NULL"),
        nullable=True,
        comment="Cita que originó esta orden (opcional)"
    )

    # Jefe de taller asignado (M2 — asignación)
    jefe_taller_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("empleados.id", ondelete="SET NULL"),
        nullable=True,
        comment="Jefe de taller responsable de la orden"
    )

    # Fase 3 (Recepción) — CTI
    asesor_posventa_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("empleados.id", ondelete="RESTRICT"),
        nullable=False,
        comment="Asesor de posventa que atiende la recepción (RN-REC)"
    )
    motivo_excepcion_km: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
        comment="RN-REC-016: obligatorio solo si no se pudo leer el odómetro"
    )
    fecha_vencimiento_soat: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        comment="Fecha de vencimiento del SOAT al momento de la recepción"
    )
    fecha_vencimiento_tecnomecanica: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        comment="Fecha de vencimiento de la tecnomecánica al momento de la recepción"
    )
    fecha_matricula: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="RN-REC-012: fecha de matrícula del vehículo (opcional)"
    )
    tipo_ingreso: Mapped[str] = mapped_column(
        String(20),
        default="mantenimiento",
        nullable=False,
        comment="mantenimiento | aseguradora | retoma — decide si aplica aseguradora/terceros"
    )
    subtipo_mantenimiento: Mapped[str | None] = mapped_column(
        String(30),
        nullable=True,
        comment="preventivo | correctivo | lamina_pintura — solo si tipo_ingreso='mantenimiento'"
    )
    aseguradora_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("aseguradoras.id", ondelete="SET NULL"),
        nullable=True,
        comment="Aseguradora asociada — solo si tipo_ingreso='aseguradora'"
    )
    perito_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("peritos.id", ondelete="SET NULL"),
        nullable=True,
        comment="Perito de la aseguradora asignado — solo si tipo_ingreso='aseguradora'"
    )
    identificador_siniestro: Mapped[str | None] = mapped_column(
        String(50),
        nullable=True,
        comment="Auditoría CTI v2 — obligatorio si tipo_ingreso='aseguradora' (RN-REC-024/025)"
    )
    numero_poliza: Mapped[str | None] = mapped_column(
        String(50),
        nullable=True,
        comment="Auditoría CTI v2 — obligatorio si tipo_ingreso='aseguradora' (RN-REC-024/025)"
    )
    requiere_inventario_ingreso: Mapped[bool] = mapped_column(
        default=False,
        nullable=False,
        comment="Auditoría CTI v2 — decidido por el Asesor durante la recepción (RN-REC-022/023); "
                "bloquea el avance a inspección hasta finalizar el inventario (RN-INV-001/008)"
    )

    # Flags de flujo (M1/M2/M7)
    requiere_prueba_ruta: Mapped[bool] = mapped_column(
        default=False,
        nullable=False,
        comment="M2: Jefe taller decide si necesita prueba de ruta antes del diagnóstico"
    )
    bloqueo_trabajo: Mapped[bool] = mapped_column(
        default=False,
        nullable=False,
        comment="M7: True cuando hay incidencia activa — congela movimientos físicos"
    )
    # WHY: M3 (Presupuesto y Repuestos) — 'Presupuesto Consolidado' del
    #      documento M3 no es un estado nuevo en la maquina oficial CTI
    #      (seccion 6), sino un hito dentro de en_diagnostico: marca que el
    #      asesor ya digito mano de obra y el jefe de repuestos ya valido
    #      stock, listo para presentar al cliente.
    presupuesto_consolidado: Mapped[bool] = mapped_column(
        default=False,
        nullable=False,
        comment="M3: presupuesto (mano de obra + repuestos) listo para presentar al cliente"
    )

    # Estado y fechas
    estado: Mapped[str] = mapped_column(
        String(40),
        default="abierta",
        nullable=False,
        comment=(
            "Estados oficiales CTI (seccion 6): abierta → en_diagnostico → "
            "pendiente_aprobacion → (aprobada | rechazada) → en_reparacion → "
            "(pendiente_repuestos | control_calidad) → lista_entrega → "
            "entregada → cerrada; cancelada es terminal alcanzable desde abierta"
        )
    )
    fecha_inspeccion: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="Auditoría CTI v2 — cuándo se completó la inspección (separada de la "
                "asignación de técnico, RN-AST). None = todavía no inspeccionada."
    )
    fecha_inicio: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="Cuándo se inició el trabajo"
    )
    fecha_completada: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="Cuándo se completó el trabajo"
    )
    fecha_entrega: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="Cuándo se entregó el vehículo"
    )

    # Información del vehículo al momento del servicio
    kilometraje_ingreso: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
        comment="Kilometraje al ingresar el vehículo"
    )
    kilometraje_salida: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
        comment="Kilometraje al entregar el vehículo"
    )

    # Motivo y diagnóstico
    motivo_ingreso: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        comment="Motivo reportado por el cliente"
    )
    # WHY (QA Yasmin #47, ago 2026): distinto de sintomas/operaciones
    # solicitadas (SintomaSolicitud) — texto libre, sin autogenerar todavía
    # (pendiente confirmar con funcional si se genera desde diagnósticos
    # previos del vehículo).
    operaciones_sugeridas: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
        comment="Operaciones sugeridas — distinto de síntomas/operaciones solicitadas (QA Yasmin #47)"
    )
    diagnostico_inicial: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
        comment="Diagnóstico inicial del técnico"
    )
    diagnostico_final: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
        comment="Diagnóstico final después del servicio"
    )

    # Autorización y estimados
    requiere_autorizacion: Mapped[bool] = mapped_column(
        default=False,
        nullable=False,
        comment="Si requiere autorización del cliente"
    )
    autorizada_cliente: Mapped[bool] = mapped_column(
        default=False,
        nullable=False,
        comment="Cliente autorizó el trabajo"
    )
    fecha_autorizacion: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="Cuándo autorizó el cliente"
    )
    # WHY (auditoría CTI v2, RN-PREV — Fase 8, alcance incremental): número
    # de ronda de cotización actual. Empieza en 1; CotizacionService.
    # generar_nueva_version() lo incrementa cuando el cliente rechazó y hay
    # que renegociar. Cada línea (ManoObraCotizada/OrdenServicio/
    # OrdenProducto) queda etiquetada con la versión en la que se creó o se
    # reincorporó (ver columna `version` en esos modelos).
    version_cotizacion: Mapped[int] = mapped_column(
        Integer,
        default=1,
        nullable=False,
        comment="RN-PREV: ronda de cotización actual — se incrementa al generar nueva versión"
    )

    # Totales
    total_mano_obra: Mapped[Decimal] = mapped_column(
        Numeric(10, 2),
        default=0,
        nullable=False,
        comment="Total de mano de obra"
    )
    total_repuestos: Mapped[Decimal] = mapped_column(
        Numeric(10, 2),
        default=0,
        nullable=False,
        comment="Total de repuestos y productos"
    )
    total_impuestos: Mapped[Decimal] = mapped_column(
        Numeric(10, 2),
        default=0,
        nullable=False,
        comment="Total de impuestos"
    )
    total_descuentos: Mapped[Decimal] = mapped_column(
        Numeric(10, 2),
        default=0,
        nullable=False,
        comment="Total de descuentos aplicados"
    )

    # Observaciones
    observaciones_tecnico: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
        comment="Observaciones del técnico durante el trabajo"
    )
    recomendaciones: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
        comment="Recomendaciones para el cliente"
    )
    observaciones_entrega: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
        comment="Observaciones al entregar el vehículo"
    )

    # Control de calidad
    revision_calidad: Mapped[bool] = mapped_column(
        default=False,
        nullable=False,
        comment="Pasó revisión de calidad"
    )
    revisado_por: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True,
        comment="Quién hizo la revisión de calidad"
    )

    # Garantía
    garantia_dias: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
        comment="Días de garantía del trabajo"
    )
    garantia_km: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
        comment="Kilómetros de garantía del trabajo"
    )

    # Relaciones
    cliente: Mapped["Cliente"] = relationship("Cliente")
    vehiculo: Mapped["Vehiculo"] = relationship(
        "Vehiculo",
        back_populates="ordenes_trabajo"
    )
    tecnico_asignado: Mapped["Empleado | None"] = relationship(
        "Empleado",
        back_populates="ordenes_asignadas",
        foreign_keys=[tecnico_id]
    )
    jefe_taller: Mapped["Empleado | None"] = relationship(
        "Empleado",
        foreign_keys=[jefe_taller_id]
    )
    asesor_posventa: Mapped["Empleado"] = relationship(
        "Empleado",
        foreign_keys=[asesor_posventa_id]
    )
    aseguradora: Mapped["Aseguradora | None"] = relationship("Aseguradora")
    cita: Mapped["Cita | None"] = relationship("Cita")

    # Relaciones M1
    sintomas: Mapped[list["SintomaSolicitud"]] = relationship(
        "SintomaSolicitud",
        back_populates="orden",
        cascade="all, delete-orphan"
    )
    inventario_recepcion: Mapped["InventarioRecepcion | None"] = relationship(
        "InventarioRecepcion",
        back_populates="orden",
        uselist=False,
        cascade="all, delete-orphan"
    )

    # Relaciones M2
    mano_obra_cotizada: Mapped[list["ManoObraCotizada"]] = relationship(
        "ManoObraCotizada",
        back_populates="orden",
        cascade="all, delete-orphan"
    )
    pruebas_ruta: Mapped[list["PruebaRuta"]] = relationship(
        "PruebaRuta",
        back_populates="orden",
        cascade="all, delete-orphan"
    )

    # Líneas de detalle (servicios y productos)
    servicios: Mapped[list["OrdenServicio"]] = relationship(
        "OrdenServicio",
        back_populates="orden",
        cascade="all, delete-orphan"
    )
    productos: Mapped[list["OrdenProducto"]] = relationship(
        "OrdenProducto",
        back_populates="orden",
        cascade="all, delete-orphan"
    )

    @property
    def total_general(self) -> Decimal:
        """WHY: Calcular total general de la orden."""
        return (self.total_mano_obra + self.total_repuestos +
                self.total_impuestos - self.total_descuentos)

    @property
    def esta_vencida_autorizacion(self) -> bool:
        """WHY: Verificar si la autorización está vencida."""
        if not self.requiere_autorizacion or self.autorizada_cliente:
            return False
        # WHY: Considerar vencida si pasaron más de 48 horas sin autorización
        from datetime import datetime, timedelta, timezone
        return (datetime.now(timezone.utc) - self.created_at) > timedelta(hours=48)

    def __repr__(self) -> str:
        return f"<OrdenTrabajo(numero='{self.numero_orden}', estado='{self.estado}')>"


class OrdenServicio(Base, UUIDMixin, TimestampMixin):
    """
    WHY: Detalle de servicios realizados en una orden de trabajo.
         Permite múltiples servicios por orden con pricing individual.
    """

    __tablename__ = "orden_servicios"

    # Relaciones
    orden_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("ordenes_trabajo.id", ondelete="CASCADE"),
        nullable=False,
        comment="Orden de trabajo padre"
    )
    servicio_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("servicios.id", ondelete="CASCADE"),
        nullable=False,
        comment="Servicio realizado"
    )

    # Detalles del servicio
    cantidad: Mapped[Decimal] = mapped_column(
        Numeric(8, 2),
        default=1,
        nullable=False,
        comment="Cantidad (usualmente 1, pero puede ser horas)"
    )
    precio_unitario: Mapped[Decimal] = mapped_column(
        Numeric(10, 2),
        nullable=False,
        comment="Precio unitario del servicio al momento de la orden"
    )
    descuento_porcentaje: Mapped[Decimal] = mapped_column(
        Numeric(5, 2),
        default=0,
        nullable=False,
        comment="Descuento aplicado en porcentaje"
    )

    # Tiempos
    tiempo_estimado: Mapped[Decimal | None] = mapped_column(
        Numeric(4, 2),
        nullable=True,
        comment="Tiempo estimado en horas"
    )
    tiempo_real: Mapped[Decimal | None] = mapped_column(
        Numeric(4, 2),
        nullable=True,
        comment="Tiempo real empleado en horas"
    )

    # Estado específico del servicio
    estado: Mapped[str] = mapped_column(
        String(20),
        default="pendiente",
        nullable=False,
        comment="Estado: pendiente, en_proceso, completado"
    )
    # WHY: aprobación por línea individual (módulo de cotización) — mismo
    # patrón que OrdenProducto.aprobado_cliente. None=pendiente de
    # respuesta, no lo mismo que False (rechazado explícitamente).
    aprobado_cliente: Mapped[bool | None] = mapped_column(
        nullable=True,
        default=None,
        comment="None=pendiente, True=aprobado, False=rechazado por el cliente"
    )
    # WHY (auditoría CTI v2, RN-PREV): ronda de cotización en la que se creó
    # o reincorporó esta línea — ver OrdenTrabajo.version_cotizacion.
    version: Mapped[int] = mapped_column(
        Integer, default=1, nullable=False,
        comment="Ronda de cotización (OrdenTrabajo.version_cotizacion) de esta línea"
    )
    # WHY (auditoría CTI v2, RN-PLA-009 — Fase 9, alcance incremental):
    # mismo criterio que ManoObraCotizada.ejecutor_id — técnico que
    # ejecutará este servicio ya aprobado por el cliente.
    ejecutor_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("empleados.id", ondelete="SET NULL"),
        nullable=True,
        comment="RN-PLA-009: técnico responsable de ejecutar esta línea aprobada"
    )

    # Relaciones
    orden: Mapped["OrdenTrabajo"] = relationship(
        "OrdenTrabajo",
        back_populates="servicios"
    )
    servicio: Mapped["Servicio"] = relationship("Servicio")
    ejecutor: Mapped["Empleado | None"] = relationship("Empleado", foreign_keys=[ejecutor_id])

    @property
    def subtotal(self) -> Decimal:
        """WHY: Calcular subtotal del servicio con descuento."""
        base = self.cantidad * self.precio_unitario
        descuento = base * (self.descuento_porcentaje / 100)
        return base - descuento


class OrdenProducto(Base, UUIDMixin, TimestampMixin):
    """
    WHY: Detalle de productos/repuestos utilizados en una orden de trabajo.
         Permite tracking de inventario y costos por orden.
    """

    __tablename__ = "orden_productos"

    # Relaciones
    orden_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("ordenes_trabajo.id", ondelete="CASCADE"),
        nullable=False,
        comment="Orden de trabajo padre"
    )
    producto_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("productos.id", ondelete="CASCADE"),
        nullable=False,
        comment="Producto utilizado"
    )

    # Detalles del producto
    cantidad: Mapped[Decimal] = mapped_column(
        Numeric(8, 2),
        nullable=False,
        comment="Cantidad del producto utilizada"
    )
    precio_unitario: Mapped[Decimal] = mapped_column(
        Numeric(10, 2),
        nullable=False,
        comment="Precio unitario al momento de la orden"
    )
    costo_unitario: Mapped[Decimal | None] = mapped_column(
        Numeric(10, 2),
        nullable=True,
        comment="Costo unitario para cálculo de margen"
    )
    descuento_porcentaje: Mapped[Decimal] = mapped_column(
        Numeric(5, 2),
        default=0,
        nullable=False,
        comment="Descuento aplicado en porcentaje"
    )

    # Control de inventario
    reservado: Mapped[bool] = mapped_column(
        default=False,
        nullable=False,
        comment="Producto reservado del inventario"
    )
    despachado: Mapped[bool] = mapped_column(
        default=False,
        nullable=False,
        comment="Producto despachado del inventario"
    )
    # WHY: aprobación por línea individual (módulo de cotización) — None
    # significa "el cliente todavía no respondió esta línea", no lo mismo
    # que False (rechazada explícitamente). Ver src/services/cotizacion.py.
    aprobado_cliente: Mapped[bool | None] = mapped_column(
        nullable=True,
        default=None,
        comment="None=pendiente, True=aprobado, False=rechazado por el cliente"
    )
    # WHY (auditoría CTI v2, RN-PREV): ronda de cotización en la que se creó
    # o reincorporó esta línea — ver OrdenTrabajo.version_cotizacion.
    version: Mapped[int] = mapped_column(
        Integer, default=1, nullable=False,
        comment="Ronda de cotización (OrdenTrabajo.version_cotizacion) de esta línea"
    )

    # Relaciones
    orden: Mapped["OrdenTrabajo"] = relationship(
        "OrdenTrabajo",
        back_populates="productos"
    )
    producto: Mapped["Producto"] = relationship("Producto")

    @property
    def subtotal(self) -> Decimal:
        """WHY: Calcular subtotal del producto con descuento."""
        base = self.cantidad * self.precio_unitario
        descuento = base * (self.descuento_porcentaje / 100)
        return base - descuento

    @property
    def margen(self) -> Decimal | None:
        """WHY: Calcular margen de ganancia si hay costo unitario."""
        if not self.costo_unitario:
            return None
        return self.subtotal - (self.cantidad * self.costo_unitario)