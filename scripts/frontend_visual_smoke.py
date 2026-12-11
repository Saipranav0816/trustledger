"""Playwright visual/interaction smoke test for the isolated exhibition frontend branch.

Run against a LOCAL demo server only. Never exercise real payments, approvals or financial mutations.
"""
import os
import re
from pathlib import Path
from urllib.parse import urlsplit
from playwright.sync_api import expect, sync_playwright

BASE = os.environ.get("FRONTEND_TEST_URL", "http://127.0.0.1:8000").rstrip("/")
assert urlsplit(BASE).scheme == "http" and urlsplit(BASE).hostname in {"127.0.0.1", "localhost", "::1"}, "Use only an isolated local demo server"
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
    # Real-website pages: reviews, about, how it works, contact form submission.
    for path in ("/reviews", "/about", "/how-it-works"):
        assert home.goto(BASE + path, wait_until="networkidle").status == 200, path
    home.goto(BASE + "/contact", wait_until="networkidle")
    home.locator("#contact-name").fill("Browser Test")
    home.locator("#contact-email").fill("visitor@example.com")
    home.locator("#contact-subject").select_option("General question")
    home.locator("#contact-message").fill("Hello from the automated browser test.")
    home.locator('form[action="/contact"] button[type="submit"]').click()
    home.wait_for_url("**/contact?sent=1")
    expect(home.get_by_text("Your message reached the admin team", exact=False)).to_be_visible()
    home.goto(BASE + "/", wait_until="networkidle")
    assert home.locator(".tl-reviews .tl-review").count() >= 1, "home reviews section"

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
    wp.locator('[data-demo-email="admin@demo.org"]').click()
    expect(wp.locator("#email")).to_have_value("admin@demo.org")
    expect(wp.locator("#pw")).to_have_value("demo1234")
    wp.locator('[data-password-toggle="pw"]').click()
    expect(wp.locator("#pw")).to_have_attribute("type", "text")
    wp.locator('[data-password-toggle="pw"]').click()
    expect(wp.locator("#pw")).to_have_attribute("type", "password")
    wp.locator('form[action="/login"] button[type="submit"]').click()
    wp.wait_for_url("**/admin", timeout=15000)
    assert wp.locator(".tl-sidebar").count() == 1
    capture(wp, "12-admin-dashboard.png")
    for path, filename in (
        ("/admin/emergency", "14-emergency.png"),
        ("/admin/support", "15-support-inbox.png"),
    ):
        resp = wp.goto(BASE + path, wait_until="networkidle")
        assert resp and resp.status == 200, (path, resp.status if resp else None)
        capture(wp, filename)
    # Check each role in a fresh browser context. Never bypass role authorization.
    for email, path in (("admin2@demo.org", "/admin"), ("coord@demo.org", "/coordinator"), ("donor@demo.org", "/needs")):
        ctx = browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
        page = ctx.new_page()
        page.on("pageerror", lambda exc: errors.append(str(exc)))
        page.goto(BASE + "/login")
        page.locator(f'[data-demo-email="{email}"]').click()
        expect(page.locator("#email")).to_have_value(email)
        expect(page.locator("#pw")).to_have_value("demo1234")
        page.locator('form[action="/login"] button[type="submit"]').click()
        page.wait_for_url("**" + path, timeout=15000)
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 2"), (email, "mobile overflow")
        capture(page, "role-" + email.split("@")[0] + ".png")
        if email.startswith("coord"):
            expect(page.locator("#voice-box")).to_be_visible()
            expect(page.locator("#fairprice-box")).to_be_visible()
            assert page.goto(BASE + "/admin").status == 403
        if email.startswith("donor"):
            assert page.goto(BASE + "/admin").status == 403
            # TL-0005 is the open seeded demo need. Require explicit demo mode before submitting.
            page.goto(BASE + "/case/TL-0005")
            expect(page.get_by_text("Demo payment mode", exact=False)).to_be_visible()
            page.locator("#amt").fill("10")
            page.locator('#donate-form button[type="submit"]').click()
            page.wait_for_url("**/donate/demo/order_demo_*")
            page.locator('button[name="outcome"][value="failure"]').click()
            page.wait_for_url(re.compile(r"/case/TL-0005\?err="))
            page.locator("#amt").fill("10")
            page.locator('#donate-form button[type="submit"]').click()
            page.wait_for_url("**/donate/demo/order_demo_*")
            page.locator('button[name="outcome"][value="success"]').click()
            page.wait_for_url("**/receipt/*")
            capture(page, "16-donor-demo-receipt.png")
            page.locator("main").get_by_role("link", name="Follow my rupee", exact=False).first.click()
            page.wait_for_url("**/trail/*")
            expect(page.locator("[data-actual-stage]")).to_have_count(8)
            expect(page.locator('[data-actual-stage="1"]')).to_have_attribute("data-status", "recorded")
            expect(page.locator('[data-actual-stage="8"]')).to_have_attribute("data-status", "pending")
            page.locator('[data-real-route="7"]').click()
            expect(page.locator("[data-real-state]")).to_have_text("Pending / not established")
            capture(page, "17-donor-actual-journey-mobile.png")
            # A donor who has given can leave a review; it shows on /reviews and the home page.
            page.goto(BASE + "/reviews")
            page.locator("#review-text").fill("Browser test: the receipt and the journey were easy to follow.")
            page.locator('form[action="/reviews"] button').click()
            page.wait_for_url(re.compile(r"/reviews\?msg="))
            expect(page.get_by_text("Browser test: the receipt", exact=False).first).to_be_visible()
            capture(page, "18-donor-review-mobile.png")
        ctx.close()
    assert not errors, "Browser JavaScript errors: " + "; ".join(errors)
    browser.close()
    print("Frontend smoke PASS; desktop/mobile/reduced-motion/screenshots and admin tools checked.")
