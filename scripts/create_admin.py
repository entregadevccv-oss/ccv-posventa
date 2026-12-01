"""
scripts/create_admin.py

WHY: Script para crear usuario administrador inicial.
     Útil para setup inicial y testing de autenticación.

Uso: python scripts/create_admin.py
"""

import asyncio
import getpass
from pathlib import Path

# Agregar src al path para imports
import sys
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.core.database import async_session_factory
from src.schemas.auth import UserCreate
from src.services.usuarios import UsuarioService


async def create_admin_user():
    """Crear usuario administrador interactivo."""

    print("=== Crear Usuario Administrador ===")
    print()

    # Solicitar datos
    username = input("Nombre de usuario: ").strip()
    if not username:
        print("Error: Nombre de usuario requerido")
        return False

    email = input("Email: ").strip()
    if not email:
        print("Error: Email requerido")
        return False

    nombre_completo = input("Nombre completo: ").strip()
    if not nombre_completo:
        print("Error: Nombre completo requerido")
        return False

    password = getpass.getpass("Password: ")
    if len(password) < 6:
        print("Error: Password debe tener al menos 6 caracteres")
        return False

    password_confirm = getpass.getpass("Confirmar password: ")
    if password != password_confirm:
        print("Error: Los passwords no coinciden")
        return False

    # Confirmar creación
    print()
    print(f"Crear usuario administrador:")
    print(f"  Username: {username}")
    print(f"  Email: {email}")
    print(f"  Nombre: {nombre_completo}")
    print(f"  Admin: Sí")

    confirm = input("\n¿Confirmar? (y/N): ").strip().lower()
    if confirm != 'y':
        print("Cancelado.")
        return False

    # Crear usuario
    try:
        user_data = UserCreate(
            username=username,
            email=email,
            password=password,
            nombre_completo=nombre_completo,
            is_admin=True
        )

        async with async_session_factory() as db:
            user = await UsuarioService.create_user(db, user_data)
            await db.commit()

        print()
        print("✅ Usuario administrador creado exitosamente!")
        print(f"   ID: {user.id}")
        print(f"   Username: {user.username}")
        print(f"   Email: {user.email}")
        return True

    except ValueError as e:
        print(f"\n❌ Error: {e}")
        return False
    except Exception as e:
        print(f"\n❌ Error inesperado: {e}")
        return False


async def main():
    """Punto de entrada del script."""
    try:
        success = await create_admin_user()
        exit_code = 0 if success else 1

    except KeyboardInterrupt:
        print("\n\nCancelado por usuario.")
        exit_code = 1

    except Exception as e:
        print(f"\n❌ Error fatal: {e}")
        exit_code = 1

    return exit_code


if __name__ == "__main__":
    exit_code = asyncio.run(main())
    exit(exit_code)