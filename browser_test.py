"""Test: Was zeigen Card Ladder und Sports Card Investor ohne Login? (Chromium headless)"""
import json
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

SEITEN = [
    ("cardladder_sales", "https://app.cardladder.com/sales-history?q=venomoth%20jungle%201st%20edition%20psa%209&sort=date&direction=desc"),
    ("cardladder_home", "https://www.cardladder.com/"),
    ("sci_psa9", "https://www.sportscardinvestor.com/cards/venomoth-pokemon/1999-jungle-1st-edition-holo-13-64/psa-9"),
]

aus = Path("browser_test")
aus.mkdir(exist_ok=True)

with sync_playwright() as p:
    browser = p.chromium.launch()
    ctx = browser.new_context(
        user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                   "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
        locale="en-US", viewport={"width": 1366, "height": 2400})
    for name, url in SEITEN:
        page = ctx.new_page()
        anfragen = []
        page.on("response", lambda r, a=anfragen: a.append(
            f"{r.status} {r.request.resource_type} {r.url[:220]}")
            if r.request.resource_type in ("xhr", "fetch", "document") else None)
        print(f"\n===== {name}: {url}")
        try:
            page.goto(url, wait_until="domcontentloaded", timeout=45000)
            page.wait_for_timeout(9000)
        except Exception as e:
            print("Fehler:", e)
        print("Finale URL:", page.url)
        print("Titel:", page.title())
        text = page.inner_text("body") if page.query_selector("body") else ""
        print("--- Text (Anfang) ---")
        print(text[:3500])
        print("--- XHR/Fetch ---")
        for a in anfragen[:60]:
            print(a)
        page.screenshot(path=str(aus / f"{name}.png"), full_page=False)
        (aus / f"{name}.html").write_text(page.content(), encoding="utf-8")
        page.close()
    browser.close()
