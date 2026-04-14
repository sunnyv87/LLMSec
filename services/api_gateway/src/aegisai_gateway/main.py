"""API Gateway entrypoint — tenant-aware reverse proxy to all services."""

from __future__ import annotations

import httpx
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse, Response

from aegisai_core.auth import require_tenant_context
from aegisai_core.config import settings
from aegisai_core.errors import AegisError
from aegisai_core.logging import configure_logging, get_logger

log = get_logger(__name__)


def _pick_upstream(path: str) -> str | None:
    # Very simple path-prefix routing; Envoy does this with much more nuance in prod.
    if path.startswith("/v1/scans"):
        return settings.url_scanner
    if path.startswith("/v1/attacks"):
        return settings.url_attack
    if path.startswith("/v1/evals"):
        return settings.url_eval
    if path.startswith("/v1/campaigns"):
        return settings.url_orchestrator
    if path.startswith("/v1/findings"):
        return settings.url_findings
    if path.startswith("/v1/score"):
        return settings.url_risk
    return None


app = FastAPI(title="AegisAI API Gateway", version="2026.4.0")


@app.on_event("startup")
async def _startup() -> None:
    configure_logging("api-gateway")
    app.state.client = httpx.AsyncClient(timeout=30)


@app.on_event("shutdown")
async def _shutdown() -> None:
    await app.state.client.aclose()


@app.exception_handler(AegisError)
async def aegis_error_handler(_request, exc: AegisError):
    return JSONResponse(
        status_code=exc.status,
        content={"code": exc.code, "message": str(exc), "details": exc.details},
    )


@app.get("/healthz")
async def healthz() -> dict[str, str]:
    return {"status": "ok", "service": "gateway"}


@app.api_route(
    "/{path:path}",
    methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    include_in_schema=False,
)
async def proxy(path: str, request: Request) -> Response:
    # Enforce auth at the edge.
    await require_tenant_context(request.headers.get("authorization"))

    upstream = _pick_upstream("/" + path)
    if upstream is None:
        raise HTTPException(status_code=404, detail=f"no route for /{path}")

    url = f"{upstream}/{path}"
    body = await request.body()
    headers = {k: v for k, v in request.headers.items() if k.lower() != "host"}
    client: httpx.AsyncClient = request.app.state.client
    resp = await client.request(request.method, url, content=body, headers=headers)
    log.info("gateway.proxy", method=request.method, path=path, upstream=upstream, status=resp.status_code)
    return Response(
        content=resp.content,
        status_code=resp.status_code,
        headers={k: v for k, v in resp.headers.items() if k.lower() not in ("content-length", "transfer-encoding")},
        media_type=resp.headers.get("content-type"),
    )
