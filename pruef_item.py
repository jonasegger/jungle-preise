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
for q in (f"{name} jungle PSA 9", f'{name} "psa 9" "holo" "jungle" "edition" -non'):
    filt = "conditionIds:{2750},buyingOptions:{FIXED_PRICE|AUCTION}"
    alle = j.ebay_abfrage(s, q, filt)
    titel = [x.get("title", "") for x in alle]
    passend = [t for t in titel if j.titel_passt(t, nr, name, "PSA", "9")]
    print(f"\nSuche {q!r}: {len(alle)} Treffer, enthalten={any(item_id in (x.get('itemId') or '') for x in alle)}, "
          f"passend (Filter) = {len(passend)}")
    print("  Titel mit 'non':", sum("non" in t.lower() for t in titel),
          "| ohne 'holo':", sum("holo" not in t.lower() for t in titel),
          "| ohne 'psa 9':", sum("psa 9" not in t.lower() for t in titel))
    for t in titel[:6]:
        print("   ", t[:100])
items = j.ebay_suchen(s, name, "PSA", "9")
print(f"\nebay_suchen (Script): {len(items)} Treffer, enthalten={any(item_id in (x.get('itemId') or '') for x in items)}")
