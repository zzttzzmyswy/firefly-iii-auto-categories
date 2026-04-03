from __future__ import annotations

import hashlib
import hmac
import json
import logging
from collections.abc import Awaitable, Callable
from typing import Any

from fastapi import APIRouter, HTTPException, Request

from .config import Settings

log = logging.getLogger(__name__)


def verify_firefly_signature(secret: str, body: bytes, signature_header: str | None) -> bool:
    if not signature_header:
        return False
    timestamp: str | None = None
    sig_hash: str | None = None
    for part in signature_header.split(","):
        part = part.strip()
        if part.startswith("t="):
            timestamp = part[2:]
        elif part.startswith("v1="):
            sig_hash = part[3:].strip()
    if not timestamp or not sig_hash:
        return False
    payload = f"{timestamp}.{body.decode('utf-8')}"
    expected = hmac.new(
        secret.encode("utf-8"),
        payload.encode("utf-8"),
        hashlib.sha3_256,
    ).hexdigest()
    return hmac.compare_digest(expected, sig_hash)


def extract_transaction_group_id(obj: Any) -> str | None:
    if not isinstance(obj, dict):
        return None
    content = obj.get("content")
    if isinstance(content, dict) and content.get("id") is not None:
        return str(content["id"])
    if isinstance(obj.get("id"), (int, str)) and isinstance(obj.get("transactions"), list):
        return str(obj["id"])
    return None


def create_webhook_router(
    settings: Settings,
    on_group_id: Callable[[str, str], Awaitable[None]],
) -> APIRouter:
    router = APIRouter()
    path = settings.webhook_path.strip()
    if not path.startswith("/"):
        path = "/" + path

    @router.post(path)
    async def firefly_webhook(request: Request) -> dict[str, str]:
        body = await request.body()
        sig = request.headers.get("signature") or request.headers.get("Signature")
        if not verify_firefly_signature(settings.webhook_secret, body, sig):
            log.warning("webhook signature invalid or missing")
            raise HTTPException(status_code=401, detail="invalid signature")
        try:
            data = json.loads(body.decode("utf-8") or "{}")
        except json.JSONDecodeError as e:
            raise HTTPException(status_code=400, detail="invalid json") from e
        gid = extract_transaction_group_id(data)
        if not gid:
            log.warning("webhook: could not extract transaction group id: %s", data)
            raise HTTPException(status_code=400, detail="missing transaction group id")
        await on_group_id(gid, "webhook")
        return {"status": "ok", "group_id": gid}

    return router
