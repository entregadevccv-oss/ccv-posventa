"""
scripts/seed_admin.py

WHY: Script para crear usuario administrador predeterminado para testing.
     No requiere interacción - crea usuario admin/admin123.

Uso: python scripts/seed_admin.py
"""

import asyncio
from pathlib import Path

# Agregar src al path para imports
import sys
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.core.database import async_session_factory
from src.schemas.auth import UserCreate
from src.services.usuarios import UsuarioService


async def create_default_admin():
    """Crear usuario administrador por defecto."""

    print("Creando usuario administrador por defecto...")

    user_data = UserCreate(
        username="admin",
        email="admin@pitstopia.com",
        password="admin123",
        nombre_completo="Admin Sistema",
        is_admin=True
    )

    try:
        async with async_session_factory() as db:
            # Verificar si ya existe
            existing_user = await UsuarioService.get_by_username(db, "admin")
            if existing_user:
                print(f"Usuario administrador ya existe: {existing_user.username}")
                return True

            # Crear usuario
            user = await UsuarioService.create_user(db, user_data)
            await db.commit()

        print(f"Usuario administrador creado exitosamente!")
        print(f"  Username: {user.username}")
        print(f"  Email: {user.email}")
        print(f"  Password: admin123")
        print(f"  Admin: {user.is_admin}")
        print()
        print("IMPORTANTE: Cambiar el password en produccion!")
        return True

    except Exception as e:
        print(f"Error creando usuario administrador: {e}")
        return False


async def main():
    """Punto de entrada del script."""
    try:
        success = await create_default_admin()
        exit_code = 0 if success else 1

    except Exception as e:
        print(f"Error fatal: {e}")
        exit_code = 1

    return exit_code


if __name__ == "__main__":
    exit_code = asyncio.run(main())
    exit(exit_code)