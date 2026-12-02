"""Test: Welche Quelle kennt den Venomoth-PSA-9-Verkauf vom 30.11.2026 (~$350-$378)? Läuft auf GitHub."""
import re

import requests
from playwright.sync_api import sync_playwright

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")
H = {"User-Agent": UA, "Accept-Language": "en-US,en;q=0.9",
     "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8"}

PSA = "https://www.psacard.com/auctionprices/tcg-cards/pokemon-jungle/venomoth-holo-1st-edition/values/544185"
EBAY = ("https://www.ebay.com/sch/i.html?_nkw=venomoth+jungle+1st+edition+psa+9"
        "&LH_Sold=1&LH_Complete=1&_sacat=183454&_sop=13")


def zeigen(name, status, text):
    t = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", text))
    treffer = [m.start() for m in re.finditer(r"378\.35|\$350|Nov(ember)? 30|11/30/2026|2026-11-30", t)]
    print(f"\n===== {name}: HTTP {status}, {len(text)} Zeichen, Treffer 30.11./378/350: {len(treffer)}")
    for i in treffer[:6]:
        print("  …", t[max(0, i - 200):i + 120])
    print("  Anfang:", t[:900])


def req(name, url, **kw):
    try:
        r = requests.get(url, headers=H, timeout=30, **kw)
        zeigen(name + " (requests)", r.status_code, r.text)
    except Exception as e:
        print(f"\n===== {name} (requests): Fehler {e}")


req("PSA APR", PSA)
req("eBay verkauft", EBAY)

# 130point: Formular der Seite schickt POST an back.130point.com
for url in ("https://back.130point.com/sales/", "https://130point.com/sales/"):
    try:
        r = requests.post(url, headers={**H, "Origin": "https://130point.com", "Referer": "https://130point.com/sales/"},
                          data={"query": "venomoth jungle 1st psa 9", "type": "2", "subcat": "-1",
                                "tab_id": "1", "tz": "Europe/Berlin", "sort": "EndTimeSoonest"}, timeout=30)
        zeigen(f"130point POST {url}", r.status_code, r.text)
    except Exception as e:
        print(f"\n===== 130point {url}: Fehler {e}")

with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(user_agent=UA, locale="en-US", viewport={"width": 1366, "height": 3000})
    for name, url in (("PSA APR", PSA), ("eBay verkauft", EBAY), ("130point", "https://130point.com/sales/")):
        pg = ctx.new_page()
        try:
            r = pg.goto(url, wait_until="domcontentloaded", timeout=45000)
            if name == "130point":
                pg.wait_for_timeout(3000)
                feld = pg.query_selector("input[type=text], input[type=search], #searchBar")
                if feld:
                    feld.fill("venomoth jungle 1st psa 9")
                    feld.press("Enter")
            pg.wait_for_timeout(10000)
            zeigen(name + " (Browser) " + pg.title(), r.status if r else "?", pg.content())
        except Exception as e:
            print(f"\n===== {name} (Browser): Fehler {e}")
        pg.close()
    b.close()
