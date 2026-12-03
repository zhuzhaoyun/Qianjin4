# SPDX-License-Identifier: Apache-2.0
"""Local entry point and FastAPI application factory for the Qianjin4 enterprise control plane."""

from __future__ import annotations

import os

import httpx
import uvicorn
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

from market.config import MarketSettings
from market.public_catalog import PublicCatalogService
from market.router import create_market_router
from market.seed import seed_builtin_enterprise_packages
from market.storage import MarketStore


def create_app(
    settings: MarketSettings | None = None,
    *,
    http_client: httpx.AsyncClient | None = None,
) -> FastAPI:
    cfg = settings or MarketSettings()
    store = MarketStore(cfg.data_dir, max_tarball_bytes=cfg.max_tarball_bytes)
    if cfg.seed_builtin_packages:
        seed_builtin_enterprise_packages(store)
    public_service = PublicCatalogService(cfg, store, http_client=http_client)

    application = FastAPI(
        redirect_slashes=False,
        title="Qianjin4 control plane",
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
    )
    application.state.market_settings = cfg
    application.state.market_store = store
    application.state.public_catalog = public_service

    @application.exception_handler(HTTPException)
    async def handle_http_error(request: Request, exc: HTTPException) -> JSONResponse:
        if exc.status_code in (404, 405) and not request.url.path.startswith(("/api/v1/", "/registry/")):
            return JSONResponse({"error": "not_found"}, status_code=404)
        return JSONResponse({"detail": exc.detail}, status_code=exc.status_code, headers=exc.headers)

    @application.get("/healthz")
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    application.include_router(create_market_router(cfg, store, public_service))
    return application


app = create_app()


def serve() -> None:
    port = int(os.getenv("PORT", "4310"))
    if not 0 <= port <= 65535:
        raise ValueError("PORT must be between 0 and 65535")
    uvicorn.run(app, host="127.0.0.1", port=port)


if __name__ == "__main__":
    serve()
