"""
src/api/auth.py

WHY: Endpoints de autenticación sobre la sesión propia — login, logout,
     cambio de password, ver/editar el propio perfil.
     NOTE: el auto-registro público (`POST /register`) se eliminó — permitía
     que cualquiera se creara una cuenta con is_admin=true en el body sin
     autenticación (escalación de privilegios). La única forma de crear
     usuarios ahora es vía api/usuarios.py (admin-only), ver Parametrización.

Responsabilidad única: endpoints HTTP de autenticación.
NO hace: lógica de negocio (usa services/), validaciones (usa schemas/),
administración de usuarios de terceros (ver api/usuarios.py).
"""

from __future__ import annotations

import uuid
from datetime import timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.config import get_settings
from src.core.database import get_db
from src.core.security import create_access_token, get_current_user
from src.middleware.rate_limit import get_login_rate_limit
from src.models.usuarios import Usuario
from src.schemas.auth import (
    ChangePasswordRequest,
    CurrentUser,
    LoginRequest,
    TokenResponse,
    UserResponse,
    UserUpdate,
)
from src.schemas.common import ResponseEnvelope
from src.services.usuarios import UsuarioService

router = APIRouter()
settings = get_settings()


def to_user_response(user: Usuario) -> UserResponse:
    """WHY: compartido con api/usuarios.py — mismo shape de respuesta en
    ambos routers, un solo lugar para no desincronizar."""
    return UserResponse(
        id=str(user.id),
        username=user.username,
        email=user.email,
        nombre_completo=user.nombre_completo,
        is_active=user.is_active,
        is_admin=user.is_admin,
        concesionario_id=str(user.concesionario_id) if user.concesionario_id else None,
        created_at=user.created_at.isoformat()
    )


@router.post("/token", response_model=TokenResponse)
async def login_for_access_token(
    form_data: Annotated[OAuth2PasswordRequestForm, Depends()],
    db: Annotated[AsyncSession, Depends(get_db)],
    _rate: Annotated[None, Depends(get_login_rate_limit)] = None
) -> TokenResponse:
    """
    WHY: Endpoint OAuth2 estándar para obtener token JWT.
         Compatible con swagger UI y bibliotecas OAuth2.
    """
    user = await UsuarioService.authenticate_user(
        db, form_data.username, form_data.password
    )
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Credenciales incorrectas",
            headers={"WWW-Authenticate": "Bearer"},
        )

    access_token_expires = timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(
        data={
            "sub": str(user.id),
            "username": user.username,
            "is_admin": user.is_admin,
            "concesionario_id": str(user.concesionario_id) if user.concesionario_id else None,
        },
        expires_delta=access_token_expires
    )

    return TokenResponse(
        access_token=access_token,
        token_type="bearer",
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60
    )


@router.post("/login", response_model=ResponseEnvelope[TokenResponse])
async def login(
    login_data: LoginRequest,
    db: Annotated[AsyncSession, Depends(get_db)],
    _rate: Annotated[None, Depends(get_login_rate_limit)] = None
) -> ResponseEnvelope[TokenResponse]:
    """
    WHY: Endpoint de login con formato JSON para frontend.
         Alternativa a /token para UIs que prefieren JSON sobre form-data.
    """
    user = await UsuarioService.authenticate_user(
        db, login_data.username, login_data.password
    )
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Usuario o password incorrectos"
        )

    access_token_expires = timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(
        data={
            "sub": str(user.id),
            "username": user.username,
            "is_admin": user.is_admin,
            "concesionario_id": str(user.concesionario_id) if user.concesionario_id else None,
        },
        expires_delta=access_token_expires
    )

    token_response = TokenResponse(
        access_token=access_token,
        token_type="bearer",
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60
    )

    return ResponseEnvelope(data=token_response)


@router.get("/me", response_model=ResponseEnvelope[UserResponse])
async def get_current_user_info(
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)]
) -> ResponseEnvelope[UserResponse]:
    """
    WHY: Obtener información del usuario actual desde el token JWT.
         Útil para validar sesión y mostrar datos en UI.
    """
    user = await UsuarioService.get_by_id(db, uuid.UUID(current_user["sub"]))
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Usuario no encontrado"
        )

    return ResponseEnvelope(data=to_user_response(user))


@router.put("/me", response_model=ResponseEnvelope[UserResponse])
async def update_current_user(
    user_update: UserUpdate,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)]
) -> ResponseEnvelope[UserResponse]:
    """WHY: Actualizar datos del usuario actual."""
    try:
        user = await UsuarioService.update_user(
            db, uuid.UUID(current_user["sub"]), user_update
        )
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )

    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Usuario no encontrado"
        )

    return ResponseEnvelope(data=to_user_response(user))


@router.post("/change-password", response_model=ResponseEnvelope[dict])
async def change_password(
    password_data: ChangePasswordRequest,
    current_user: Annotated[dict, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)]
) -> ResponseEnvelope[dict]:
    """WHY: Cambiar password del usuario actual."""
    success = await UsuarioService.change_password(
        db,
        uuid.UUID(current_user["sub"]),
        password_data.current_password,
        password_data.new_password
    )

    if not success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Password actual incorrecto"
        )

    return ResponseEnvelope(data={"message": "Password actualizado exitosamente"})


@router.post("/logout", response_model=ResponseEnvelope[dict])
async def logout(
    current_user: Annotated[dict, Depends(get_current_user)]
) -> ResponseEnvelope[dict]:
    """
    WHY: Endpoint de logout (principalmente para consistencia de API).
         En JWT stateless, el logout real se maneja en el frontend borrando el token.
         En el futuro se podría implementar blacklist de tokens.
    """
    return ResponseEnvelope(
        data={"message": "Logout exitoso. Elimina el token del lado cliente."}
    )