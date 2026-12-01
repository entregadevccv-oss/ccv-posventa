"""
src/api/inventario_catalogos.py

WHY: Endpoints REST de los maestros de inventario administrados desde
     Parametrización (Marca, Línea, Tipo, Categoría, Unidad de Medida).
     Las 5 tablas comparten la misma forma y lógica — un solo factory de
     router evita repetir el mismo boilerplate FastAPI 5 veces.

Responsabilidad única: endpoints HTTP de los maestros de inventario.
NO hace: lógica de negocio (usa services/inventario_catalogos.py), CRUD de
Producto (usa api/productos.py).
"""

from __future__ import annotations

import unicodedata
import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, UploadFile, status
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.database import get_db
from src.core.security import get_current_user
from src.models.inventario_catalogos import (
    CategoriaProducto,
    LineaProducto,
    MarcaProducto,
    TipoProducto,
    UnidadMedida,
)
from src.schemas.common import ResponseEnvelope
from src.schemas.inventario_catalogos import (
    CatalogoInventarioCreate,
    CatalogoInventarioResponse,
    CatalogoInventarioUpdate,
    FilaOmitidaCsv,
    ImportarCsvResultado,
)
from src.services.inventario_catalogos import CatalogoInventarioService


def _requiere_admin(current_user: dict) -> None:
    if not current_user.get("is_admin", False):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Solo administradores pueden realizar esta acción",
        )


def _slug_archivo(nombre_recurso: str) -> str:
    """WHY: nombre de archivo ASCII a partir de la etiqueta visible (que trae
    tildes/mayúsculas, ej. 'Línea' -> 'linea') — evita problemas de
    Content-Disposition con caracteres no-ASCII."""
    sin_tildes = unicodedata.normalize("NFD", nombre_recurso)
    sin_tildes = "".join(c for c in sin_tildes if unicodedata.category(c) != "Mn")
    return sin_tildes.lower().replace(" ", "-")


def crear_router_catalogo(model: type, nombre_recurso: str) -> APIRouter:
    """WHY: genera el mismo set de endpoints (listar/crear/actualizar +
    exportar-csv/importar-csv, carga masiva pedida por el usuario ago 2026)
    parametrizado por la clase de modelo — reusado por los 5 maestros de
    inventario de Producto y por los 4 catálogos de clasificación de
    Vehículo (ver api/vehiculo_catalogos.py)."""
    router = APIRouter()
    slug = _slug_archivo(nombre_recurso)

    @router.get("", response_model=ResponseEnvelope[list[CatalogoInventarioResponse]])
    async def listar(
        current_user: Annotated[dict, Depends(get_current_user)],
        db: Annotated[AsyncSession, Depends(get_db)],
        solo_activos: Annotated[bool, Query()] = True,
    ) -> ResponseEnvelope[list[CatalogoInventarioResponse]]:
        items = await CatalogoInventarioService.listar(db, model, solo_activos)
        return ResponseEnvelope(data=[CatalogoInventarioResponse.model_validate(i) for i in items])

    @router.post(
        "", response_model=ResponseEnvelope[CatalogoInventarioResponse],
        status_code=status.HTTP_201_CREATED,
    )
    async def crear(
        data: CatalogoInventarioCreate,
        current_user: Annotated[dict, Depends(get_current_user)],
        db: Annotated[AsyncSession, Depends(get_db)],
    ) -> ResponseEnvelope[CatalogoInventarioResponse]:
        _requiere_admin(current_user)
        try:
            item = await CatalogoInventarioService.crear(db, model, data.nombre)
        except ValueError as e:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
        return ResponseEnvelope(data=CatalogoInventarioResponse.model_validate(item))

    @router.put("/{item_id}", response_model=ResponseEnvelope[CatalogoInventarioResponse])
    async def actualizar(
        item_id: uuid.UUID,
        data: CatalogoInventarioUpdate,
        current_user: Annotated[dict, Depends(get_current_user)],
        db: Annotated[AsyncSession, Depends(get_db)],
    ) -> ResponseEnvelope[CatalogoInventarioResponse]:
        _requiere_admin(current_user)
        try:
            item = await CatalogoInventarioService.actualizar(
                db, model, item_id, nombre=data.nombre, activo=data.activo
            )
        except ValueError as e:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
        if not item:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"{nombre_recurso} no encontrado",
            )
        return ResponseEnvelope(data=CatalogoInventarioResponse.model_validate(item))

    @router.get("/exportar-csv")
    async def exportar_csv(
        current_user: Annotated[dict, Depends(get_current_user)],
        db: Annotated[AsyncSession, Depends(get_db)],
    ) -> StreamingResponse:
        items = await CatalogoInventarioService.listar(db, model, solo_activos=False)
        # WHY: utf-8-sig (BOM) — Excel en Windows sin el BOM interpreta los
        # acentos como Latin-1 y los muestra corruptos al abrir el archivo.
        contenido = CatalogoInventarioService.exportar_csv(items).encode("utf-8-sig")
        return StreamingResponse(
            iter([contenido]),
            media_type="text/csv",
            headers={"Content-Disposition": f'attachment; filename="{slug}.csv"'},
        )

    @router.post("/importar-csv", response_model=ResponseEnvelope[ImportarCsvResultado])
    async def importar_csv(
        current_user: Annotated[dict, Depends(get_current_user)],
        db: Annotated[AsyncSession, Depends(get_db)],
        archivo: UploadFile,
    ) -> ResponseEnvelope[ImportarCsvResultado]:
        _requiere_admin(current_user)
        crudo = await archivo.read()
        try:
            texto = crudo.decode("utf-8-sig")
        except UnicodeDecodeError as e:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="El archivo no es un CSV de texto válido (UTF-8)",
            ) from e

        try:
            creados, omitidos = await CatalogoInventarioService.importar_csv(db, model, texto)
        except ValueError as e:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e)) from e

        return ResponseEnvelope(
            data=ImportarCsvResultado(creados=creados, omitidos=[FilaOmitidaCsv(**o) for o in omitidos])
        )

    return router


marcas_router = crear_router_catalogo(MarcaProducto, "Marca")
lineas_router = crear_router_catalogo(LineaProducto, "Línea")
tipos_router = crear_router_catalogo(TipoProducto, "Tipo")
categorias_router = crear_router_catalogo(CategoriaProducto, "Categoría")
unidades_medida_router = crear_router_catalogo(UnidadMedida, "Unidad de medida")
