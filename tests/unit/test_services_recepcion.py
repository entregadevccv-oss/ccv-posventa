"""
tests/unit/test_services_recepcion.py

WHY: Tests del inventario de recepción (Documento 1.4) — checklist SI/NO de
accesorios y diagrama de daños por zona (equivalente digital de la silueta
del vehículo del formato físico, ver docs/FORMATOS_CCV_Yas_16072026).
No existía suite de tests para RecepcionService antes de esta extensión.
"""

from __future__ import annotations

import io
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pytest
import pytest_asyncio
from fastapi import UploadFile
from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.catalogos import (
    ClaseVehiculo, Combustible, Ciudad, Color, Linea, Marca, Pais, TipoCarroceria,
    TipoIdentificacion, TipoPersona,
)
from src.models.clientes import Cliente
from src.models.empleados import Empleado
from src.models.ordenes_trabajo import OrdenTrabajo
from src.models.recepcion import CATEGORIAS_FOTO_GENERAL
from src.models.vehiculos import Vehiculo
from src.schemas.clientes import ClienteCreate
from src.schemas.empleados import EmpleadoCreate
from src.schemas.ordenes_trabajo import OrdenCreate
from src.schemas.recepcion import (
    MAX_FOTOS_POR_ZONA,
    ZONAS_VEHICULO,
    InventarioDanoCreate,
    InventarioRecepcionCreate,
    SintomaSolicitudCreate,
)
from src.schemas.vehiculos import VehiculoCreate
from src.services import recepcion as recepcion_module
from src.services.clientes import ClienteService
from src.services.empleados import EmpleadoService
from src.services.ordenes_trabajo import OrdenTrabajoService
from src.services.recepcion import RecepcionService
from src.services.vehiculos import VehiculoService


@pytest.fixture(autouse=True)
def upload_dir_temporal(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """WHY: nunca escribir fotos/video de test en el UPLOAD_DIR real."""
    monkeypatch.setattr(recepcion_module, "_upload_root", lambda: tmp_path)
    return tmp_path


def _foto_falsa(nombre: str = "foto.jpg") -> UploadFile:
    return UploadFile(filename=nombre, file=io.BytesIO(b"contenido-de-prueba-jpg"))


def _video_falso(nombre: str = "video.mp4", contenido: bytes = b"contenido-de-video") -> UploadFile:
    return UploadFile(filename=nombre, file=io.BytesIO(contenido))


@pytest_asyncio.fixture
async def cliente(
    test_session: AsyncSession, tipo_persona_natural: TipoPersona,
    tipo_identificacion_cc: TipoIdentificacion, ciudad_test: Ciudad,
    pais_test: Pais,
) -> Cliente:
    data = ClienteCreate(
        tipo_persona_id=tipo_persona_natural.id, tipo_identificacion_id=tipo_identificacion_cc.id,
        numero_identificacion="66677788", razon_social="Cliente Test Inventario",
        direccion="Calle 1 #2-3", pais_id=pais_test.id, departamento_id=ciudad_test.departamento_id, ciudad_id=ciudad_test.id,
        telefono="3006667788", email="inventario@test.com",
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
        propietario_nombre=cliente.razon_social, propietario_cliente_id=cliente.id, patente="INV123", vin="1HGCM82633A000321", motor="MTR-INV-001",
        marca_id=marca_test.id, linea_id=linea_test.id, color_id=color_test.id, año=2023,
        clase_vehiculo_id=clase_vehiculo_test.id, tipo_carroceria_id=tipo_carroceria_test.id, combustible_id=combustible_test.id, kilometraje=15000,
    )
    vehiculo, _ = await VehiculoService.create_vehiculo(test_session, data)
    return vehiculo


@pytest_asyncio.fixture
async def asesor(test_session: AsyncSession) -> Empleado:
    data = EmpleadoCreate(
        codigo_empleado="EMP-ASESOR-INV", cedula="98333444", nombre_completo="Asesor Inventario",
        cargo="asesor posventa", fecha_ingreso=date(2024, 1, 1),
    )
    return await EmpleadoService.create_empleado(test_session, data)


@pytest_asyncio.fixture
async def orden(
    test_session: AsyncSession, cliente: Cliente, vehiculo: Vehiculo, asesor: Empleado,
) -> OrdenTrabajo:
    data = OrdenCreate(
        cliente_id=cliente.id, vehiculo_id=vehiculo.id, asesor_posventa_id=asesor.id,
        motivo_ingreso="Revision de ingreso", kilometraje_ingreso=15000,
        fecha_vencimiento_soat=datetime.now(timezone.utc) + timedelta(days=180),
        fecha_vencimiento_tecnomecanica=datetime.now(timezone.utc) + timedelta(days=90),
        sintomas=[{"descripcion": "Ruido en el motor"}],
    )
    return await OrdenTrabajoService.create_orden(test_session, data)


@pytest.mark.asyncio
async def test_registrar_inventario_guarda_checklist_de_accesorios(test_session: AsyncSession, orden: OrdenTrabajo):
    data = InventarioRecepcionCreate(
        nivel_combustible=75, gato=True, herramientas=False, radio=True,
        recibido_por="Asesor Test",
    )

    inventario = await RecepcionService.registrar_inventario(test_session, orden.id, data)

    assert inventario.nivel_combustible == 75
    assert inventario.gato is True
    assert inventario.herramientas is False
    assert inventario.radio is True
    assert inventario.encendedor is None  # no diligenciado, distinto de False


@pytest.mark.asyncio
async def test_registrar_inventario_guarda_danos_por_zona(test_session: AsyncSession, orden: OrdenTrabajo):
    data = InventarioRecepcionCreate(
        danos=[
            InventarioDanoCreate(zona="izquierda", codigo="R", descripcion="Rayón en puerta"),
            InventarioDanoCreate(zona="frontal", codigo="P", descripcion="Parachoques partido"),
        ],
    )

    inventario = await RecepcionService.registrar_inventario(test_session, orden.id, data)

    assert len(inventario.danos) == 2
    zonas = {d.zona for d in inventario.danos}
    assert zonas == {"izquierda", "frontal"}


@pytest.mark.asyncio
async def test_registrar_inventario_dos_veces_reemplaza_danos(test_session: AsyncSession, orden: OrdenTrabajo):
    """WHY: el diagrama de daños se reemplaza completo, no se acumula
    historial — mismo criterio que el resto de campos del inventario."""
    primero = InventarioRecepcionCreate(
        danos=[InventarioDanoCreate(zona="izquierda", codigo="R")],
    )
    await RecepcionService.registrar_inventario(test_session, orden.id, primero)

    segundo = InventarioRecepcionCreate(
        danos=[
            InventarioDanoCreate(zona="trasera", codigo="S"),
            InventarioDanoCreate(zona="derecha", codigo="C"),
        ],
    )
    inventario = await RecepcionService.registrar_inventario(test_session, orden.id, segundo)

    assert len(inventario.danos) == 2
    zonas = {d.zona for d in inventario.danos}
    assert zonas == {"trasera", "derecha"}  # el daño "izquierda" del primer registro ya no está


@pytest.mark.asyncio
async def test_registrar_inventario_actualiza_existente_no_duplica(test_session: AsyncSession, orden: OrdenTrabajo):
    await RecepcionService.registrar_inventario(test_session, orden.id, InventarioRecepcionCreate(nivel_combustible=50))
    actualizado = await RecepcionService.registrar_inventario(test_session, orden.id, InventarioRecepcionCreate(nivel_combustible=90))

    assert actualizado.nivel_combustible == 90
    encontrado = await RecepcionService.get_inventario(test_session, orden.id)
    assert encontrado.id == actualizado.id


@pytest.mark.asyncio
async def test_get_inventario_trae_danos_sin_lazy_load(test_session: AsyncSession, orden: OrdenTrabajo):
    """WHY: get_inventario debe eager-cargar 'danos' — accederlo aquí, fuera
    de cualquier await posterior, no debe reventar con MissingGreenlet."""
    await RecepcionService.registrar_inventario(
        test_session, orden.id,
        InventarioRecepcionCreate(danos=[InventarioDanoCreate(zona="superior", codigo="M")]),
    )

    inventario = await RecepcionService.get_inventario(test_session, orden.id)

    assert inventario is not None
    assert len(inventario.danos) == 1
    assert inventario.danos[0].codigo == "M"


def test_dano_zona_invalida_rechaza():
    with pytest.raises(ValidationError, match="zona"):
        InventarioDanoCreate(zona="techo", codigo="R")


def test_dano_codigo_invalido_rechaza():
    with pytest.raises(ValidationError, match="codigo"):
        InventarioDanoCreate(zona="frontal", codigo="X")


# ── Garantía de las 5 zonas (RN pedida por el usuario) ──────────────────────

@pytest.mark.asyncio
async def test_registrar_inventario_garantiza_las_5_zonas_aunque_no_haya_danos(
    test_session: AsyncSession, orden: OrdenTrabajo,
):
    inventario = await RecepcionService.registrar_inventario(
        test_session, orden.id, InventarioRecepcionCreate(nivel_combustible=50),
    )

    assert {z.zona for z in inventario.zonas} == set(ZONAS_VEHICULO)


@pytest.mark.asyncio
async def test_registrar_inventario_dos_veces_no_duplica_zonas(test_session: AsyncSession, orden: OrdenTrabajo):
    await RecepcionService.registrar_inventario(test_session, orden.id, InventarioRecepcionCreate())
    segundo = await RecepcionService.registrar_inventario(test_session, orden.id, InventarioRecepcionCreate())

    assert len(segundo.zonas) == len(ZONAS_VEHICULO)


@pytest.mark.asyncio
async def test_registrar_inventario_no_borra_fotos_de_zona_ya_subidas(
    test_session: AsyncSession, orden: OrdenTrabajo,
):
    """WHY: el get-or-create de zonas nunca debe ser destructivo — perder
    fotos ya subidas en un re-guardado del formulario sería inaceptable."""
    await RecepcionService.registrar_inventario(test_session, orden.id, InventarioRecepcionCreate())
    await RecepcionService.agregar_foto_zona(test_session, orden.id, "frontal", _foto_falsa())

    await RecepcionService.registrar_inventario(test_session, orden.id, InventarioRecepcionCreate(nivel_combustible=80))

    inventario = await RecepcionService.get_inventario(test_session, orden.id)
    zona_frontal = next(z for z in inventario.zonas if z.zona == "frontal")
    assert len(zona_frontal.fotos) == 1


# ── Fotos por zona ───────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_agregar_foto_zona_crea_inventario_perezosamente(
    test_session: AsyncSession, orden: OrdenTrabajo, upload_dir_temporal: Path,
):
    """WHY: subir una foto debe funcionar antes de guardar el formulario
    general — crea el inventario y solo la zona tocada (las otras 4 se
    garantizan al guardar el formulario general, ver registrar_inventario)."""
    foto = await RecepcionService.agregar_foto_zona(test_session, orden.id, "frontal", _foto_falsa())

    ruta_completa = upload_dir_temporal / foto.ruta_archivo
    assert ruta_completa.exists()
    inventario = await RecepcionService.get_inventario(test_session, orden.id)
    assert inventario is not None
    assert {z.zona for z in inventario.zonas} == {"frontal"}


@pytest.mark.asyncio
async def test_agregar_foto_zona_rechaza_zona_invalida(test_session: AsyncSession, orden: OrdenTrabajo):
    with pytest.raises(ValueError, match="zona"):
        await RecepcionService.agregar_foto_zona(test_session, orden.id, "techo", _foto_falsa())


@pytest.mark.asyncio
async def test_agregar_foto_zona_rechaza_extension_no_permitida(test_session: AsyncSession, orden: OrdenTrabajo):
    with pytest.raises(ValueError, match="Formato no permitido"):
        await RecepcionService.agregar_foto_zona(test_session, orden.id, "frontal", _foto_falsa("documento.pdf"))


@pytest.mark.asyncio
async def test_agregar_foto_zona_rechaza_tercera_foto(test_session: AsyncSession, orden: OrdenTrabajo):
    for i in range(MAX_FOTOS_POR_ZONA):
        await RecepcionService.agregar_foto_zona(test_session, orden.id, "frontal", _foto_falsa(f"f{i}.jpg"))

    with pytest.raises(ValueError, match="máximo de 2 fotos"):
        await RecepcionService.agregar_foto_zona(test_session, orden.id, "frontal", _foto_falsa("tercera.jpg"))


@pytest.mark.asyncio
async def test_eliminar_foto_zona_borra_archivo(
    test_session: AsyncSession, orden: OrdenTrabajo, upload_dir_temporal: Path,
):
    foto = await RecepcionService.agregar_foto_zona(test_session, orden.id, "frontal", _foto_falsa())
    ruta_completa = upload_dir_temporal / foto.ruta_archivo

    eliminado = await RecepcionService.eliminar_foto_zona(test_session, foto.id)

    assert eliminado is True
    assert not ruta_completa.exists()


# ── Fotos generales ──────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_agregar_foto_general_rechaza_categoria_invalida(test_session: AsyncSession, orden: OrdenTrabajo):
    with pytest.raises(ValueError, match="categoria debe ser una de"):
        await RecepcionService.agregar_foto_general(test_session, orden.id, "frontal", _foto_falsa())


@pytest.mark.asyncio
async def test_agregar_foto_general_llena_las_categorias_sin_error(test_session: AsyncSession, orden: OrdenTrabajo):
    for categoria in CATEGORIAS_FOTO_GENERAL:
        foto = await RecepcionService.agregar_foto_general(test_session, orden.id, categoria, _foto_falsa(f"{categoria}.jpg"))
        assert foto.categoria == categoria


@pytest.mark.asyncio
async def test_agregar_foto_general_reemplaza_foto_en_mismo_slot(
    test_session: AsyncSession, orden: OrdenTrabajo, upload_dir_temporal: Path,
):
    f1 = await RecepcionService.agregar_foto_general(test_session, orden.id, "motor", _foto_falsa("a.jpg"))
    ruta_vieja = upload_dir_temporal / f1.ruta_archivo
    assert ruta_vieja.exists()

    f2 = await RecepcionService.agregar_foto_general(test_session, orden.id, "motor", _foto_falsa("b.jpg"))

    assert f2.id == f1.id
    assert not ruta_vieja.exists()


@pytest.mark.asyncio
async def test_eliminar_foto_general_borra_archivo(
    test_session: AsyncSession, orden: OrdenTrabajo, upload_dir_temporal: Path,
):
    foto = await RecepcionService.agregar_foto_general(test_session, orden.id, "motor", _foto_falsa())
    ruta_completa = upload_dir_temporal / foto.ruta_archivo

    eliminado = await RecepcionService.eliminar_foto_general(test_session, foto.id)

    assert eliminado is True
    assert not ruta_completa.exists()


# ── Video ────────────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_subir_video_guarda_archivo_y_ruta(
    test_session: AsyncSession, orden: OrdenTrabajo, upload_dir_temporal: Path,
):
    inventario = await RecepcionService.subir_video(test_session, orden.id, _video_falso())

    assert inventario.video_ruta is not None
    assert (upload_dir_temporal / inventario.video_ruta).exists()


@pytest.mark.asyncio
async def test_subir_video_reemplaza_el_anterior(
    test_session: AsyncSession, orden: OrdenTrabajo, upload_dir_temporal: Path,
):
    primero = await RecepcionService.subir_video(test_session, orden.id, _video_falso("a.mp4"))
    ruta_primera = upload_dir_temporal / primero.video_ruta

    segundo = await RecepcionService.subir_video(test_session, orden.id, _video_falso("b.mp4"))

    assert not ruta_primera.exists()
    assert (upload_dir_temporal / segundo.video_ruta).exists()


@pytest.mark.asyncio
async def test_subir_video_rechaza_extension_no_permitida(test_session: AsyncSession, orden: OrdenTrabajo):
    with pytest.raises(ValueError, match="Formato no permitido"):
        await RecepcionService.subir_video(test_session, orden.id, _video_falso("video.avi"))


@pytest.mark.asyncio
async def test_subir_video_rechaza_mas_de_100mb(test_session: AsyncSession, orden: OrdenTrabajo):
    contenido_grande = b"x" * (101 * 1024 * 1024)
    with pytest.raises(ValueError, match="máximo de 100MB"):
        await RecepcionService.subir_video(test_session, orden.id, _video_falso(contenido=contenido_grande))


@pytest.mark.asyncio
async def test_eliminar_video_borra_archivo_y_referencia(
    test_session: AsyncSession, orden: OrdenTrabajo, upload_dir_temporal: Path,
):
    inventario = await RecepcionService.subir_video(test_session, orden.id, _video_falso())
    ruta_completa = upload_dir_temporal / inventario.video_ruta

    eliminado = await RecepcionService.eliminar_video(test_session, orden.id)

    assert eliminado is True
    assert not ruta_completa.exists()
    actualizado = await RecepcionService.get_inventario(test_session, orden.id)
    assert actualizado.video_ruta is None


@pytest.mark.asyncio
async def test_eliminar_video_sin_video_no_falla(test_session: AsyncSession, orden: OrdenTrabajo):
    eliminado = await RecepcionService.eliminar_video(test_session, orden.id)
    assert eliminado is False


# ── QA Yasmin (docs/CTI_Fixes_QA_Yasmin.md, ago 2026) — Módulo Órdenes de Servicio ─


@pytest.mark.asyncio
async def test_yasmin_48_agregar_sintoma_queda_en_mayusculas(test_session: AsyncSession, orden: OrdenTrabajo):
    """Ítem 48: mismo fix que en la creación de la orden, aplicado al
    segundo punto de entrada (agregar síntoma DESPUÉS de creada la orden)."""
    sintoma = await RecepcionService.agregar_sintoma(
        test_session, orden.id,
        SintomaSolicitudCreate(descripcion_problema="vibracion al frenar en carretera"),
    )
    assert sintoma.descripcion_problema == "VIBRACION AL FRENAR EN CARRETERA"
