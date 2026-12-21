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
auk = [(k, x) for k, x in gesehen.items() if x[0].get("auktion")]
print(f"davon Auktionen: {len(auk)}")
for k, (a, se, it) in sorted(auk, key=lambda x: x[1][0].get("ende_dt") or 0):
    t = it.get("title", "")
    karte = next(((nr, n) for nr, n, _ in j.KARTEN if j.titel_passt(t, nr, n, "PSA", "9")), None)
    grund = ""
    if not karte:
        kr = [(nr, n) for nr, n, _ in j.KARTEN if j.karte_passt(t, nr, n)]
        grund = "anderer Grade" if kr else "Titel-Filter"
    elif karte[0] in j.ANGEBOT_OHNE:
        grund = "nicht gesucht (gekauft/ausgeschlossen)"
    print(f"AUKTION {('OK ' + str(karte[0])) if karte and not grund else 'NEIN':<8} {grund:<38} ${a.get('gesamt_usd') or 0:>9,.2f} "
          f"{(a.get('ende_dt').strftime('%d.%m. %H:%M') if a.get('ende_dt') else ''):<12} {t[:90]}")
print()
for k, (a, se, it) in sorted(gesehen.items(), key=lambda x: -(x[1][0].get("gesamt_usd") or 0)):
    s_txt = (" [SET: " + j.set_karten_text(se["karten"], se["komplett"]) + "]") if se else ""
    print(f"${a.get('gesamt_usd') or 0:>10,.2f}  {a['typ'][:40]:<40} {it.get('title', '')[:95]}{s_txt}")
    print(f"             {(it.get('itemWebUrl') or '').split('?')[0]}")
