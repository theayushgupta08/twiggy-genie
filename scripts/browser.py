"""Responsive UI smoke test. Use a fresh demo and never place an order."""

import os
import json
from pathlib import Path
from shutil import which
from playwright.sync_api import expect, sync_playwright

base = os.environ.get("TWIGGY_URL", "http://localhost:5173").rstrip("/")
with sync_playwright() as runtime:
    browser = runtime.chromium.launch(
        executable_path=which("google-chrome") or which("chromium")
    )
    page = browser.new_page(viewport={"width": 375, "height": 820})
    expect.set_options(timeout=60000)
    page.set_default_timeout(60000)
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))

    def button(name):
        return page.get_by_role("button", name=name, exact=True)

    def check_width():
        for width in (320, 1280, 375):
            page.set_viewport_size({"width": width, "height": 820})
            assert page.evaluate("document.documentElement.scrollWidth") <= width

    page.goto(base + "/orders")
    expect(page.get_by_role("dialog")).to_be_visible()
    expect(button("Try a demo account")).to_be_visible()
    # A click before the session check returns must still lead to the menu.
    page.route(
        "**/api/profile",
        lambda route: (page.wait_for_timeout(1500), route.continue_()),
        times=1,
    )
    page.goto(base + "/", wait_until="commit")
    button("Browse the menu").click()
    button("Try a demo account").click()
    expect(button("Profile")).to_be_visible()
    expect(page).to_have_url(base + "/menu")
    page.get_by_label("Search dishes or restaurants").fill("Jain Paneer Kadhai")
    page.route(
        "**/api/cart/items",
        lambda route: route.fulfill(status=500, json={"detail": "Traceback PRIVATE"}),
        times=1,
    )
    page.get_by_role("button", name="Add Jain Paneer Kadhai").first.click()
    expect(page.locator(".basket [role=alert]")).to_contain_text("try again")
    expect(page.locator("body")).not_to_contain_text("PRIVATE")
    button("Close cart").click()
    page.locator("body").click(position={"x": 3, "y": 3})
    page.keyboard.press("Space")
    page.keyboard.press("Space")
    expect(page.get_by_label("Message Genie")).to_be_visible()
    print("Protected navigation, exception masking and Genie shortcut passed")
    page.get_by_label("Message Genie").fill("Order a vegetarian pizza")
    button("Send message").click()
    expect(button("Review my order")).to_be_visible()
    expect(button("Place order")).to_have_count(0)
    reply = page.locator(".theirs").last
    for name in ("Copy reply", "Edit my message"):
        expect(reply.get_by_role("button", name=name)).to_be_visible()
    # Shoppers see what happened, never tool names or the model.
    expect(reply.locator(".steps")).to_contain_text("Added to your cart")
    expect(page.locator(".transcript")).not_to_contain_text("add_to_cart")
    expect(page.locator(".transcript")).not_to_contain_text("Understood by")
    # The page itself must not scroll away from the message box.
    assert page.evaluate(
        "document.documentElement.scrollHeight <= innerHeight && scrollY === 0"
    )
    button("Add something else").click()
    expect(page.locator(".theirs").last).to_contain_text("What else")
    expect(button("Place order")).to_have_count(0)
    page.get_by_label("Message Genie").fill("Review my order")
    button("Send message").click()
    address = page.locator(".conversation .addressBox input")
    expect(address).to_be_visible()
    expect(button("Place order")).to_have_count(0)
    address.fill("   ")
    expect(button("Save and review")).to_be_disabled()
    address.fill("42 Fictional Lane")
    button("Save and review").click()
    expect(button("Place order")).to_be_visible()
    expect(page.locator(".deliveryTo")).to_contain_text("42 Fictional Lane")
    check_width()
    print("Preview fits three widths")
    page.goto(base + "/dashboard")
    expect(page).to_have_url(base + "/menu")
    expect(page.get_by_role("heading", name="Menu in")).to_be_visible()
    expect(page.get_by_text("Dashboard")).to_have_count(0)
    page.get_by_role("link", name="Twiggy Genie").click()
    expect(page).to_have_url(base + "/")
    button("Browse the menu").click()
    expect(page).to_have_url(base + "/menu")
    button("Ask Genie").click()
    expect(page).to_have_url(base + "/genie")
    button("Chats").click()
    page.locator(".threads button[title]").first.click()
    expect(button("Place order")).to_be_visible()
    # An assistant such as ChatGPT sends the person here to sign in and allow it.
    back = "https://chatgpt.com/connector/oauth/check"
    client = page.request.post(
        base + "/api/oauth/register",
        data={"client_name": "ChatGPT", "redirect_uris": [back]},
    ).json()["client_id"]
    ask = "&".join(
        [
            "response_type=code",
            "client_id=" + client,
            "redirect_uri=" + back.replace(":", "%3A").replace("/", "%2F"),
            "code_challenge=" + "a" * 43,
            "code_challenge_method=S256",
            "state=kept",
        ]
    )
    visitor = browser.new_context().new_page()
    visitor.route(back + "**", lambda route: route.fulfill(body="Back in ChatGPT"))
    visitor.goto(base + "/connect?" + ask)
    expect(visitor.get_by_text("chatgpt.com")).to_be_visible()
    expect(visitor.get_by_role("button", name="Allow", exact=True)).to_have_count(0)
    visitor.get_by_role("button", name="Try a demo account").click()
    visitor.get_by_role("button", name="Allow", exact=True).click()
    visitor.wait_for_url(back + "**")
    assert "code=" in visitor.url and "state=kept" in visitor.url
    visitor.goto(base + "/connect?" + ask)
    visitor.get_by_role("button", name="Don’t allow").click()
    visitor.wait_for_url(back + "**")
    assert "error=access_denied" in visitor.url and "code=" not in visitor.url
    visitor.goto(base + "/connect?" + ask.replace("chatgpt.com", "evil.example"))
    expect(visitor.get_by_text("This link doesn’t work")).to_be_visible()
    visitor.close()
    print("Assistant sign-in, refusal and unknown redirects passed")
    page.goto(base + "/developers")
    expect(page.get_by_text("14 of 14 tools")).to_be_visible()
    button("Ask Genie").click()
    widget = page.locator("twiggy-genie")
    widget.get_by_placeholder("Message Genie").fill("view cart")
    widget.get_by_role("button", name="Send").click()
    expect(widget.get_by_role("log")).to_contain_text("₹")
    widget.get_by_role("button", name="Close", exact=True).click()
    print("The widget reads the same signed-in cart")
    page.get_by_label("Find tools").fill("place_order")
    page.locator("summary", has_text="place_order").click()
    expect(page.get_by_text("Input", exact=True)).to_be_visible()
    button("Generate test token").click()
    expect(button("Revoke token")).to_be_visible()
    check_width()
    button("Revoke token").click()
    expect(page.get_by_text("Token revoked.")).to_be_visible()
    page.goto(base + "/")
    expect(button("Profile")).to_be_visible()
    button("Profile").click()
    larger = page.get_by_role("switch", name="Larger text")
    larger.click()
    expect(larger).to_be_checked()
    assert page.evaluate("document.documentElement.dataset.reading") == "yes"
    larger.click()
    expect(page.get_by_text("Technical details in chat")).to_have_count(0)
    button("Close").click()
    print("Token lifecycle preserved browser session")
    page.goto(base + "/evaluations")
    expect(button("Assessment · 40")).to_have_count(1)
    expect(page.get_by_text("40 matching cases")).to_be_visible()
    button("Live site sample").click()
    expect(page.get_by_text("5 matching cases")).to_be_visible()
    button("Failures only").click()
    report = json.loads(
        (
            Path(__file__).resolve().parents[1] / "frontend/public/sample.json"
        ).read_text()
    )
    failures = sum(not item["success"] for item in report["results"])
    expect(page.get_by_text(f"{failures} matching cases")).to_be_visible()
    button("Full suite").click()
    expect(page.get_by_text("200 matching cases")).to_be_visible()
    page.get_by_label("Category").select_option("Injection")
    expect(page.get_by_text("18 matching cases")).to_be_visible()
    page.locator("summary").first.click()
    check_width()
    assert not errors, errors
    print("Reports load, filter and expand without page errors")
    browser.close()
