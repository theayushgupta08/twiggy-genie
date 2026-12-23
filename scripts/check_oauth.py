"""Connect the way ChatGPT and Claude do, with the official SDK's OAuth client."""

import asyncio
import os
from urllib.parse import parse_qs, urlsplit

import httpx
from mcp import ClientSession
from mcp.client.auth import OAuthClientProvider
from mcp.client.streamable_http import streamable_http_client
from mcp.shared.auth import OAuthClientMetadata

BASE = os.getenv("TWIGGY_URL", "http://127.0.0.1:8000").rstrip("/")
WEB = {"X-Twiggy": "web"}


class Memory:
    tokens = client = None

    async def get_tokens(self):
        return self.tokens

    async def set_tokens(self, tokens):
        self.tokens = tokens

    async def get_client_info(self):
        return self.client

    async def set_client_info(self, info):
        self.client = info


async def main():
    answer = {}

    async def visit(url):
        """Stand in for the person who signs in and presses Allow."""
        asked = {k: v[0] for k, v in parse_qs(urlsplit(url).query).items()}
        async with httpx.AsyncClient(base_url=BASE, timeout=60) as http:
            shown = await http.get("/api/oauth/request", params=asked)
            assert shown.raise_for_status().json()["name"] == "Twiggy check"
            signed = await http.post("/api/auth/demo", headers=WEB)
            cookie = signed.raise_for_status().headers["set-cookie"].split(";")[0]
            allowed = await http.post(
                "/api/oauth/approve", json=asked, headers={**WEB, "Cookie": cookie}
            )
            answer.update(
                parse_qs(urlsplit(allowed.raise_for_status().json()["redirect"]).query)
            )

    async def callback():
        return answer["code"][0], answer["state"][0]

    store = Memory()
    auth = OAuthClientProvider(
        server_url=BASE + "/mcp",
        client_metadata=OAuthClientMetadata(
            client_name="Twiggy check",
            redirect_uris=["https://chatgpt.com/connector/oauth/check"],
            grant_types=["authorization_code", "refresh_token"],
            response_types=["code"],
            token_endpoint_auth_method="none",
        ),
        storage=store,
        redirect_handler=visit,
        callback_handler=callback,
    )
    async with httpx.AsyncClient(auth=auth, timeout=60) as http:
        async with streamable_http_client(BASE + "/mcp", http_client=http) as (r, w, _):
            async with ClientSession(r, w) as client:
                await client.initialize()
                assert len((await client.list_tools()).tools) == 14
                found = await client.call_tool("search_restaurants", {"limit": 1})
                assert not found.isError and found.structuredContent["total"]
    assert store.tokens.access_token.startswith("tgo_")
    print("OAuth discovery, registration, sign-in and a tool call passed")


asyncio.run(main())
