"""
src/api/catalogos.py

WHY: Endpoints de solo lectura para los catálogos transversales de Fase 1
     (Cliente): TipoPersona, TipoIdentificacion, Departamento, Ciudad.
     El frontend los usa para poblar selects y aplicar filtrado en cascada
     (tipo_identificacion por tipo_persona, ciudad por departamento).

Responsabilidad única: endpoints HTTP de catálogos.
NO hace: lógica de negocio (usa services/catalogos.py).
"""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Response, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.database import get_db
from src.core.security import get_current_user
from src.models.catalogos import Marca
from src.schemas.catalogos import (
    AseguradoraCreate,
    AseguradoraResponse,
    AseguradoraUpdate,
    CiudadCreate,
    CiudadResponse,
    CiudadUpdate,
    ColorCreate,
    ColorResponse,
    DepartamentoCreate,
    DepartamentoResponse,
    DepartamentoUpdate,
    ImportadorCreate,
    ImportadorResponse,
    ImportadorUpdate,
    LineaCreate,
    LineaResponse,
    MarcaCreate,
    MarcaResponse,
    MarcaUpdate,
    PaisCreate,
    PaisResponse,
    PaisUpdate,
    PeritoCreate,
    PeritoResponse,
    PeritoUpdate,
    TipoIdentificacionResponse,
    TipoPersonaResponse,
    TipoRelacionResponse,
)
from src.schemas.common import ResponseEnvelope
from src.services.catalogos import CatalogoService, PeritoService

router = APIRouter()


def _requiere_admin(current_user: dict) -> None:
    if not current_user.get("is_admin", False):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Solo administradores pueden realizar esta acción",
        )


def _to_marca_response(marca: Marca) -> MarcaResponse:
    """WHY: mismo criterio que ConfiguracionDocumentos — logo_url servible vía
    el proxy /uploads (Vite) en vez de exponer la ruta interna de disco."""
    return MarcaResponse(
        id=marca.id,
        nombre=marca.nombre,
        es_propia=marca.es_propia,
        logo_url=f"/uploads/{marca.logo_ruta}" if marca.logo_ruta else None,
    )


@router.get("/tipos-persona", response_model=ResponseEnvelope[list[TipoPersonaResponse]])
async def list_tipos_persona(
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[list[TipoPersonaResponse]]:
    """Catálogo Natural / Jurídica."""
    tipos = await CatalogoService.list_tipos_persona(db)
    return ResponseEnvelope(data=[TipoPersonaResponse.model_validate(t) for t in tipos])


@router.get("/tipos-identificacion", response_model=ResponseEnvelope[list[TipoIdentificacionResponse]])
async def list_tipos_identificacion(
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    tipo_persona_id: Annotated[
        uuid.UUID | None,
        Query(description="RN-CLI-001: filtrar solo los tipos válidos para este tipo de persona"),
    ] = None,
) -> ResponseEnvelope[list[TipoIdentificacionResponse]]:
    """Catálogo CC/CE/NIT, filtrable por tipo_persona_id (CL009/CL010)."""
    tipos = await CatalogoService.list_tipos_identificacion(db, tipo_persona_id)
    return ResponseEnvelope(data=[TipoIdentificacionResponse.model_validate(t) for t in tipos])


@router.get("/paises", response_model=ResponseEnvelope[list[PaisResponse]])
async def list_paises(
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    solo_activos: Annotated[bool, Query()] = True,
) -> ResponseEnvelope[list[PaisResponse]]:
    """Catálogo de países (QA Yasmin #3 — obligatorio en Cliente para FE)."""
    paises = await CatalogoService.list_paises(db, solo_activos)
    return ResponseEnvelope(data=[PaisResponse.model_validate(p) for p in paises])


@router.get("/importadores", response_model=ResponseEnvelope[list[ImportadorResponse]])
async def list_importadores(
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    solo_activos: Annotated[bool, Query()] = True,
) -> ResponseEnvelope[list[ImportadorResponse]]:
    """Catálogo de importadores (QA Yasmin #20 — Marca -> Importador)."""
    importadores = await CatalogoService.list_importadores(db, solo_activos)
    return ResponseEnvelope(data=[ImportadorResponse.model_validate(i) for i in importadores])


@router.post("/importadores", response_model=ResponseEnvelope[ImportadorResponse], status_code=status.HTTP_201_CREATED)
async def create_importador(
    data: ImportadorCreate,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[ImportadorResponse]:
    _requiere_admin(current_user)
    try:
        importador = await CatalogoService.crear_importador(db, data.nombre)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    return ResponseEnvelope(data=ImportadorResponse.model_validate(importador))


@router.put("/importadores/{importador_id}", response_model=ResponseEnvelope[ImportadorResponse])
async def update_importador(
    importador_id: uuid.UUID,
    data: ImportadorUpdate,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[ImportadorResponse]:
    _requiere_admin(current_user)
    try:
        importador = await CatalogoService.actualizar_importador(
            db, importador_id, data.nombre, data.activo
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    if not importador:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Importador no encontrado")
    return ResponseEnvelope(data=ImportadorResponse.model_validate(importador))


@router.post("/paises", response_model=ResponseEnvelope[PaisResponse], status_code=status.HTTP_201_CREATED)
async def create_pais(
    data: PaisCreate,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[PaisResponse]:
    _requiere_admin(current_user)
    try:
        pais = await CatalogoService.crear_pais(db, data.nombre, data.codigo_iso)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    return ResponseEnvelope(data=PaisResponse.model_validate(pais))


@router.put("/paises/{pais_id}", response_model=ResponseEnvelope[PaisResponse])
async def update_pais(
    pais_id: uuid.UUID,
    data: PaisUpdate,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[PaisResponse]:
    _requiere_admin(current_user)
    try:
        pais = await CatalogoService.actualizar_pais(
            db, pais_id, nombre=data.nombre, codigo_iso=data.codigo_iso, activo=data.activo,
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    if not pais:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="País no encontrado")
    return ResponseEnvelope(data=PaisResponse.model_validate(pais))


@router.get("/departamentos", response_model=ResponseEnvelope[list[DepartamentoResponse]])
async def list_departamentos(
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    solo_activos: Annotated[bool, Query()] = True,
) -> ResponseEnvelope[list[DepartamentoResponse]]:
    """Catálogo de departamentos."""
    departamentos = await CatalogoService.list_departamentos(db, solo_activos)
    return ResponseEnvelope(data=[DepartamentoResponse.model_validate(d) for d in departamentos])


@router.post(
    "/departamentos", response_model=ResponseEnvelope[DepartamentoResponse],
    status_code=status.HTTP_201_CREATED,
)
async def create_departamento(
    data: DepartamentoCreate,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[DepartamentoResponse]:
    """WHY: administrado desde Parametrización (admin-only, pedido explícito ago 2026)."""
    _requiere_admin(current_user)
    try:
        departamento = await CatalogoService.crear_departamento(db, data.nombre, data.codigo_dane)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    return ResponseEnvelope(data=DepartamentoResponse.model_validate(departamento))


@router.put("/departamentos/{departamento_id}", response_model=ResponseEnvelope[DepartamentoResponse])
async def update_departamento(
    departamento_id: uuid.UUID,
    data: DepartamentoUpdate,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[DepartamentoResponse]:
    _requiere_admin(current_user)
    try:
        departamento = await CatalogoService.actualizar_departamento(
            db, departamento_id, nombre=data.nombre, codigo_dane=data.codigo_dane, activo=data.activo,
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    if not departamento:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Departamento no encontrado")
    return ResponseEnvelope(data=DepartamentoResponse.model_validate(departamento))


@router.get("/ciudades", response_model=ResponseEnvelope[list[CiudadResponse]])
async def list_ciudades(
    departamento_id: Annotated[
        uuid.UUID, Query(description="RN-CLI-005: ciudades filtradas por departamento")
    ],
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    solo_activos: Annotated[bool, Query()] = True,
) -> ResponseEnvelope[list[CiudadResponse]]:
    """Catálogo de ciudades de un departamento (CL019 — filtrado en cascada)."""
    ciudades = await CatalogoService.list_ciudades(db, departamento_id, solo_activos)
    return ResponseEnvelope(data=[CiudadResponse.model_validate(c) for c in ciudades])


@router.post(
    "/ciudades", response_model=ResponseEnvelope[CiudadResponse],
    status_code=status.HTTP_201_CREATED,
)
async def create_ciudad(
    data: CiudadCreate,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[CiudadResponse]:
    """WHY: ciudad siempre atada a un departamento existente (admin-only)."""
    _requiere_admin(current_user)
    departamento = await CatalogoService.get_departamento(db, data.departamento_id)
    if not departamento:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Departamento no encontrado")
    try:
        ciudad = await CatalogoService.crear_ciudad(db, data.departamento_id, data.nombre, data.codigo_dane)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    return ResponseEnvelope(data=CiudadResponse.model_validate(ciudad))


@router.put("/ciudades/{ciudad_id}", response_model=ResponseEnvelope[CiudadResponse])
async def update_ciudad(
    ciudad_id: uuid.UUID,
    data: CiudadUpdate,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[CiudadResponse]:
    _requiere_admin(current_user)
    try:
        ciudad = await CatalogoService.actualizar_ciudad(
            db, ciudad_id, nombre=data.nombre, codigo_dane=data.codigo_dane, activo=data.activo,
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    if not ciudad:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ciudad no encontrada")
    return ResponseEnvelope(data=CiudadResponse.model_validate(ciudad))


# ── Fase 2 (Vehículo): Marca / Línea / Color — creación "al vuelo" ─────────

@router.get("/marcas", response_model=ResponseEnvelope[list[MarcaResponse]])
async def list_marcas(
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[list[MarcaResponse]]:
    """Catálogo de marcas de vehículos."""
    marcas = await CatalogoService.list_marcas(db)
    return ResponseEnvelope(data=[_to_marca_response(m) for m in marcas])


@router.post("/marcas", response_model=ResponseEnvelope[MarcaResponse])
async def create_marca(
    data: MarcaCreate,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    response: Response,
) -> ResponseEnvelope[MarcaResponse]:
    """
    WHY: RN-VEH-006/007 — crear marca "al vuelo" durante el registro de un
         vehículo. VEH019: si no existe, la crea (201). VEH020: si ya existe
         (ignorando mayúsculas/espacios), reutiliza la existente (200).
    """
    marca, creada = await CatalogoService.get_or_create_marca(db, data.nombre)
    response.status_code = 201 if creada else 200
    return ResponseEnvelope(data=_to_marca_response(marca))


@router.put("/marcas/{marca_id}", response_model=ResponseEnvelope[MarcaResponse])
async def update_marca(
    marca_id: uuid.UUID,
    data: MarcaUpdate,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[MarcaResponse]:
    """WHY: multimarcas — admin-only, marca una marca como "propia" (habilita
    su logo en los 7 formatos PDF, ver DocumentoService._contexto_base)."""
    _requiere_admin(current_user)
    try:
        marca = await CatalogoService.update_marca(db, marca_id, data)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
    return ResponseEnvelope(data=_to_marca_response(marca))


@router.post("/marcas/{marca_id}/logo", response_model=ResponseEnvelope[MarcaResponse])
async def subir_logo_marca(
    marca_id: uuid.UUID,
    archivo: UploadFile,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[MarcaResponse]:
    """WHY: multimarcas — admin-only, subir/reemplazar el logo de una marca propia."""
    _requiere_admin(current_user)
    try:
        marca = await CatalogoService.actualizar_logo_marca(db, marca_id, archivo)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    return ResponseEnvelope(data=_to_marca_response(marca))


@router.delete("/marcas/{marca_id}/logo", response_model=ResponseEnvelope[MarcaResponse])
async def quitar_logo_marca(
    marca_id: uuid.UUID,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[MarcaResponse]:
    _requiere_admin(current_user)
    try:
        marca = await CatalogoService.eliminar_logo_marca(db, marca_id)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
    return ResponseEnvelope(data=_to_marca_response(marca))


@router.delete("/marcas/{marca_id}", response_model=ResponseEnvelope[dict])
async def delete_marca(
    marca_id: uuid.UUID,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[dict]:
    """WHY: admin-only, hard-delete — ver CatalogoService.eliminar_marca para
    la protección contra marcas en uso (FK RESTRICT en Vehiculo.marca_id)."""
    _requiere_admin(current_user)
    try:
        await CatalogoService.eliminar_marca(db, marca_id)
    except ValueError as e:
        detail = str(e)
        code = status.HTTP_409_CONFLICT if "hay vehículos" in detail else status.HTTP_404_NOT_FOUND
        raise HTTPException(status_code=code, detail=detail)
    return ResponseEnvelope(data={"message": "Marca eliminada exitosamente"})


@router.get("/lineas", response_model=ResponseEnvelope[list[LineaResponse]])
async def list_lineas(
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    marca_id: Annotated[
        uuid.UUID | None, Query(description="RN-VEH-005: filtrar líneas por marca")
    ] = None,
) -> ResponseEnvelope[list[LineaResponse]]:
    """Catálogo de líneas, filtrable por marca_id (VEH009)."""
    lineas = await CatalogoService.list_lineas(db, marca_id)
    return ResponseEnvelope(data=[LineaResponse.model_validate(linea) for linea in lineas])


@router.post("/lineas", response_model=ResponseEnvelope[LineaResponse])
async def create_linea(
    data: LineaCreate,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    response: Response,
) -> ResponseEnvelope[LineaResponse]:
    """WHY: RN-VEH-006/007 — crear línea "al vuelo", atada a una marca (VEH019/VEH020)."""
    linea, creada = await CatalogoService.get_or_create_linea(db, data.marca_id, data.nombre)
    response.status_code = 201 if creada else 200
    return ResponseEnvelope(data=LineaResponse.model_validate(linea))


@router.get("/colores", response_model=ResponseEnvelope[list[ColorResponse]])
async def list_colores(
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[list[ColorResponse]]:
    """Catálogo de colores de vehículos."""
    colores = await CatalogoService.list_colores(db)
    return ResponseEnvelope(data=[ColorResponse.model_validate(c) for c in colores])


@router.post("/colores", response_model=ResponseEnvelope[ColorResponse])
async def create_color(
    data: ColorCreate,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    response: Response,
) -> ResponseEnvelope[ColorResponse]:
    """WHY: RN-VEH-008/009 — crear color "al vuelo" (VEH019/VEH020)."""
    color, creado = await CatalogoService.get_or_create_color(db, data.nombre)
    response.status_code = 201 if creado else 200
    return ResponseEnvelope(data=ColorResponse.model_validate(color))


# ── Fase 3 (Recepción): Aseguradora / TipoRelacion — catálogos administrados ─

@router.get("/aseguradoras", response_model=ResponseEnvelope[list[AseguradoraResponse]])
async def list_aseguradoras(
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    solo_activos: Annotated[bool, Query()] = True,
) -> ResponseEnvelope[list[AseguradoraResponse]]:
    """Catálogo de aseguradoras con convenio — se usa cuando tipo_ingreso='aseguradora'."""
    aseguradoras = await CatalogoService.list_aseguradoras(db, solo_activos)
    return ResponseEnvelope(data=[AseguradoraResponse.model_validate(a) for a in aseguradoras])


@router.post(
    "/aseguradoras", response_model=ResponseEnvelope[AseguradoraResponse],
    status_code=status.HTTP_201_CREATED,
)
async def create_aseguradora(
    data: AseguradoraCreate,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[AseguradoraResponse]:
    """WHY: catálogo administrado desde Parametrización (admin-only) — no se crea "al vuelo"."""
    _requiere_admin(current_user)
    try:
        aseguradora = await CatalogoService.crear_aseguradora(db, data.nombre, data.nit, data.tiene_convenio)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    return ResponseEnvelope(data=AseguradoraResponse.model_validate(aseguradora))


@router.put("/aseguradoras/{aseguradora_id}", response_model=ResponseEnvelope[AseguradoraResponse])
async def update_aseguradora(
    aseguradora_id: uuid.UUID,
    data: AseguradoraUpdate,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[AseguradoraResponse]:
    _requiere_admin(current_user)
    try:
        aseguradora = await CatalogoService.actualizar_aseguradora(
            db, aseguradora_id,
            nombre=data.nombre, nit=data.nit, tiene_convenio=data.tiene_convenio, activo=data.activo,
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    if not aseguradora:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Aseguradora no encontrada")
    return ResponseEnvelope(data=AseguradoraResponse.model_validate(aseguradora))


@router.get("/tipos-relacion", response_model=ResponseEnvelope[list[TipoRelacionResponse]])
async def list_tipos_relacion(
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[list[TipoRelacionResponse]]:
    """Catálogo fijo de tipos de relación de un tercero con el vehículo."""
    tipos = await CatalogoService.list_tipos_relacion(db)
    return ResponseEnvelope(data=[TipoRelacionResponse.model_validate(t) for t in tipos])


# ── Peritos — anidados bajo su aseguradora (1 aseguradora : N peritos) ──────

@router.get(
    "/aseguradoras/{aseguradora_id}/peritos",
    response_model=ResponseEnvelope[list[PeritoResponse]],
)
async def list_peritos(
    aseguradora_id: uuid.UUID,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    solo_activos: Annotated[bool, Query()] = False,
) -> ResponseEnvelope[list[PeritoResponse]]:
    """Peritos de una aseguradora — cada uno con correo y teléfono de contacto."""
    peritos = await PeritoService.listar(db, aseguradora_id, solo_activos)
    return ResponseEnvelope(data=[PeritoResponse.model_validate(p) for p in peritos])


@router.post(
    "/aseguradoras/{aseguradora_id}/peritos", response_model=ResponseEnvelope[PeritoResponse],
    status_code=status.HTTP_201_CREATED,
)
async def create_perito(
    aseguradora_id: uuid.UUID,
    data: PeritoCreate,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[PeritoResponse]:
    _requiere_admin(current_user)
    aseguradora = await CatalogoService.get_aseguradora(db, aseguradora_id)
    if not aseguradora:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Aseguradora no encontrada")
    perito = await PeritoService.crear(db, aseguradora_id, data.nombre, data.email, data.telefono)
    return ResponseEnvelope(data=PeritoResponse.model_validate(perito))


@router.put("/peritos/{perito_id}", response_model=ResponseEnvelope[PeritoResponse])
async def update_perito(
    perito_id: uuid.UUID,
    data: PeritoUpdate,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[PeritoResponse]:
    _requiere_admin(current_user)
    perito = await PeritoService.actualizar(
        db, perito_id,
        nombre=data.nombre, email=data.email, telefono=data.telefono, activo=data.activo,
    )
    if not perito:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Perito no encontrado")
    return ResponseEnvelope(data=PeritoResponse.model_validate(perito))
