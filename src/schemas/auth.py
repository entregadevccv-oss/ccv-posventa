"""
src/schemas/auth.py

WHY: Schemas de Pydantic para autenticación y autorización.
     Valida requests de login, registro y respuestas de tokens.

Responsabilidad única: validación de datos de autenticación.
NO hace: lógica de autenticación, hash de passwords.
"""

from __future__ import annotations

import uuid

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class LoginRequest(BaseModel):
    """WHY: Datos requeridos para login del usuario."""

    username: str = Field(..., min_length=3, max_length=50, description="Nombre de usuario")
    password: str = Field(..., min_length=6, description="Password del usuario")


class TokenResponse(BaseModel):
    """WHY: Respuesta del login exitoso con token JWT."""

    access_token: str = Field(..., description="Token de acceso JWT")
    token_type: str = Field(default="bearer", description="Tipo de token")
    expires_in: int = Field(..., description="Tiempo de expiración en segundos")


class UserCreate(BaseModel):
    """WHY: Datos para crear un nuevo usuario."""

    username: str = Field(..., min_length=3, max_length=50, description="Nombre de usuario único")
    email: EmailStr = Field(..., description="Email único del usuario")
    password: str = Field(..., min_length=6, description="Password (será hasheado)")
    nombre_completo: str = Field(..., min_length=2, max_length=255, description="Nombre completo")
    is_admin: bool = Field(default=False, description="Si es administrador")
    # WHY (multi-concesionario, Fase A): obligatorio si is_admin=False,
    # validado en UsuarioService.create_user (no acá — depende de is_admin).
    concesionario_id: uuid.UUID | None = Field(
        default=None, description="Concesionario al que pertenece — NULL solo si is_admin=True"
    )


class UserResponse(BaseModel):
    """WHY: Datos del usuario para respuestas (sin password)."""

    id: str
    username: str
    email: str
    nombre_completo: str
    is_active: bool
    is_admin: bool
    concesionario_id: str | None = None
    created_at: str

    model_config = ConfigDict(from_attributes=True)


class UserUpdate(BaseModel):
    """
    WHY: Datos opcionales para actualizar usuario — usado por PUT /auth/me
    (self-service). NUNCA agregar is_admin acá: permitiría que un usuario
    se auto-asigne administrador editando su propio perfil, la misma
    vulnerabilidad que se cerró al eliminar POST /auth/register. El cambio
    de rol solo existe en UserAdminUpdate (api/usuarios.py, admin-only).
    """

    email: EmailStr | None = None
    nombre_completo: str | None = Field(None, min_length=2, max_length=255)
    is_active: bool | None = None


class UserAdminUpdate(UserUpdate):
    """WHY: extiende UserUpdate con is_admin y concesionario_id — exclusivo
    del endpoint admin-only PUT /usuarios/{id} (api/usuarios.py)."""

    is_admin: bool | None = None
    # WHY: uuid.UUID | None no distingue "no lo mandaron" de "lo mandaron
    # en null" porque el default ya es None — se resuelve en el service
    # combinando con model_dump(exclude_unset=True), igual que el resto
    # de los campos de UserUpdate.
    concesionario_id: uuid.UUID | None = None


class ChangePasswordRequest(BaseModel):
    """WHY: Datos para cambiar password del usuario."""

    current_password: str = Field(..., description="Password actual")
    new_password: str = Field(..., min_length=6, description="Nuevo password")


class CurrentUser(BaseModel):
    """WHY: Datos del usuario actual extraídos del token JWT."""

    sub: str = Field(..., description="Subject (user ID) del token")
    username: str = Field(..., description="Nombre de usuario")
    is_admin: bool = Field(default=False, description="Si es administrador")
    concesionario_id: str | None = Field(
        default=None, description="Concesionario del usuario — None si es super-admin"
    )
    exp: int = Field(..., description="Timestamp de expiración")
    iat: int = Field(..., description="Timestamp de creación")