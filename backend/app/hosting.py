"""Adapt Vercel's named /api/:path* rewrite to strict FastAPI query models."""

import os
from urllib.parse import unquote_plus

from . import db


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


class ReleaseConnections:
    """Give the database connections back when the last running request ends.

    Serverless copies are frozen between requests. Connections they kept would
    stay open and lock every other copy out of the database. Within a request,
    including the tool calls a chat makes in process, connections are reused.
    """

    def __init__(self, app):
        self.app = app
        self.running = 0

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or os.getenv("TWIGGY_LOCAL_TRANSPORT") != "1":
            return await self.app(scope, receive, send)

        async def respond(message):
            last = message["type"] == "http.response.body" and not message.get(
                "more_body"
            )
            if last and self.running == 1:
                # The copy may be frozen as soon as the response is complete.
                db.release()
            await send(message)

        self.running += 1
        try:
            await self.app(scope, receive, respond)
        finally:
            self.running -= 1
            if not self.running:
                db.release()
