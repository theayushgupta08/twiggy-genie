"""Responsive UI smoke test. Use a fresh demo and never place an order."""

import os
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

    page.goto(base + "/")
    button("Sign in").click()
    button("Try a demo account").click()
    expect(button("Profile")).to_be_visible()
    page.get_by_label("Message Genie").fill("Order a vegetarian pizza")
    button("Send message").click()
    expect(button("Review my order")).to_be_visible()
    expect(button("Place order")).to_have_count(0)
    button("Review my order").click()
    expect(button("Place order")).to_be_visible()
    check_width()
    print("Preview fits three widths")
    page.goto(base + "/developers")
    expect(page.get_by_text("14 of 14 tools")).to_be_visible()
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
    print("Token lifecycle preserved browser session")
    page.goto(base + "/evaluations")
    button("Live site sample").click()
    expect(page.get_by_text("5 matching cases")).to_be_visible()
    button("Failures only").click()
    expect(page.get_by_text("0 matching cases")).to_be_visible()
    button("Full suite").click()
    expect(page.get_by_text("200 matching cases")).to_be_visible()
    page.get_by_label("Category").select_option("Injection")
    expect(page.get_by_text("18 matching cases")).to_be_visible()
    page.locator("summary").first.click()
    check_width()
    assert not errors, errors
    print("Reports load, filter and expand without page errors")
    browser.close()
