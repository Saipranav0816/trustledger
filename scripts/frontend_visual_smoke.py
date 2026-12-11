"""Playwright visual/interaction smoke test for the isolated exhibition frontend branch.

Run against a LOCAL demo server only. Never exercise real payments, approvals or financial mutations.
"""
import os
from pathlib import Path
from playwright.sync_api import sync_playwright

BASE = os.environ.get("FRONTEND_TEST_URL", "http://127.0.0.1:8000")
ART = Path("frontend-screenshots")
ART.mkdir(exist_ok=True)


def capture(page, name):
    page.screenshot(path=str(ART / name), full_page=True, animations="disabled")


with sync_playwright() as p:
    browser = p.chromium.launch(headless=True, args=["--no-sandbox"])
    errors = []
    desktop = browser.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1)
    home = desktop.new_page()
    home.on("pageerror", lambda exc: errors.append(str(exc)))
    response = home.goto(BASE + "/", wait_until="networkidle", timeout=45000)
    assert response and response.status == 200, "Home response"
    assert home.locator("#follow-my-rupee").count() == 1
    assert home.locator("[data-rj-jump]").count() == 8
    assert home.locator('a[href="/needs"]').count() > 0
    capture(home, "01-public-home-desktop.png")
    home.locator("#follow-my-rupee").scroll_into_view_if_needed()
    capture(home, "02-follow-my-rupee-start.png")
    home.locator('[data-rj-jump="7"]').click()
    home.wait_for_timeout(650)
    assert home.locator("[data-rj-name]").inner_text().casefold() == "impact", f"stage={home.locator('[data-rj-name]').inner_text()}, progress={home.evaluate('window.scrollY')}, js={home.evaluate('document.querySelector(\"[data-rupee-journey]\").dataset.rjReady')}"
    capture(home, "03-follow-my-rupee-impact.png")
    home.locator("[data-rj-replay]").click()
    home.wait_for_timeout(450)
    assert home.locator("[data-rj-name]").inner_text().casefold() == "contribution"
    home.goto(BASE + "/ledger?verify=1", wait_until="networkidle")
    capture(home, "04-ledger-desktop.png")
    home.goto(BASE + "/contact", wait_until="networkidle")
    assert home.locator('form[action="/contact"]').count() == 1
    capture(home, "05-contact-desktop.png")
    home.goto(BASE + "/faq", wait_until="networkidle")
    capture(home, "06-faq-desktop.png")

    mobile = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=1, is_mobile=True, has_touch=True)
    m = mobile.new_page()
    m.on("pageerror", lambda exc: errors.append(str(exc)))
    m.goto(BASE + "/", wait_until="networkidle")
    assert m.locator("#follow-my-rupee").count() == 1
    assert m.evaluate("document.documentElement.scrollWidth <= innerWidth + 2"), "Mobile horizontal overflow"
    capture(m, "07-public-home-mobile.png")
    m.locator("#tl-menu-toggle").click()
    assert m.locator("#more").get_attribute("aria-hidden") == "false"
    capture(m, "08-mobile-nav.png")
    m.locator("#tl-menu-close").click()
    m.locator("#follow-my-rupee").scroll_into_view_if_needed()
    capture(m, "09-follow-my-rupee-mobile.png")
    m.goto(BASE + "/needs", wait_until="networkidle")
    assert m.evaluate("document.documentElement.scrollWidth <= innerWidth + 2"), "Needs horizontal overflow"
    capture(m, "10-needs-mobile.png")

    reduced = browser.new_context(viewport={"width": 1280, "height": 800}, reduced_motion="reduce")
    rm = reduced.new_page()
    rm.goto(BASE + "/", wait_until="networkidle")
    assert rm.locator(".rj-mobile-stages details").count() == 8
    assert rm.locator(".rj-scroll").evaluate("(el) => getComputedStyle(el).height") != "0px"
    capture(rm, "11-reduced-motion.png")

    work = browser.new_context(viewport={"width": 1440, "height": 900})
    wp = work.new_page()
    wp.on("pageerror", lambda exc: errors.append(str(exc)))
    wp.goto(BASE + "/login", wait_until="networkidle")
    wp.locator("#email").fill("admin@demo.org")
    wp.locator("#pw").fill("demo1234")
    wp.locator('form[action="/login"] button[type="submit"], form[action="/login"] button').first.click()
    wp.wait_for_url("**/admin", timeout=15000)
    assert wp.locator(".tl-sidebar").count() == 1
    capture(wp, "12-admin-dashboard.png")
    for path, filename in (
        ("/admin/ai-auditor", "13-ai-auditor.png"),
        ("/admin/emergency", "14-emergency.png"),
        ("/admin/support", "15-support-inbox.png"),
    ):
        resp = wp.goto(BASE + path, wait_until="networkidle")
        assert resp and resp.status == 200, (path, resp.status if resp else None)
        capture(wp, filename)
    assert not errors, "Browser JavaScript errors: " + "; ".join(errors)
    browser.close()
    print("Frontend smoke PASS; desktop/mobile/reduced-motion/screenshots and admin tools checked.")
