"""
src/core/config.py

WHY: Centraliza toda la configuración de la aplicación desde variables de entorno.
      Usa pydantic-settings para validación temprana y tipado fuerte.
      Un solo punto de verdad para settings evita dispersión de os.getenv().

Responsabilidad única: cargar y validar settings desde .env / entorno.
NO hace: lógica de negocio, conexiones a DB, inicialización de frameworks.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).parent.parent.parent


class Settings(BaseSettings):
    """
    WHY: pydantic-settings valida tipos al iniciar, fallando rápido
         en lugar de errores crípticos en runtime.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # ── Ambiente ──────────────────────────────────────────────────────
    ENV: Literal["dev", "staging", "prod", "test"] = "dev"
    LOG_LEVEL: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"

    # ── Cloud ─────────────────────────────────────────────────────────
    CLOUD_PROVIDER: str = "local"
    CLOUD_REGION: str = "us-east-1"
    CLOUD_ACCESS_KEY_ID: str | None = None
    CLOUD_SECRET_ACCESS_KEY: str | None = None

    # ── Base de datos ─────────────────────────────────────────────────
    DATABASE_URL: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/app"
    DATABASE_URL_SYNC: str = "postgresql://postgres:postgres@localhost:5432/app"

    # ── Seguridad ─────────────────────────────────────────────────────
    SECRET_KEY: str = "cambiar-por-llave-segura-generada"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    ALGORITHM: str = "HS256"
    # WHY: SSO con front360 (panel central de login, repo hermano
    # front360app/front360ccv) — mismo valor que su propio SECRET_KEY,
    # coordinado por fuera del código. None = SSO deshabilitado (get_current_user
    # ignora la cookie access_token si no está configurado). Ver
    # INTEGRACION_MODULOS_SSO.md en el repo de front360.
    FRONT360_SECRET_KEY: str | None = None
    # WHY (ecosistema CCV): puente de Cliente — otros módulos (ej. Ventas)
    # llaman a un contrato angosto de este servicio (src/api/service.py) para
    # resolver/crear un Cliente compartido. Mapa {nombre_del_llamador: clave}
    # en vez de una sola clave global, para poder identificar/revocar el
    # acceso de un módulo sin afectar a los demás. {} = deshabilitado (todo
    # X-API-Key recibe 401). Nunca la misma clave que SECRET_KEY/FRONT360_SECRET_KEY.
    SERVICE_API_KEYS: dict[str, str] = {}

    # ── API ───────────────────────────────────────────────────────────
    API_V1_PREFIX: str = "/api/v1"
    PROJECT_NAME: str = "Pit Stop IA"
    ALLOWED_ORIGINS: list[str] = ["http://localhost:3000", "http://localhost:5173"]
    # WHY: base para armar el link del portal público de cotización que se
    # envía al cliente por WhatsApp — configurar el dominio real en prod.
    FRONTEND_URL: str = "http://localhost:3000"

    # ── IA y Agentes ──────────────────────────────────────────────────
    ANTHROPIC_API_KEY: str | None = None
    MINIMAX_API_KEY: str | None = None
    # WHY: por defecto Claude es el proveedor primario y MiniMax solo entra
    # como fallback automático si Claude falla (ver TallerAIAgent.process_request).
    # Este flag permite forzar MiniMax explícitamente para probarlo en un
    # ambiente donde ANTHROPIC_API_KEY sigue configurada — evita tener que
    # apagarla temporalmente solo para validar que MiniMax responde bien.
    # None/no configurada = comportamiento normal (Claude primero).
    AI_FORCE_PROVIDER: Literal["claude", "minimax"] | None = None

    # ── Archivos subidos (fotos de vehículo, firmas de documentos) ─────
    # WHY: disco local en dev; en prod debería migrar a almacenamiento en
    # la nube (CLOUD_PROVIDER ya existe para eso, ver decisiones de las notas de desarrollo).
    UPLOAD_DIR: str = "uploads"
    MAX_UPLOAD_SIZE_MB: int = 5
    # WHY: un video de inventario es un archivo muy distinto a una foto —
    # cap separado (RN pedida por el usuario: máx. 100MB, sin validar duración).
    MAX_VIDEO_SIZE_MB: int = 100

    # ── Integraciones ─────────────────────────────────────────────────
    WHATSAPP_API_TOKEN: str | None = None
    WHATSAPP_PHONE_ID: str | None = None
    N8N_WEBHOOK_URL: str | None = None
    N8N_API_KEY: str | None = None

    # ── Envío de documentos por correo (SMTP genérico) ─────────────────
    # WHY: sin proveedor específico hardcodeado — funciona con cualquier
    # servidor SMTP (Gmail, Outlook, SendGrid SMTP, correo corporativo)
    # según lo que se configure en .env.
    SMTP_HOST: str | None = None
    SMTP_PORT: int = 587
    SMTP_USER: str | None = None
    SMTP_PASSWORD: str | None = None
    SMTP_FROM_EMAIL: str | None = None
    SMTP_FROM_NAME: str = "Pit Stop IA"
    SMTP_USE_TLS: bool = True

    @property
    def is_production(self) -> bool:
        return self.ENV == "prod"


@lru_cache
def get_settings() -> Settings:
    """
    WHY: lru_cache garantiza singleton de settings sin estado global mutable.
         Cada llamada retorna la misma instancia validada.
    """
    return Settings()
