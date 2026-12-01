"""
tests/unit/test_core_config.py

WHY: Verifica que la configuración carga correctamente con valores default
      y que las propiedades calculadas (is_production) funcionan.
"""

from __future__ import annotations

from src.core.config import Settings


def test_settings_default_values():
    settings = Settings()
    assert settings.ENV == "dev"
    assert settings.LOG_LEVEL == "INFO"
    assert settings.ALGORITHM == "HS256"
    assert settings.ACCESS_TOKEN_EXPIRE_MINUTES == 60


def test_settings_is_production_false_in_dev():
    settings = Settings(ENV="dev")
    assert settings.is_production is False


def test_settings_is_production_true_in_prod():
    settings = Settings(ENV="prod")
    assert settings.is_production is True


def test_settings_custom_env():
    settings = Settings(
        ENV="staging",
        DATABASE_URL="postgresql+asyncpg://custom:pass@host/db",
        SECRET_KEY="test-key",
    )
    assert settings.ENV == "staging"
    assert "custom:pass@host" in settings.DATABASE_URL
    assert settings.SECRET_KEY == "test-key"
