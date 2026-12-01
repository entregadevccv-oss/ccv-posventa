"""
src/api/service.py

WHY (ecosistema CCV): contrato server-a-servidor angosto para que otros
     módulos del ecosistema (ej. Ventas, repo gestor_ventasccv) resuelvan o
     creen un Cliente compartido, sin necesitar una sesión de usuario humano
     (ni cookie de front360 ni Bearer propio) — ver
     core/security.py::get_service_caller. Deliberadamente NO expone el CRUD
     completo de clientes (eso sigue siendo src/api/clientes.py, solo para
     usuarios humanos autenticados) — solo lo mínimo que Ventas necesita:
     resolver-o-crear por teléfono y una lectura básica de vuelta.

Responsabilidad única: endpoints HTTP del contrato de servicio.
NO hace: lógica de negocio de Cliente (usa services/clientes.py, sin
duplicar sus reglas RN-CLI-*), auth de usuario humano (eso es
get_current_user, un mecanismo completamente separado).
"""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.database import get_db
from src.core.security import get_service_caller
from src.schemas.clientes import ClienteRegistroRapido, ClienteResponse
from src.schemas.common import ResponseEnvelope
from src.services.clientes import ClienteService

router = APIRouter()


class ClienteResponsePuenteVentas(ClienteResponse):
    """
    WHY: Cliente.movil_contacto se renombró a telefono en toda la app (ago
    2026) — pero Ventas (gestor_ventasccv) probablemente todavía lee la
    clave `movil_contacto` del JSON de este puente específico. Se mantiene
    como alias adicional SOLO acá (no en src/api/clientes.py, que es
    exclusivamente para usuarios humanos) para no romper el contrato sin
    coordinar con el equipo de Ventas. Remover cuando confirmen que ya
    migraron a leer `telefono`.
    """
    movil_contacto: str


def _con_alias_ventas(cliente) -> ClienteResponsePuenteVentas:
    base = ClienteResponse.model_validate(cliente)
    return ClienteResponsePuenteVentas(**base.model_dump(), movil_contacto=cliente.telefono)


@router.post("/clientes/resolver", response_model=ResponseEnvelope[ClienteResponsePuenteVentas])
async def resolver_cliente(
    data: ClienteRegistroRapido,
    caller: Annotated[str, Depends(get_service_caller)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[ClienteResponsePuenteVentas]:
    """
    WHY: reutiliza EXACTAMENTE ClienteService.crear_cliente_rapido (Fase 2,
    agente WhatsApp) — mismo shape de entrada (razon_social + telefono)
    que ya usan los campos cliente_nombre/cliente_telefono de Ventas, mismo
    comportamiento de dedupe por teléfono (RN-CLI, sin duplicar esa lógica
    acá). `caller` (nombre del módulo, ver get_service_caller) no se usa en
    la lógica todavía — queda disponible para auditoría/logging futuro.
    """
    try:
        cliente = await ClienteService.crear_cliente_rapido(db, data)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    return ResponseEnvelope(data=_con_alias_ventas(cliente))


@router.get("/clientes/{cliente_id}", response_model=ResponseEnvelope[ClienteResponsePuenteVentas])
async def obtener_cliente(
    cliente_id: uuid.UUID,
    caller: Annotated[str, Depends(get_service_caller)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ResponseEnvelope[ClienteResponsePuenteVentas]:
    """WHY: para que Ventas pueda refrescar datos si el asesor completó el
    registro en Taller después del resolver-o-crear inicial."""
    cliente = await ClienteService.get_by_id(db, cliente_id)
    if not cliente:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Cliente no encontrado")
    return ResponseEnvelope(data=_con_alias_ventas(cliente))
