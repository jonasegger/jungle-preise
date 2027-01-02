#!/usr/bin/env python3
"""
Jungle 1st Edition Holo – tägliche Preise und Angebote
======================================================

Läuft täglich per GitHub Actions (siehe .github/workflows/taeglich.yml):

1. Preise: PSA-Mediane aller 16 Holo-Karten aus Jungle 1st Edition (1999, EN)
   über die PokeInvest-API -> daten/preise.csv (Verlauf, wird ins Repo committet).
   Prices by PokeInvest – https://www.pokeinvest.io
2. Angebote: aktuelle Angebote auf eBay (offizielle Browse-API) und
   Fanatics Collect (über ReefAPI) für die gewählten Karten/Grades,
   verglichen mit dem Median.
3. Bericht: Zusammenfassung im Actions-Lauf, bericht/angebote.html als Download,
   Webseite (GitHub Pages) und ein GitHub-Issue als Archiv, wenn neue günstige Angebote auftauchen.

Schlüssel kommen aus GitHub-Secrets (Umgebungsvariablen):
    POKEINVEST_API_KEY   (nötig)
    EBAY_CLIENT_ID, EBAY_CLIENT_SECRET   (optional, für eBay)
    REEF_API_KEY         (optional, für Fanatics Collect)

Lokal testen:
    pip install -r requirements.txt
    POKEINVEST_API_KEY=... python jungle.py
"""

import argparse
import base64
import csv
import datetime as dt
import html
import json
import os
import re
import statistics
import sys
import time
from pathlib import Path
from urllib.parse import urlencode
from zoneinfo import ZoneInfo

import requests

# ================================================================== EINSTELLUNGEN
# Preise, die täglich gespeichert werden (gilt für alle 16 Karten):
PREIS_GRADES = [("PSA", "8"), ("PSA", "9"), ("PSA", "10")]

# Angebotssuche (eBay + Fanatics):
ANGEBOT_GRADES = [("PSA", "9")]
GEKAUFT = {1, 7, 11, 15}        # bereits gekauft: 1 Clefable, 7 Nidoqueen, 11 Snorlax, 15 Vileplume
ANGEBOT_OHNE = {2, 14} | GEKAUFT  # ohne Angebotssuche: 2 Electrode, 14 Victreebel + gekaufte (Preise laufen weiter)
VERGLEICH = "letzte_verkaeufe"  # Vergleichswert für Angebote:
                                #   "letzte_verkaeufe" = Mittel der letzten VERGLEICH_ANZAHL PSA-9-Verkäufe
                                #   "letzter_verkauf"  = nur der neueste bekannte Verkauf
                                #   "median" = PokeInvest-Median 90 Tage, "pricecharting" = PriceCharting-Wert
VERGLEICH_ANZAHL = 5            # bei "letzte_verkaeufe": so viele der neuesten Verkäufe
VERGLEICH_MITTEL = "median"     # "median" (robust gegen Ausreißer) oder "durchschnitt"
# Alle drei lassen sich ohne Code-Änderung überschreiben: GitHub -> Settings -> Secrets and variables
# -> Actions -> Reiter "Variables": VERGLEICH, VERGLEICH_ANZAHL, VERGLEICH_MITTEL
MELDEN_UNTER_PROZENT = 100      # Issue für Auktionen UNTER diesem % des Vergleichswerts
SOFORTKAUF_MELDEN_UNTER_PROZENT = 86   # Issue für Sofortkauf-Angebote nur UNTER diesem % des Vergleichswerts
ANZEIGEN_BIS_PROZENT = 110      # Zusammenfassung zeigt Angebote bis zu diesem % des Vergleichswerts
AUKTION_MELDEN_STUNDEN = 24     # Auktionen nur melden, wenn sie innerhalb dieser Stunden enden

EBAY_MARKT = "EBAY_US"          # Haupt-Marktplatz (für Links "eBay verkauft")
EBAY_MAERKTE = ("EBAY_US", "EBAY_DE", "EBAY_CH")   # hier wird nach Angeboten gesucht (gleiche Artikel nur einmal)
EBAY_LIEFERLAND = None          # z. B. "DE": nur Angebote mit Lieferung nach Deutschland
PRICECHARTING_AKTIV = True       # PSA-9-Wert + Einzelverkäufe von pricecharting.com (Webseite)
FANATICS_AKTIV = True           # einmal täglich (07:17) mit den Gratis-Credits; schaltet sich vor Kosten selbst ab
FANATICS_GRATIS_CREDITS = 1000  # ReefAPI-Startguthaben; Fanatics schaltet sich ab, bevor es verbraucht ist
FANATICS_CREDITS_RESERVE = 20   # so viele Credits bleiben sicherheitshalber übrig
FANATICS_SUCHEN = ("jungle 1st edition holo",)   # Suchbegriffe (je Begriff mind. 1 Abfrage)
FANATICS_AUFGELD = 0.20         # Käufer-Aufgeld auf Fanatics-Auktionen (für den Preisvergleich)
FANATICS_KARTENGEBUEHR = 0.029  # Zahlung per Kreditkarte/Apple Pay/Google Pay (ACH nur mit US-Bankkonto)
FANATICS_AUSLIEFERUNG = 0.03    # Auslieferung aus dem Vault: ca. 3 % des Werts (nach 90 Tagen ca. 1 %) + FedEx
FANATICS_MAX_SEITEN = 4         # je 50 Angebote pro Abfrage (2 ReefAPI-Credits je Abfrage)
# Neue Verkäufe (alle 16 Karten, PSA 9) – beide Dienste im Gratis-Plan:
#   CompsAPI:     eBay-Verkäufe am selben Tag, mit echtem Best-Offer-Preis (100 Anfragen/Monat)
#   The Card API: Fanatics Collect, Goldin u. a., ca. 1 Tag Verzögerung (2.000 Zeilen/Tag)
VERKAEUFE_SUCHE = "jungle 1st edition holo psa"   # alle Noten (Einzelkarten: nur PSA 9; Sets: alle)
COMPS_AKTIV = True
COMPS_TAGE = 4                  # täglich die letzten 4 Tage abfragen (überbrückt ausgefallene Läufe)
COMPS_START_TAGE = 120          # beim allerersten Lauf: so weit zurück auffüllen
COMPS_MAX_MONAT = 90            # Sicherheitsgrenze (Gratis-Plan: 100 Anfragen/Monat)
COMPS_MAX_TAG = 4               # höchstens so viele Anfragen pro Tag
CARDAPI_AKTIV = True
CARDAPI_TAGE = 7
CARDAPI_START_TAGE = 120
# Sets & Lots: mehrere Jungle-1st-Edition-Holos in PSA (jede Note), komplette Holo-Sets oder Teile davon
SETS_AKTIV = True
SETS_EBAY_SUCHEN = ("jungle 1st edition holo psa lot", "jungle 1st edition holo psa set",
                    "jungle 1st edition (complete,full) set psa")   # ohne Kategoriefilter (Sets stehen oft bei Lots)

ZEITZONE = ZoneInfo("Europe/Berlin")

# Überschreibungen aus GitHub-Variablen (leer = Wert von oben)
VERGLEICH = os.environ.get("VERGLEICH", "").strip() or VERGLEICH
try:
    VERGLEICH_ANZAHL = max(1, int(os.environ.get("VERGLEICH_ANZAHL", "").strip() or VERGLEICH_ANZAHL))
except ValueError:
    pass
VERGLEICH_MITTEL = (os.environ.get("VERGLEICH_MITTEL", "").strip().lower() or VERGLEICH_MITTEL)

KARTEN = [  # Nr, Name, PokeInvest-Seite (für Links)
    (1,  "Clefable",   "jungle/clefable-1st-edition-1"),
    (2,  "Electrode",  "jungle/electrode-1st-edition-2"),
    (3,  "Flareon",    "jungle/flareon-1st-edition-3"),
    (4,  "Jolteon",    "jungle/jolteon-1st-edition-4"),
    (5,  "Kangaskhan", "jungle/kangaskhan-1st-edition-5"),
    (6,  "Mr. Mime",   "jungle/mr-mime-1st-edition-6"),
    (7,  "Nidoqueen",  "jungle/nidoqueen-1st-edition-7"),
    (8,  "Pidgeot",    "jungle/pidgeot-1st-edition-8"),
    (9,  "Pinsir",     "jungle/pinsir-1st-edition-9"),
    (10, "Scyther",    "jungle/scyther-1st-edition-10"),
    (11, "Snorlax",    "jungle/snorlax-1st-edition-11"),
    (12, "Vaporeon",   "jungle/vaporeon-1st-edition-12"),
    (13, "Venomoth",   "jungle/venomoth-1st-edition-13"),
    (14, "Victreebel", "jungle/victreebel-1st-edition-14"),
    (15, "Vileplume",  "jungle/vileplume-1st-edition-15"),
    (16, "Wigglytuff", "jungle/wigglytuff-1st-edition-16"),
]
# PokeInvest-IDs für die API (abgefragt als pi_<Nummer>; die Nummer steht auf jeder
# Kartenseite im Link "compare-grading-companies?card_id=...")
API_ID = {1: 35630, 2: 35641, 3: 35650, 4: 35661, 5: 35666, 6: 35680, 7: 35684, 8: 35699,
          9: 35705, 10: 35718, 11: 35724, 12: 35734, 13: 35739, 14: 35746, 15: 35750, 16: 35756}
# ================================================================================

BASIS = "https://www.pokeinvest.io"
ORDNER = Path(__file__).resolve().parent
DATEN = ORDNER / "daten"
CSV_DATEI = DATEN / "preise.csv"
GEMELDET_DATEI = DATEN / "gemeldet.txt"
BERICHT = ORDNER / "bericht"
EBAY_HTML = BERICHT / "angebote.html"
ISSUE_DATEI = BERICHT / "neue_angebote.md"
SITE = ORDNER / "site"                              # Webseite für GitHub Pages
VERLAUF_CSV = DATEN / "angebote_verlauf.csv"        # jede gemeldete Angebot-Zeile, dauerhaft
VERLAUF_SPALTEN = ["Gemeldet", "Quelle", "Nr", "Karte", "Grade", "Preis_USD", "Prozent", "Vergleich", "Titel", "Link",
                   "Art", "Ende", "Geprueft"]
FANATICS_CACHE = DATEN / "fanatics_angebote.json"   # letzte Fanatics-Angebote (für die stündliche Webseite)
REEF_CREDITS_DATEI = DATEN / "reef_credits.txt"   # mitgezählte ReefAPI-Credits
FANATICS_AUS_DATEI = DATEN / "fanatics_aus.txt"     # existiert -> Fanatics bleibt abgeschaltet
HINWEIS_DATEI = BERICHT / "hinweis.md"              # einmaliger Hinweis (Workflow macht ein Issue daraus)
REEF_CREDITS_PRO_ABFRAGE = 2
COMPS_URL = "https://api.compsapi.com/v1/sold"
COMPS_ZAEHLER = DATEN / "compsapi_anfragen.json"     # mitgezählte CompsAPI-Anfragen
CARDAPI_URL = "https://www.thecardapi.com/api/v1/market/sales"
CARDAPI_STAND = DATEN / "cardapi_stand.txt"          # Tag des letzten erfolgreichen Abrufs
SETS_CSV = DATEN / "sets_verkauft.csv"               # verkaufte Sets/Lots
SET_SPALTEN = ["Verkaufsdatum", "Quelle", "Preis_USD", "Best_Offer", "Karten", "Komplett", "Grades",
               "Titel", "Link", "ID", "Erfasst_am"]
VERKAUF_AUSSCHLUSS = ["signed", "autograph", "auto ", "/dna", "dna auto", "qualifier", " oc", "(oc)", "mc)", "(st)"]
PC_BASIS = "https://www.pricecharting.com"
PC_CSV = DATEN / "pricecharting.csv"
PC_VERKAEUFE_CSV = DATEN / "verkaeufe_psa9.csv"
PC_PAUSE = 3                    # Sekunden zwischen zwei PriceCharting-Seiten
PC_SPALTEN = ["Datum", "Nr", "Karte", "PSA9_USD", "PSA10_USD", "Neuester_Verkauf_Datum",
              "Neuester_Verkauf_USD", "Anzahl_PSA9_Verkaeufe", "Link"]
PC_VERKAUF_SPALTEN = ["Verkaufsdatum", "Nr", "Karte", "Grade", "Preis_USD", "Gelistet_USD",
                      "Best_Offer", "Quelle", "Titel", "Link", "ID", "Erfasst_am"]
SPALTEN = ["Datum", "Nr", "Karte", "Grade", "Median_USD", "Verkaeufe",
           "Tage", "Low_USD", "High_USD", "Letzter_Verkauf_USD", "Letzter_Verkauf_Datum", "Link"]

EBAY_KATEGORIE = "183454"   # CCG Individual Cards
EBAY_DOMAIN = {"EBAY_US": "www.ebay.com", "EBAY_DE": "www.ebay.de", "EBAY_GB": "www.ebay.co.uk",
               "EBAY_FR": "www.ebay.fr", "EBAY_IT": "www.ebay.it", "EBAY_ES": "www.ebay.es",
               "EBAY_CA": "www.ebay.ca", "EBAY_AU": "www.ebay.com.au", "EBAY_CH": "www.ebay.ch"}
TITEL_AUSSCHLUSS = ["unlimited", "no symbol", "scratch", "error", "lot", "proxy", "custom",
                    "reprint", "japanese", "japan", "korean", "chinese", "fake", "replica",
                    "shadowless", "sticker", "binder", "empty", "slab only", "case only",
                    "non-holo", "non holo", "nonholo", "non-foil", "non foil", "no holo", "kein holo",
                    "ohne holo", "spanish", "espanol", "español", "german",
                    "deutsch", "french", "francais", "français", "italian", "italiano", "portuguese",
                    "dutch", "polish"]
ANDERE_GRADER = ["psa", "cgc", "bgs", "beckett", "sgc", "tag", "ace", "ags"]
IN_ACTIONS = os.environ.get("GITHUB_ACTIONS") == "true"


def jetzt():
    return dt.datetime.now(ZEITZONE)


def heute():
    return jetzt().date().isoformat()


def angebots_karten():
    return [k for k in KARTEN if k[0] not in ANGEBOT_OHNE]


# ------------------------------------------------------------------ PokeInvest
def key_laden():
    key = os.environ.get("POKEINVEST_API_KEY", "").strip()
    if not key:
        sys.exit("Kein PokeInvest-Key. Im Repo unter Settings -> Secrets and variables -> Actions "
                 "das Secret POKEINVEST_API_KEY anlegen (Key holen: Workflow 'PokeInvest-Key anfordern').")
    return key


def key_anfordern(email):
    r = requests.post(f"{BASIS}/data-api/free", data={"email": email}, timeout=30)
    try:
        daten = r.json()
    except ValueError:
        sys.exit(f"Unerwartete Antwort ({r.status_code}): {r.text[:300]}")
    key = daten.get("api_key")
    if not key:
        sys.exit(f"Kein Key erhalten ({r.status_code}): {daten}")
    if IN_ACTIONS:
        print(f"::add-mask::{key}")  # Key im öffentlichen Log verbergen
        zusammenfassung(
            "## Dein PokeInvest-Key\n\n"
            f"`{key}`\n\n"
            "Kopiere ihn und lege ihn im Repo unter **Settings → Secrets and variables → Actions → "
            "New repository secret** mit dem Namen `POKEINVEST_API_KEY` an.\n\n"
            f"Kontingent: {daten.get('calls_per_month', '?')} Abfragen/Monat.\n")
        print("Key erhalten – siehe Zusammenfassung dieses Laufs (Summary).")
    else:
        print(f"Dein Key: {key}")


def preise_holen(session, karten_id):
    for versuch in range(3):
        r = session.get(f"{BASIS}/api/prices/{karten_id}", timeout=30)
        if r.status_code == 404:
            raise RuntimeError("Karte bei PokeInvest nicht gefunden (ID prüfen)")
        if r.status_code == 401:
            sys.exit("API-Key ungültig (401). Neuen Key mit --key-anfordern holen.")
        if r.status_code == 429:
            sys.exit("Monatskontingent aufgebraucht (429). Reset am Monatsersten.")
        if r.status_code >= 500 and versuch < 2:
            time.sleep(5 * (versuch + 1))
            continue
        r.raise_for_status()
        return r.json()
    raise RuntimeError("Server antwortet nicht")


def gleicher_grade(a, b):
    try:
        return float(a) == float(b)
    except (TypeError, ValueError):
        return str(a).strip() == str(b).strip()


def grade_eintrag(daten, grader, grade):
    for e in daten.get("graded") or []:
        if str(e.get("grader", "")).upper() == grader.upper() and gleicher_grade(e.get("grade"), grade):
            return e
    return None



def geld(x):
    return "—" if x is None else f"${float(x):,.2f}"


def datum_de(text):
    """'2026-11-28' oder '2026-11-28T14:03:00Z' -> '28.11.2026'"""
    try:
        return dt.date.fromisoformat(str(text)[:10]).strftime("%d.%m.%Y")
    except ValueError:
        return str(text)



# ------------------------------------------------------------------ CSV
def csv_lesen():
    if not CSV_DATEI.exists():
        return []
    with open(CSV_DATEI, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f, delimiter=";"))


def csv_anhaengen(zeilen):
    DATEN.mkdir(exist_ok=True)
    neu = not CSV_DATEI.exists()
    with open(CSV_DATEI, "a", encoding="utf-8", newline="") as f:
        w = csv.writer(f, delimiter=";")
        if neu:
            w.writerow(SPALTEN)
        w.writerows(zeilen)


def letzter_preis(alt, nr, grade, tag):
    for z in reversed(alt):
        if z["Nr"] == str(nr) and z["Grade"] == grade and z["Datum"] < tag and z["Median_USD"]:
            return float(z["Median_USD"])
    return None


def mediane_laden():
    """Letzter bekannter Median je (Nr, Grade) aus der CSV."""
    m = {}
    for z in csv_lesen():
        if z["Median_USD"]:
            m[(int(z["Nr"]), z["Grade"])] = (float(z["Median_USD"]), z["Datum"])
    return m


# ------------------------------------------------------------------ Zusammenfassung (GitHub)
def zusammenfassung(text):
    """Schreibt Markdown in die Zusammenfassung des Actions-Laufs (lokal: Konsole)."""
    ziel = os.environ.get("GITHUB_STEP_SUMMARY")
    if ziel:
        with open(ziel, "a", encoding="utf-8") as f:
            f.write(text + "\n")
    elif not IN_ACTIONS:
        print("\n" + text)


def md(text):
    return str(text).replace("|", "\\|").replace("\n", " ")


def prozent_text(d, vorher):
    if d is None or not vorher:
        return ""
    return f"{'+' if d >= 0 else ''}{d / vorher * 100:.1f} %"


# ------------------------------------------------------------------ 1. Preise
def preise_lauf(key):
    """Täglich: PokeInvest-Mediane + PriceCharting-Werte/Verkäufe, dann Zusammenfassung."""
    tag = heute()
    code = pokeinvest_lauf(key, tag)
    if PRICECHARTING_AKTIV:
        print()
        try:
            pricecharting_lauf(tag)
        except Exception as e:
            print(f"PriceCharting fehlgeschlagen: {e}", file=sys.stderr)
    for aktiv, name, lauf in ((COMPS_AKTIV, "CompsAPI", comps_lauf), (CARDAPI_AKTIV, "The Card API", cardapi_lauf)):
        if aktiv:
            print()
            try:
                lauf(tag)
            except Exception as e:
                print(f"{name} fehlgeschlagen: {e}", file=sys.stderr)
                zusammenfassung(f"**{name} fehlgeschlagen:** {md(str(e))}")
    preis_zusammenfassung(tag)
    return code


def pokeinvest_lauf(key, tag):
    alt = csv_lesen()
    fertig = {z["Nr"] for z in alt if z["Datum"] == tag}
    offen = [k for k in KARTEN if str(k[0]) not in fertig]
    if not offen:
        print(f"PokeInvest: für {tag} sind schon alle Preise gespeichert.")
        return 0

    s = requests.Session()
    s.headers.update({"X-API-Key": key, "User-Agent": "jungle-preise/1.0"})
    print(f"{tag}: {len(offen)} Karten bei PokeInvest abfragen ...\n")

    neue, fehler = [], 0
    for i, (nr, name, kid) in enumerate(offen):
        try:
            daten = preise_holen(s, f"pi_{API_ID[nr]}")
        except Exception as e:
            fehler += 1
            print(f"  #{nr:<2} {name:<11} Fehler: {e}", file=sys.stderr)
            continue
        link = f"{BASIS}/card/{kid}"
        for grader, grade in PREIS_GRADES:
            label = f"{grader} {grade}"
            e = grade_eintrag(daten, grader, grade) or {}
            median = e.get("median_usd")
            neu_v = e.get("newest_sale") or {}
            print(f"  #{nr:<2} {name:<11} {label:<7} {geld(median):>11}  {e.get('sales', '')} Verk.")
            neue.append([tag, nr, name, label,
                         "" if median is None else f"{float(median):.2f}",
                         e.get("sales", ""), e.get("window_days", ""),
                         e.get("low_usd", ""), e.get("high_usd", ""),
                         neu_v.get("usd", ""), neu_v.get("date", ""), link])
        if i < len(offen) - 1:
            time.sleep(1)

    csv_anhaengen(neue)
    print(f"\nGespeichert in daten/{CSV_DATEI.name}  ({len(offen) - fehler} Karten, {fehler} Fehler)")
    return 1 if fehler == len(offen) else 0


# ------------------------------------------------------------------ PriceCharting (Webseite)
def pc_url(nr, name):
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return f"{PC_BASIS}/game/pokemon-jungle/{slug}-1st-edition-{nr}"


def pc_zahl(text):
    t = re.sub(r"[^\d.]", "", text or "")
    return float(t) if t else None


def pc_seite_lesen(session, url):
    """Liest PSA-9-/PSA-10-Wert und die PSA-9-Einzelverkäufe einer PriceCharting-Kartenseite."""
    from bs4 import BeautifulSoup
    r = session.get(url, timeout=30)
    r.raise_for_status()
    soup = BeautifulSoup(r.text, "html.parser")

    def wert(html_id):
        td = soup.find(id=html_id)
        span = td.find("span", class_="price") if td else None
        return pc_zahl(span.get_text(strip=True)) if span else None

    verkaeufe, gesehen = [], set()
    for box in soup.find_all("div", class_="completed-auctions-graded"):   # Bereich "Grade 9"
        for tr in box.find_all("tr"):
            d, t, n = (tr.find("td", class_=c) for c in ("date", "title", "numeric"))
            if not (d and t and n):
                continue
            titel_a = t.find("a")
            titel = " ".join((titel_a or t).get_text(" ", strip=True).split())
            tl = titel.lower()
            # nur PSA 9 (nicht 9.5, keine anderen Grader, keine Sonderversionen)
            if not re.search(r"\bpsa\b[^\d]{0,15}9(?!\.\d|\d)", tl):
                continue
            if any(re.search(rf"\b{g}\b", tl) for g in ANDERE_GRADER if g != "psa"):
                continue
            if any(w in tl for w in ("unlimited", "no symbol", "japanese", " lot ")):
                continue
            preise = n.find_all("span", class_="js-price")
            bezahlt = next((pc_zahl(sp.get_text()) for sp in preise
                            if "listed-price-inline" not in (sp.get("class") or [])), None)
            gelistet = next((pc_zahl(sp.get_text()) for sp in preise
                             if "listed-price-inline" in (sp.get("class") or [])), None)
            quelle = re.search(r"\[([^\]]+)\]", t.get_text(" ", strip=True))
            kennung = tr.get("id") or (titel_a.get("href") if titel_a else titel)
            if kennung in gesehen or bezahlt is None:
                continue
            gesehen.add(kennung)
            verkaeufe.append({
                "id": kennung, "datum": d.get_text(strip=True), "preis": bezahlt, "gelistet": gelistet,
                "best_offer": gelistet is not None, "quelle": quelle.group(1) if quelle else "",
                "titel": titel, "link": (titel_a.get("href") or "").split("?")[0] if titel_a else ""})
    verkaeufe.sort(key=lambda v: v["datum"], reverse=True)
    return {"psa9": wert("graded_price"), "psa10": wert("manual_only_price"), "verkaeufe": verkaeufe}


def pc_csv_lesen(datei):
    if not datei.exists():
        return []
    with open(datei, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f, delimiter=";"))


def pc_csv_anhaengen(datei, spalten, zeilen):
    DATEN.mkdir(exist_ok=True)
    neu = not datei.exists()
    with open(datei, "a", encoding="utf-8", newline="") as f:
        w = csv.writer(f, delimiter=";")
        if neu:
            w.writerow(spalten)
        w.writerows(zeilen)


def pricecharting_lauf(tag):
    alt = pc_csv_lesen(PC_CSV)
    fertig = {z["Nr"] for z in alt if z["Datum"] == tag}
    offen = [k for k in KARTEN if str(k[0]) not in fertig]
    if not offen:
        print(f"PriceCharting: für {tag} schon gespeichert.")
        return
    alle_verkaeufe = pc_csv_lesen(PC_VERKAEUFE_CSV)
    bekannte = {z["ID"] for z in alle_verkaeufe}

    s = requests.Session()
    s.headers.update({"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                                    "(KHTML, like Gecko) Chrome/131.0 Safari/537.36",
                      "Accept-Language": "en-US,en;q=0.9"})
    print(f"PriceCharting: {len(offen)} Karten abfragen ...\n")
    werte, neue_verkaeufe = [], []
    for i, (nr, name, _) in enumerate(offen):
        url = pc_url(nr, name)
        try:
            d = pc_seite_lesen(s, url)
        except Exception as e:
            print(f"  #{nr:<2} {name:<11} Fehler: {e}", file=sys.stderr)
            continue
        v = d["verkaeufe"]
        neuester = v[0] if v else {}
        print(f"  #{nr:<2} {name:<11} PSA 9 {geld(d['psa9']):>11} | {len(v):>2} PSA-9-Verkäufe, "
              f"neuester {neuester.get('datum', '—')} {geld(neuester.get('preis')) if v else ''}")
        werte.append([tag, nr, name,
                      "" if d["psa9"] is None else f"{d['psa9']:.2f}",
                      "" if d["psa10"] is None else f"{d['psa10']:.2f}",
                      neuester.get("datum", ""),
                      "" if not v else f"{neuester['preis']:.2f}", len(v), url])
        for x in v:
            if x["id"] in bekannte or doppelt(nr, x["datum"], x["preis"], x["quelle"], alle_verkaeufe):
                continue
            if x.get("titel") and karte_falsch(x["titel"], nr):
                continue                   # z. B. Non-Holo, falsche Nummer, anderes Set
            bekannte.add(x["id"])
            neue_verkaeufe.append([x["datum"], nr, name, "PSA 9", f"{x['preis']:.2f}",
                                   "" if x["gelistet"] is None else f"{x['gelistet']:.2f}",
                                   "ja" if x["best_offer"] else "", x["quelle"], x["titel"],
                                   x["link"], x["id"], tag])
        if i < len(offen) - 1:
            time.sleep(PC_PAUSE)

    pc_csv_anhaengen(PC_CSV, PC_SPALTEN, werte)
    neue_verkaeufe.sort(key=lambda z: z[0])
    pc_csv_anhaengen(PC_VERKAEUFE_CSV, PC_VERKAUF_SPALTEN, neue_verkaeufe)
    print(f"\nPriceCharting gespeichert: {len(werte)} Karten, {len(neue_verkaeufe)} neue PSA-9-Verkäufe.")


# ------------------------------------------------------------------ Neue Verkäufe (CompsAPI, The Card API)
def quelle_familie(q):
    return (q or "").strip().split(" ")[0].lower()      # "Fanatics Collect" -> "fanatics"


def doppelt(nr, datum, preis, quelle, bestehende):
    """Derselbe Verkauf aus einer anderen Quelle? (gleiche Karte, gleiche Plattform, ±1 Tag, ±1 %)"""
    try:
        d = dt.date.fromisoformat(datum[:10])
        preis = float(preis)
    except (ValueError, TypeError):
        return False
    fam = quelle_familie(quelle)
    for z in bestehende:
        if str(z.get("Nr")) != str(nr) or quelle_familie(z.get("Quelle")) != fam or not z.get("Preis_USD"):
            continue
        try:
            if (abs((dt.date.fromisoformat(z["Verkaufsdatum"][:10]) - d).days) <= 1
                    and abs(float(z["Preis_USD"]) - preis) <= max(1.0, preis * 0.01)):
                return True
        except ValueError:
            continue
    return False


def verkauf_karte(titel, card_number=None, grader=None, grade=None, sprache=None, first_edition=None):
    """Welche der 16 Holo-Karten ist das (nur PSA 9, 1st Edition, Englisch)? -> (nr, name) oder None"""
    t = f" {titel.lower()} "
    if any(w in t for w in VERKAUF_AUSSCHLUSS):
        return None
    if grader and str(grader).upper() != "PSA":
        return None
    if grade not in (None, "") and str(grade).replace(".0", "") != "9":
        return None
    if first_edition is False:
        return None
    if sprache and str(sprache).lower() not in ("en", "english", "eng"):
        return None
    # anderer Grade ausdrücklich im Titel (z. B. "PSA 5") -> nie PSA 9
    g = re.search(r"\bpsa(?![a-z])\s*(?:gem\s*mint|mint|nm-?mt|ex-?mt|vg-?ex|ex|good|vg)?\s*(\d{1,2}(?:\.5)?)(?![\d.])", t)
    if g and g.group(1) != "9":
        return None
    ohne_grade = grade in (None, "")
    nummer = None
    m = re.match(r"\s*0?(\d{1,2})\b", str(card_number or ""))
    if m:
        nummer = int(m.group(1))
    for nr, name, _ in KARTEN:
        if nummer is not None and nummer != nr:
            continue
        if grader is None or ohne_grade:   # Grade unbekannt -> "PSA 9" muss im Titel stehen
            if titel_passt(titel, nr, name, "PSA", "9"):
                return nr, name
        elif karte_passt(titel, nr, name):
            return nr, name
    return None


VERKAEUFE_GESPERRT = DATEN / "verkaeufe_gesperrt.txt"   # von Hand aussortierte Verkäufe (eine ID pro Zeile)


def gesperrte_verkaeufe():
    try:
        return {z.split("#")[0].strip() for z in VERKAEUFE_GESPERRT.read_text(encoding="utf-8").splitlines()} - {""}
    except FileNotFoundError:
        return set()


def verkaeufe_speichern(neu, quelle_name):
    gesperrt = gesperrte_verkaeufe()
    neu = [z for z in neu if z[10] not in gesperrt]
    neu.sort(key=lambda x: x[0])
    pc_csv_anhaengen(PC_VERKAEUFE_CSV, PC_VERKAUF_SPALTEN, neu)
    for x in neu:
        bo = " (Best Offer)" if x[6] == "ja" else ""
        print(f"  {x[0]}  #{x[1]:<2} {x[2]:<11} {geld(x[4]):>10}{bo}  {x[7]}")
    print(f"{quelle_name}: {len(neu)} neue PSA-9-Verkäufe gespeichert.")


def comps_zaehler():
    try:
        z = json.loads(COMPS_ZAEHLER.read_text(encoding="utf-8"))
    except (FileNotFoundError, ValueError):
        z = {}
    monat, tag = jetzt().strftime("%Y-%m"), heute()
    if z.get("monat") != monat:
        z.update(monat=monat, anzahl=0)
    if z.get("tag") != tag:
        z.update(tag=tag, heute=0)
    z.setdefault("gesamt", 0)
    return z


def comps_lauf(tag):
    """eBay-Verkäufe über CompsAPI (Gratis-Plan, 100 Anfragen/Monat): echte Best-Offer-Preise, am selben Tag."""
    key = os.environ.get("COMPSAPI_KEY", "").strip()
    if not key:
        print("CompsAPI: Secret COMPSAPI_KEY fehlt -> übersprungen.")
        return
    z = comps_zaehler()
    erster = z["gesamt"] == 0 or (SETS_AKTIV and not SETS_CSV.exists())
    tage = COMPS_START_TAGE if erster else COMPS_TAGE
    max_seiten = 3 if erster else 2
    alle = pc_csv_lesen(PC_VERKAEUFE_CSV)
    bekannte = {x["ID"] for x in alle}
    sets = SetSammler()
    neu, gelesen = [], 0
    for seite in range(1, max_seiten + 1):
        if z["anzahl"] >= COMPS_MAX_MONAT or z["heute"] >= COMPS_MAX_TAG:
            print(f"CompsAPI: Grenze erreicht (Monat {z['anzahl']}/{COMPS_MAX_MONAT}, heute {z['heute']}) -> Stopp.")
            break
        z["anzahl"] += 1
        z["heute"] += 1
        z["gesamt"] += 1
        DATEN.mkdir(exist_ok=True)
        COMPS_ZAEHLER.write_text(json.dumps(z, indent=1) + "\n", encoding="utf-8")   # vor der Anfrage zählen
        r = requests.get(COMPS_URL, headers={"Authorization": f"Bearer {key}"}, timeout=90, params={
            "q": VERKAEUFE_SUCHE, "days": tage, "best_offer": 1, "cards": 1, "size": 240, "page": seite})
        if r.status_code == 429:
            print(f"CompsAPI: Limit erreicht (HTTP 429: {r.text[:150]}) -> Stopp.")
            break
        if r.status_code != 200:
            raise RuntimeError(f"CompsAPI HTTP {r.status_code}: {r.text[:200]}")
        d = r.json()
        items = d.get("items") or []
        gelesen += len(items)
        for it in items:
            titel = it.get("title") or ""
            c = it.get("card") or {}
            karte = verkauf_karte(titel, c.get("card_number"), c.get("grader"), c.get("grade"),
                                  c.get("language"), c.get("first_edition"))
            preis, datum = it.get("price"), (it.get("last_sold") or it.get("ended_at") or "")[:10]
            if not isinstance(preis, (int, float)) or preis <= 0 or len(datum) != 10:
                continue
            vid = f"ebay-{it.get('item_id')}"
            if not karte:
                sets.pruefen(titel, datum, "eBay", preis, "ja" if it.get("best_offer") else "",
                             (it.get("url") or "").split("?")[0], vid, tag)
                continue
            if vid in bekannte or doppelt(karte[0], datum, preis, "eBay", alle):
                continue
            bekannte.add(vid)
            neu.append([datum, karte[0], karte[1], "PSA 9", f"{preis:.2f}", "",
                        "ja" if it.get("best_offer") else "", "eBay", titel,
                        (it.get("url") or "").split("?")[0], vid, tag])
        if not d.get("next_page") or len(items) < 240:
            break
    print(f"CompsAPI: {gelesen} Verkäufe ({tage} Tage) gelesen. Anfragen diesen Monat: {z['anzahl']}/{COMPS_MAX_MONAT}.")
    verkaeufe_speichern(neu, "CompsAPI")
    sets.speichern("CompsAPI")


def cardapi_lauf(tag):
    """Fanatics Collect, Goldin, eBay-Auktionen u. a. über The Card API (Gratis-Plan: 2.000 Zeilen/Tag).
    Nur Verkäufe mit bestätigtem Preis (bei eBay-Best-Offer fehlt er dort -> kommt von CompsAPI)."""
    key = os.environ.get("CARDAPI_KEY", "").strip()
    if not key:
        print("The Card API: Secret CARDAPI_KEY fehlt -> übersprungen.")
        return
    stand_txt = CARDAPI_STAND.read_text(encoding="utf-8") if CARDAPI_STAND.exists() else ""
    erster = not stand_txt or (SETS_AKTIV and "sets" not in stand_txt)
    ab = (dt.date.fromisoformat(tag) - dt.timedelta(days=CARDAPI_START_TAGE if erster else CARDAPI_TAGE)).isoformat()
    alle = pc_csv_lesen(PC_VERKAEUFE_CSV)
    bekannte = {x["ID"] for x in alle}
    sets = SetSammler()
    neu, gelesen = [], 0
    for seite in range(1, 4):
        r = requests.get(CARDAPI_URL, headers={"x-market-api-key": key}, timeout=90,
                         params={"q": VERKAEUFE_SUCHE.replace(" psa", " PSA"), "date_from": ab,
                                 "limit": 200, "page": seite})
        if r.status_code != 200:
            raise RuntimeError(f"The Card API HTTP {r.status_code}: {r.text[:200]}")
        d = r.json()
        rows = d.get("data") or []
        gelesen += len(rows)
        for x in rows:
            titel, preis = x.get("title") or "", x.get("price_usd")
            datum = str(x.get("sale_date") or "")[:10]
            if not isinstance(preis, (int, float)) or preis <= 0 or len(datum) != 10:
                continue
            karte = verkauf_karte(titel, x.get("card_number"), x.get("grading_company") or x.get("grader"),
                                  x.get("grade"))
            plattform = x.get("platform") or "?"
            rid = str(x.get("id") or "")
            vid = f"ebay-{rid}" if plattform == "eBay" and rid.isdigit() else f"cardapi-{rid}"
            if not karte:
                typ = (x.get("listing_type") or "").lower().replace("_", "")
                sets.pruefen(titel, datum, plattform, preis, "ja" if typ == "bestoffer" else "",
                             x.get("listing_url") or "", vid, tag)
                continue
            if vid in bekannte or doppelt(karte[0], datum, preis, plattform, alle):
                continue
            bekannte.add(vid)
            alle.append({"Nr": str(karte[0]), "Quelle": plattform, "Verkaufsdatum": datum, "Preis_USD": f"{preis}"})
            typ = x.get("listing_type") or ""
            neu.append([datum, karte[0], karte[1], "PSA 9", f"{preis:.2f}", "",
                        "ja" if typ.lower().replace("_", "") == "bestoffer" else "",
                        plattform + (" (Auktion)" if typ == "auction" and plattform != "eBay" else ""),
                        titel, x.get("listing_url") or "", vid, tag])
        pg = d.get("pagination") or {}
        if not (pg.get("has_more") or pg.get("next_cursor") or pg.get("next_page")) or len(rows) < 200:
            break
    DATEN.mkdir(exist_ok=True)
    CARDAPI_STAND.write_text(tag + (" sets" if SETS_AKTIV else "") + "\n", encoding="utf-8")
    print(f"The Card API: {gelesen} Verkäufe seit {ab} gelesen.")
    verkaeufe_speichern(neu, "The Card API")
    sets.speichern("The Card API")


# ------------------------------------------------------------------ Sets & Lots
SET_WOERTER = ("lot", "set", "bundle", "collection", "holos", "complete", "sammlung", "konvolut")
KOMPLETT_MUSTER = (r"complete\s+(?:1st\s+edition\s+)?(?:jungle\s+)?holo\s+set", r"complete\s+set",
                   r"full\s+(?:16\s+)?(?:holo\s+)?(?:rares?\s+)?set", r"(?<![#\d/])\b16\s+holo\s+(?:rares?\s+)?set", r"\ball\s+16\b", r"\b16\s*/\s*16\b", r"(?<![#\d/])(?<!#\s)\b16\s+holos\b",
                   r"set\s+of\s+16", r"\b1\s*-\s*16\b", r"master\s+set")


def set_erkennen(titel, grader=None):
    """Set/Lot aus mehreren Jungle-1st-Edition-Holos in PSA? -> {"karten": [nr...], "komplett", "grades"} oder None"""
    t = f" {titel.lower()} "
    if "jungle" not in t or not re.search(r"\b(1st|first)\b|\b1\.\s?(ed|auflage)|erste\s+(edition|auflage)", t):
        return None
    if re.search(r"/\s*(82|102|62|75|105|111|132|130|64\d)\b", t):
        return None                        # Kartennummer aus einem anderen Set (z. B. Team Rocket /82)
    if "psa" not in t and str(grader or "").upper() != "PSA":
        return None
    if any(w in t for w in TITEL_AUSSCHLUSS if w not in ("lot", "binder")):
        return None
    if any(w in t for w in ("non-holo", "non holo", "nonholo", "raw", "ungraded")):
        return None
    karten = [nr for nr, name, _ in KARTEN if re.search(name_muster(name), t)]
    komplett = any(re.search(m, t) for m in KOMPLETT_MUSTER) and "holo" in t
    if len(karten) == 1:
        return None                        # genau eine Karte im Titel -> Einzelkarte, kein Set
    ohne_setname = re.sub(r"jungle\s+set", " ", t)   # "Jungle Set" ist nur der Name der Serie
    ist_set = len(karten) >= 2 or komplett or (
        "holo" in t and any(re.search(rf"\b{w}\b", ohne_setname) for w in SET_WOERTER))
    if not ist_set:
        return None
    if komplett and len(karten) < 2:
        karten = [nr for nr, _, _ in KARTEN]
    grades = sorted(set(re.findall(r"psa\s*(?:gem\s*mint\s*|mint\s*|nm-mt\s*)?(\d{1,2}(?:\.5)?)\b", t)),
                    key=lambda g: float(g))
    for von, bis in re.findall(r"psa\s*(\d{1,2})\s*(?:-|to|–)\s*(\d{1,2})\b", t):
        grades += [von, bis]
    grades = sorted({g for g in grades if 1 <= float(g) <= 10}, key=float)
    return {"karten": karten, "komplett": komplett, "grades": grades}


def set_karten_text(karten, komplett=False):
    if komplett or len(karten) == len(KARTEN):
        return "komplettes Holo-Set (16)"
    if not karten:
        return "Karten nicht im Titel"
    namen = {nr: name for nr, name, _ in KARTEN}
    return f"{len(karten)} Karten: " + ", ".join(f"#{nr} {namen[nr]}" for nr in sorted(karten))


def set_referenz(karten, grades):
    """Summe der PSA-9-Vergleichswerte der erkannten Karten (nur Orientierung, wenn nicht alles PSA 9)."""
    if not karten:
        return None, ""
    letzte_x = letzte_x_laden()
    mediane = mediane_laden()
    summe, fehlt = 0.0, 0
    for nr in karten:
        w = (letzte_x.get((nr, "PSA 9")) or (None,))[0] or (mediane.get((nr, "PSA 9")) or (None,))[0]
        if w:
            summe += w
        else:
            fehlt += 1
    if not summe:
        return None, ""
    txt = f"Summe PSA-9-Vergleich {geld(summe)}"
    if fehlt:
        txt += f" ({fehlt} Karte(n) ohne Wert)"
    if grades and set(grades) != {"9"}:
        txt += " · gemischte Noten – nur Orientierung"
    return summe, txt


class SetSammler:
    """Sammelt verkaufte Sets/Lots aus einem Abruf und speichert neue in daten/sets_verkauft.csv."""
    def __init__(self):
        self.alt = pc_csv_lesen(SETS_CSV)
        self.ids = {z["ID"] for z in self.alt}
        self.neu = []

    def pruefen(self, titel, datum, quelle, preis, bo, link, vid, tag):
        if not SETS_AKTIV:
            return
        s_ = set_erkennen(titel)
        if not s_ or vid in self.ids:
            return
        for z in self.alt:     # dasselbe Set aus einer anderen Quelle?
            if (abs(float(z["Preis_USD"] or 0) - preis) <= max(1.0, preis * 0.01)
                    and abs((dt.date.fromisoformat(z["Verkaufsdatum"]) - dt.date.fromisoformat(datum)).days) <= 1):
                return
        self.ids.add(vid)
        zeile = [datum, quelle, f"{preis:.2f}", bo, ",".join(map(str, s_["karten"])),
                 "ja" if s_["komplett"] else "", ", ".join(s_["grades"]), titel, link, vid, tag]
        self.neu.append(zeile)
        self.alt.append(dict(zip(SET_SPALTEN, zeile)))

    def speichern(self, name):
        if not SETS_AKTIV:
            return
        self.neu.sort(key=lambda z: z[0])
        DATEN.mkdir(exist_ok=True)
        if not SETS_CSV.exists():
            pc_csv_anhaengen(SETS_CSV, SET_SPALTEN, [])
        pc_csv_anhaengen(SETS_CSV, SET_SPALTEN, self.neu)
        for z in self.neu:
            print(f"  SET {z[0]}  {geld(z[2]):>11}  {z[1]:<16} {z[7][:80]}")
        print(f"{name}: {len(self.neu)} neue Sets/Lots gespeichert.")


def set_angebot(a, s_):
    """Angebots-Dict (eBay/Fanatics) zu einem Set-Angebot erweitern."""
    ref, ref_txt = set_referenz(s_["karten"], s_["grades"])
    a.update({"set": True, "karten": s_["karten"], "komplett": s_["komplett"], "grades": s_["grades"],
              "karten_text": set_karten_text(s_["karten"], s_["komplett"]), "nr": 0, "name": "Set",
              "grade": "PSA " + "/".join(s_["grades"]) if s_["grades"] else "PSA",
              "vergleich": ref, "vergleich_text": ref_txt,
              "prozent": (a["gesamt_usd"] / ref * 100) if (ref and a.get("gesamt_usd")) else None})
    return a


# ------------------------------------------------------------------ Gleiche Angebote zusammenfassen
def cert_aus(a):
    c = str(a.get("cert") or "")
    if not c:
        m = re.search(r"(?:cert(?:ificate)?\s*#?\s*:?\s*)?\b(\d{8,10})\b", a.get("titel", ""), re.I)
        c = m.group(1) if m else ""
    return c


def zusammenfassen(angebote):
    """Dasselbe Angebot mehrfach (gleicher Link) oder auf mehreren Plattformen (gleiche PSA-Cert-Nr.,
    oder gleiche Karte + Grade + gleicher Sofortkaufpreis) -> ein Eintrag, günstigster zuerst, mit allen Links."""
    eindeutig, links = [], set()
    for a in angebote:
        l = (a.get("link") or "").split("?")[0]
        if l and l in links:
            continue
        links.add(l)
        eindeutig.append(a)
    eindeutig.sort(key=lambda a: (a.get("gesamt_usd") is None, a.get("gesamt_usd") or 0))
    gruppen = []
    for a in eindeutig:
        c = cert_aus(a)
        treffer = None
        for g in gruppen:
            h = g[0]
            if c and c == cert_aus(h):
                treffer, g_art = g, "gleiche PSA-Cert-Nr."
                break
            if (not a.get("auktion") and not h.get("auktion") and a["quelle"] != h["quelle"]
                    and a.get("nr") == h.get("nr") and a.get("grade") == h.get("grade") and a.get("nr")
                    and a.get("gesamt_usd") and h.get("gesamt_usd")
                    and abs(a["gesamt_usd"] - h["gesamt_usd"]) <= max(1.0, h["gesamt_usd"] * 0.005)
                    and not (cert_aus(h) and c)):
                treffer, g_art = g, "gleicher Preis – vermutlich dasselbe Angebot"
                break
        if treffer:
            treffer.append(a)
            treffer[0].setdefault("gleich_grund", g_art)
        else:
            gruppen.append([a])
    ergebnis = []
    for g in gruppen:
        h = g[0]
        if len(g) > 1:
            h["weitere"] = [{"quelle": x["quelle"], "gesamt_usd": x.get("gesamt_usd"), "link": x["link"],
                             "typ": x.get("typ", "")} for x in g[1:]]
            h["quellen"] = " + ".join(dict.fromkeys([h["quelle"]] + [x["quelle"] for x in g[1:]]))
        ergebnis.append(h)
    return ergebnis


def pc_letzte_verkaeufe(nr, anzahl=3):
    """Die letzten PSA-9-Verkäufe einer Karte aus daten/verkaeufe_psa9.csv."""
    v = [z for z in pc_csv_lesen(PC_VERKAEUFE_CSV) if z["Nr"] == str(nr)]
    v.sort(key=lambda z: z["Verkaufsdatum"], reverse=True)
    return v[:anzahl]


def pc_werte_laden():
    """Letzter PriceCharting-PSA-9-Wert je Karte."""
    m = {}
    for z in pc_csv_lesen(PC_CSV):
        if z["PSA9_USD"]:
            m[int(z["Nr"])] = (float(z["PSA9_USD"]), z["Datum"])
    return m


def verkauf_kurz(z):
    bo = " (Best Offer)" if z.get("Best_Offer") == "ja" else ""
    return f'{datum_de(z["Verkaufsdatum"])[:6]} {geld(z["Preis_USD"])}{bo}'


def preis_zusammenfassung(tag):
    alle = csv_lesen()
    pc = {int(z["Nr"]): z for z in pc_csv_lesen(PC_CSV) if z["Datum"] == tag}
    zeilen = []
    gesamt = gesamt_pc = 0.0
    for nr, name, kid in KARTEN:
        z = next((z for z in reversed(alle) if z["Nr"] == str(nr) and z["Grade"] == "PSA 9"
                  and z["Datum"] == tag), None)
        m = float(z["Median_USD"]) if z and z["Median_USD"] else None
        if m is not None:
            gesamt += m
        vorher = letzter_preis(alle, nr, "PSA 9", tag) if m is not None else None
        d = m - vorher if (m is not None and vorher) else None
        p = pc.get(nr)
        pc_wert = float(p["PSA9_USD"]) if p and p["PSA9_USD"] else None
        if pc_wert is not None:
            gesamt_pc += pc_wert
        letzte = ", ".join(verkauf_kurz(v) for v in pc_letzte_verkaeufe(nr, 2))
        if not letzte and z and z["Letzter_Verkauf_USD"]:
            letzte = f'{datum_de(z["Letzter_Verkauf_Datum"])[:6]} {geld(z["Letzter_Verkauf_USD"])}'
        zeilen.append(f"| #{nr} [{md(name)}]({BASIS}/card/{kid}) | {geld(m)} | {prozent_text(d, vorher)} | "
                      f"[{geld(pc_wert)}]({pc_url(nr, name)}) | {md(letzte)} |")
    zusammenfassung(
        f"## PSA-9-Preise am {datum_de(tag)}\n\n"
        "| Karte | PokeInvest (Median 90 T.) | ggü. Vortag | PriceCharting | Letzte PSA-9-Verkäufe |\n"
        "|---|---:|---:|---:|---|\n" + "\n".join(zeilen) +
        f"\n\n**Alle zusammen:** PokeInvest {geld(gesamt)} · PriceCharting {geld(gesamt_pc)}\n\n"
        f"Prices by [PokeInvest]({BASIS}) · Werte und Verkäufe: [PriceCharting]({PC_BASIS})\n")


# ------------------------------------------------------------------ Schlüssel
def ebay_keys():
    cid = os.environ.get("EBAY_CLIENT_ID", "").strip()
    sec = os.environ.get("EBAY_CLIENT_SECRET", "").strip()
    return (cid, sec) if cid and sec else None


def reef_key():
    return os.environ.get("REEF_API_KEY", "").strip() or None


def fanatics_jetzt():
    """Fanatics nur im täglichen Lauf (und bei manuellem Start) -> ca. 4 Credits pro Tag.
    Der Workflow setzt FANATICS_JETZT=true/false; lokal immer."""
    wert = os.environ.get("FANATICS_JETZT")
    return True if wert is None else wert.strip().lower() == "true"


# ------------------------------------------------------------------ eBay
def ebay_token(cid, sec):
    auth = base64.b64encode(f"{cid}:{sec}".encode()).decode()
    r = requests.post("https://api.ebay.com/identity/v1/oauth2/token",
                      headers={"Authorization": f"Basic {auth}",
                               "Content-Type": "application/x-www-form-urlencoded"},
                      data={"grant_type": "client_credentials",
                            "scope": "https://api.ebay.com/oauth/api_scope"}, timeout=30)
    if r.status_code != 200:
        raise RuntimeError(f"eBay-Login fehlgeschlagen ({r.status_code}): {r.text[:200]}")
    return r.json()["access_token"]


_kurse = {"USD": 1.0}


def in_usd(betrag, waehrung):
    """Rechnet Fremdwährung per EZB-Kurs (frankfurter) in USD um; None wenn unbekannt."""
    if betrag is None:
        return None
    if waehrung not in _kurse:
        _kurse[waehrung] = None
        for url in (f"https://api.frankfurter.dev/v1/latest?base={waehrung}&symbols=USD",
                    f"https://api.frankfurter.app/latest?from={waehrung}&to=USD"):
            try:
                _kurse[waehrung] = float(requests.get(url, timeout=15).json()["rates"]["USD"])
                break
            except Exception:
                continue
    kurs = _kurse[waehrung]
    return None if kurs is None else betrag * kurs


def name_muster(name):
    woerter = re.findall(r"[a-z]+", name.lower())
    return r"\b" + r"[\s.\-]*".join(woerter) + r"\b"


def karte_passt(titel, nr, name):
    """Richtige Karte? (Name, Jungle, 1st Edition, Holo-Nummer, keine Sonderversion)"""
    t = titel.lower()
    if not re.search(name_muster(name), t):
        return False
    if "jungle" not in t or not re.search(r"\b(1st|first)\b|\b1\.\s?(ed|auflage)|erste\s+(edition|auflage)", t):
        return False
    return not karte_falsch(titel, nr)


def karte_falsch(titel, nr):
    """Eindeutig falsch? (Ausschlusswort, andere Karte im Titel, falsche Nummer, Non-Holo-Nummer, anderes Set)"""
    t = titel.lower()
    if re.search(r"\b(fossil|base set|team rocket|gym|neo)\b", t) and "jungle" not in t:
        return True
    if any(w in t for w in TITEL_AUSSCHLUSS):
        return True
    # versiegelte Booster-Packs (z. B. "Scyther Pack PSA 9" = Pack mit Scyther-Motiv), aber "pack fresh" ist ok
    if re.search(r"\bbooster\b", t) or (re.search(r"\bpacks?\b(?!\s*-?\s*fresh)", t)
                                         and not re.search(r"(from|out of|fresh)\s+(the\s+|a\s+)?pack", t)):
        return True
    if any(re.search(name_muster(n2), t) for nr2, n2, _ in KARTEN if nr2 != nr):
        return True                        # mehrere Karten im Titel -> Paket/Lot
    nummern = (re.findall(r"(?<!\d)0?(\d{1,2})\s*/\s*64(?!\d)", t) + re.findall(r"#\s*0?(\d{1,2})\b", t)
               + re.findall(r"\b(?:no|nr|number|card)\.?\s*#?\s*0?(\d{1,2})\b", t))
    if nummern and str(nr) not in nummern:
        return True                        # falsche Kartennummer
    # Non-Holo-Version derselben Karte hat in Jungle die Nummer + 16 (z. B. Flareon Holo #3, Non-Holo #19):
    # steht diese Nummer irgendwo im Titel (auch ohne # oder /64) und nicht die richtige -> Non-Holo
    if str(nr) not in nummern and re.search(rf"(?<![\d.,/$])0?{nr + 16}(?![\d.,%$])", t):
        return True
    return False


def titel_passt(titel, nr, name, grader, grade):
    """Richtige Karte UND richtiger Grade laut Titel (für eBay)."""
    if not karte_passt(titel, nr, name):
        return False
    t, g = titel.lower(), grader.lower()
    if not re.search(rf"\b{g}(?![a-z])[^\d]{{0,15}}{re.escape(grade)}(?!\.\d|\d)", t):   # auch "PSA9"
        return False
    if any(re.search(rf"\b{a}\b", t) for a in ANDERE_GRADER if a != g):
        return False
    return True


# ------------------------------------------------------------------ Fanatics Collect (über ReefAPI)
def reef_credits_gelesen():
    try:
        return int(REEF_CREDITS_DATEI.read_text(encoding="utf-8").strip() or 0)
    except (FileNotFoundError, ValueError):
        return 0


def reef_credits_speichern(wert):
    DATEN.mkdir(exist_ok=True)
    REEF_CREDITS_DATEI.write_text(f"{wert}\n", encoding="utf-8")


def fanatics_abschalten(grund):
    """Schaltet Fanatics dauerhaft ab (Datei im Repo) und erzeugt einmalig einen Hinweis."""
    if FANATICS_AUS_DATEI.exists():
        return
    DATEN.mkdir(exist_ok=True)
    FANATICS_AUS_DATEI.write_text(f"{jetzt():%Y-%m-%d %H:%M} {grund}\n", encoding="utf-8")
    BERICHT.mkdir(exist_ok=True)
    HINWEIS_DATEI.write_text(
        f"Die Fanatics-Collect-Suche wurde automatisch **abgeschaltet**, damit keine Kosten entstehen.\n\n"
        f"Grund: {grund}\n\n"
        f"eBay und die Preisabfragen laufen normal weiter.\n\n"
        f"Wieder einschalten (z. B. nach dem Kauf von ReefAPI-Credits): die Datei "
        f"`daten/{FANATICS_AUS_DATEI.name}` im Repo löschen und `daten/{REEF_CREDITS_DATEI.name}` "
        f"auf 0 setzen bzw. `FANATICS_GRATIS_CREDITS` anpassen.\n", encoding="utf-8")
    print(f"Fanatics Collect abgeschaltet: {grund}")


class GratisCreditsAufgebraucht(Exception):
    pass


def fanatics_suchen(key):
    """Holt alle aktiven Jungle-1st-Edition-Angebote (PSA etc.) in wenigen Abfragen.
    Zählt jede erfolgreiche Abfrage mit und hört rechtzeitig vor Ende der Gratis-Credits auf."""
    grader = sorted({g for g, _ in ANGEBOT_GRADES})
    grades = [float(x) for _, x in ANGEBOT_GRADES]
    zeilen, gesehen = [], set()
    # Fanatics-Titel lauten einheitlich "1999 Pokemon Jungle 1st Edition Holo <Name> #<Nr> PSA 9 ..."
    # -> eine gezielte Suche genügt (meist < 50 Treffer = 1 Abfrage = 2 Credits pro Tag)
    for gr, suchtext in [(g, q) for g in grader for q in FANATICS_SUCHEN]:
        for seite in range(1, FANATICS_MAX_SEITEN + 1):
            verbraucht = reef_credits_gelesen()
            if verbraucht + REEF_CREDITS_PRO_ABFRAGE > FANATICS_GRATIS_CREDITS - FANATICS_CREDITS_RESERVE:
                raise GratisCreditsAufgebraucht(
                    f"{verbraucht} von {FANATICS_GRATIS_CREDITS} Gratis-Credits verbraucht")
            body = {"query": suchtext, "category": "pokemon_english", "status": "live",
                    "grader": gr, "grade_min": min(grades), "grade_max": max(grades),
                    "sort": "price_asc", "limit": 50, "page": seite}
            r = requests.post("https://api.reefapi.com/fanaticscollect/v1/search", json=body,
                              headers={"x-api-key": key}, timeout=60)
            if r.status_code in (401, 403):
                raise RuntimeError(f"ReefAPI-Key ungültig ({r.status_code})")
            if r.status_code == 402:
                raise GratisCreditsAufgebraucht("ReefAPI meldet: Guthaben aufgebraucht (HTTP 402)")
            r.raise_for_status()
            daten = r.json()
            if not daten.get("ok", True):
                raise RuntimeError(str(daten)[:200])
            reef_credits_speichern(reef_credits_gelesen() + REEF_CREDITS_PRO_ABFRAGE)
            rows = (daten.get("data") or {}).get("rows") or []
            for row in rows:
                rid = row.get("listing_id") or row.get("url") or row.get("title")
                if rid not in gesehen:
                    gesehen.add(rid)
                    zeilen.append(row)
            if len(rows) < 50:
                break
            time.sleep(1)
    return zeilen


def fanatics_auswerten(row, median):
    typ_roh = (row.get("type") or "").lower()
    ende_dt = None
    if typ_roh in ("weekly", "premier"):
        preis = row.get("current_bid_usd") or row.get("starting_bid_usd") or row.get("price_usd")
        try:
            gebote = int(row.get("bid_count") or 0)
        except (TypeError, ValueError):
            gebote = 0
        if not row.get("current_bid_usd"):
            gebote = 0
        ende = row.get("ends_at") or ""
        try:
            ende_dt = dt.datetime.fromisoformat(str(ende).replace("Z", "+00:00")).astimezone(ZEITZONE)
            ende = ende_dt.strftime("%d.%m. %H:%M")
        except ValueError:
            pass
        typ = (f"{typ_roh.capitalize()}-Auktion ("
               + ("Startpreis, noch keine Gebote" if not gebote else f"aktuelles Gebot, {gebote} Gebot{'e' if gebote != 1 else ''}")
               + f", Gesamt inkl. {FANATICS_AUFGELD:.0%} Aufgeld), endet {ende}")
    else:
        gebote = None
        preis = row.get("buy_now_price_usd") or row.get("price_usd")
        typ = "Buy Now" + (" / Preisvorschlag" if row.get("allow_offers") else "")
    preis = float(preis or 0)
    # Auktionen: Käufer zahlt Gebot + Aufgeld -> erst damit mit Verkaufspreisen vergleichbar
    gesamt = round(preis * (1 + FANATICS_AUFGELD), 2) if typ_roh in ("weekly", "premier") else preis
    prozent = gesamt / median * 100 if (gesamt and median) else None
    hinweis = []
    if row.get("great_price"):
        hinweis.append("Fanatics: Great Price")
    if row.get("cert"):
        hinweis.append(f'Cert {row["cert"]}')
    if row.get("ships_internationally") is False:
        hinweis.append("kein internationaler Versand")
    karte_geb = round(gesamt * FANATICS_KARTENGEBUEHR, 2)
    auslief = round(gesamt * FANATICS_AUSLIEFERUNG, 2)
    zusatz = (f"Zusatzkosten (nicht im Preis): Kartenzahlung +2,9 % ≈ ${karte_geb:,.2f} · "
              f"Auslieferung aus dem Vault ca. 3 % ≈ ${auslief:,.2f} + FedEx-Versand · ggf. Einfuhrabgaben")
    return {"quelle": "Fanatics", "auktion": typ_roh in ("weekly", "premier"), "ende_dt": ende_dt,
            "titel": row.get("title", ""), "preis": preis, "versand": None,
            "versand_text": "Vault, Versand extra", "zusatz_text": zusatz,
            "zusatz_usd": round(karte_geb + auslief, 2), "gesamt": gesamt, "waehrung": "USD", "gesamt_usd": gesamt,
            "prozent": prozent, "typ": typ, "gebote": gebote, "geprueft": jetzt().isoformat(timespec="minutes"),
            "verkaeufer": " · ".join(hinweis),
            "link": row.get("url", "")}


def fanatics_angebote(mediane):
    key = reef_key()
    if not (FANATICS_AKTIV and key):
        if FANATICS_AKTIV:
            print("\nFanatics Collect: kein ReefAPI-Key (Secret REEF_API_KEY) -> übersprungen.")
        return [], [], [], []
    if FANATICS_AUS_DATEI.exists():
        print(f"\nFanatics Collect: abgeschaltet (Gratis-Credits aufgebraucht, siehe daten/{FANATICS_AUS_DATEI.name}).")
        return [], [], []
    print(f"\nFanatics-Collect-Suche ... ({reef_credits_gelesen()} von {FANATICS_GRATIS_CREDITS} Gratis-Credits verbraucht)")
    try:
        rows = fanatics_suchen(key)
    except GratisCreditsAufgebraucht as e:
        fanatics_abschalten(str(e))
        return [], [], []
    except Exception as e:
        return [], [f"Fanatics Collect: {e}"], []
    angebote, sets = [], []
    for row in rows:
        titel = row.get("title", "") + " " + (row.get("subtitle") or "")
        s_ = set_erkennen(titel, row.get("grader")) if SETS_AKTIV else None
        if s_:
            a = fanatics_auswerten(row, None)
            a["cert"] = row.get("cert")
            sets.append(set_angebot(a, s_))
            continue
        try:
            grade = float(row.get("grade"))
        except (TypeError, ValueError):
            continue
        for nr, name, _ in angebots_karten():
            if not karte_passt(titel, nr, name):
                continue
            for grader, g in ANGEBOT_GRADES:
                if str(row.get("grader", "")).upper() == grader.upper() and grade == float(g):
                    label = f"{grader} {g}"
                    median = (mediane.get((nr, label)) or (None,))[0]
                    a = fanatics_auswerten(row, median)
                    a.update({"nr": nr, "name": name, "grade": label, "median": median, "cert": row.get("cert")})
                    angebote.append(a)
            break
    print(f"  {len(rows)} Jungle-1st-Angebote geladen, {len(angebote)} passen zu deinen Karten/Grades, "
          f"{len(sets)} Sets/Lots.")
    return angebote, [], sets


def ebay_link(name, grader, grade, verkauft=False):
    q = f'{name} jungle 1st {grader} {grade} -unlimited -japanese -"no symbol" -lot'
    p = {"_nkw": q, "_sacat": EBAY_KATEGORIE, "_sop": "13" if verkauft else "15"}
    if verkauft:
        p.update({"LH_Sold": "1", "LH_Complete": "1"})
    return f"https://{EBAY_DOMAIN.get(EBAY_MARKT, 'www.ebay.com')}/sch/i.html?{urlencode(p)}"


# eBay-Suche je Karte ("..." = genau dieser Begriff, -non = ohne "non", z. B. Non-Holo)
EBAY_SUCHMUSTER = '{name} "{grader} {grade}" jungle (holo,foil,"{nr}/64") (edition,"1st ed") -non'
EBAY_MAX_SEITEN = 6     # je 100 Treffer; nach Preis sortiert -> alle Seiten holen, sonst fallen teure Karten raus


def ebay_abfrage(session, q, filt, kategorie=None):
    """Alle Treffer einer eBay-Suche (mehrere Seiten à 100). kategorie="" = ohne Kategoriefilter."""
    alle = []
    kat = EBAY_KATEGORIE if kategorie is None else kategorie
    for seite in range(EBAY_MAX_SEITEN):
        params = {"q": q, "filter": filt, "sort": "price", "limit": "100", "offset": str(seite * 100)}
        if kat:
            params["category_ids"] = kat
        r = session.get("https://api.ebay.com/buy/browse/v1/item_summary/search", timeout=30, params=params)
        if r.status_code == 429:
            raise RuntimeError("eBay-Tageslimit erreicht")
        r.raise_for_status()
        d = r.json()
        alle += d.get("itemSummaries") or []
        if not d.get("next") or len(alle) >= (d.get("total") or 0):
            break
        time.sleep(0.2)
    return alle


def ebay_suchen(session, name, grader, grade):
    filt = "conditionIds:{2750},buyingOptions:{FIXED_PRICE|AUCTION}"
    if EBAY_LIEFERLAND:
        filt += f",deliveryCountry:{EBAY_LIEFERLAND}"
    nr = next((k for k, n, _ in KARTEN if n == name), "")
    return ebay_abfrage(session, EBAY_SUCHMUSTER.format(name=name, nr=nr, grader=grader.lower(), grade=grade), filt)


def ebay_suchen_text(session, q, graded=True, kategorie=None):
    filt = "buyingOptions:{FIXED_PRICE|AUCTION}" + (",conditionIds:{2750}" if graded else "")
    if EBAY_LIEFERLAND:
        filt += f",deliveryCountry:{EBAY_LIEFERLAND}"
    return ebay_abfrage(session, q, filt, kategorie)


def angebot_auswerten(item, median):
    preis_obj = item.get("currentBidPrice") if "AUCTION" in item.get("buyingOptions", []) \
        and "FIXED_PRICE" not in item.get("buyingOptions", []) else item.get("price")
    preis_obj = preis_obj or item.get("price") or {}
    preis = float(preis_obj.get("value", 0) or 0)
    waehrung = preis_obj.get("currency", "USD")
    versand = None
    for o in item.get("shippingOptions") or []:
        kosten = (o.get("shippingCost") or {}).get("value")
        if kosten is not None:
            versand = float(kosten)
            break
    gesamt = preis + (versand or 0)
    gesamt_usd = in_usd(gesamt, waehrung)
    prozent = gesamt_usd / median * 100 if (gesamt_usd is not None and median) else None
    opts = item.get("buyingOptions", [])
    ende_dt = None
    gebote = None
    if "FIXED_PRICE" not in opts:
        try:
            gebote = int(item.get("bidCount") or 0)
        except (TypeError, ValueError):
            gebote = 0
        if not item.get("currentBidPrice"):
            gebote = 0                     # ohne Gebot liefert eBay nur den Startpreis
    if "FIXED_PRICE" in opts:
        typ = "Sofortkauf" + (" / Preisvorschlag" if "BEST_OFFER" in opts else "")
    else:
        ende = item.get("itemEndDate", "")
        try:
            ende_dt = dt.datetime.fromisoformat(ende.replace("Z", "+00:00")).astimezone(ZEITZONE)
            ende = ende_dt.strftime("%d.%m. %H:%M")
        except ValueError:
            pass
        typ = (f"Auktion ({'Startpreis, noch keine Gebote' if not gebote else f'aktuelles Gebot, {gebote} Gebot' + ('e' if gebote != 1 else '')}), "
               f"endet {ende}")
    s = item.get("seller") or {}
    return {"quelle": "eBay", "auktion": "FIXED_PRICE" not in opts, "ende_dt": ende_dt,
            "titel": item.get("title", ""), "preis": preis, "versand": versand, "gesamt": gesamt,
            "waehrung": waehrung, "gesamt_usd": gesamt_usd, "prozent": prozent, "typ": typ, "gebote": gebote,
            "verkaeufer": (f'{s["username"]} ({s.get("feedbackPercentage", "?")} %, '
                           f'{s.get("feedbackScore", "?")} Bewertungen)') if s.get("username") else "",
            "link": item.get("itemWebUrl", "")}



# ------------------------------------------------------------------ Vergleichswert
def letzte_verkaeufe_laden():
    """Neuester bekannter Verkauf je (Nr, Grade): Preis, Datum, Quelle.
    PriceCharting-Einzelverkäufe (PSA 9, echte Best-Offer-Preise) und PokeInvest 'newest_sale';
    es zählt der jüngere. Mehrere Verkäufe am selben Tag -> mittlerer Preis."""
    ref = {}
    for z in csv_lesen():
        if z["Letzter_Verkauf_USD"] and z["Letzter_Verkauf_Datum"]:
            key, d = (int(z["Nr"]), z["Grade"]), z["Letzter_Verkauf_Datum"][:10]
            if key not in ref or d >= ref[key][1]:
                ref[key] = (float(z["Letzter_Verkauf_USD"]), d, "PokeInvest")
    je_karte = {}
    for z in pc_csv_lesen(PC_VERKAEUFE_CSV):
        if z["Preis_USD"]:
            je_karte.setdefault((int(z["Nr"]), z["Grade"]), []).append(z)
    for key, v in je_karte.items():
        tag = max(x["Verkaufsdatum"] for x in v)
        preise = sorted(float(x["Preis_USD"]) for x in v if x["Verkaufsdatum"] == tag)
        n = len(preise)
        mitte = preise[n // 2] if n % 2 else (preise[n // 2 - 1] + preise[n // 2]) / 2
        if key not in ref or tag >= ref[key][1]:
            ref[key] = (mitte, tag, "PriceCharting" + (f", {n} Verkäufe" if n > 1 else ""))
    return ref


def mittel(werte):
    werte = sorted(werte)
    if VERGLEICH_MITTEL == "median":
        n = len(werte)
        return werte[n // 2] if n % 2 else (werte[n // 2 - 1] + werte[n // 2]) / 2
    return sum(werte) / len(werte)


def letzte_x_laden():
    """Mittel der letzten VERGLEICH_ANZAHL Einzelverkäufe je (Nr, Grade) aus daten/verkaeufe_psa9.csv."""
    je = {}
    for z in pc_csv_lesen(PC_VERKAEUFE_CSV):
        if z["Preis_USD"]:
            je.setdefault((int(z["Nr"]), z["Grade"]), []).append(z)
    ref = {}
    for key, v in je.items():
        v.sort(key=lambda z: z["Verkaufsdatum"])
        auswahl = v[-VERGLEICH_ANZAHL:]
        ref[key] = (mittel(float(z["Preis_USD"]) for z in auswahl), auswahl[0]["Verkaufsdatum"],
                    auswahl[-1]["Verkaufsdatum"], len(auswahl))
    return ref


def vergleich_beschreibung():
    art = "Median" if VERGLEICH_MITTEL == "median" else "Durchschnitt"
    return {"letzte_verkaeufe": f"{art} der letzten {VERGLEICH_ANZAHL} PSA-9-Verkäufe",
            "letzter_verkauf": "neuester bekannter PSA-9-Verkauf",
            "median": "PokeInvest-Median (90 Tage)", "pricecharting": "PriceCharting-Wert"}.get(VERGLEICH, VERGLEICH)


def vergleich_setzen(angebote, mediane):
    letzte = letzte_verkaeufe_laden()
    letzte_x = letzte_x_laden() if VERGLEICH == "letzte_verkaeufe" else {}
    pc = pc_werte_laden()
    for a in angebote:
        key = (a["nr"], a["grade"])
        wert, text = None, ""
        if VERGLEICH == "letzte_verkaeufe" and key in letzte_x:
            w, von, bis, n = letzte_x[key]
            art = "Median" if VERGLEICH_MITTEL == "median" else "Ø"
            zeitraum = datum_de(bis)[:6] if von == bis else f"{datum_de(von)[:6]}–{datum_de(bis)[:6]}"
            wert, text = w, f"{art} letzte {n} Verkäufe {geld(w)} ({zeitraum})"
        elif VERGLEICH in ("letzter_verkauf", "letzte_verkaeufe") and key in letzte:
            w, d, q = letzte[key]
            wert, text = w, f"letzter Verkauf {datum_de(d)[:6]} {geld(w)} ({q})"
        elif VERGLEICH == "pricecharting" and a["grade"] == "PSA 9" and a["nr"] in pc:
            wert, text = pc[a["nr"]][0], f"PriceCharting {geld(pc[a['nr']][0])}"
        if wert is None and a.get("median"):
            wert, text = a["median"], f"Median {geld(a['median'])}"
        a["vergleich"], a["vergleich_text"] = wert, text
        a["prozent"] = (a["gesamt_usd"] / wert * 100) if (wert and a.get("gesamt_usd") is not None) else None


def meldewuerdig(a):
    if a["prozent"] is None or a["prozent"] >= MELDEN_UNTER_PROZENT or not a["link"]:
        return False
    if a.get("auktion"):
        ende = a.get("ende_dt")
        if not ende:
            return False
        rest = (ende - jetzt()).total_seconds() / 3600
        return 0 < rest <= AUKTION_MELDEN_STUNDEN
    return a["prozent"] < SOFORTKAUF_MELDEN_UNTER_PROZENT


# ------------------------------------------------------------------ 2. Angebote
def angebote_lauf():
    mediane = mediane_laden()
    if not mediane:
        print("Angebote: noch keine Mediane vorhanden – zuerst die Preisabfrage laufen lassen.")
        return
    keys = ebay_keys()
    angebote, fehler, sets = [], [], []
    set_ids = set()

    def set_pruefen(item, quelle="eBay"):
        if not SETS_AKTIV:
            return
        key = item.get("itemId") or item.get("itemWebUrl")
        if key in set_ids:
            return
        s_ = set_erkennen(item.get("title", ""))
        if s_:
            set_ids.add(key)
            sets.append(set_angebot(angebot_auswerten(item, None), s_))

    if keys:
        try:
            token = ebay_token(*keys)
        except Exception as e:
            fehler.append(f"eBay: {e}")
            token = None
        gesehen = set()      # derselbe Artikel erscheint auf mehreren Marktplätzen -> nur einmal

        def neu_gesehen(it):
            teile = (it.get("itemId") or "").split("|")
            k = it.get("legacyItemId") or (teile[1] if len(teile) > 1 else it.get("itemId"))
            if k in gesehen:
                return False
            gesehen.add(k)
            return True

        for markt in (EBAY_MAERKTE if token else ()):
            s = requests.Session()
            s.headers.update({"Authorization": f"Bearer {token}",
                              "X-EBAY-C-MARKETPLACE-ID": markt})
            if EBAY_LIEFERLAND:
                s.headers["X-EBAY-C-ENDUSERCTX"] = f"contextualLocation=country%3D{EBAY_LIEFERLAND}"
            quelle = "eBay" if markt == "EBAY_US" else "eBay." + markt.split("_")[1].lower()
            print(f"eBay-Suche ({markt}) ...")
            vorher_markt = len(angebote)
            for nr, name, _ in angebots_karten():
                for grader, grade in ANGEBOT_GRADES:
                    label = f"{grader} {grade}"
                    median = (mediane.get((nr, label)) or (None,))[0]
                    try:
                        items = ebay_suchen(s, name, grader, grade)
                    except Exception as e:
                        fehler.append(f"eBay #{nr} {name} {label}: {e}")
                        continue
                    for it in items:
                        if not neu_gesehen(it):
                            continue
                        if titel_passt(it.get("title", ""), nr, name, grader, grade):
                            a = angebot_auswerten(it, median)
                            a.update({"nr": nr, "name": name, "grade": label, "median": median, "quelle": quelle})
                            angebote.append(a)
                        else:
                            set_pruefen(it)
                    time.sleep(0.3)
            print(f"  {len(angebote) - vorher_markt} passende Einzelkarten-Angebote (neu auf {markt})")
            if SETS_AKTIV:
                for q in SETS_EBAY_SUCHEN:
                    try:
                        items = ebay_suchen_text(s, q, graded=False, kategorie="")
                        vorher = len(sets)
                        for it in items:
                            set_pruefen(it)
                        print(f"  eBay Sets-Suche '{q}': {len(items)} Treffer, {len(sets) - vorher} neue Sets/Lots erkannt")
                    except Exception as e:
                        fehler.append(f"eBay Sets '{q}': {e}")
                    time.sleep(0.3)
    else:
        print("eBay: keine Secrets EBAY_CLIENT_ID / EBAY_CLIENT_SECRET -> übersprungen.")

    fanatics_alt, fanatics_stand = [], None
    if not FANATICS_AKTIV:
        pass
    elif fanatics_jetzt():
        f_angebote, f_fehler, f_sets = fanatics_angebote(mediane)
        angebote += f_angebote
        sets += f_sets
        fehler += f_fehler
        if not f_fehler and not FANATICS_AUS_DATEI.exists():
            fanatics_speichern(f_angebote, f_sets)
    else:
        print("Fanatics Collect: nur im täglichen Lauf (07:17) -> diesmal übersprungen.")

    vergleich_setzen(angebote, mediane)
    angebote = zusammenfassen(angebote)
    angebote.sort(key=lambda a: (a["prozent"] is None, a["prozent"] or 0))
    if not any(a["quelle"] == "Fanatics" for a in sets):
        sets += fanatics_laden(sets=True)[0]
    sets = zusammenfassen(sets)
    sets.sort(key=lambda a: (a.get("gesamt_usd") is None, a.get("gesamt_usd") or 0))
    for a in sets:
        print(f'  SET {a["quelle"]:<8} {geld(a.get("gesamt_usd")):>11}  {a["karten_text"][:60]:<60} | {a["titel"][:70]}')
    if SETS_AKTIV:
        print(f"{len(sets)} Set-/Lot-Angebote gefunden.")
    for a in angebote:
        if a["quelle"] == "Fanatics":
            p = "  —  " if a["prozent"] is None else f'{a["prozent"]:4.0f} %'
            print(f'  Fanatics {p}  #{a["nr"]:<2} {a["name"]:<11} {a["gesamt"]:>10,.2f} $  '
                  f'{a["typ"][:40]:<40} vs {a["vergleich_text"]} | {a["titel"][:70]}')
    for f in fehler:
        print(f"Fehler: {f}", file=sys.stderr)
    print(f"{len(angebote)} passende Angebote gefunden.")

    BERICHT.mkdir(exist_ok=True)
    html_bericht(angebote, mediane, bool(keys) or bool(reef_key()))
    angebot_zusammenfassung(angebote, fehler)
    melden(angebote, sets)
    # Webseite: in stündlichen Läufen ohne Fanatics die zuletzt gespeicherten Fanatics-Angebote zeigen
    if not any(a["quelle"] == "Fanatics" for a in angebote):
        fanatics_alt, fanatics_stand = fanatics_laden()
        vergleich_setzen(fanatics_alt, mediane)
    try:
        webseite_erzeugen(sorted(zusammenfassen(angebote + fanatics_alt),
                                 key=lambda a: (a["prozent"] is None, a["prozent"] or 0)), sets,
                          fanatics_stand or (jetzt().strftime("%d.%m.%Y %H:%M") if any(
                              a["quelle"] == "Fanatics" for a in angebote) else None))
    except Exception as e:
        print(f"Webseite fehlgeschlagen: {e}", file=sys.stderr)


def fanatics_speichern(angebote, sets=()):
    def roh(liste):
        daten = []
        for a in liste:
            x = dict(a)
            x["ende_dt"] = a["ende_dt"].isoformat() if a.get("ende_dt") else None
            daten.append(x)
        return daten
    DATEN.mkdir(exist_ok=True)
    FANATICS_CACHE.write_text(json.dumps({"stand": jetzt().strftime("%d.%m.%Y %H:%M"), "angebote": roh(angebote),
                                          "sets": roh(sets)}, ensure_ascii=False), encoding="utf-8")


def fanatics_laden(sets=False):
    try:
        d = json.loads(FANATICS_CACHE.read_text(encoding="utf-8"))
    except (FileNotFoundError, ValueError):
        return [], None
    liste = []
    stand_iso = ""
    try:
        stand_iso = dt.datetime.strptime(d.get("stand") or "", "%d.%m.%Y %H:%M").replace(
            tzinfo=ZEITZONE).isoformat(timespec="minutes")
    except ValueError:
        pass
    for a in d.get("sets" if sets else "angebote", []):
        a["ende_dt"] = dt.datetime.fromisoformat(a["ende_dt"]) if a.get("ende_dt") else None
        a.setdefault("geprueft", stand_iso)
        if a.get("auktion") and a["ende_dt"] and a["ende_dt"] < jetzt():
            continue    # abgelaufene Auktionen nicht mehr zeigen
        liste.append(a)
    return liste, d.get("stand")


def webseite_erzeugen(angebote, sets, fanatics_stand):
    import webseite
    karten = [(nr, name, f"{BASIS}/card/{kid}", pc_url(nr, name)) for nr, name, kid in KARTEN]
    vgl = vergleich_beschreibung()
    webseite.bauen(SITE, karten=karten, angebots_nrn={k[0] for k in angebots_karten()}, gekauft=GEKAUFT,
                   preise=csv_lesen(), pc_werte=pc_csv_lesen(PC_CSV), verkaeufe=pc_csv_lesen(PC_VERKAEUFE_CSV),
                   angebote=angebote, verlauf=pc_csv_lesen(VERLAUF_CSV),
                   sets_angebote=sets, sets_verkauft=pc_csv_lesen(SETS_CSV),
                   stand=jetzt().strftime("%d.%m.%Y %H:%M"), vergleich_text=vgl, fanatics_stand=fanatics_stand)
    daten_json_schreiben()
    print(f"Webseite erzeugt: {SITE / 'index.html'}")


def daten_json_schreiben(anzahl=10):
    """site/daten.json für die Chrome-Erweiterung: je Karte die letzten Verkäufe + Mediane (PSA 9)."""
    verk = pc_csv_lesen(PC_VERKAEUFE_CSV)
    heute_ = dt.date.fromisoformat(heute())
    karten = {}
    for nr, name, _ in KARTEN:
        v = sorted((z for z in verk if z.get("Nr") == str(nr) and z.get("Preis_USD")),
                   key=lambda z: (z["Verkaufsdatum"], z.get("Erfasst_am", "")), reverse=True)
        p5 = [float(z["Preis_USD"]) for z in v[:VERGLEICH_ANZAHL]]
        p90 = [float(z["Preis_USD"]) for z in v
               if (heute_ - dt.date.fromisoformat(z["Verkaufsdatum"][:10])).days <= 90]
        karten[str(nr)] = {
            "name": name,
            "median5": round(statistics.median(p5), 2) if p5 else None,
            "median90": round(statistics.median(p90), 2) if p90 else None,
            "anzahl90": len(p90),
            "verkaeufe": [{"datum": z["Verkaufsdatum"][:10], "preis": float(z["Preis_USD"]),
                           "best_offer": z.get("Best_Offer") == "ja",
                           "gelistet": float(z["Gelistet_USD"]) if z.get("Gelistet_USD") else None,
                           "quelle": z.get("Quelle", ""), "titel": z.get("Titel", ""), "link": z.get("Link", "")}
                          for z in v[:anzahl]]}
    SITE.mkdir(exist_ok=True)
    (SITE / "daten.json").write_text(json.dumps({
        "stand": jetzt().isoformat(timespec="minutes"), "grade": "PSA 9",
        "kurse": {w: round(k, 6) for w in ("EUR", "CHF", "GBP") if (k := in_usd(1.0, w))},
        "vergleich_anzahl": VERGLEICH_ANZAHL, "karten": karten,
        "gekauft": sorted(GEKAUFT), "ohne_suche": sorted(ANGEBOT_OHNE)}, ensure_ascii=False), encoding="utf-8")


def angebot_text(a):
    versand = a.get("versand_text") or (
        "Versand ?" if a["versand"] is None else
        ("versandfrei" if a["versand"] == 0 else f'+ {a["versand"]:,.2f} Versand'))
    return f'{a["preis"]:,.2f} {a["waehrung"]} ({versand})'


def angebot_zusammenfassung(angebote, fehler):
    zeit = jetzt().strftime("%d.%m.%Y %H:%M")
    zeigen = [a for a in angebote if a["prozent"] is not None and a["prozent"] <= ANZEIGEN_BIS_PROZENT]
    text = f"## Angebote bis {ANZEIGEN_BIS_PROZENT} % des Vergleichswerts ({zeit})\n\n"
    if zeigen:
        text += ("| % | Quelle | Karte | Grade | Preis | Vergleichswert | Art |\n"
                 "|---:|---|---|---|---|---|---|\n")
        for a in zeigen[:40]:
            text += (f'| **{a["prozent"]:.0f} %** | {a.get("quellen") or a["quelle"]} | [#{a["nr"]} {md(a["name"])}]({a["link"]}) | '
                     f'{a["grade"]} | {md(angebot_text(a))} | {md(a["vergleich_text"])} | {md(a["typ"])} |\n')
    else:
        text += "_Keine passenden Angebote unter dieser Grenze._\n"
    text += f"\n{len(angebote)} passende Angebote insgesamt – alle im Download **angebote** (HTML).\n"
    if fehler:
        text += "\n**Fehler:**\n" + "".join(f"- {md(f)}\n" for f in fehler)
    zusammenfassung(text)


def geprueft_text(iso):
    """'2026-12-08T07:17+01:00' -> '08.12. 07:17 (vor 5 Std.)'"""
    try:
        t = dt.datetime.fromisoformat(iso)
    except (TypeError, ValueError):
        return ""
    std = (jetzt() - t).total_seconds() / 3600
    vor = f"vor {std * 60:.0f} Min." if std < 1 else f"vor {std:.0f} Std." if std < 48 else f"vor {std / 24:.0f} Tagen"
    return f'{t.astimezone(ZEITZONE).strftime("%d.%m. %H:%M")} ({vor})'


def melden(angebote, sets=()):
    """Neue günstige Angebote und neue Sets -> bericht/neue_angebote.md (daraus macht der Workflow ein Issue)."""
    gemeldet = []
    if GEMELDET_DATEI.exists():
        gemeldet = GEMELDET_DATEI.read_text(encoding="utf-8").splitlines()
    # ältere Einträge hatten die Form "link|preis" -> nur den Link vergleichen
    def kennung(link):
        # eBay: Artikelnummer statt Link -> dasselbe Angebot auf ebay.com/.de/.ch nur einmal melden
        m = re.search(r"ebay\.[a-z.]+/itm/(?:[^/?#]+/)?(\d{9,})", link or "")
        return f"ebay-{m.group(1)}" if m else (link or "").split("?")[0]
    gemeldet = list(dict.fromkeys(kennung(z.split("|")[0]) for z in gemeldet if z.strip()))
    schon = set(gemeldet)
    def alle_links(a):
        return [kennung(x["link"]) for x in [a] + a.get("weitere", []) if x.get("link")]

    neu, neue_sets = [], []
    for a in angebote:
        if not meldewuerdig(a):
            continue
        # jedes Angebot nur einmal melden (auch wenn der Preis später sinkt); zusammengefasste: alle Links
        ls = alle_links(a)
        if not any(l in schon for l in ls):
            neu.append(a)
        for l in ls:
            if l not in schon:
                schon.add(l)
                gemeldet.append(l)
    for a in sets:
        if a.get("auktion") and not meldewuerdig({**a, "prozent": 0}):
            continue    # Set-Auktionen erst kurz vor Ende
        ls = alle_links(a)
        if ls and not any(l in schon for l in ls):
            neue_sets.append(a)
        for l in ls:
            if l not in schon:
                schon.add(l)
                gemeldet.append(l)
    if ISSUE_DATEI.exists():
        ISSUE_DATEI.unlink()
    if not neu and not neue_sets:
        print("Keine neuen Angebote zum Melden.")
        DATEN.mkdir(exist_ok=True)
        GEMELDET_DATEI.write_text("\n".join(gemeldet[-3000:]) + "\n", encoding="utf-8")
        return
    grenze = (f"unter dem Vergleichswert ({vergleich_beschreibung()})" if MELDEN_UNTER_PROZENT == 100
              else f"unter {MELDEN_UNTER_PROZENT} % des Vergleichswerts ({vergleich_beschreibung()})")
    anzahl = "1 neues Angebot" if len(neu) == 1 else f"{len(neu)} neue Angebote"
    text = (f"{anzahl} ({jetzt().strftime('%d.%m.%Y %H:%M')}), Vergleichswert = {vergleich_beschreibung()}:\n"
            f"Sofortkauf unter {SOFORTKAUF_MELDEN_UNTER_PROZENT} %, Auktionen unter {MELDEN_UNTER_PROZENT} %, "
            f"wenn sie in den nächsten {AUKTION_MELDEN_STUNDEN} Stunden enden.\n\n") if neu else ""
    pc_werte = pc_werte_laden()
    neu.sort(key=lambda a: (not a.get("auktion"), a.get("ende_dt") or jetzt(), a["prozent"] or 0))
    for a in neu:
        grader, grade = a["grade"].split(" ", 1)
        pc_wert = (pc_werte.get(a["nr"]) or (None,))[0] if a["grade"] == "PSA 9" else None
        pc_txt = f" · PriceCharting {geld(pc_wert)}" if pc_wert else ""
        letzte = ", ".join(verkauf_kurz(v) for v in pc_letzte_verkaeufe(a["nr"], 3)) if a["grade"] == "PSA 9" else ""
        auk = ""
        if a.get("auktion"):
            std = ((a["ende_dt"] - jetzt()).total_seconds() / 3600) if a.get("ende_dt") else None
            auk = "🔨 **Auktion** · " + (f"⏰ endet in {int(std)} Std. {int((std % 1) * 60):02d} Min. · " if std else "")
        text += (f'- {auk}**{a["prozent"]:.0f} %** · {a["quelle"]} · **#{a["nr"]} {a["name"]} {a["grade"]}** · '
                 f'{angebot_text(a)} · Vergleich: {a["vergleich_text"]} · Median {geld(a["median"])}{pc_txt} · {a["typ"]}\n'
                 f'  [{md(a["titel"])}]({a["link"]})\n'
                 + (f'  Letzte PSA-9-Verkäufe: {md(letzte)}\n' if letzte else "")
                 + (f'  {md(a["zusatz_text"])}\n' if a.get("zusatz_text") else "")
                 + (f'  Preis zuletzt geprüft: {geprueft_text(a["geprueft"])} (Fanatics wird 1× täglich abgefragt)\n'
                    if a.get("geprueft") and a["quelle"] == "Fanatics" else "")
                 + "".join(f'  Auch bei {x["quelle"]}: [{geld(x["gesamt_usd"])}]({x["link"]})'
                           f' ({a.get("gleich_grund", "")})\n' for x in a.get("weitere", []))
                 + f'  Prüfen: [eBay verkauft]({ebay_link(a["name"], grader, grade, True)}) · '
                   f'[PriceCharting]({pc_url(a["nr"], a["name"])})\n')
    if neue_sets:
        text += (f"\n## {len(neue_sets)} neue{'s' if len(neue_sets) == 1 else ''} Set/Lot-Angebot"
                 f"{'' if len(neue_sets) == 1 else 'e'} (Jungle 1st Edition Holo, PSA)\n\n")
        for a in neue_sets:
            p = f' · **{a["prozent"]:.0f} %** der Summe' if a.get("prozent") else ""
            text += (f'- {"🔨 **Auktion** · " if a.get("auktion") else ""}{a["quelle"]} · **{geld(a.get("gesamt_usd"))}** · {a["karten_text"]}'
                     f'{" · Noten " + ", ".join(a["grades"]) if a.get("grades") else ""}{p} · {a["typ"]}\n'
                     f'  [{md(a["titel"])}]({a["link"]})\n'
                     + (f'  {md(a["vergleich_text"])}\n' if a.get("vergleich_text") else "")
                     + (f'  {md(a["zusatz_text"])}\n' if a.get("zusatz_text") else "")
                     + "".join(f'  Auch bei {x["quelle"]}: [{geld(x["gesamt_usd"])}]({x["link"]})\n'
                               for x in a.get("weitere", [])))
    text += ("\nTitel wurden automatisch gefiltert – vor dem Kauf Bilder, Kartennummer, "
             "1st-Edition-Symbol und PSA-Zertifikat prüfen.\n")
    BERICHT.mkdir(exist_ok=True)
    ISSUE_DATEI.write_text(text, encoding="utf-8")
    pc_csv_anhaengen(VERLAUF_CSV, VERLAUF_SPALTEN, [
        [jetzt().strftime("%Y-%m-%d %H:%M"), a["quelle"], a["nr"], a["name"], a["grade"],
         f'{(a["gesamt_usd"] or a["gesamt"]):.2f}', f'{a["prozent"]:.0f}', a.get("vergleich_text", ""),
         a["titel"], a["link"], "Auktion" if a.get("auktion") else "Sofortkauf",
         a["ende_dt"].strftime("%Y-%m-%d %H:%M") if a.get("ende_dt") else "",
         (a.get("geprueft") or "")[:16].replace("T", " ")] for a in neu])
    DATEN.mkdir(exist_ok=True)
    GEMELDET_DATEI.write_text("\n".join(gemeldet[-3000:]) + "\n", encoding="utf-8")
    print(f"{len(neu)} neue Angebote, {len(neue_sets)} neue Sets -> Issue.")


def html_bericht(angebote, mediane, mit_api):
    e = html.escape
    zeit = jetzt().strftime("%d.%m.%Y %H:%M")

    def farbe(p):
        if p is None:
            return ""
        return "gut" if p <= 90 else "ok" if p <= 100 else ""

    zeilen = []
    for a in angebote:
        versand = a.get("versand_text") or (
            "?" if a["versand"] is None else ("frei" if a["versand"] == 0 else f'{a["versand"]:,.2f}'))
        prozent = "—" if a["prozent"] is None else f'{a["prozent"]:.0f} %'
        median = e(a.get("vergleich_text") or "—")
        zeilen.append(
            f'<tr class="{farbe(a["prozent"])}"><td class="r">{prozent}</td><td>{e(a.get("quellen") or a["quelle"])}</td>'
            f'<td>#{a["nr"]} {e(a["name"])}</td><td>{e(a["grade"])}</td>'
            f'<td class="r">{a["preis"]:,.2f}</td><td class="r">{versand}</td>'
            f'<td class="r"><b>{a["gesamt"]:,.2f} {e(a["waehrung"])}</b></td><td class="r">{median}</td>'
            f'<td>{e(a["typ"])}</td><td><a href="{e(a["link"])}" target="_blank">{e(a["titel"])}</a>'
            f'<div class="s">{e(a["verkaeufer"])}</div></td></tr>')

    links = []
    for nr, name, kid in angebots_karten():
        for grader, grade in ANGEBOT_GRADES:
            label = f"{grader} {grade}"
            m = mediane.get((nr, label))
            anz = sum(1 for a in angebote if a["nr"] == nr and a["grade"] == label)
            links.append(
                f'<tr><td>#{nr} {e(name)}</td><td>{label}</td>'
                f'<td class="r">{"—" if not m else f"${m[0]:,.2f}"}</td>'
                f'<td class="r">{anz if mit_api else ""}</td>'
                f'<td><a href="{e(ebay_link(name, grader, grade))}" target="_blank">eBay Angebote</a> · '
                f'<a href="{e(ebay_link(name, grader, grade, True))}" target="_blank">eBay verkauft</a> · '
                f'<a href="{BASIS}/card/{kid}" target="_blank">PokeInvest</a></td></tr>')

    tabelle = ""
    if mit_api:
        tabelle = (f"<h2>Aktuelle Angebote ({len(angebote)})</h2>"
                   "<p class='s'>Sortiert nach Preis inkl. Versand im Verhältnis zum Vergleichswert (neuester bekannter Verkauf). "
                   "Grün = ≤ 90 %, gelb = ≤ 100 %. Bei Auktionen ist es das aktuelle Gebot. "
                   "Fanatics: Karten liegen im Vault, bei Auslieferung kommt eine Versandgebühr dazu; "
                   "auf Auktionen kommt ein Käufer-Aufgeld. "
                   "Titel wurden automatisch gefiltert – vor dem Kauf Bilder, Zertifikat und Karte prüfen.</p>"
                   "<table><tr><th>%</th><th>Quelle</th><th>Karte</th><th>Grade</th><th>Preis</th>"
                   "<th>Versand</th><th>Gesamt</th><th>Vergleichswert</th><th>Art</th><th>Angebot</th></tr>"
                   + "".join(zeilen) + "</table>")

    seite = f"""<!DOCTYPE html><html lang="de"><head><meta charset="utf-8">
<title>Jungle 1st Edition Holo – Angebote {zeit}</title>
<style>
body{{font-family:system-ui,sans-serif;margin:24px;color:#222}} h1{{font-size:20px}} h2{{font-size:16px;margin-top:28px}}
table{{border-collapse:collapse;width:100%;font-size:13px}} th,td{{border-bottom:1px solid #e3e3e3;padding:6px 8px;text-align:left;vertical-align:top}}
th{{background:#f5f5f5;position:sticky;top:0}} .r{{text-align:right;white-space:nowrap}} .s{{color:#777;font-size:12px}}
tr.gut{{background:#e6f6e6}} tr.ok{{background:#fff8dc}} a{{color:#0654ba}}
</style></head><body>
<h1>Jungle 1st Edition Holo – Angebote auf eBay &amp; Fanatics Collect</h1>
<p class="s">Stand {zeit} · Markt {EBAY_MARKT}{' · Lieferung nach ' + EBAY_LIEFERLAND if EBAY_LIEFERLAND else ''} ·
Mediane: <a href="{BASIS}">Prices by PokeInvest</a></p>
{tabelle}
<h2>Suchlinks je Karte</h2>
<table><tr><th>Karte</th><th>Grade</th><th>Median</th><th>{'Treffer' if mit_api else ''}</th><th>Links</th></tr>
{''.join(links)}</table>
</body></html>"""
    EBAY_HTML.write_text(seite, encoding="utf-8")


# ------------------------------------------------------------------ Start
def main():
    ap = argparse.ArgumentParser(description="Jungle 1st Edition Holo – Preise und Angebote")
    ap.add_argument("--preise", action="store_true", help="PokeInvest-Preise abfragen")
    ap.add_argument("--angebote", action="store_true", help="eBay/Fanatics-Angebote suchen")
    ap.add_argument("--key-anfordern", metavar="EMAIL", help="Kostenlosen PokeInvest-Key holen")
    args = ap.parse_args()

    if args.key_anfordern:
        return key_anfordern(args.key_anfordern)
    beides = not (args.preise or args.angebote)
    code = 0
    print(f"--- {jetzt():%d.%m.%Y %H:%M} ---")
    if args.preise or beides:
        code = preise_lauf(key_laden())
    if args.angebote or beides:
        print()
        angebote_lauf()
    sys.exit(code)


if __name__ == "__main__":
    main()
