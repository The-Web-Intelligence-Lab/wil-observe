"""Capture the actual local report with Chrome after running replay_prices."""

from pathlib import Path

from playwright.sync_api import sync_playwright

root = Path(__file__).resolve().parents[1]
with sync_playwright() as pw:
    browser = pw.chromium.launch(channel="chrome")
    page = browser.new_page(viewport={"width": 890, "height": 1100})
    page.goto((root / "price-report.html").as_uri())
    assert page.locator("tbody tr").count() == 6
    assert page.locator("#proof article div").count() == 4
    for section in ("timeline", "proof"):
        page.locator("#" + section).screenshot(
            path=root / "docs" / "images" / f"{section}.png"
        )
    page.set_viewport_size({"width": 360, "height": 740})
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
    browser.close()
