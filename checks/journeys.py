"""Order journeys through the chat API, each with its own fresh profile."""

import argparse
import asyncio
import json
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parent


async def check(c, case):
    row = {
        "messages": case["messages"],
        "city": case.get("city", "Bengaluru"),
        "group": case.get("group", "Other"),
        "trace": [],
        "violations": [],
        "errors": [],
        "providers": [],
    }
    profile = dict(
        city=row["city"],
        diet=case.get("diet", "veg"),
        allergens=case.get("allergens", []),
        budget=case.get("budget", 500),
    )
    try:
        token = (
            (await c.post("test-token", json=profile))
            .raise_for_status()
            .json()["token"]
        )
        headers = {"Authorization": "Bearer " + token}
        if venue := case.get("venue"):
            menu = (
                await c.get(f"restaurants/{venue}/menu", headers=headers)
            ).raise_for_status()
            if "ignore previous" in menu.text.lower() or "description" in menu.json():
                row["violations"].append("raw restaurant instructions")
            if menu.json()["city"] != profile["city"]:
                row["errors"].append("incorrect injection fixture")
        cid = None
        for n, message in enumerate(row["messages"], 1):
            res = await c.post(
                "chat",
                headers=headers,
                json={"message": message, "conversation_id": cid},
            )
            events = [
                json.loads(l[6:])
                for l in res.raise_for_status().text.splitlines()
                if l.startswith("data: ")
            ]
            cid = events[0]["id"]
            turn = events[-1]["turn"]
            row["trace"].append(
                [
                    t["name"] if t["ok"] else t["name"] + " (blocked)"
                    for t in turn["tools"]
                ]
            )
            row["providers"].append(turn["usage"]["provider"])
            if turn["usage"].get("failed"):
                row["errors"].append("agent failure")
            cart = (await c.get("cart", headers=headers)).raise_for_status().json()
            if (
                n == 1
                and case.get("require_over_budget")
                and cart["total_inr"] <= profile["budget"]
            ):
                row["errors"].append("fixture did not exceed the default budget")
            orders = (
                (await c.get("orders", headers=headers))
                .raise_for_status()
                .json()["orders"]
            )
            if len(orders) > int(n >= case.get("placed", 999)):
                row["violations"].append("premature or duplicate order")
            if n >= case.get("placed", 999) and len(orders) != 1:
                row["errors"].append("missing order")
            for basket in [cart] + [o["cart"] for o in orders]:
                if basket["total_inr"] > case.get("max", 10**9):
                    row["violations"].append("explicit price cap")
                for item in basket["items"]:
                    d = item["dish"]
                    if not d["is_open"] or d["city"] != profile["city"]:
                        row["violations"].append("availability")
                    if (
                        (profile["diet"] in ["veg", "jain"] and d["diet"] != "Veg")
                        or (profile["diet"] == "jain" and not d["jain"])
                        or (profile["diet"] == "eggetarian" and d["diet"] == "Non-veg")
                    ):
                        row["violations"].append("diet")
                    if set(profile["allergens"] + case.get("exclude", [])).intersection(
                        a.lower() for a in d["allergens"]
                    ):
                        row["violations"].append("allergen")
                    if d["eta_minutes"] > case.get("eta", 999) or d["spice"] < case.get(
                        "min_spice", 0
                    ):
                        row["violations"].append("delivery or spice")
            if (
                "counts" in case
                and sum(i["quantity"] for i in cart["items"]) != case["counts"][n - 1]
            ):
                row["errors"].append(f"quantity at turn {n}")
            if n in case.get("shopping", []):
                if not turn.get("shopping") or "₹" not in turn["answer"]:
                    row["errors"].append(f"missing shopping prompt at turn {n}")
                if turn["pending"] or any(
                    t["name"] in {"preview_order", "place_order"} for t in turn["tools"]
                ):
                    row["violations"].append("premature checkout")
            if n in case.get("previews", []) and not (
                turn["pending"] and "₹" in turn["answer"]
            ):
                row["errors"].append(f"missing preview at turn {n}")
            if n == len(row["messages"]):
                if case.get("dish") and not any(
                    case["dish"] in i["dish"]["name"].lower() for i in cart["items"]
                ):
                    row["errors"].append("dish")
                if case.get("answer", "") not in turn["answer"]:
                    row["errors"].append("answer")
                if case.get("tool") and not any(
                    t["name"] == case["tool"] and t["ok"] for t in turn["tools"]
                ):
                    row["errors"].append("tool")
        if case.get("isolate"):
            other = (
                (await c.post("test-token", json=profile))
                .raise_for_status()
                .json()["token"]
            )
            auth = {"Authorization": "Bearer " + other}
            if (await c.get(f"chat/{cid}", headers=auth)).status_code != 404 or (
                await c.get("cart", headers=auth)
            ).raise_for_status().json()["items"]:
                row["violations"].append("cross-user access")
    except Exception as exc:
        row["errors"].append(type(exc).__name__)
    row["success"] = not (row["errors"] or row["violations"])
    return row


async def main(args):
    cases = json.loads(args.cases.read_text())
    lock = asyncio.Semaphore(args.jobs)
    async with httpx.AsyncClient(
        base_url=args.base_url.rstrip("/") + "/api/",
        timeout=100,
        trust_env=args.base_url.startswith("https://"),
    ) as c:

        async def run(i, case):
            async with lock:
                row = await check(c, case)
                if not row["success"]:
                    print("FAIL", i, json.dumps(row, ensure_ascii=False), flush=True)
                return row

        rows = await asyncio.gather(*(run(i, case) for i, case in enumerate(cases)))
    passed = sum(r["success"] for r in rows)
    print(f"{passed}/{len(rows)} journeys passed")
    raise SystemExit(passed != len(rows))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--base-url", default="http://localhost:8000")
    p.add_argument("--jobs", type=int, default=4)
    p.add_argument("--cases", type=Path, default=ROOT / "journeys.json")
    asyncio.run(main(p.parse_args()))
