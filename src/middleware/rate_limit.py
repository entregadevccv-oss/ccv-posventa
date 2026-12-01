"""
src/middleware/rate_limit.py

WHY: Rate limiting simple en memoria para proteger endpoints sensibles (login, register).
     Limita intentos por IP para prevenir brute-force sin depender de Redis externo.

NOTE: En producción con múltiples workers, usar Redis o almacenamiento compartido.
      Para un solo worker (dev/Hostinger pequeño) esto es suficiente.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timedelta
from typing import Annotated

from fastapi import Depends, HTTPException, Request, status


class RateLimiter:
    """
    WHY: Rate limiter basado en IP con ventana deslizante en memoria.
         Sin dependencias externas, ideal para dev y producción pequeña.
    """

    def __init__(self, max_requests: int = 5, window_seconds: int = 60):
        self.max_requests = max_requests
        self.window = timedelta(seconds=window_seconds)
        self._attempts: dict[str, list[datetime]] = defaultdict(list)

    def _get_client_ip(self, request: Request) -> str:
        """Extraer IP real del cliente considerando proxies."""
        forwarded = request.headers.get("X-Forwarded-For")
        if forwarded:
            return forwarded.split(",")[0].strip()
        client = getattr(request, "client", None)
        return client.host if client else "unknown"

    def is_rate_limited(self, client_ip: str) -> bool:
        """Verificar si una IP excedió el límite. Si no, registrar intento."""
        now = datetime.now()
        self._attempts[client_ip] = [
            t for t in self._attempts[client_ip]
            if now - t < self.window
        ]
        if len(self._attempts[client_ip]) >= self.max_requests:
            return True
        self._attempts[client_ip].append(now)
        return False

    def __call__(self, request: Request) -> None:
        """Usar como dependencia de FastAPI."""
        ip = self._get_client_ip(request)
        if self.is_rate_limited(ip):
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=f"Demasiados intentos. Esperá {self.window.seconds} segundos.",
            )


# ── Limitadores predefinidos ─────────────────────────────────────────────

login_limiter = RateLimiter(max_requests=5, window_seconds=60)   # 5 intentos/min


def get_login_rate_limit(
    request: Request,
) -> None:
    """Dependencia para endpoints de login."""
    login_limiter(request)
