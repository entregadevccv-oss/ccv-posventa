"""
src/middleware/logging.py

WHY: Middleware que agrega request_id a cada petición y loguea
      método, path, status code y duración.
      Facilita trazabilidad en logs y debugging de errores.

Responsabilidad única: logging estructurado de requests HTTP.
NO hace: autenticación, rate limiting, modificación de respuestas.
"""

from __future__ import annotations

import logging
import time
import uuid

from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware

logger = logging.getLogger("api.access")


class RequestLoggingMiddleware(BaseHTTPMiddleware):
    """
    NOTE: Agrega X-Request-ID a cada request y lo loguea al completar.
          En producción, usar JSON logging para integración con sistemas
          de agregación como CloudWatch, Datadog o Grafana Loki.
    """

    async def dispatch(self, request: Request, call_next):
        request_id = request.headers.get("X-Request-ID", str(uuid.uuid4()))
        request.state.request_id = request_id

        start_time = time.time()
        response = await call_next(request)
        duration = (time.time() - start_time) * 1000

        response.headers["X-Request-ID"] = request_id

        logger.info(
            "request_completed",
            extra={
                "request_id": request_id,
                "method": request.method,
                "path": request.url.path,
                "status_code": response.status_code,
                "duration_ms": round(duration, 2),
            },
        )

        return response
