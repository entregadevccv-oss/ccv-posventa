"""
src/schemas/ordenes_trabajo.py

WHY: Schemas de Pydantic para operaciones CRUD de ordenes de trabajo.
     Validacion de entrada y formato de salida para APIs de ordenes.

Responsabilidad unica: validacion y serializacion de ordenes de trabajo.
NO hace: logica de negocio, operaciones de base de datos.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

TIPOS_INGRESO_VALIDOS = {"mantenimiento", "aseguradora", "retoma"}
SUBTIPOS_MANTENIMIENTO_VALIDOS = {"preventivo", "correctivo", "lamina_pintura"}


# WHY: Estados validos para la maquina de estados de ordenes — tabla oficial
#      de docs/CTI_Implementacion_Escenarios.md (seccion 6).
ESTADOS_ORDEN_VALIDOS = {
    "abierta",
    "en_diagnostico",
    "pendiente_aprobacion",
    "aprobada",
    "rechazada",
    "en_reparacion",
    "pendiente_repuestos",
    "control_calidad",
    "lista_entrega",
    "entregada",
    "cerrada",
    "cancelada",
}


class SintomaOperacionItem(BaseModel):
    """Item individual para sintomas[] u operaciones_solicitadas[] en la recepción (RN-REC-014)."""

    descripcion: str = Field(..., min_length=5, description="Texto libre del síntoma u operación")
    categoria: str | None = Field(None, description="Categoría opcional: mecanica, electrica, latoneria, etc.")

    # WHY (QA Yasmin #48, ago 2026): síntomas/operaciones estaban quedando
    # en minúscula — misma regla general de mayúsculas obligatorias (ítem 5)
    # que ya aplica en Cliente, reforzada acá en el backend (fuente de
    # verdad, no solo CSS/JS del frontend).
    @field_validator("descripcion", mode="before")
    @classmethod
    def uppercase_descripcion(cls, v: str) -> str:
        if isinstance(v, str):
            return v.upper()
        return v


class TerceroAsociacion(BaseModel):
    """WHY: Solo aplica cuando tipo_ingreso='aseguradora' — persona relacionada con el vehículo."""

    nombre: str = Field(..., min_length=2, description="Nombre completo del tercero")
    documento_identidad: str | None = Field(None, description="Documento de identidad (opcional)")
    telefono: str | None = Field(None, description="Teléfono de contacto (opcional)")
    tipo_relacion_id: uuid.UUID = Field(..., description="Tipo de relación con el vehículo")


class OrdenCreate(BaseModel):
    """Schema para crear una orden de trabajo (recepción — Fase 3 CTI)."""

    cliente_id: uuid.UUID = Field(..., description="ID del cliente propietario del vehiculo")
    vehiculo_id: uuid.UUID = Field(..., description="ID del vehiculo a reparar")
    asesor_posventa_id: uuid.UUID = Field(..., description="Asesor de posventa que atiende la recepción")
    motivo_ingreso: str = Field(..., min_length=5, description="Motivo reportado por el cliente")

    # RN-REC-015/016: kilometraje o motivo de excepcion, uno de los dos
    kilometraje_ingreso: int | None = Field(
        None, ge=0, description="Kilometraje al ingresar el vehiculo (obligatorio si el odómetro es legible)"
    )
    motivo_excepcion_km: str | None = Field(
        None, description="Obligatorio solo si no hay lectura de odómetro (RN-REC-016)"
    )

    fecha_vencimiento_soat: datetime = Field(..., description="Fecha de vencimiento del SOAT")
    fecha_vencimiento_tecnomecanica: datetime = Field(..., description="Fecha de vencimiento de la tecnomecánica")
    fecha_matricula: datetime | None = Field(None, description="Fecha de matrícula (opcional, RN-REC-012)")

    tipo_ingreso: str = Field(default="mantenimiento", description="mantenimiento | aseguradora | retoma")
    subtipo_mantenimiento: str | None = Field(
        None, description="preventivo | correctivo | lamina_pintura — solo si tipo_ingreso='mantenimiento'"
    )
    aseguradora_id: uuid.UUID | None = Field(
        None, description="Aseguradora — solo si tipo_ingreso='aseguradora'"
    )
    perito_id: uuid.UUID | None = Field(
        None, description="Perito de la aseguradora asignado — solo si tipo_ingreso='aseguradora'"
    )
    identificador_siniestro: str | None = Field(
        None, max_length=50, description="Obligatorio si tipo_ingreso='aseguradora' (RN-REC-024/025)"
    )
    numero_poliza: str | None = Field(
        None, max_length=50, description="Obligatorio si tipo_ingreso='aseguradora' (RN-REC-024/025)"
    )
    terceros: list[TerceroAsociacion] = Field(
        default_factory=list, description="Terceros relacionados — solo aplica si tipo_ingreso='aseguradora'"
    )
    # WHY: default=False (no Field(...) obligatorio) — a diferencia de
    # requiere_prueba_ruta en InspeccionRequest (flujo nuevo y
    # aislado), OrdenCreate ya tiene consumidores existentes (frontend,
    # tests, posibles integraciones) que no conocen este campo; forzarlo
    # obligatorio rompe la creación de cualquier orden que no lo envíe.
    requiere_inventario_ingreso: bool = Field(
        default=False, description="RN-REC-022/023: el asesor lo decide durante la recepción"
    )

    # RN-REC-013/014: al menos uno de los dos, texto libre, múltiples
    sintomas: list[SintomaOperacionItem] = Field(default_factory=list)
    operaciones_solicitadas: list[SintomaOperacionItem] = Field(default_factory=list)
    # WHY (QA Yasmin #47, ago 2026): distinto de "Síntomas y Operaciones
    # Solicitadas" — texto libre por ahora, sin autogenerar desde
    # diagnósticos previos (pendiente confirmar con funcional si aplica).
    operaciones_sugeridas: str | None = Field(
        None, description="Operaciones sugeridas — distinto de sintomas/operaciones_solicitadas"
    )

    tecnico_id: uuid.UUID | None = Field(None, description="ID del tecnico principal asignado")
    cita_id: uuid.UUID | None = Field(None, description="ID de la cita que origino esta orden")

    @field_validator("operaciones_sugeridas", mode="before")
    @classmethod
    def uppercase_operaciones_sugeridas(cls, v: str | None) -> str | None:
        if isinstance(v, str):
            return v.upper()
        return v

    @field_validator("tipo_ingreso")
    @classmethod
    def validar_tipo_ingreso(cls, v: str) -> str:
        if v not in TIPOS_INGRESO_VALIDOS:
            raise ValueError(f"tipo_ingreso debe ser uno de: {', '.join(sorted(TIPOS_INGRESO_VALIDOS))}")
        return v

    @field_validator("subtipo_mantenimiento")
    @classmethod
    def validar_subtipo_mantenimiento(cls, v: str | None) -> str | None:
        if v is not None and v not in SUBTIPOS_MANTENIMIENTO_VALIDOS:
            raise ValueError(
                f"subtipo_mantenimiento debe ser uno de: {', '.join(sorted(SUBTIPOS_MANTENIMIENTO_VALIDOS))}"
            )
        return v

    @model_validator(mode="after")
    def validar_reglas_recepcion(self) -> "OrdenCreate":
        # RN-REC-016: sin lectura de odómetro, el motivo de excepción es obligatorio
        if self.kilometraje_ingreso is None and not self.motivo_excepcion_km:
            raise ValueError(
                "motivo_excepcion_km es obligatorio cuando no hay kilometraje_ingreso (RN-REC-016)"
            )
        # RN-REC-013: síntomas y operaciones no pueden estar ambos vacíos
        if not self.sintomas and not self.operaciones_solicitadas:
            raise ValueError(
                "Debe registrar al menos un síntoma o una operación solicitada (RN-REC-013)"
            )
        # RN-REC-024/025: identificador_siniestro y numero_poliza son
        # obligatorios cuando SÍ hay aseguradora asociada. WHY no exigir
        # aseguradora_id en sí (aunque v2 lo liste como obligatorio
        # "si motivo=Aseguradora" sin condición): el propio frontend ya
        # modela "Sin aseguradora" como opción válida dentro de
        # tipo_ingreso='aseguradora' — un siniestro sin todo riesgo, donde
        # el cliente paga y reclama después. Forzarlo rompería ese flujo
        # ya en uso; se documenta como desviación consciente de la regla
        # literal del insumo.
        if self.tipo_ingreso == "aseguradora" and self.aseguradora_id:
            faltantes = [
                nombre for nombre, valor in (
                    ("identificador_siniestro", self.identificador_siniestro),
                    ("numero_poliza", self.numero_poliza),
                ) if not valor
            ]
            if faltantes:
                raise ValueError(
                    f"{', '.join(faltantes)} son obligatorios cuando hay aseguradora asociada "
                    f"(RN-REC-024/025)"
                )
        elif self.tipo_ingreso != "aseguradora" and (
            self.aseguradora_id or self.perito_id or self.terceros
            or self.identificador_siniestro or self.numero_poliza
        ):
            raise ValueError(
                "aseguradora_id, perito_id, identificador_siniestro, numero_poliza y terceros "
                "solo aplican cuando tipo_ingreso='aseguradora'"
            )
        # WHY: el perito pertenece a una aseguradora — no tiene sentido sin ella
        if self.perito_id and not self.aseguradora_id:
            raise ValueError("perito_id requiere que aseguradora_id también esté presente")
        # WHY: el sub-desglose solo tiene sentido dentro de mantenimiento
        if self.tipo_ingreso != "mantenimiento" and self.subtipo_mantenimiento:
            raise ValueError(
                "subtipo_mantenimiento solo aplica cuando tipo_ingreso='mantenimiento'"
            )
        return self


class OrdenUpdate(BaseModel):
    """Schema para actualizar orden de trabajo (todos los campos opcionales)."""

    tecnico_id: uuid.UUID | None = None
    diagnostico_inicial: str | None = None
    diagnostico_final: str | None = None
    observaciones_tecnico: str | None = None
    recomendaciones: str | None = None
    observaciones_entrega: str | None = None
    kilometraje_salida: int | None = None
    requiere_autorizacion: bool | None = None
    revision_calidad: bool | None = None
    revisado_por: str | None = None
    garantia_dias: int | None = None
    garantia_km: int | None = None
    operaciones_sugeridas: str | None = None

    @field_validator("operaciones_sugeridas", mode="before")
    @classmethod
    def uppercase_operaciones_sugeridas(cls, v: str | None) -> str | None:
        if isinstance(v, str):
            return v.upper()
        return v


class OrdenServicioItem(BaseModel):
    """Schema para item de servicio dentro de la respuesta de orden."""

    id: uuid.UUID
    servicio_id: uuid.UUID
    nombre: str
    cantidad: Decimal
    precio_unitario: Decimal
    descuento_porcentaje: Decimal
    tiempo_estimado: Decimal | None
    tiempo_real: Decimal | None
    estado: str
    ejecutor_id: uuid.UUID | None

    model_config = ConfigDict(from_attributes=True)


class OrdenProductoItem(BaseModel):
    """Schema para item de producto dentro de la respuesta de orden."""

    id: uuid.UUID
    producto_id: uuid.UUID
    descripcion: str
    cantidad: Decimal
    precio_unitario: Decimal
    costo_unitario: Decimal | None
    descuento_porcentaje: Decimal
    reservado: bool
    despachado: bool

    model_config = ConfigDict(from_attributes=True)


class OrdenResponse(BaseModel):
    """Schema de respuesta con datos completos de la orden de trabajo."""

    id: uuid.UUID
    numero_orden: str
    cliente_id: uuid.UUID
    vehiculo_id: uuid.UUID
    tecnico_id: uuid.UUID | None
    jefe_taller_id: uuid.UUID | None
    cita_id: uuid.UUID | None
    asesor_posventa_id: uuid.UUID
    estado: str
    requiere_prueba_ruta: bool
    fecha_inspeccion: datetime | None
    fecha_inicio: datetime | None
    fecha_completada: datetime | None
    fecha_entrega: datetime | None
    kilometraje_ingreso: int | None
    kilometraje_salida: int | None
    motivo_excepcion_km: str | None
    fecha_vencimiento_soat: datetime
    fecha_vencimiento_tecnomecanica: datetime
    fecha_matricula: datetime | None
    tipo_ingreso: str
    subtipo_mantenimiento: str | None
    aseguradora_id: uuid.UUID | None
    perito_id: uuid.UUID | None
    identificador_siniestro: str | None
    numero_poliza: str | None
    requiere_inventario_ingreso: bool
    presupuesto_consolidado: bool
    motivo_ingreso: str
    operaciones_sugeridas: str | None
    diagnostico_inicial: str | None
    diagnostico_final: str | None
    requiere_autorizacion: bool
    autorizada_cliente: bool
    fecha_autorizacion: datetime | None
    total_mano_obra: Decimal
    total_repuestos: Decimal
    total_impuestos: Decimal
    total_descuentos: Decimal
    total_general: Decimal
    observaciones_tecnico: str | None
    recomendaciones: str | None
    observaciones_entrega: str | None
    revision_calidad: bool
    revisado_por: str | None
    garantia_dias: int | None
    garantia_km: int | None
    created_at: datetime
    updated_at: datetime
    servicios: list[OrdenServicioItem] = Field(default_factory=list)
    productos: list[OrdenProductoItem] = Field(default_factory=list)

    model_config = ConfigDict(from_attributes=True)


class OrdenListItem(BaseModel):
    """Schema para listado de ordenes (campos resumidos)."""

    id: uuid.UUID
    numero_orden: str
    cliente_id: uuid.UUID
    vehiculo_id: uuid.UUID
    estado: str
    total_general: Decimal
    created_at: datetime

    # WHY: denormalizado para el listado — sin esto la UI solo tendria
    # UUIDs para mostrar (mismo patron que CitaListItem, ver src/schemas/citas.py).
    vehiculo_placa: str
    cliente_nombre: str

    model_config = ConfigDict(from_attributes=True)


class OrdenServicioAdd(BaseModel):
    """Schema para agregar un servicio a una orden de trabajo."""

    servicio_id: uuid.UUID = Field(..., description="ID del servicio a agregar")
    cantidad: Decimal = Field(
        default=Decimal("1"), gt=0, description="Cantidad (unidades u horas)"
    )
    descuento_porcentaje: Decimal = Field(
        default=Decimal("0"), ge=0, le=100, description="Descuento en porcentaje"
    )


class OrdenProductoAdd(BaseModel):
    """Schema para agregar un producto a una orden de trabajo."""

    producto_id: uuid.UUID = Field(..., description="ID del producto a agregar")
    cantidad: Decimal = Field(..., gt=0, description="Cantidad del producto a utilizar")
    descuento_porcentaje: Decimal = Field(
        default=Decimal("0"), ge=0, le=100, description="Descuento en porcentaje"
    )


class OrdenCambioEstado(BaseModel):
    """Schema para cambio de estado de una orden de trabajo."""

    nuevo_estado: str = Field(..., description="Nuevo estado de la orden")
    observaciones: str | None = Field(None, description="Observaciones del cambio de estado")

    @field_validator("nuevo_estado")
    @classmethod
    def validate_estado(cls, v: str) -> str:
        """WHY: Validar que el estado sea uno de los valores permitidos."""
        if v not in ESTADOS_ORDEN_VALIDOS:
            raise ValueError(
                f"Estado debe ser uno de: {', '.join(sorted(ESTADOS_ORDEN_VALIDOS))}"
            )
        return v
