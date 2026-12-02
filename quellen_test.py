"""Test der Gratis-Pläne: Kennen The Card API / CompsAPI / OpenWeb Ninja den Venomoth-PSA-9-Verkauf
vom 30.11.2026 – und mit welchem Preis ($350 echt oder $378.35 Angebotspreis)?
Verbraucht: The Card API ~150 Zeilen (von 2.000/Tag), CompsAPI 2 Anfragen (von 100/Monat),
OpenWeb Ninja 1 Anfrage (von 100/Monat)."""
import json
import os
import re

import requests


def zeigen(titel, zeilen):
    print(f"\n----- {titel}: {len(zeilen)} Treffer")
    for z in zeilen[:40]:
        print("  " + z)


def kurz(x, n=110):
    return (x or "").replace("\n", " ")[:n]


def json_anfang(daten):
    print("  Rohdaten (Anfang):", json.dumps(daten, ensure_ascii=False)[:1500])


# ---------------------------------------------------------------- The Card API
key = os.environ.get("CARDAPI_KEY", "").strip()
print("\n================ The Card API ================")
if not key:
    print("Secret CARDAPI_KEY fehlt -> übersprungen")
else:
    for q, ab, limit in (("Venomoth", "2026-08-01", 100),
                         ("Venomoth PSA 9", "2026-08-01", 100),
                         ("Jungle 1st Edition Holo PSA 9", "2026-10-01", 200)):
        try:
            r = requests.get("https://www.thecardapi.com/api/v1/market/sales", timeout=60,
                             headers={"x-market-api-key": key},
                             params={"q": q, "date_from": ab, "limit": limit})
            print(f"\nAnfrage q='{q}' ab {ab}: HTTP {r.status_code}")
            d = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
            if r.status_code != 200 or not d:
                print("  ", r.text[:600])
                continue
            rows = d.get("data") or d.get("sales") or []
            if rows:
                print("  Felder:", json.dumps(rows[0], ensure_ascii=False)[:900])
            print("  total:", d.get("total"), "| weitere Schlüssel:", [k for k in d if k != "data"])
            rows.sort(key=lambda x: str(x.get("sale_date", "")), reverse=True)
            zeigen(q, [f'{x.get("sale_date")}  ${x.get("price_usd")}  (orig {x.get("original_price")})  '
                       f'{x.get("listing_type", ""):<11} {x.get("platform", ""):<16} {kurz(x.get("title"), 90)}'
                       for x in rows if "venomoth" in (x.get("title") or "").lower() or q.startswith("Jungle")])
        except Exception as e:
            print("  Fehler:", e)

# ---------------------------------------------------------------- CompsAPI
key = os.environ.get("COMPSAPI_KEY", "").strip()
print("\n================ CompsAPI ================")
if not key:
    print("Secret COMPSAPI_KEY fehlt -> übersprungen")
else:
    for q, tage in (("venomoth jungle 1st edition psa 9", 120), ("jungle 1st edition holo psa 9", 10)):
        try:
            r = requests.get("https://api.compsapi.com/v1/sold", timeout=60,
                             headers={"Authorization": f"Bearer {key}"},
                             params={"q": q, "days": tage, "best_offer": 1, "cards": 1})
            print(f"\nAnfrage q='{q}' {tage} Tage: HTTP {r.status_code}")
            try:
                d = r.json()
            except ValueError:
                d = {}
            if r.status_code != 200 or not d:
                print("  ", r.text[:600])
                continue
            json_anfang(d)
            rows = d.get("data") or d.get("results") or d.get("sales") or d.get("items") or []
            if isinstance(rows, dict):
                rows = rows.get("items") or rows.get("sales") or []

            def feld(x, *namen):
                for n in namen:
                    if x.get(n) not in (None, ""):
                        return x.get(n)
                return ""
            rows.sort(key=lambda x: str(feld(x, "sold_date", "date", "end_date", "sale_date")), reverse=True)
            zeigen(q, [f'{feld(x, "sold_date", "date", "end_date", "sale_date")}  '
                       f'${feld(x, "price", "sold_price", "sale_price")}  '
                       f'Liste {feld(x, "list_price", "original_price", "asking_price")}  '
                       f'BO {feld(x, "best_offer", "is_best_offer", "best_offer_accepted")}  '
                       f'{kurz(feld(x, "title", "name"))}' for x in rows])
        except Exception as e:
            print("  Fehler:", e)

# ---------------------------------------------------------------- OpenWeb Ninja (Vergleich)
key = os.environ.get("OPENWEBNINJA_API_KEY", "").strip()
print("\n================ OpenWeb Ninja ================")
if not key:
    print("Secret OPENWEBNINJA_API_KEY fehlt -> übersprungen")
else:
    try:
        r = requests.get("https://api.openwebninja.com/real-time-ebay-data/search", timeout=60,
                         headers={"x-api-key": key},
                         params={"query": "venomoth jungle 1st edition psa 9", "show_only": "sold_items",
                                 "sort_by": "RECENTLY_SOLD", "domain": "com"})
        print(f"HTTP {r.status_code}")
        d = r.json()
        json_anfang(d)
        rows = (d.get("data") or {}).get("products") or []
        zeigen("Venomoth", [f'{kurz(x.get("caption"), 25):<25} ${x.get("price")}  (orig {x.get("original_price")})  '
                           f'{x.get("buying_format")}  {kurz(x.get("title"))}' for x in rows])
    except Exception as e:
        print("  Fehler:", e)

print("\nGesucht: Venomoth PSA 9, verkauft 30.11.2026 – eBay zeigt $378.35, Card Ladder $350.")
