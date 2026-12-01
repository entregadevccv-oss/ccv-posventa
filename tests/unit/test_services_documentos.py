"""
tests/unit/test_services_documentos.py

WHY: Tests del piloto de expedición de formatos CCV — firmas digitales
     (mismo patrón de disco temporal que test_services_vehiculo_fotos.py) y
     generación de PDF (Síntomas y Solicitud de Reparación, Cotización).
"""

from __future__ import annotations

import io
import uuid
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest
import pytest_asyncio
from fastapi import UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.catalogos import (
    ClaseVehiculo, Combustible, Ciudad, Color, Linea, Marca, Pais, TipoCarroceria,
    TipoIdentificacion, TipoPersona,
)
from src.models.clientes import Cliente
from src.models.empleados import Empleado
from src.models.ordenes_trabajo import OrdenTrabajo
from src.models.paquetes import CatalogoItem
from src.models.productos import Producto
from src.models.vehiculos import Vehiculo
from src.schemas.clientes import ClienteCreate
from src.schemas.diagnostico import ManoObraCotizadaCreate, PruebaRutaIniciar
from src.schemas.documentos import ROLES_FIRMANTE, TIPOS_DOCUMENTO
from src.schemas.empleados import EmpleadoCreate
from src.schemas.constancia import ConstanciaReparacionCreate
from src.schemas.control_calidad import ControlCalidadCreate, ControlCalidadItemInput
from src.schemas.ordenes_trabajo import OrdenCreate, OrdenProductoAdd
from src.schemas.paquetes import PaqueteComponenteAdd, PaqueteServicioCreate
from src.schemas.recepcion import InventarioDanoCreate, InventarioRecepcionCreate
from src.schemas.vehiculos import VehiculoCreate
from src.services import documentos as documentos_module
from src.services.clientes import ClienteService
from src.services.constancia import ConstanciaService
from src.services.control_calidad import ControlCalidadService
from src.services.diagnostico import DiagnosticoService
from src.services.documentos import DocumentoService
from src.services.empleados import EmpleadoService
from src.services.ordenes_trabajo import OrdenTrabajoService
from src.services.paquetes import PaqueteServicioService
from src.services.recepcion import RecepcionService
from src.services.vehiculos import VehiculoService


@pytest.fixture(autouse=True)
def upload_dir_temporal(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """WHY: nunca escribir firmas de test en el UPLOAD_DIR real del proyecto."""
    monkeypatch.setattr(documentos_module, "_upload_root", lambda: tmp_path)
    return tmp_path


def _firma_falsa(nombre: str = "firma.png") -> UploadFile:
    return UploadFile(filename=nombre, file=io.BytesIO(b"contenido-png-de-prueba"))


@pytest_asyncio.fixture
async def cliente(
    test_session: AsyncSession, tipo_persona_natural: TipoPersona,
    tipo_identificacion_cc: TipoIdentificacion, ciudad_test: Ciudad,
    pais_test: Pais,
) -> Cliente:
    data = ClienteCreate(
        tipo_persona_id=tipo_persona_natural.id, tipo_identificacion_id=tipo_identificacion_cc.id,
        numero_identificacion="77788899", razon_social="Cliente Test Documentos",
        direccion="Calle 1 #2-3", pais_id=pais_test.id, departamento_id=ciudad_test.departamento_id, ciudad_id=ciudad_test.id,
        telefono="3007778899", email="documentos@test.com",
    )
    cliente, _ = await ClienteService.create_cliente(test_session, data)
    return cliente


@pytest_asyncio.fixture
async def vehiculo(
    test_session: AsyncSession, cliente: Cliente, marca_test: Marca, linea_test: Linea, color_test: Color,
    clase_vehiculo_test: ClaseVehiculo, tipo_carroceria_test: TipoCarroceria,
    combustible_test: Combustible,
) -> Vehiculo:
    data = VehiculoCreate(
        propietario_nombre=cliente.razon_social, propietario_cliente_id=cliente.id, patente="DOC123", vin="1HGCM82633A000123", motor="MTR-DOC-001",
        marca_id=marca_test.id, linea_id=linea_test.id, color_id=color_test.id, año=2021,
        clase_vehiculo_id=clase_vehiculo_test.id, tipo_carroceria_id=tipo_carroceria_test.id, combustible_id=combustible_test.id, kilometraje=30000,
    )
    vehiculo, _ = await VehiculoService.create_vehiculo(test_session, data)
    return vehiculo


@pytest_asyncio.fixture
async def asesor(test_session: AsyncSession) -> Empleado:
    data = EmpleadoCreate(
        codigo_empleado="EMP-ASESOR-DOC", cedula="98222333", nombre_completo="Asesor Documentos",
        cargo="asesor posventa", fecha_ingreso=date(2024, 1, 1),
    )
    return await EmpleadoService.create_empleado(test_session, data)


@pytest_asyncio.fixture
async def producto_test(
    test_session: AsyncSession, linea_producto_test, tipo_producto_test, unidad_medida_test,
) -> Producto:
    producto = Producto(
        linea_producto_id=linea_producto_test.id, tipo_producto_id=tipo_producto_test.id,
        descripcion="Pastillas de freno Test Doc", unidad_medida_id=unidad_medida_test.id,
        precio_venta=Decimal("50000"), precio_compra=Decimal("30000"),
        stock_actual=10, control_stock=True,
    )
    test_session.add(producto)
    await test_session.flush()
    await test_session.refresh(producto)
    return producto


@pytest_asyncio.fixture
async def orden(
    test_session: AsyncSession, cliente: Cliente, vehiculo: Vehiculo, asesor: Empleado,
) -> OrdenTrabajo:
    data = OrdenCreate(
        cliente_id=cliente.id, vehiculo_id=vehiculo.id, asesor_posventa_id=asesor.id,
        motivo_ingreso="Revision general", kilometraje_ingreso=30000,
        fecha_vencimiento_soat=datetime.now(timezone.utc) + timedelta(days=180),
        fecha_vencimiento_tecnomecanica=datetime.now(timezone.utc) + timedelta(days=90),
        sintomas=[{"descripcion": "Ruido en suspension delantera"}],
        operaciones_solicitadas=[{"descripcion": "Cambio de aceite y filtro"}],
    )
    return await OrdenTrabajoService.create_orden(test_session, data)


# ── firmas ────────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_agregar_firma_guarda_archivo_y_registro(
    test_session: AsyncSession, orden, upload_dir_temporal: Path,
):
    firma = await DocumentoService.agregar_firma(
        test_session, orden.id, "cotizacion", "asesor", _firma_falsa(),
        nombre_firmante="Juan Perez", numero_identificacion="123456",
    )

    assert firma.orden_id == orden.id
    assert firma.rol_firmante == "asesor"
    ruta_completa = upload_dir_temporal / firma.ruta_archivo
    assert ruta_completa.exists()
    assert ruta_completa.read_bytes() == b"contenido-png-de-prueba"


@pytest.mark.asyncio
async def test_agregar_firma_sobrescribe_la_misma_rol(
    test_session: AsyncSession, orden, upload_dir_temporal: Path,
):
    primera = await DocumentoService.agregar_firma(test_session, orden.id, "cotizacion", "cliente", _firma_falsa("a.png"))
    ruta_primera = upload_dir_temporal / primera.ruta_archivo

    segunda = await DocumentoService.agregar_firma(test_session, orden.id, "cotizacion", "cliente", _firma_falsa("b.png"))

    firmas = await DocumentoService.listar_firmas(test_session, orden.id, "cotizacion")
    assert len(firmas) == 1
    assert firmas[0].id == primera.id  # mismo registro, no uno nuevo
    assert not ruta_primera.exists()  # archivo viejo se borro
    assert (upload_dir_temporal / segunda.ruta_archivo).exists()


@pytest.mark.asyncio
async def test_agregar_firma_tipo_documento_invalido_rechaza(test_session: AsyncSession, orden):
    with pytest.raises(ValueError, match="tipo_documento"):
        await DocumentoService.agregar_firma(test_session, orden.id, "factura", "asesor", _firma_falsa())


@pytest.mark.asyncio
async def test_agregar_firma_rol_invalido_rechaza(test_session: AsyncSession, orden):
    with pytest.raises(ValueError, match="rol_firmante"):
        await DocumentoService.agregar_firma(test_session, orden.id, "cotizacion", "gerente", _firma_falsa())


@pytest.mark.asyncio
async def test_agregar_firma_extension_no_png_rechaza(test_session: AsyncSession, orden):
    with pytest.raises(ValueError, match="PNG"):
        await DocumentoService.agregar_firma(test_session, orden.id, "cotizacion", "asesor", _firma_falsa("firma.jpg"))


# ── finalizar inventario (RN-INV-001/005/006/008, auditoría CTI v2) ────────

@pytest.mark.asyncio
async def test_finalizar_inventario_sin_registro_rechaza(test_session: AsyncSession, orden):
    with pytest.raises(ValueError, match="No hay inventario"):
        await RecepcionService.finalizar_inventario(test_session, orden.id)


@pytest.mark.asyncio
async def test_finalizar_inventario_sin_firmas_rechaza(test_session: AsyncSession, orden):
    await RecepcionService.registrar_inventario(test_session, orden.id, InventarioRecepcionCreate())

    with pytest.raises(ValueError, match="asesor, cliente"):
        await RecepcionService.finalizar_inventario(test_session, orden.id)


@pytest.mark.asyncio
async def test_finalizar_inventario_solo_una_firma_rechaza(test_session: AsyncSession, orden):
    await RecepcionService.registrar_inventario(test_session, orden.id, InventarioRecepcionCreate())
    await DocumentoService.agregar_firma(test_session, orden.id, "inventario", "asesor", _firma_falsa())

    with pytest.raises(ValueError, match="cliente"):
        await RecepcionService.finalizar_inventario(test_session, orden.id)


@pytest.mark.asyncio
async def test_finalizar_inventario_con_ambas_firmas_marca_finalizado(test_session: AsyncSession, orden):
    await RecepcionService.registrar_inventario(test_session, orden.id, InventarioRecepcionCreate())
    await DocumentoService.agregar_firma(test_session, orden.id, "inventario", "asesor", _firma_falsa("a.png"))
    await DocumentoService.agregar_firma(test_session, orden.id, "inventario", "cliente", _firma_falsa("c.png"))

    inventario = await RecepcionService.finalizar_inventario(test_session, orden.id)

    assert inventario.finalizado is True
    assert inventario.fecha_finalizacion is not None


@pytest.mark.asyncio
async def test_finalizar_inventario_dos_veces_es_idempotente(test_session: AsyncSession, orden):
    await RecepcionService.registrar_inventario(test_session, orden.id, InventarioRecepcionCreate())
    await DocumentoService.agregar_firma(test_session, orden.id, "inventario", "asesor", _firma_falsa("a.png"))
    await DocumentoService.agregar_firma(test_session, orden.id, "inventario", "cliente", _firma_falsa("c.png"))
    primera = await RecepcionService.finalizar_inventario(test_session, orden.id)

    segunda = await RecepcionService.finalizar_inventario(test_session, orden.id)

    assert segunda.fecha_finalizacion == primera.fecha_finalizacion


@pytest.mark.asyncio
async def test_editar_inventario_finalizado_rechaza(test_session: AsyncSession, orden):
    """RN-INV-005: una vez finalizado es un documento legal — inmutable,
    mismo criterio que PruebaRuta."""
    await RecepcionService.registrar_inventario(test_session, orden.id, InventarioRecepcionCreate())
    await DocumentoService.agregar_firma(test_session, orden.id, "inventario", "asesor", _firma_falsa("a.png"))
    await DocumentoService.agregar_firma(test_session, orden.id, "inventario", "cliente", _firma_falsa("c.png"))
    await RecepcionService.finalizar_inventario(test_session, orden.id)

    with pytest.raises(ValueError, match="finalizado"):
        await RecepcionService.registrar_inventario(
            test_session, orden.id, InventarioRecepcionCreate(nivel_combustible=10)
        )


def test_constantes_documento_y_roles():
    assert "sintomas_solicitud" in TIPOS_DOCUMENTO
    assert "cotizacion" in TIPOS_DOCUMENTO
    assert "inventario" in TIPOS_DOCUMENTO
    assert "prueba_ruta" in TIPOS_DOCUMENTO
    assert "control_calidad" in TIPOS_DOCUMENTO
    assert "constancia_reparacion" in TIPOS_DOCUMENTO
    assert "paquete_reparacion" in TIPOS_DOCUMENTO
    assert set(ROLES_FIRMANTE) == {"asesor", "cliente", "jefe_taller"}


# ── generación de PDF ───────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_generar_pdf_sintomas_solicitud_sin_firmas(test_session: AsyncSession, orden):
    """WHY: debe poder generar un preview aunque nadie haya firmado todavia."""
    pdf_bytes = await DocumentoService.generar_pdf_sintomas_solicitud(test_session, orden.id)

    assert pdf_bytes.startswith(b"%PDF")
    assert len(pdf_bytes) > 500


@pytest.mark.asyncio
async def test_generar_pdf_sintomas_solicitud_con_firmas(test_session: AsyncSession, orden):
    await DocumentoService.agregar_firma(test_session, orden.id, "sintomas_solicitud", "asesor", _firma_falsa())
    await DocumentoService.agregar_firma(test_session, orden.id, "sintomas_solicitud", "jefe_taller", _firma_falsa())

    pdf_bytes = await DocumentoService.generar_pdf_sintomas_solicitud(test_session, orden.id)

    assert pdf_bytes.startswith(b"%PDF")


@pytest.mark.asyncio
async def test_generar_pdf_sintomas_solicitud_orden_inexistente_rechaza(test_session: AsyncSession):
    with pytest.raises(ValueError, match="no encontrada"):
        await DocumentoService.generar_pdf_sintomas_solicitud(test_session, uuid.uuid4())


@pytest.mark.asyncio
async def test_generar_pdf_cotizacion_con_lineas_reales(
    test_session: AsyncSession, orden, producto_test: Producto,
):
    await DiagnosticoService.agregar_mano_obra(
        test_session, orden.id,
        ManoObraCotizadaCreate(descripcion="Cambio de aceite", valor_final_aplicado=Decimal("80000")),
    )
    await OrdenTrabajoService.agregar_producto(
        test_session, orden.id, OrdenProductoAdd(producto_id=producto_test.id, cantidad=Decimal("1")),
    )
    await DocumentoService.agregar_firma(test_session, orden.id, "cotizacion", "asesor", _firma_falsa())

    pdf_bytes = await DocumentoService.generar_pdf_cotizacion(test_session, orden.id)

    assert pdf_bytes.startswith(b"%PDF")
    assert len(pdf_bytes) > 500


@pytest.mark.asyncio
async def test_generar_pdf_cotizacion_orden_inexistente_rechaza(test_session: AsyncSession):
    with pytest.raises(ValueError, match="no encontrada"):
        await DocumentoService.generar_pdf_cotizacion(test_session, uuid.uuid4())


@pytest.mark.asyncio
async def test_generar_pdf_inventario_con_checklist_y_danos(test_session: AsyncSession, orden):
    await RecepcionService.registrar_inventario(
        test_session, orden.id,
        InventarioRecepcionCreate(
            nivel_combustible=60, gato=True, herramientas=False,
            porcentaje_desgaste_llantas=20,
            danos=[InventarioDanoCreate(zona="frontal", codigo="R", descripcion="Rayón en parachoques")],
        ),
    )
    await DocumentoService.agregar_firma(test_session, orden.id, "inventario", "cliente", _firma_falsa())

    pdf_bytes = await DocumentoService.generar_pdf_inventario(test_session, orden.id)

    assert pdf_bytes.startswith(b"%PDF")
    assert len(pdf_bytes) > 500


@pytest.mark.asyncio
async def test_generar_pdf_inventario_sin_registrar_rechaza(test_session: AsyncSession, orden):
    """WHY: a diferencia de síntomas/cotización, el inventario no se crea
    implícitamente al crear la orden — hay que registrarlo primero."""
    with pytest.raises(ValueError, match="inventario de recepción"):
        await DocumentoService.generar_pdf_inventario(test_session, orden.id)


@pytest.mark.asyncio
async def test_generar_pdf_inventario_orden_inexistente_rechaza(test_session: AsyncSession):
    with pytest.raises(ValueError, match="no encontrada"):
        await DocumentoService.generar_pdf_inventario(test_session, uuid.uuid4())


@pytest.mark.asyncio
async def test_generar_pdf_prueba_ruta_usa_la_mas_reciente(test_session: AsyncSession, orden):
    await DiagnosticoService.iniciar_prueba_ruta(
        test_session, orden.id, PruebaRutaIniciar(km_inicial=100, combustible_inicial=80),
    )
    await DiagnosticoService.iniciar_prueba_ruta(
        test_session, orden.id, PruebaRutaIniciar(km_inicial=200, combustible_inicial=75),
    )

    pdf_bytes = await DocumentoService.generar_pdf_prueba_ruta(test_session, orden.id)

    assert pdf_bytes.startswith(b"%PDF")
    assert len(pdf_bytes) > 300


@pytest.mark.asyncio
async def test_generar_pdf_prueba_ruta_sin_registrar_rechaza(test_session: AsyncSession, orden):
    with pytest.raises(ValueError, match="prueba de ruta"):
        await DocumentoService.generar_pdf_prueba_ruta(test_session, orden.id)


@pytest.mark.asyncio
async def test_generar_pdf_prueba_ruta_orden_inexistente_rechaza(test_session: AsyncSession):
    with pytest.raises(ValueError, match="no encontrada"):
        await DocumentoService.generar_pdf_prueba_ruta(test_session, uuid.uuid4())


@pytest.mark.asyncio
async def test_generar_pdf_control_calidad_con_checklist_y_firma(test_session: AsyncSession, orden):
    await ControlCalidadService.registrar(
        test_session, orden.id,
        ControlCalidadCreate(
            numero_incidentes_reportados=1, numero_incidentes_resueltos=1, requiere_retrabajo=False,
            trabajos_pendientes_a_prever="Revisar amortiguadores en el proximo servicio",
            items=[
                ControlCalidadItemInput(grupo="instrumentos", item="velocimetro", resultado="ok"),
                ControlCalidadItemInput(grupo="puertas", item="bateria", resultado="mal"),
            ],
        ),
    )
    await DocumentoService.agregar_firma(test_session, orden.id, "control_calidad", "jefe_taller", _firma_falsa())

    pdf_bytes = await DocumentoService.generar_pdf_control_calidad(test_session, orden.id)

    assert pdf_bytes.startswith(b"%PDF")
    assert len(pdf_bytes) > 500


@pytest.mark.asyncio
async def test_generar_pdf_control_calidad_sin_registrar_rechaza(test_session: AsyncSession, orden):
    with pytest.raises(ValueError, match="control de calidad"):
        await DocumentoService.generar_pdf_control_calidad(test_session, orden.id)


@pytest.mark.asyncio
async def test_generar_pdf_control_calidad_orden_inexistente_rechaza(test_session: AsyncSession):
    with pytest.raises(ValueError, match="no encontrada"):
        await DocumentoService.generar_pdf_control_calidad(test_session, uuid.uuid4())


@pytest.mark.asyncio
async def test_generar_pdf_constancia_reparacion_con_operaciones_autorizadas(
    test_session: AsyncSession, orden, producto_test: Producto,
):
    """WHY: las operaciones/repuestos autorizados o no se derivan de
    aprobado_cliente ya digitado por el módulo de Cotización — no son un
    campo nuevo de este formato."""
    await DiagnosticoService.agregar_mano_obra(
        test_session, orden.id,
        ManoObraCotizadaCreate(descripcion="Cambio de aceite", valor_final_aplicado=Decimal("50000")),
    )
    await OrdenTrabajoService.agregar_producto(
        test_session, orden.id, OrdenProductoAdd(producto_id=producto_test.id, cantidad=Decimal("1")),
    )
    orden_actualizada = await OrdenTrabajoService.get_by_id(test_session, orden.id)
    orden_actualizada.mano_obra_cotizada[0].aprobado_cliente = True
    orden_actualizada.productos[0].aprobado_cliente = False
    await test_session.flush()

    await ConstanciaService.registrar(
        test_session, orden.id,
        ConstanciaReparacionCreate(inspeccion_5000=True, inspeccion_10000=None, entrega_repuestos=True),
    )
    await DocumentoService.agregar_firma(test_session, orden.id, "constancia_reparacion", "cliente", _firma_falsa())

    pdf_bytes = await DocumentoService.generar_pdf_constancia_reparacion(test_session, orden.id)

    assert pdf_bytes.startswith(b"%PDF")
    assert len(pdf_bytes) > 500


@pytest.mark.asyncio
async def test_generar_pdf_constancia_reparacion_sin_registrar_rechaza(test_session: AsyncSession, orden):
    with pytest.raises(ValueError, match="constancia de reparación"):
        await DocumentoService.generar_pdf_constancia_reparacion(test_session, orden.id)


@pytest.mark.asyncio
async def test_generar_pdf_constancia_reparacion_orden_inexistente_rechaza(test_session: AsyncSession):
    with pytest.raises(ValueError, match="no encontrada"):
        await DocumentoService.generar_pdf_constancia_reparacion(test_session, uuid.uuid4())


# ── Paquete de Reparación (Documento 7 — checklist de ejecución) ───────────

@pytest_asyncio.fixture
async def catalogo_item_mo_test(test_session: AsyncSession) -> CatalogoItem:
    item = CatalogoItem(
        tipo="mano_de_obra", codigo_proveedor="MT00010", descripcion="ACEITE DEL MOTOR - REEMPLAZO",
        unidad="HRS", horas=None, precio_unitario=Decimal("18000"), afecta_iva=True,
        categoria_mo="mecanica",
    )
    test_session.add(item)
    await test_session.flush()
    await test_session.refresh(item)
    return item


@pytest_asyncio.fixture
async def catalogo_item_repuesto_test(test_session: AsyncSession) -> CatalogoItem:
    item = CatalogoItem(
        tipo="repuesto", codigo_proveedor="6731803009", descripcion="ELEMENTO FILTRO ACEITE MOTOR",
        unidad="UND", horas=None, precio_unitario=Decimal("44000"), afecta_iva=True,
    )
    test_session.add(item)
    await test_session.flush()
    await test_session.refresh(item)
    return item


@pytest_asyncio.fixture
async def paquete_test(
    test_session: AsyncSession, catalogo_item_mo_test: CatalogoItem, catalogo_item_repuesto_test: CatalogoItem,
):
    paquete = await PaqueteServicioService.create_paquete(
        test_session, PaqueteServicioCreate(nombre="Revision 20000km")
    )
    await PaqueteServicioService.agregar_componente(
        test_session, paquete.id,
        PaqueteComponenteAdd(catalogo_item_id=catalogo_item_mo_test.id, cantidad=Decimal("1")),
    )
    await PaqueteServicioService.agregar_componente(
        test_session, paquete.id,
        PaqueteComponenteAdd(catalogo_item_id=catalogo_item_repuesto_test.id, cantidad=Decimal("1")),
    )
    return await PaqueteServicioService.get_by_id(test_session, paquete.id)


@pytest.mark.asyncio
async def test_generar_pdf_paquete_reparacion_con_checklist_y_firma(
    test_session: AsyncSession, orden, paquete_test,
):
    resultado = await PaqueteServicioService.aplicar_a_orden(test_session, paquete_test.id, orden.id)
    await DocumentoService.agregar_firma(
        test_session, orden.id, "paquete_reparacion", "asesor", _firma_falsa(),
        referencia_id=resultado.paquete_aplicado_id,
    )

    pdf_bytes = await DocumentoService.generar_pdf_paquete_reparacion(
        test_session, orden.id, resultado.paquete_aplicado_id
    )

    assert pdf_bytes.startswith(b"%PDF")
    assert len(pdf_bytes) > 500


@pytest.mark.asyncio
async def test_generar_pdf_paquete_reparacion_aplicado_inexistente_rechaza(test_session: AsyncSession, orden):
    with pytest.raises(ValueError, match="no existe"):
        await DocumentoService.generar_pdf_paquete_reparacion(test_session, orden.id, uuid.uuid4())


@pytest.mark.asyncio
async def test_generar_pdf_paquete_reparacion_orden_inexistente_rechaza(test_session: AsyncSession):
    with pytest.raises(ValueError, match="no encontrada"):
        await DocumentoService.generar_pdf_paquete_reparacion(test_session, uuid.uuid4(), uuid.uuid4())


# ── generar_pdf() unificado ──────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_generar_pdf_despacha_por_tipo_documento(test_session: AsyncSession, orden):
    pdf_bytes = await DocumentoService.generar_pdf(test_session, orden.id, "sintomas_solicitud")
    assert pdf_bytes.startswith(b"%PDF")


@pytest.mark.asyncio
async def test_generar_pdf_paquete_reparacion_sin_paquete_aplicado_id_rechaza(
    test_session: AsyncSession, orden,
):
    with pytest.raises(ValueError, match="paquete_aplicado_id es obligatorio"):
        await DocumentoService.generar_pdf(test_session, orden.id, "paquete_reparacion")


@pytest.mark.asyncio
async def test_generar_pdf_paquete_reparacion_con_id_despacha_correcto(
    test_session: AsyncSession, orden, paquete_test,
):
    resultado = await PaqueteServicioService.aplicar_a_orden(test_session, paquete_test.id, orden.id)
    pdf_bytes = await DocumentoService.generar_pdf(
        test_session, orden.id, "paquete_reparacion", resultado.paquete_aplicado_id
    )
    assert pdf_bytes.startswith(b"%PDF")


# ── Envío por email / WhatsApp ───────────────────────────────────────────────

@pytest.mark.asyncio
async def test_enviar_por_email_genera_pdf_y_llama_email_service(test_session: AsyncSession, orden):
    mock_service = AsyncMock()
    with patch("src.services.documentos.EmailService", return_value=mock_service):
        await DocumentoService.enviar_por_email(
            test_session, orden.id, "sintomas_solicitud", "cliente@test.com"
        )

    mock_service.send_pdf.assert_called_once()
    kwargs = mock_service.send_pdf.call_args.kwargs
    assert kwargs["to_email"] == "cliente@test.com"
    assert orden.numero_orden in kwargs["subject"]
    assert kwargs["pdf_bytes"].startswith(b"%PDF")
    assert kwargs["filename"] == f"sintomas_solicitud_{orden.numero_orden}.pdf"


@pytest.mark.asyncio
async def test_enviar_por_email_propaga_error_del_servicio(test_session: AsyncSession, orden):
    mock_service = AsyncMock()
    mock_service.send_pdf.side_effect = ValueError("El envío de correo no está configurado")
    with patch("src.services.documentos.EmailService", return_value=mock_service):
        with pytest.raises(ValueError, match="no está configurado"):
            await DocumentoService.enviar_por_email(
                test_session, orden.id, "sintomas_solicitud", "cliente@test.com"
            )


@pytest.mark.asyncio
async def test_enviar_por_email_orden_inexistente_rechaza(test_session: AsyncSession):
    with pytest.raises(ValueError, match="no encontrada"):
        await DocumentoService.enviar_por_email(
            test_session, uuid.uuid4(), "sintomas_solicitud", "cliente@test.com"
        )


@pytest.mark.asyncio
async def test_enviar_por_whatsapp_genera_pdf_y_llama_whatsapp_service(test_session: AsyncSession, orden):
    from src.services.notifications import NotificationResponse

    mock_service = AsyncMock()
    mock_service.send_document.return_value = NotificationResponse(
        success=True, message_id="wamid-1", provider="whatsapp-360dialog"
    )
    with patch("src.services.documentos.WhatsAppService", return_value=mock_service):
        await DocumentoService.enviar_por_whatsapp(
            test_session, orden.id, "sintomas_solicitud", "3001234567"
        )

    mock_service.send_document.assert_called_once()
    kwargs = mock_service.send_document.call_args.kwargs
    assert kwargs["phone_number"] == "3001234567"
    assert kwargs["pdf_bytes"].startswith(b"%PDF")
    assert orden.numero_orden in kwargs["caption"]


@pytest.mark.asyncio
async def test_enviar_por_whatsapp_falla_propaga_error(test_session: AsyncSession, orden):
    from src.services.notifications import NotificationResponse

    mock_service = AsyncMock()
    mock_service.send_document.return_value = NotificationResponse(
        success=False, error="WhatsApp API no configurada", provider="whatsapp-360dialog"
    )
    with patch("src.services.documentos.WhatsAppService", return_value=mock_service):
        with pytest.raises(ValueError, match="no configurada"):
            await DocumentoService.enviar_por_whatsapp(
                test_session, orden.id, "sintomas_solicitud", "3001234567"
            )
