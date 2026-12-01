"""
tests/integration/test_api_health.py

WHY: Verifica que el health check de la API responde correctamente.
      Test de integración mínimo que confirma que la app arranca.
"""

from __future__ import annotations

import pytest
from httpx import AsyncClient


@pytest.mark.integration
@pytest.mark.asyncio
async def test_health_check_returns_ok(test_client: AsyncClient):
    response = await test_client.get("/api/v1/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert "environment" in data
