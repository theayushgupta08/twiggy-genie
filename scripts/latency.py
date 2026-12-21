"""Time public menu and a single isolated chat preview. Never place an order."""

import os
import json
from time import perf_counter
import httpx

with httpx.Client(
    base_url=os.getenv("TWIGGY_URL", "http://127.0.0.1:8000"), timeout=100
) as c:
    for i in range(3):
        start = perf_counter()
        r = c.get("/api/catalogue?city=Bengaluru").raise_for_status()
        print(
            "menu ms",
            round(1000 * (perf_counter() - start)),
            r.headers.get("x-vercel-cache"),
            r.headers.get("x-vercel-id", "").split("::")[:2],
            flush=True,
        )
    p = {"city": "Bengaluru", "diet": "veg", "allergens": ["peanut"], "budget": 500}
    token = c.post("/api/eval/token", json=p).raise_for_status().json()["token"]
    c.headers["Authorization"] = "Bearer " + token
    start = perf_counter()
    first = True
    with c.stream(
        "POST",
        "/api/chat",
        json={
            "message": "Order spicy vegetarian food under ₹300 within 30 minutes without peanuts"
        },
    ) as r:
        r.raise_for_status()
        for line in r.iter_lines():
            if not line.startswith("data: "):
                continue
            event = json.loads(line[6:])
            ms = round(1000 * (perf_counter() - start))
            if first:
                print("first event ms", ms, flush=True)
                first = False
            if "turn" in event:
                t = event["turn"]
                print(
                    "total ms",
                    ms,
                    "server ms",
                    t["ms"],
                    t["usage"],
                    t["tools"],
                    t["answer"],
                )
                assert t["pending"] and not t["order_id"]
    c.post("/api/auth/logout").raise_for_status()
