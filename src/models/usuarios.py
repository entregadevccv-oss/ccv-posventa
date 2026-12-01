"""
src/models/usuarios.py

WHY: Modelo para autenticación y gestión de usuarios del taller.
     Separado de empleados porque un usuario puede no ser empleado (admin, propietario).

Responsabilidad única: estructura de datos para autenticación.
NO hace: lógica de autenticación, hash de passwords.
"""

from __future__ import annotations

import uuid

from sqlalchemy import Boolean, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.core.database import Base
from src.models.base import TimestampMixin, UUIDMixin, SoftDeleteMixin
# WHY: import directo (no solo el string "Concesionario" en relationship())
# para garantizar que la clase esté registrada en el registry de SQLAlchemy
# sin depender del orden en que otros módulos importen las cosas — Usuario
# se importa muy temprano en la cadena de arranque (security.py, services/usuarios.py).
from src.models.concesionarios import Concesionario  # noqa: F401


class Usuario(Base, UUIDMixin, TimestampMixin, SoftDeleteMixin):
    """
    WHY: Usuario del sistema con autenticación básica.
         Roles simples para controlar acceso a funciones del taller.
    """

    __tablename__ = "usuarios"

    # Datos básicos
    username: Mapped[str] = mapped_column(
        String(50),
        unique=True,
        nullable=False,
        comment="Nombre de usuario único para login"
    )
    email: Mapped[str] = mapped_column(
        String(255),
        unique=True,
        nullable=False,
        comment="Email único del usuario"
    )
    hashed_password: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        comment="Password hasheado con bcrypt"
    )

    # Información personal
    nombre_completo: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        comment="Nombre completo del usuario"
    )

    # Control de acceso
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False,
        comment="Usuario activo en el sistema"
    )
    is_admin: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False,
        comment="Usuario con permisos de administrador"
    )

    # WHY: SSO con front360 — fila "espejo" get-or-create por el sub (UUID)
    # del usuario de front360 (get_current_user en security.py). NULL para
    # usuarios que solo usan el login propio de Pit Stop IA. Se guarda el
    # sub (estable) en vez del username (podría cambiar en front360).
    front360_id: Mapped[str | None] = mapped_column(
        String(36),
        unique=True,
        nullable=True,
        comment="sub del usuario de front360 — NULL si es un usuario local"
    )

    # WHY (multi-concesionario, Fase A): NULL = super-admin, ve todos los
    # concesionarios — solo permitido si is_admin=True (validado en
    # UsuarioService, no acá). Todo usuario no-admin exige un
    # concesionario_id no nulo. Usuarios espejo de front360 nacen con
    # concesionario_id=None (front360 no conoce el concesionario todavía)
    # hasta que un admin de Taller se lo asigne manualmente.
    concesionario_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("concesionarios.id", ondelete="RESTRICT"),
        nullable=True,
        comment="NULL = super-admin (ve todos) — obligatorio si is_admin=False"
    )

    concesionario: Mapped["Concesionario | None"] = relationship("Concesionario")

    def __repr__(self) -> str:
        return f"<Usuario(username='{self.username}', email='{self.email}')>"