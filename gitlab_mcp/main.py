"""Entry point: single ASGI app serving FastAPI REST + mounted FastMCP HTTP transport."""
from __future__ import annotations

import logging

import uvicorn
from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from . import __version__
from .auth import api_key_middleware
from .client import ToolError
from .config import settings
from .mcp_server import mcp
from .rest_api import public_router, router as rest_router

logging.basicConfig(
    level=settings.log_level.upper(),
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
logger = logging.getLogger("gitlab_mcp")


def create_app() -> FastAPI:
    # FastMCP exposes a streamable-HTTP ASGI sub-app. Its lifespan must be
    # propagated to the parent FastAPI app or tool streaming will break.
    mcp_app = mcp.http_app(path="/")

    app = FastAPI(
        title="GitLab MCP",
        version=__version__,
        description=(
            "GitLab MCP server with a parallel REST API.\n\n"
            "- `/mcp` — MCP streamable HTTP endpoint (send `X-API-Key` or `Authorization: Bearer <key>`).\n"
            "- `/api/v1/*` — REST mirror of common operations (send `X-API-Key`).\n"
            "- `/health` — unauthenticated liveness probe.\n"
        ),
        lifespan=mcp_app.lifespan,
    )

    # Auth middleware: protects /mcp path. REST uses FastAPI Depends.
    app.add_middleware(BaseHTTPMiddleware, dispatch=api_key_middleware)

    # Routes
    app.include_router(public_router)  # /health (no auth)
    app.include_router(rest_router, prefix="/api/v1")  # REST (auth via Depends)
    app.mount("/mcp", mcp_app)  # MCP transport (auth via middleware)

    @app.exception_handler(ToolError)
    async def _handle_tool_error(request: Request, exc: ToolError):
        return JSONResponse(
            status_code=status.HTTP_502_BAD_GATEWAY,
            content={"detail": str(exc)},
        )

    logger.info(
        "gitlab-mcp v%s starting on %s:%s, target=%s",
        __version__,
        settings.server_host,
        settings.server_port,
        settings.gitlab_url,
    )
    return app


app = create_app()


def run() -> None:
    uvicorn.run(
        "gitlab_mcp.main:app",
        host=settings.server_host,
        port=settings.server_port,
        log_level=settings.log_level.lower(),
        reload=False,
    )


if __name__ == "__main__":
    run()
