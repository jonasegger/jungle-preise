"""Einmalige Preisermittlung eines kompletten Sets in PSA 9 über PriceCharting (gleiches Tooling wie jungle.py).

Aufruf:  python set_preis.py pokemon-team-rocket-1st-edition
Liest die Set-Seite (alle Karten), dann jede Kartenseite: PSA-9-Wert + PSA-9-Einzelverkäufe.
"""
import csv
import os
import re
import statistics as st
import sys
import time

import requests
from bs4 import BeautifulSoup

import jungle as j

NICHT_KARTE = ("booster", "box", "pack", "theme deck", "deck", "blister", "tin", "bundle", "case", "sealed")


def karten_links(session, slug, tcg_set):
    """Kartenliste: zuerst die PriceCharting-Set-Seite, falls gesperrt aus der freien Pokémon-TCG-API."""
    try:
        r = session.get(f"{j.PC_BASIS}/console/{slug}", timeout=30)
        if r.status_code == 200:
            soup = BeautifulSoup(r.text, "html.parser")
            links = {}
            for a in soup.select(f'a[href*="/game/{slug}/"]'):
                href = a["href"].split("?")[0]
                links[href if href.startswith("http") else j.PC_BASIS + href] = " ".join(a.get_text(" ", strip=True).split())
            if len(links) > 60:
                return {h: [h] for h in links}, {h: n for h, n in links.items()}
        print(f"PriceCharting-Set-Seite: HTTP {r.status_code} -> Kartenliste aus der Pokémon-TCG-API")
    except requests.RequestException as e:
        print(f"PriceCharting-Set-Seite: {e} -> Kartenliste aus der Pokémon-TCG-API")
    # Kartendaten der Pokémon-TCG-API, als JSON auf GitHub (zuverlässiger als api.pokemontcg.io)
    r = requests.get(f"https://raw.githubusercontent.com/PokemonTCG/pokemon-tcg-data/master/cards/en/{tcg_set}.json",
                     timeout=60)
    r.raise_for_status()
    karten = sorted(r.json(), key=lambda k: int(re.sub(r"\D", "", k["number"]) or 0))
    print(f"Pokémon-TCG-API: {len(karten)} Karten im Set {tcg_set}")
    urls, namen = {}, {}
    for k in karten:
        nr, name = k["number"], k["name"]
        varianten = []
        for nm in (name.replace("'", ""), name.replace("'", "%27"), name):
            sl = re.sub(r"[^a-z0-9%]+", "-", nm.lower().replace("é", "e")).strip("-")
            u = f"{j.PC_BASIS}/game/{slug}/{sl}-1st-edition-{nr}"   # nur 1st-Edition-Seiten
            if u not in varianten:
                varianten.append(u)
        key = f"#{nr} {name}"
        urls[key], namen[key] = varianten, f"{name} #{nr}"
    return urls, namen


def nummer(name, href):
    m = re.search(r"#\s*(\d+)", name) or re.search(r"-(\d+)$", href)
    return int(m.group(1)) if m else 999


def main():
    slug = sys.argv[1] if len(sys.argv) > 1 else "pokemon-team-rocket-1st-edition"
    s = requests.Session()
    s.headers.update({"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                                    "(KHTML, like Gecko) Chrome/131.0 Safari/537.36",
                      "Accept-Language": "en-US,en;q=0.9"})   # gleiche Kopfzeilen wie der tägliche Lauf
    tcg_set = sys.argv[2] if len(sys.argv) > 2 else "base5"
    urls, namen = karten_links(s, slug, tcg_set)
    karten = {k: n for k, n in namen.items()
              if not any(re.search(rf"\b{w}\b", n.lower()) for w in NICHT_KARTE)}   # "Dratini" ist kein "tin"
    print(f"{len(karten)} Karten\n")

    zeilen = []
    for key, name in sorted(karten.items(), key=lambda x: (nummer(x[1], x[0]), x[1])):
        d, href = {"psa9": None, "psa10": None, "verkaeufe": []}, ""
        for u in urls[key]:
            try:
                d, href = j.pc_seite_lesen(s, u), u
                break
            except requests.HTTPError as e:
                # unbekannte Adresse: PriceCharting leitet auf die (gesperrte) Suche um -> nächste Variante
                if e.response is None or (e.response.status_code != 404 and "search-products" not in e.response.url):
                    print(f"FEHLER {name}: {e}")
                    break
            except Exception as e:  # noqa: BLE001
                print(f"FEHLER {name}: {e}")
                break
            finally:
                time.sleep(j.PC_PAUSE)
        if not href:
            print(f"NICHT GEFUNDEN {name}: {urls[key][0]}")
        v = d["verkaeufe"]
        m5 = st.median([x["preis"] for x in v[:5]]) if v else None
        letzt = v[0] if v else {}
        zeilen.append({"Nr": nummer(name, href), "Karte": name, "PSA9_Wert_USD": d["psa9"],
                       "Median_letzte5_USD": m5, "Anzahl_Verkaeufe": len(v),
                       "Letzter_Verkauf": letzt.get("datum", ""), "Letzter_Preis_USD": letzt.get("preis"),
                       "PSA10_Wert_USD": d["psa10"], "Link": href})
        print(f"#{zeilen[-1]['Nr']:<3} {name[:38]:<38} PSA9 {j.geld(d['psa9']) if d['psa9'] else '-':>11}"
              f"  Med5 {j.geld(m5) if m5 else '-':>11}  ({len(v)} Verk., letzter {letzt.get('datum', '-')})")

    with open("set_preis.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(zeilen[0]), delimiter=";")
        w.writeheader()
        w.writerows(zeilen)

    def summe(feld):
        werte = [z[feld] for z in zeilen if z[feld]]
        return sum(werte), len(werte)

    s9, n9 = summe("PSA9_Wert_USD")
    s5, n5 = summe("Median_letzte5_USD")
    s10, n10 = summe("PSA10_Wert_USD")
    # Kombiniert: Median der letzten 5 Verkäufe, sonst PriceCharting-Wert
    komb = [z["Median_letzte5_USD"] or z["PSA9_Wert_USD"] for z in zeilen]
    sk, nk = sum(x for x in komb if x), sum(1 for x in komb if x)
    top = sorted(zeilen, key=lambda z: -(z["Median_letzte5_USD"] or z["PSA9_Wert_USD"] or 0))[:10]
    fehlen = [z["Karte"] for z in zeilen if not (z["Median_letzte5_USD"] or z["PSA9_Wert_USD"])]
    txt = [f"## {slug}: {len(zeilen)} Karten in PSA 9", "",
           f"- Summe PriceCharting-PSA-9-Werte: **{j.geld(s9)}** ({n9} Karten mit Wert)",
           f"- Summe Median letzte 5 PSA-9-Verkäufe: **{j.geld(s5)}** ({n5} Karten mit Verkäufen)",
           f"- Kombiniert (Median letzte 5, sonst Wert): **{j.geld(sk)}** ({nk} Karten)",
           f"- Zum Vergleich PSA 10: {j.geld(s10)} ({n10} Karten)",
           f"- Ohne Preis: {', '.join(fehlen) or 'keine'}", "", "Teuerste 10:"]
    txt += [f"- {z['Karte']}: {j.geld(z['Median_letzte5_USD'] or z['PSA9_Wert_USD'])}" for z in top]
    print("\n" + "\n".join(txt))
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
            f.write("\n".join(txt) + "\n")


if __name__ == "__main__":
    main()
