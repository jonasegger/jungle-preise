"""Freie eBay-Suche über alle Marktplätze (python ebay_suche.py "suche 1" "suche 2" ...)."""
import sys
import requests
import jungle as j

tok = j.ebay_token(*j.ebay_keys())
gesehen = {}
for q in sys.argv[1:]:
    for markt in j.EBAY_MAERKTE:
        s = requests.Session()
        s.headers.update({"Authorization": f"Bearer {tok}", "X-EBAY-C-MARKETPLACE-ID": markt})
        try:
            items = j.ebay_abfrage(s, q, "buyingOptions:{FIXED_PRICE|AUCTION}", kategorie="")
        except Exception as e:
            print(f"{markt} '{q}': Fehler {e}")
            continue
        print(f"{markt} '{q}': {len(items)} Treffer")
        for it in items:
            k = it.get("legacyItemId") or it.get("itemId")
            if k in gesehen:
                continue
            gesehen[k] = it
            a = j.angebot_auswerten(it, None)
            se = j.set_erkennen(it.get("title", ""))
            gesehen[k] = (a, se, it)
print(f"\n===== {len(gesehen)} verschiedene Angebote =====")
for k, (a, se, it) in sorted(gesehen.items(), key=lambda x: -(x[1][0].get("gesamt_usd") or 0)):
    s_txt = (" [SET: " + j.set_karten_text(se["karten"], se["komplett"]) + "]") if se else ""
    print(f"${a.get('gesamt_usd') or 0:>10,.2f}  {a['typ'][:40]:<40} {it.get('title', '')[:95]}{s_txt}")
    print(f"             {(it.get('itemWebUrl') or '').split('?')[0]}")
