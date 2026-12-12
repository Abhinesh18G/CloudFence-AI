"""FastAPI layer with API-key and administrator-key protection.

Local prototype defaults to localhost. Keep it off public networks until TLS,
rate limiting, deployment secrets, and stronger identity management are added.
"""
import os
import secrets
from typing import Annotated, Any, Dict, Optional

from fastapi import Depends, FastAPI, Header, HTTPException, Path, Query, status
from pydantic import BaseModel, Field, StringConstraints

from backend.canonicalizer import CanonicalizationError
from backend.digest_generator import fingerprint
from backend.proxy import CloudFenceProxy
from database import database

MAX_REQUEST_BODY_BYTES = 1_048_576  # 1 MiB; prototype API accepts small JSON requests only.


class RequestSizeLimitMiddleware:
    """Reject oversized request bodies before endpoint processing."""

    def __init__(self, app, max_bytes: int = MAX_REQUEST_BODY_BYTES):
        self.app = app
        self.max_bytes = max_bytes

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        headers = dict(scope.get("headers", []))
        content_length = headers.get(b"content-length")
        if content_length:
            try:
                if int(content_length) > self.max_bytes:
                    await self._reject(send)
                    return
            except ValueError:
                await self._reject(send, status_code=400, detail="Invalid Content-Length header")
                return

        body_parts = []
        total = 0
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            if message["type"] == "http.request":
                chunk = message.get("body", b"")
                total += len(chunk)
                if total > self.max_bytes:
                    await self._reject(send)
                    return
                body_parts.append(message)
                if not message.get("more_body", False):
                    break

        replay_index = 0

        async def replay_receive():
            nonlocal replay_index
            if replay_index < len(body_parts):
                item = body_parts[replay_index]
                replay_index += 1
                return item
            return {"type": "http.request", "body": b"", "more_body": False}

        await self.app(scope, replay_receive, send)

    async def _reject(self, send, status_code: int = 413, detail: str = "Request body too large"):
        import json
        body = json.dumps({"detail": detail}).encode("utf-8")
        await send({
            "type": "http.response.start",
            "status": status_code,
            "headers": [(b"content-type", b"application/json"), (b"content-length", str(len(body)).encode("ascii"))],
        })
        await send({"type": "http.response.body", "body": body})

VERSION = "1.0.0"
app = FastAPI(
    title="CloudFence AI",
    version=VERSION,
    description=(
        "Schema-driven deterministic transaction verification and rollback "
        "protection for cloud-based AI agents (college prototype)."
    ),
)
app.add_middleware(RequestSizeLimitMiddleware, max_bytes=MAX_REQUEST_BODY_BYTES)
proxy = CloudFenceProxy(os.environ.get("CLOUDFENCE_DB"))


class AuthorizeBody(BaseModel):
    agent_id: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=128)]
    request: Dict[str, Any]


class ExecuteBody(BaseModel):
    agent_id: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=128)]
    request: Dict[str, Any]
    authorization: Optional[Dict[str, Any]] = None
    agent_epoch: Optional[int] = Field(default=None, ge=1)


class CanonBody(BaseModel):
    request: Dict[str, Any]


class FailModeBody(BaseModel):
    fail_mode: Optional[str] = None  # null | "lose_response" | "fail_before"
    lookup_down: bool = False


def require_api_key(x_api_key: Optional[str] = Header(default=None, alias="X-API-Key")):
    """Require the configured API key for every non-health endpoint."""
    expected = os.environ.get("CLOUDFENCE_API_KEY")
    if not expected:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="API authentication is not configured",
        )
    if not x_api_key or not secrets.compare_digest(x_api_key, expected):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing or invalid API key",
            headers={"WWW-Authenticate": "ApiKey"},
        )


def require_admin_key(
    x_admin_key: Optional[str] = Header(default=None, alias="X-Admin-Key"),
):
    """Require a separate administrator key in addition to the API key."""
    expected = os.environ.get("CLOUDFENCE_ADMIN_KEY")
    if not expected:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Administrator authentication is not configured",
        )
    if not x_admin_key or not secrets.compare_digest(x_admin_key, expected):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Missing or invalid administrator key",
        )


# All application endpoints except /health require API authentication.
@app.get("/health")
def health():
    return {"status": "ok", "version": VERSION}


@app.post("/canonicalize", dependencies=[Depends(require_api_key)])
def canonicalize_preview(body: CanonBody):
    """Shows the canonical form and SHA-256 digest WITHOUT executing anything."""
    try:
        c = fingerprint(body.request)
    except CanonicalizationError as e:
        raise HTTPException(status_code=422, detail={"code": e.code, "message": e.message})
    return {"canonical_json": c["canonical_json"], "digest": c["digest"], "effect": c["effect"]}


@app.post("/authorize", dependencies=[Depends(require_api_key)])
def authorize(body: AuthorizeBody):
    try:
        return proxy.authorize(body.agent_id, body.request)
    except CanonicalizationError as e:
        raise HTTPException(status_code=422, detail={"code": e.code, "message": e.message})


@app.post("/execute", dependencies=[Depends(require_api_key)])
def execute(body: ExecuteBody):
    return proxy.execute(body.agent_id, body.request, body.authorization, body.agent_epoch)


@app.get("/agents/{agent_id}/epoch", dependencies=[Depends(require_api_key)])
def get_epoch(agent_id: str = Path(min_length=1, max_length=128)):
    return {"agent_id": agent_id, "epoch": proxy.get_epoch(agent_id)}


@app.post(
    "/agents/{agent_id}/restore",
    dependencies=[Depends(require_api_key), Depends(require_admin_key)],
)
def restore(agent_id: str = Path(min_length=1, max_length=128)):
    """Simulates a checkpoint restoration: increments the external execution epoch."""
    return {"agent_id": agent_id, "epoch": proxy.restore_agent(agent_id)}


@app.post(
    "/transactions/{tx_id}/reconcile",
    dependencies=[Depends(require_api_key), Depends(require_admin_key)],
)
def reconcile(tx_id: int = Path(ge=1)):
    return proxy.reconcile(tx_id)


@app.post(
    "/recovery/run",
    dependencies=[Depends(require_api_key), Depends(require_admin_key)],
)
def recovery_run(older_than_seconds: float = Query(default=0, ge=0, le=86400)):
    return proxy.recover(older_than_seconds)


@app.get("/transactions", dependencies=[Depends(require_api_key)])
def transactions():
    return proxy.table("transactions")


@app.get("/attempts", dependencies=[Depends(require_api_key)])
def attempts():
    return proxy.table("attempts")


@app.get("/authorizations", dependencies=[Depends(require_api_key)])
def authorizations():
    return proxy.table("authorizations")


@app.get("/receipts", dependencies=[Depends(require_api_key)])
def receipts():
    return proxy.table("receipts")


@app.get("/stats", dependencies=[Depends(require_api_key)])
def stats():
    return proxy.stats()


@app.post(
    "/admin/fail-mode",
    dependencies=[Depends(require_api_key), Depends(require_admin_key)],
)
def set_fail_mode(body: FailModeBody):
    if body.fail_mode not in (None, "lose_response", "fail_before"):
        raise HTTPException(status_code=422, detail="fail_mode must be null, lose_response or fail_before")
    proxy.cloud.fail_mode = body.fail_mode
    proxy.cloud.lookup_down = body.lookup_down
    return {"fail_mode": proxy.cloud.fail_mode, "lookup_down": proxy.cloud.lookup_down}


@app.post(
    "/admin/reset",
    dependencies=[Depends(require_api_key), Depends(require_admin_key)],
)
def reset():
    database.reset_db(proxy.db_path)
    proxy.cloud.fail_mode = None
    proxy.cloud.lookup_down = False
    return {"status": "database reset"}
