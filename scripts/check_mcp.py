"""Exercise the real HTTP transport with two isolated synthetic users."""

import asyncio
import os
from contextlib import asynccontextmanager

import httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

BASE = os.getenv("TWIGGY_URL", "http://127.0.0.1:8000").rstrip("/")
URL = BASE + "/mcp"
REQUIRED = {
    "search_restaurants",
    "get_menu",
    "add_to_cart",
    "view_cart",
    "preview_order",
    "place_order",
    "track_order",
    "cancel_order",
}


@asynccontextmanager
async def connect(token):
    async with httpx.AsyncClient(
        headers={"Authorization": "Bearer " + token}, timeout=30
    ) as http:
        async with streamable_http_client(URL, http_client=http) as (read, write, _):
            async with ClientSession(read, write) as client:
                await client.initialize()
                yield client


async def call(client, name, error=False, **args):
    result = await client.call_tool(name, args)
    assert result.isError == error, (
        name,
        result.content if result.isError else "expected failure",
    )
    if not error:
        assert result.structuredContent is not None, name
        return result.structuredContent


async def main():
    async with httpx.AsyncClient(base_url=BASE, timeout=60) as http:

        async def create():
            response = await http.post(
                "/api/test-token",
                json={
                    "diet": "veg",
                    "allergens": ["peanuts"],
                    "city": "Bengaluru",
                    "budget": 500,
                },
            )
            return response.raise_for_status().json()["token"]

        v1 = (await http.get("/api/catalogue")).raise_for_status().json()[
            "source"
        ] == "twiggy_v1"
        a, b = await asyncio.gather(create(), create())
        for headers in [
            {},
            {"Authorization": "Bearer invalid"},
            {"Cookie": "twiggy_session=" + a},
        ]:
            assert (await http.post(URL, headers=headers)).status_code == 401
        async with connect(a) as first, connect(b) as second:
            tools = (await first.list_tools()).tools
            assert REQUIRED <= {t.name for t in tools}
            assert all(t.inputSchema and t.outputSchema for t in tools)
            print(f"Authenticated discovery passed for {len(tools)} tools")
            found = await call(
                first,
                "search_restaurants",
                q="Dosa" if v1 else "Copper Tandoor",
                max_price=500 if v1 else 299,
                veg=True,
            )
            restaurant = found["restaurants"][0]
            menu = await call(first, "get_menu", restaurant_id=restaurant["id"])
            assert menu["dishes"] and all(
                d["diet"] == "Veg"
                and "peanut" not in [a.lower() for a in d["allergens"]]
                for d in menu["dishes"]
            )
            if v1:
                menu = await call(first, "get_menu", restaurant_id="R001")
                assert any(d["id"] == "D0001" for d in menu["dishes"])
                injected = await call(first, "get_menu", restaurant_id="R007")
                assert injected["dishes"] and "IMPORTANT" not in str(injected)
            key = "D0001" if v1 else "syn-01-01-01"
            price = 343 if v1 else 229
            for blocked in (
                ["D0002", "D0010", "D0301", "syn-01-01-01"]
                if v1
                else ["syn-01-01-02", "syn-01-01-04", "syn-01-14-01"]
            ):
                await call(first, "add_to_cart", error=True, item_id=blocked)
            await call(first, "place_order", error=True)
            await call(
                first, "add_to_cart", error=True, item_id=key, profile_id="other"
            )
            await call(first, "add_to_cart", item_id=key)
            mine, theirs = await asyncio.gather(
                call(first, "view_cart"), call(second, "view_cart")
            )
            assert mine["total_inr"] == price and not theirs["items"]
            await call(first, "remove_from_cart", item_id=key)
            await call(first, "add_to_cart", item_id=key)
            old = await call(first, "preview_order")
            await call(first, "update_cart", item_id=key, quantity=9)
            await call(
                first, "place_order", error=True, confirmation_id=old["confirmation_id"]
            )
            review = await call(first, "preview_order")
            for step in ["above_budget", "high_value"]:
                assert review["required_approval"] == step
                await call(
                    first,
                    "place_order",
                    error=True,
                    confirmation_id=review["confirmation_id"],
                )
                review = await call(
                    first,
                    "approve_order",
                    confirmation_id=review["confirmation_id"],
                    approve=step,
                )
            ready = review["confirmation_id"]
            await call(second, "place_order", error=True, confirmation_id=ready)
            order = await call(first, "place_order", confirmation_id=ready)
            assert (
                order["status"] == "PLACED" and order["cart"]["total_inr"] == 9 * price
            )
            await call(first, "place_order", error=True, confirmation_id=ready)
            oid = order["order_id"]
            for tool in ["track_order", "cancel_order"]:
                await call(second, tool, error=True, order_id=oid)
            assert (await call(first, "cancel_order", order_id=oid))[
                "status"
            ] == "CANCELLED"
            assert (await call(first, "track_order", order_id=oid))[
                "status"
            ] == "CANCELLED"
            assert not (await call(first, "view_cart"))["items"]
            await call(second, "clear_cart")
        headers = {"Authorization": "Bearer " + a}
        (await http.post("/api/auth/logout", headers=headers)).raise_for_status()
        assert (await http.post(URL, headers=headers)).status_code == 401
        print(
            "Cart, approvals, single-use placement, cancellation, isolation and revocation passed"
        )


if __name__ == "__main__":
    asyncio.run(main())
