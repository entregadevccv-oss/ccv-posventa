"""
scripts/health_check.py

WHY: Verificación rápida del entorno antes de correr el proyecto.
     Falla rápido con mensajes claros en lugar de errores crípticos más tarde.
     Corre sin dependencias externas — solo stdlib.
"""

from __future__ import annotations

import importlib
import os
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).parent.parent

# WHY: Cargar .env manualmente (sin python-dotenv) para que health_check
#      funcione sin dependencias externas y detecte variables correctamente
_env_file = PROJECT_ROOT / ".env"
if _env_file.exists():
    for line in _env_file.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, _, value = line.partition("=")
            os.environ.setdefault(key.strip(), value.strip())

# ── Variables de entorno requeridas ───────────────────────────────────────
# NOTE: Agregar aquí cada variable que el proyecto necesita obligatoriamente
REQUIRED_ENV_VARS: list[str] = [
    # WHY: ENV es necesaria para distinguir dev/prod - pero tiene default, así que
    #      solo verificar DATABASE_URL que es crítica
    "DATABASE_URL",
]

# ── Dependencias Python requeridas ────────────────────────────────────────
REQUIRED_PACKAGES: list[str] = [
    "fastapi",
    "sqlalchemy",
    "pydantic_settings",
    "alembic",
    "bcrypt",
    "jose",
    "httpx",
]

# ── Archivos requeridos ───────────────────────────────────────────────────
REQUIRED_FILES: list[Path] = [
    PROJECT_ROOT / ".env",
    PROJECT_ROOT / ".env.example",
]


def check_env_vars() -> list[str]:
    return [v for v in REQUIRED_ENV_VARS if not os.getenv(v)]


def check_packages() -> list[str]:
    missing = []
    for pkg in REQUIRED_PACKAGES:
        try:
            importlib.import_module(pkg)
        except ImportError:
            missing.append(pkg)
    return missing


def check_files() -> list[Path]:
    return [f for f in REQUIRED_FILES if not f.exists()]


def check_python_version() -> str | None:
    major, minor = sys.version_info[:2]
    if major < 3 or (major == 3 and minor < 11):
        return f"Python 3.11+ requerido, tienes {major}.{minor}"
    return None


def main() -> None:
    width = 52
    print(f"\n{'=' * width}")
    print(f"  Health Check — {PROJECT_ROOT.name}")
    print(f"{'=' * width}\n")

    errors: list[str] = []
    warnings: list[str] = []

    # Python version
    py_err = check_python_version()
    if py_err:
        warnings.append(py_err)
        print(f"  WARN  PYTHON: {py_err}")
    else:
        print(f"  OK  PYTHON: {sys.version.split()[0]}")

    # Env vars
    missing_vars = check_env_vars()
    if missing_vars:
        errors.append(f"ENV VARS faltantes: {', '.join(missing_vars)}")
        print(f"  FAIL  ENV VARS: {missing_vars}")
    else:
        count = len(REQUIRED_ENV_VARS)
        print(f"  OK  ENV VARS: OK ({count} verificada{'s' if count != 1 else ''})")

    # Packages
    missing_pkgs = check_packages()
    if missing_pkgs:
        errors.append(f"Paquetes no instalados: {', '.join(missing_pkgs)}")
        print(f"  FAIL  PACKAGES: {missing_pkgs}")
    else:
        count = len(REQUIRED_PACKAGES)
        status = f"OK ({count} verificado{'s' if count != 1 else ''})" if count else "sin dependencias configuradas"
        print(f"  OK  PACKAGES: {status}")

    # Files
    missing_files = check_files()
    if missing_files:
        errors.append(f"Archivos faltantes: {[f.name for f in missing_files]}")
        print(f"  FAIL  FILES: {[f.name for f in missing_files]}")
        if PROJECT_ROOT / ".env" in missing_files:
            print(f"       -> Corre: cp config/.env.example .env")
    else:
        print(f"  OK  FILES: OK ({len(REQUIRED_FILES)} verificado{'s' if len(REQUIRED_FILES) != 1 else ''})")

    print()

    if errors:
        print("  Estado: FALL FALLO\n")
        for e in errors:
            print(f"    -> {e}")
        print()
        sys.exit(1)
    else:
        if warnings:
            print("  Estado: WARN LISTO CON ADVERTENCIAS\n")
            for w in warnings:
                print(f"    -> {w}")
        else:
            print("  Estado: OK LISTO PARA CORRER\n")


if __name__ == "__main__":
    main()
