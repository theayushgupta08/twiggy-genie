"""Adapt Vercel's named /api/:path* rewrite to strict FastAPI query models."""

import os
from urllib.parse import unquote_plus


class RewriteQuery:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if (
            scope["type"] == "http"
            and os.getenv("TWIGGY_LOCAL_TRANSPORT") == "1"
            and scope["path"].startswith("/api/")
        ):
            # The ASGI path already contains the route. Strip only the routing
            # key and preserve repeated filters, encoding and validation.
            fields = scope.get("query_string", b"").split(b"&")
            query = b"&".join(
                field
                for field in fields
                if unquote_plus(field.partition(b"=")[0].decode("latin1")) != "path"
            )
            scope = {**scope, "query_string": query}
        await self.app(scope, receive, send)
