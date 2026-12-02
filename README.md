# Jungle 1st Edition Holo – Preise & Angebote

Läuft automatisch in der Cloud (GitHub Actions), dein PC muss nicht an sein.

| Was | Wie oft | Quelle |
|---|---|---|
| PSA 8 / 9 / 10 Mediane aller 16 Holos | täglich 07:17 Uhr | [PokeInvest](https://www.pokeinvest.io) (kostenlos) |
| PSA-9-Wert + einzelne PSA-9-Verkäufe (inkl. echter Best-Offer-Preise) | täglich 07:17 Uhr | [PriceCharting](https://www.pricecharting.com) (Webseite, kostenlos) |
| Neue PSA-9-Verkäufe direkt von eBay (alle 16 Karten, meist am selben Tag) | täglich 07:17 Uhr | [OpenWeb Ninja](https://www.openwebninja.com/api/real-time-ebay-data) Gratis-Plan (100 Anfragen/Monat, harte Grenze), 1 Anfrage pro Tag |
| Angebote PSA 9, 14 Karten (ohne Electrode, Victreebel) | stündlich | eBay Browse-API (kostenlos) |
| Angebote PSA 9 auf Fanatics Collect | täglich 07:17 Uhr | [ReefAPI](https://reefapi.com), nur Gratis-Credits: reicht über ein Jahr, schaltet sich vor Kosten selbst ab |

**Webseite (für dich und deinen Bruder):** https://jonasegger.github.io/jungle-preise/ – aktuelle Angebote, Preisübersicht, Verlauf aller PSA-9-Verkäufe je Karte und alle gemeldeten Angebote. Wird bei jedem Lauf aktualisiert.

**Ergebnisse**
- **Neue Angebote unter dem Vergleichswert** → auf der Webseite und als Issue (Archiv). Jedes Angebot wird nur einmal gemeldet. Es werden keine E-Mails verschickt.
- **Zusammenfassung** jedes Laufs: Reiter **Actions** → Lauf anklicken → Preise und Angebote als Tabelle.
- **Alle Angebote als Webseite**: im Lauf unten bei *Artifacts* → `angebote` herunterladen → `angebote.html` öffnen.
- **Preisverlauf**: [`daten/preise.csv`](daten/preise.csv) (wird täglich ergänzt, in Excel öffnen: Trennzeichen `;`).
- **PriceCharting**: [`daten/pricecharting.csv`](daten/pricecharting.csv) (Tageswerte) und [`daten/verkaeufe_psa9.csv`](daten/verkaeufe_psa9.csv) (jeder PSA-9-Verkauf einmal, mit Datum, bezahltem Preis, Best Offer ja/nein und Link).

---

## Einrichtung (einmalig, alles im Browser)

### 1. PokeInvest-Key holen (nötig)
1. Reiter **Actions** → links **PokeInvest-Key anfordern (einmalig)** → **Run workflow** → E-Mail eintragen → **Run workflow**.
2. Den fertigen Lauf öffnen → in der Zusammenfassung steht dein Key.
3. **Settings → Secrets and variables → Actions → New repository secret**
   Name: `POKEINVEST_API_KEY`, Wert: der Key.

> Das Repo sollte **privat** bleiben, weil der Key in der Zusammenfassung des Laufs steht.

### 2. eBay-Keys (für die eBay-Suche)
1. Auf [developer.ebay.com](https://developer.ebay.com) registrieren → **Application Keys** → **Production** Keyset erstellen.
2. Zwei Secrets anlegen (wie oben):
   - `EBAY_CLIENT_ID` = *App ID (Client ID)*
   - `EBAY_CLIENT_SECRET` = *Cert ID (Client Secret)*

Die Keys erlauben nur das Lesen öffentlicher Angebote – keine Käufe, kein Zugriff auf dein eBay-Konto.

### 3. ReefAPI-Key (optional, für Fanatics Collect)
Auf [reefapi.com](https://reefapi.com) registrieren → Key als Secret `REEF_API_KEY` anlegen.
Ohne diesen Key wird Fanatics einfach übersprungen.

### 4. OpenWeb-Ninja-Key (optional, für neue eBay-Verkäufe am selben Tag)
1. Auf [app.openwebninja.com](https://app.openwebninja.com/api/realtime-ebay-data) kostenlos registrieren und den **Free**-Plan der *Real-Time eBay Data API* wählen (keine Kreditkarte).
2. Den API-Key als Secret `OPENWEBNINJA_API_KEY` anlegen.

eBay zeigt verkaufte Artikel seit Juli 2026 nur noch angemeldeten Nutzern; OpenWeb Ninja liefert sie trotzdem.
Bei Best-Offer-Verkäufen ist nur der Angebotspreis bekannt („Best Offer möglich“ auf der Webseite) – sobald
PriceCharting denselben Verkauf mit echtem Preis kennt, wird er automatisch ersetzt.
Anfragen werden in `daten/ebay_verkauft_anfragen.json` mitgezählt (Grenze 90/Monat, höchstens 2 Läufe pro Tag).

### 5. Erster Lauf
**Actions → Preise und Angebote → Run workflow.** Danach läuft alles automatisch.


---

## Anpassen

Alles steht oben in [`jungle.py`](jungle.py) im Block **EINSTELLUNGEN** (auf GitHub mit dem Stift-Symbol bearbeiten).
`VERGLEICH`, `VERGLEICH_ANZAHL` und `VERGLEICH_MITTEL` gehen auch ohne Code: **Settings → Secrets and variables → Actions → Reiter *Variables* → New repository variable**.

| Einstellung | Bedeutung |
|---|---|
| `ANGEBOT_GRADES` | Grades für die Angebotssuche, z. B. `[("PSA", "9"), ("PSA", "10")]` |
| `ANGEBOT_OHNE` | Kartennummern ohne Angebotssuche (jetzt: 2, 14) |
| `VERGLEICH` | Vergleichswert: `letzte_verkaeufe` (Mittel der letzten X Verkäufe, Standard), `letzter_verkauf`, `median` (PokeInvest) oder `pricecharting` |
| `VERGLEICH_ANZAHL` | X = wie viele der neuesten PSA-9-Verkäufe (Standard 3) |
| `VERGLEICH_MITTEL` | `durchschnitt` (Standard) oder `median` (robuster gegen Ausreißer) |
| `MELDEN_UNTER_PROZENT` | Meldung (Issue/Webseite) nur für Angebote unter diesem % des Vergleichswerts (100 = günstiger als der letzte Verkauf) |
| `AUKTION_MELDEN_STUNDEN` | Auktionen nur melden, wenn sie in dieser Zeit enden (jetzt 24 Stunden) |
| `EBAY_MARKT` / `EBAY_LIEFERLAND` | z. B. `"EBAY_DE"` bzw. `"DE"` für Lieferung nach Deutschland |
| `EBAY_VERKAUFT_AKTIV` | eBay-Verkaufssuche an/aus; Suchbegriff in `EBAY_VERKAUFT_SUCHEN` |
| `FANATICS_AKTIV` | Fanatics an/aus (läuft einmal täglich; Credits werden in `daten/reef_credits.txt` mitgezählt) |

Die Uhrzeiten stehen in [`.github/workflows/jungle.yml`](.github/workflows/jungle.yml) (in UTC).

## Kosten & Grenzen
- **GitHub Actions** (privates Repo): 2.000 Gratis-Minuten/Monat. Stündlich + täglich ≈ 750–800 Minuten.
- **eBay**: 5.000 Abfragen/Tag; stündlich × 14 Karten = 336/Tag.
- **PokeInvest**: 1.000 Abfragen/Monat; täglich × 16 Karten ≈ 480/Monat.
- **OpenWeb Ninja**: 1 Anfrage pro Tag ≈ 30/Monat; Gratis-Plan 100/Monat mit harter Grenze → keine Kosten.
- **ReefAPI**: ca. 2 Credits pro Tag (1 Abfrage, 1× täglich) → die 1.000 Gratis-Credits reichen über ein Jahr. Kurz vor Ende schaltet sich Fanatics automatisch ab (Hinweis per Issue) – es entstehen nie Kosten.
- Geplante Läufe können sich bei GitHub zu Stoßzeiten um einige Minuten verspäten.

Angebote werden automatisch gefiltert (falscher Grade, Non-Holo, Unlimited, No Symbol, Japanisch, Konvolute …).
Vor dem Kauf trotzdem Bilder, Kartennummer, 1st-Edition-Symbol und PSA-Zertifikat prüfen.

PokeInvest: Median der letzten 90 Tage, stabil, ca. 4–5 Tage Verzögerung. PriceCharting: neueste Verkäufe meist 1–2 Tage alt. PriceCharting hat keine Gratis-API, deshalb wird die öffentliche Kartenseite einmal täglich gelesen (16 Aufrufe, mit Pause). Falls PriceCharting das blockiert, läuft alles andere normal weiter; abschalten mit `PRICECHARTING_AKTIV = False`.

Prices by [PokeInvest](https://www.pokeinvest.io) · Werte und Verkäufe: [PriceCharting](https://www.pricecharting.com).
