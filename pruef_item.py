"""Diagnose: Warum fehlt ein eBay-Angebot? (python pruef_item.py <item_id> <kartennr>)"""
import sys
import requests
import jungle as j

item_id, nr = sys.argv[1], int(sys.argv[2])
name = next(n for k, n, _ in j.KARTEN if k == nr)
tok = j.ebay_token(*j.ebay_keys())
s = requests.Session()
s.headers.update({"Authorization": f"Bearer {tok}", "X-EBAY-C-MARKETPLACE-ID": j.EBAY_MARKT})
r = s.get(f"https://api.ebay.com/buy/browse/v1/item/v1|{item_id}|0", timeout=30)
print("getItem:", r.status_code)
if r.ok:
    d = r.json()
    print(" Titel:", d.get("title"))
    print(" Preis:", d.get("price"), "| Optionen:", d.get("buyingOptions"))
    print(" Kategorie:", d.get("categoryId"), d.get("categoryPath"))
    print(" Zustand:", d.get("condition"), d.get("conditionId"))
    print(" Standort:", d.get("itemLocation"))
    print(" titel_passt:", j.titel_passt(d.get("title", ""), nr, name, "PSA", "9"))
else:
    print(r.text[:500])
filt = "conditionIds:{2750},buyingOptions:{FIXED_PRICE|AUCTION}"
alt = [x for x in j.ebay_abfrage(s, f"{name} jungle PSA 9", filt) if j.titel_passt(x.get("title", ""), nr, name, "PSA", "9")]
neu = j.ebay_suchen(s, name, "PSA", "9")
neu_ids = {x.get("itemId") for x in neu}
print(f"\nAlte Suche: {len(alt)} passend | neue Suche {j.EBAY_SUCHMUSTER.format(name=name, nr=nr, grader='psa', grade='9')!r}: "
      f"{len(neu)} Treffer, enthalten={any(item_id in (x.get('itemId') or '') for x in neu)}")
for x in alt:
    if x.get("itemId") not in neu_ids:
        print("  FEHLT in neuer Suche:", x.get("title", "")[:110], "|", x.get("price", {}).get("value"))
alt_ids = {x.get("itemId") for x in alt}
for x in neu:
    t = x.get("title", "")
    if x.get("itemId") not in alt_ids:
        print("  NUR in neuer Suche:", t[:110], "| Filter:", j.titel_passt(t, nr, name, "PSA", "9"))
