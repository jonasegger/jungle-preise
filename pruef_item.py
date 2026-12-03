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
for q in (f"{name} jungle PSA 9", f"{name} jungle 1st edition PSA 9"):
    for filt in ("conditionIds:{2750},buyingOptions:{FIXED_PRICE|AUCTION}", "buyingOptions:{FIXED_PRICE|AUCTION}"):
        r = s.get("https://api.ebay.com/buy/browse/v1/item_summary/search", timeout=30, params={
            "q": q, "category_ids": j.EBAY_KATEGORIE, "filter": filt, "sort": "price", "limit": "200"})
        d = r.json()
        ids = [x.get("itemId") for x in d.get("itemSummaries") or []]
        print(f"\nSuche '{q}' filter={filt}: total={d.get('total')} geliefert={len(ids)} "
              f"enthalten={any(item_id in (i or '') for i in ids)}")
items = j.ebay_suchen(s, name, "PSA", "9")
print(f"\nebay_suchen (Script): {len(items)} Treffer, enthalten={any(item_id in (x.get('itemId') or '') for x in items)}")
