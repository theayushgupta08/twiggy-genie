"""Bounded, per-worker throttling and non-identifying API diagnostics."""

from collections import OrderedDict
import json
import logging
import os
import threading
from time import monotonic
from uuid import uuid4
from starlette.requests import Request
from starlette.responses import JSONResponse

logger = logging.getLogger("twiggy.requests")
logger.setLevel(logging.INFO)


class Windows:
    def __init__(self):
        self.counts = OrderedDict()
        self.lock = threading.Lock()

    def accept(self, key, limit, now):
        with self.lock:
            since, n = self.counts.pop(key, (now, 0))
            if now - since >= 60:
                since, n = now, 0
            self.counts[key] = (since, n + 1)
            if len(self.counts) > 4096:
                self.counts.popitem(last=False)
            return n < limit


class Diagnostics:
    def __init__(self, app):
        self.app = app
        self.windows = Windows()

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        started = monotonic()
        rid = uuid4().hex
        request = Request(scope)
        status = 500

        async def respond(message):
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
                message.setdefault("headers", []).append(
                    (b"x-request-id", rid.encode())
                )
                if scope["path"] != "/api/catalogue":
                    message["headers"] = [
                        (k, v)
                        for k, v in message["headers"]
                        if k.lower() != b"cache-control"
                    ]
                    message["headers"].append((b"cache-control", b"private, no-store"))
            await send(message)

        try:
            path = scope["path"]
            if os.getenv("VERCEL_ENV") and scope["method"] == "POST":
                client = request.headers.get("x-vercel-forwarded-for") or (
                    request.client.host if request.client else "unknown"
                )
                if path.startswith(("/api/auth/", "/api/account/")):
                    bucket, limit = "auth", 20
                elif path in ("/api/test-token", "/api/eval/token"):
                    bucket, limit = "test-token", 60
                elif path == "/api/chat":
                    bucket, limit = "chat", 45
                else:
                    bucket, limit = "other", 300
                if not self.windows.accept((client, bucket), limit, started):
                    return await JSONResponse(
                        {"detail": "Too many requests. Please wait a minute."},
                        429,
                        headers={"Retry-After": "60"},
                    )(scope, receive, respond)
            await self.app(scope, receive, respond)
        finally:
            # Never log raw paths, queries, auth headers, profile or chat content.
            logger.info(
                json.dumps(
                    dict(
                        request_id=rid,
                        route=getattr(scope.get("route"), "path", "unmatched"),
                        method=scope["method"],
                        status=status,
                        elapsed_ms=round((monotonic() - started) * 1000),
                    )
                )
            )
