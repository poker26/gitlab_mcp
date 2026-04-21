"""API-key authentication for both FastAPI routes and the mounted MCP app."""
from __future__ import annotations

from typing import Awaitable, Callable

from fastapi import HTTPException, Request, status
from fastapi.security import APIKeyHeader
from fastapi import Depends

from .config import settings

API_KEY_HEADER = "X-API-Key"
_api_key_scheme = APIKeyHeader(name=API_KEY_HEADER, auto_error=False)


async def require_api_key(api_key: str | None = Depends(_api_key_scheme)) -> str:
    """FastAPI dependency: reject requests without a valid X-API-Key header."""
    if not api_key or api_key != settings.mcp_api_key:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing or invalid X-API-Key header",
        )
    return api_key


async def api_key_middleware(
    request: Request,
    call_next: Callable[[Request], Awaitable],
):
    """Starlette middleware that guards /mcp/* endpoints with the same API key.

    Applied selectively in main.py so that /docs, /health, and /openapi.json remain public.
    """
    if request.url.path.startswith("/mcp"):
        key = request.headers.get(API_KEY_HEADER) or _bearer_token(request)
        if key != settings.mcp_api_key:
            from starlette.responses import JSONResponse

            return JSONResponse(
                status_code=status.HTTP_401_UNAUTHORIZED,
                content={"detail": "Missing or invalid API key"},
            )
    return await call_next(request)


def _bearer_token(request: Request) -> str | None:
    auth = request.headers.get("Authorization", "")
    if auth.lower().startswith("bearer "):
        return auth.split(None, 1)[1].strip()
    return None
