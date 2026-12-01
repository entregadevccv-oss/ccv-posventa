"""
src/main.py

WHY: Entry point de la aplicación FastAPI.
      Factory function create_app() permite crear instancias con
      configuraciones diferentes para tests vs producción.
      Separar app factory del entry point facilita testing.

Responsabilidad única: ensamblar y configurar la aplicación FastAPI.
NO hace: lógica de negocio, definición de modelos o endpoints.
"""

from __future__ import annotations

import logging
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from src.api.router import router
from src.core.config import PROJECT_ROOT, get_settings
from src.core.database import engine
from src.middleware.logging import RequestLoggingMiddleware

STATIC_DIR = PROJECT_ROOT / "static"

settings = get_settings()


def setup_logging() -> None:
    """
    WHY: Configuración centralizada de logging.
         En producción usar JSON; en dev, formato legible.
    """
    log_format = (
        "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"
        if not settings.is_production
        else '{"time": "%(asctime)s", "level": "%(levelname)s", "name": "%(name)s", "message": "%(message)s"}'
    )
    logging.basicConfig(
        level=settings.LOG_LEVEL,
        format=log_format,
        datefmt="%Y-%m-%dT%H:%M:%S",
    )


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """
    NOTE: Startup: verificar conexión a DB. Shutdown: liberar conexiones.
    """
    setup_logging()
    logger = logging.getLogger(__name__)
    logger.info("Iniciando %s en ambiente %s", settings.PROJECT_NAME, settings.ENV)
    yield
    logger.info("Apagando %s", settings.PROJECT_NAME)
    await engine.dispose()


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.PROJECT_NAME,
        description="API generada con plantilla Fenova",
        version="0.1.0",
        lifespan=lifespan,
    )

    # ── CORS ──────────────────────────────────────────────────────────
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.ALLOWED_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # ── Request logging ───────────────────────────────────────────────
    app.add_middleware(RequestLoggingMiddleware)

    # ── Archivos subidos (fotos de vehículo) ────────────────────────────
    # WHY: servido como estático plano, fuera de /api/v1 — son imágenes,
    # no respuestas JSON. Dev: disco local; prod: migrar a cloud storage.
    upload_path = Path(settings.UPLOAD_DIR)
    if not upload_path.is_absolute():
        upload_path = PROJECT_ROOT / upload_path
    upload_path.mkdir(parents=True, exist_ok=True)
    app.mount("/uploads", StaticFiles(directory=str(upload_path)), name="uploads")

    # ── Router principal ──────────────────────────────────────────────
    app.include_router(router)

    # ── Frontend estático (solo si el build existe) ───────────────────
    # WHY: mismo patrón que el repo hermano front360app/front360ccv (deploy
    # de un solo contenedor en EasyPanel) — en prod el Dockerfile copia
    # frontend/dist → /app/static. En dev no existe la carpeta (el frontend
    # corre aparte con Vite en :3000), así que se omite sin error. El
    # catch-all devuelve index.html para que React Router maneje el resto.
    if STATIC_DIR.exists():
        static_root = STATIC_DIR.resolve()
        app.mount("/assets", StaticFiles(directory=STATIC_DIR / "assets"), name="assets")

        @app.get("/{full_path:path}", include_in_schema=False)
        async def serve_spa(full_path: str) -> FileResponse:
            # WHY: full_path viene de la URL sin sanitizar. Sin resolver + verificar
            # que quede dentro de static_root, "../../etc/passwd" (o su forma
            # URL-encoded "%2e%2e") escapa del directorio estático y permite leer
            # cualquier archivo legible por el proceso (código fuente,
            # /proc/self/environ con las credenciales reales, etc.).
            requested = (STATIC_DIR / full_path).resolve()
            if requested.is_relative_to(static_root) and requested.is_file():
                return FileResponse(requested)
            # WHY: sin este header, index.html queda cacheable por el navegador
            # con los mismos defaults heurísticos que un asset estático — tras
            # un deploy nuevo, un navegador con el HTML viejo en caché sigue
            # pidiendo el bundle JS hasheado de la build anterior (que ya no
            # existe, 404) y la SPA carga en blanco hasta un hard-reload. Los
            # assets en /assets sí llevan hash en el nombre, así que esos
            # pueden cachearse largo sin este problema.
            return FileResponse(
                static_root / "index.html", headers={"Cache-Control": "no-cache"}
            )

    return app


app = create_app()

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("src.main:app", host="0.0.0.0", port=8000, reload=True)
