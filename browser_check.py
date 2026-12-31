"""Optional browser smoke test. Run python browser_check.py, or pass a live HTTPS demo URL."""
import json
import os
from pathlib import Path
import sys
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent
errors = []
with sync_playwright() as p:
    browser = p.chromium.launch(channel=os.getenv("BROWSER_CHANNEL"), headless=True)
    tab = browser.new_page()
    tab.on("pageerror", lambda e: errors.append(str(e)))
    tab.set_default_timeout(6000)
    tab.goto(sys.argv[1] if len(sys.argv) > 1 else (ROOT / "docs/index.html").as_uri())
    tab.wait_for_selector("#answers .ticket")
    tab.evaluate("document.fonts.ready")
    for width in (1280, 950, 768, 390, 320):
        tab.set_viewport_size({"width":width, "height":900})
        assert tab.evaluate("document.documentElement.scrollWidth") <= width, width
        if width == 1280 and os.environ.get("PREVIEW") == "1":
            tab.screenshot(path=ROOT / "docs/preview.png")
        for i in ["02", "04", "03", "06", "22", "01"]:
            tab.locator(f'[data-case="{i}"]').click()
            assert tab.locator("#answers .ticket").count() == 2
            assert tab.evaluate("document.documentElement.scrollWidth") <= width, (width, i)
    assert "£5" in tab.locator("#answers .bad").inner_text()
    assert "£9" in tab.locator("#answers .good").inner_text()
    tab.locator("#day").fill("2026-05-31")
    tab.locator(".action").click()
    assert tab.locator("#answers .good").count() == 2
    tab.locator("#question").fill("Can I reserve a seat?")
    tab.locator(".action").click()
    assert tab.locator("#answers .hold").count() == 2
    tab.locator("#only").check()
    assert tab.locator(".case").count() == 8
    tab.locator("#omit").check()
    assert "22 / 24" in tab.locator("#reports").inner_text()
    tab.locator("#timeout").check()
    assert "Incomplete" in tab.locator("#reason").inner_text()
    with tab.expect_download() as pending:
        tab.locator("#export").click()
    report = json.loads(pending.value.path().read_text(encoding="utf8"))
    assert report["effective"]["unavailable"] == 1 and report["effective"]["total"] == 24
    assert report["effective"]["gate"] == "incomplete"
    tab.locator(".case summary").first.click()
    tab.locator("[data-retry]").first.click()
    assert tab.locator("#answers .ticket").count() == 2
    assert not errors, errors
    print("Five viewport widths, six scenarios, manual input, switches, case replay and JSON export passed.")
    browser.close()
