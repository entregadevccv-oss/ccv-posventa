"""
src/core/security.py

WHY: Agrupa toda la lógica de seguridad: JWT, hashing de passwords,
      y dependencias de autenticación para FastAPI.
      Módulo único para que cambios en crypto afecten un solo lugar.

Responsabilidad única: crear/verificar tokens JWT + hash/verificar passwords.
NO hace: lógica de usuarios, permisos, definición de modelos.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from typing import Annotated

import secrets

import bcrypt
from jose import JWTError, jwt
from fastapi import Depends, Header, HTTPException, Request, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.config import get_settings
from src.core.database import get_db

settings = get_settings()

oauth2_scheme = OAuth2PasswordBearer(
    tokenUrl=f"{settings.API_V1_PREFIX}/auth/token",
    auto_error=False,
)

# WHY: module_id de Pit Stop IA en la tabla `modules` de front360 — string
# fijo (no configuración sensible), acordado con el equipo de front360. Ver
# INTEGRACION_MODULOS_SSO.md en el repo front360app/front360ccv.
FRONT360_MODULE_ID = "carro-taller"


def hash_password(password: str) -> str:
    """
    WHY: Hashear password con bcrypt directamente.
         bcrypt tiene límite de 72 bytes, truncamos si es necesario.
    """
    # NOTE: bcrypt límite de 72 bytes
    password_bytes = password.encode('utf-8')[:72]
    salt = bcrypt.gensalt()
    hashed = bcrypt.hashpw(password_bytes, salt)
    return hashed.decode('utf-8')


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """WHY: Verificar password plano contra hash bcrypt."""
    password_bytes = plain_password.encode('utf-8')[:72]
    hashed_bytes = hashed_password.encode('utf-8')
    return bcrypt.checkpw(password_bytes, hashed_bytes)


def create_access_token(data: dict, expires_delta: timedelta | None = None) -> str:
    """
    WHY: Factory de tokens — centraliza expiración y claims estándar.
    """
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + (
        expires_delta or timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    )
    to_encode.update({"exp": expire, "iat": datetime.now(timezone.utc)})
    return jwt.encode(to_encode, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


def decode_access_token(token: str) -> dict | None:
    try:
        return jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
    except JWTError:
        return None


def decode_front360_token(token: str) -> dict | None:
    """WHY: igual que decode_access_token pero con la clave compartida de
    front360 — tokens propios y de front360 nunca se validan con la misma
    clave, así que no hay ambigüedad de cuál decodificar con cuál."""
    if not settings.FRONT360_SECRET_KEY:
        return None
    try:
        return jwt.decode(token, settings.FRONT360_SECRET_KEY, algorithms=[settings.ALGORITHM])
    except JWTError:
        return None


async def _get_current_user_from_front360(db: AsyncSession, payload: dict) -> dict:
    """
    WHY: normaliza una sesión de front360 a una fila "espejo" en la tabla
    Usuario propia (get-or-create por front360_id) y devuelve el MISMO shape
    de diccionario que ya devuelve el login propio (sub/username/is_admin)
    — así el resto de la app (~15+ endpoints que hacen
    current_user.get("is_admin")/current_user["sub"]) no necesita cambios.

    Import diferido de UsuarioService: evita import circular (services/usuarios.py
    ya importa hash_password/verify_password desde este módulo).
    """
    from src.services.usuarios import UsuarioService

    if not (payload.get("is_superuser") or FRONT360_MODULE_ID in payload.get("modules", [])):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Tu usuario no tiene acceso a este módulo",
        )

    usuario = await UsuarioService.get_or_create_from_front360(
        db,
        front360_id=payload["sub"],
        username=payload["username"],
        is_admin=bool(payload.get("is_superuser")),
    )
    return {
        "sub": str(usuario.id),
        "username": usuario.username,
        "is_admin": usuario.is_admin,
        "concesionario_id": str(usuario.concesionario_id) if usuario.concesionario_id else None,
    }


async def get_current_user(
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db)],
    token: str | None = Depends(oauth2_scheme),
) -> dict:
    """
    NOTE: Dependencia FastAPI — inyectar con `Depends(get_current_user)`.
          Retorna el payload del token si es válido, o lanza 401.
          Los endpoints públicos deben usar `auto_error=False` en oauth2_scheme
          y manejar token=None manualmente.

    WHY: Pit Stop IA no usa cookies para nada más — la sola presencia de la
    cookie `access_token` (nombre compartido con front360 a propósito, ver
    INTEGRACION_MODULOS_SSO.md) ya indica sin ambigüedad que es una sesión de
    front360, y se prioriza sobre el Bearer token propio. Si la cookie está
    pero es inválida/expirada, se rechaza con 401 en vez de caer al Bearer —
    una cookie inválida no debe disfrazarse silenciosamente de "no hay sesión".
    """
    front360_cookie = request.cookies.get("access_token")
    if front360_cookie is not None and settings.FRONT360_SECRET_KEY:
        payload = decode_front360_token(front360_cookie)
        if payload is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Sesión de front360 inválida o expirada",
            )
        return await _get_current_user_from_front360(db, payload)

    if token is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token de acceso requerido",
            headers={"WWW-Authenticate": "Bearer"},
        )
    payload = decode_access_token(token)
    if payload is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token inválido o expirado",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return payload


async def require_concesionario_id(
    current_user: Annotated[dict, Depends(get_current_user)],
    concesionario_id: uuid.UUID | None = None,
) -> uuid.UUID:
    """
    WHY (multi-concesionario, Fase A): dependencia para endpoints sobre
    tablas "scoped" a partir de Fase B — expone el concesionario_id
    EFECTIVO con el que debe operar la request. Un usuario regular siempre
    usa el de su propia sesión (el query param se ignora, nunca se confía
    en lo que mande el cliente para un usuario no-admin). Un admin
    (concesionario_id=None en el JWT) no tiene uno propio — debe indicarlo
    explícitamente vía `?concesionario_id=`; nunca se "adivina" un
    concesionario implícito para un admin.
    """
    user_concesionario = current_user.get("concesionario_id")
    if user_concesionario is not None:
        return uuid.UUID(user_concesionario)

    if not current_user.get("is_admin", False):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Tu usuario no tiene un concesionario asignado — contacta a un administrador",
        )

    if concesionario_id is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Como administrador, debes indicar ?concesionario_id= para esta operación",
        )
    return concesionario_id


async def get_service_caller(x_api_key: Annotated[str | None, Header()] = None) -> str:
    """
    WHY (ecosistema CCV): puente de Cliente — un módulo hermano (ej. Ventas)
    llama a `src/api/service.py` server-a-servidor, sin sesión de usuario
    humano (ni cookie de front360 ni Bearer propio) — necesita su propio
    mecanismo, completamente separado de get_current_user, que nunca debe
    validar contra las mismas claves. `SERVICE_API_KEYS` mapea
    {nombre_del_llamador: clave} — retorna el nombre para que el endpoint
    pueda loguear/auditar quién llamó, no solo que "alguien válido" llamó.
    """
    if x_api_key is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="X-API-Key requerido",
        )
    for caller, key in settings.SERVICE_API_KEYS.items():
        if secrets.compare_digest(x_api_key, key):
            return caller
    raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="X-API-Key inválido")
