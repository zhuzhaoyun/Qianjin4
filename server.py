"""Local entry point for the Qianjin4 enterprise control plane."""

import os

import uvicorn
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

app = FastAPI(redirect_slashes=False, title="Qianjin4 control plane", docs_url=None, redoc_url=None, openapi_url=None)


@app.exception_handler(HTTPException)
async def handle_http_error(request: Request, exc: HTTPException) -> JSONResponse:
    if exc.status_code in (404, 405):
        return JSONResponse({"error": "not_found"}, status_code=404)
    return JSONResponse({"detail": exc.detail}, status_code=exc.status_code, headers=exc.headers)


@app.get("/healthz")
async def health() -> dict[str, str]:
    return {"status": "ok"}


if __name__ == "__main__":
    port = int(os.getenv("PORT", "4310"))
    if not 0 <= port <= 65535:
        raise ValueError("PORT must be between 0 and 65535")
    uvicorn.run(app, host="127.0.0.1", port=port)
