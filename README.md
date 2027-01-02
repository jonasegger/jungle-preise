# Jungle 1st Edition Holo – Preise & Angebote

Läuft automatisch in der Cloud (GitHub Actions), dein PC muss nicht an sein.

| Was | Wie oft | Quelle |
|---|---|---|
| PSA 8 / 9 / 10 Mediane aller 16 Holos | täglich 07:17 Uhr | [PokeInvest](https://www.pokeinvest.io) (kostenlos) |
| PSA-9-Wert + einzelne PSA-9-Verkäufe (inkl. echter Best-Offer-Preise) | täglich 07:17 Uhr | [PriceCharting](https://www.pricecharting.com) (Webseite, kostenlos) |
| Neue PSA-9-Verkäufe auf eBay, mit echtem Best-Offer-Preis (meist am selben Tag) | täglich 07:17 Uhr | [CompsAPI](https://compsapi.com) Gratis-Plan (100 Anfragen/Monat), 1 Anfrage pro Tag |
| Neue PSA-9-Verkäufe auf Fanatics Collect, Goldin u. a. (ca. 1 Tag Verzögerung) | täglich 07:17 Uhr | [The Card API](https://www.thecardapi.com) Gratis-Plan (2.000 Zeilen/Tag) |
| Angebote PSA 9, 10 Karten (ohne Electrode, Victreebel und die gekauften Clefable, Nidoqueen, Snorlax, Vileplume – Einstellung `GEKAUFT`) | stündlich | eBay Browse-API (kostenlos), ebay.com + ebay.de + ebay.ch; Suche je Karte: `Name "psa 9" jungle (holo,foil,"Nr/64") (edition,"1st ed") -non` |
| Angebote PSA 9 auf Fanatics Collect | täglich 07:17 Uhr | [ReefAPI](https://reefapi.com), nur Gratis-Credits: reicht über ein Jahr, schaltet sich vor Kosten selbst ab |

**Webseite (für dich und deinen Bruder):** https://jonasegger.github.io/jungle-preise/ – aktuelle Angebote, Preisübersicht, Verlauf aller PSA-9-Verkäufe je Karte und alle gemeldeten Angebote. Wird bei jedem Lauf aktualisiert.

**Sets & Lots:** Angebote und Verkäufe mit mehreren Jungle-1st-Edition-Holos in PSA (jede Note) oder kompletten
Holo-Sets werden erkannt und getrennt gezeigt (Webseite „Sets & Lots“, Issue, `daten/sets_verkauft.csv`).
Vergleich = Summe der PSA-9-Vergleichswerte der erkannten Karten.

**Auktionen** sind mit 🔨 gekennzeichnet und nach Ende sortiert (nächste zuerst); unter 24 Std. orange
„⏰ endet bald“, unter 3 Std. rot „⏰ endet gleich“. Der Countdown läuft auf der Webseite live, beendete Auktionen
werden ausgeblendet.

**Gleiche Angebote** auf mehreren Plattformen (gleiche PSA-Cert-Nr. oder gleiche Karte zum gleichen Sofortkaufpreis)
werden zu einem Eintrag zusammengefasst – der günstigste oben, die anderen als „Auch: …“.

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

### 4. Keys für neue Verkäufe (optional, beide gratis, keine Kreditkarte)
- **CompsAPI** (eBay-Verkäufe mit echtem Best-Offer-Preis): Key auf [app.compsapi.com](https://app.compsapi.com) → Secret `COMPSAPI_KEY`
- **The Card API** (Fanatics Collect, Goldin, eBay-Auktionen): Free-Key auf [thecardapi.com/pricing](https://www.thecardapi.com/pricing) → Secret `CARDAPI_KEY`

eBay zeigt verkaufte Artikel seit Juli 2026 nur noch angemeldeten Nutzern; diese Dienste liefern sie trotzdem.
Beim ersten Lauf werden die letzten 120 Tage nachgeladen, danach täglich die letzten Tage.
Derselbe Verkauf aus mehreren Quellen wird nur einmal gespeichert.
CompsAPI-Anfragen werden in `daten/compsapi_anfragen.json` mitgezählt (Grenze 90/Monat).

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
| `VERGLEICH_ANZAHL` | X = wie viele der neuesten PSA-9-Verkäufe (Standard 5) |
| `VERGLEICH_MITTEL` | `median` (Standard, robust gegen Ausreißer) oder `durchschnitt` |
| `SOFORTKAUF_MELDEN_UNTER_PROZENT` | Issue für neue Sofortkauf-Angebote nur unter diesem % des Vergleichswerts (86) |
| `MELDEN_UNTER_PROZENT` | Issue für Auktionen unter diesem % des Vergleichswerts (100), wenn sie innerhalb von `AUKTION_MELDEN_STUNDEN` enden |
| `AUKTION_MELDEN_STUNDEN` | Auktionen nur melden, wenn sie in dieser Zeit enden (jetzt 24 Stunden) |
| `EBAY_MARKT` / `EBAY_LIEFERLAND` | z. B. `"EBAY_DE"` bzw. `"DE"` für Lieferung nach Deutschland |
| `COMPS_AKTIV` / `CARDAPI_AKTIV` | neue Verkäufe von CompsAPI / The Card API an/aus; Suchbegriff in `VERKAEUFE_SUCHE` |
| `FANATICS_AKTIV` | Fanatics an/aus (läuft einmal täglich; Credits werden in `daten/reef_credits.txt` mitgezählt) |

Die Uhrzeiten stehen in [`.github/workflows/jungle.yml`](.github/workflows/jungle.yml) (in UTC).

## Kosten & Grenzen
- **GitHub Actions** (privates Repo): 2.000 Gratis-Minuten/Monat. Stündlich + täglich ≈ 750–800 Minuten.
- **eBay**: 5.000 Abfragen/Tag; stündlich × 14 Karten = 336/Tag.
- **PokeInvest**: 1.000 Abfragen/Monat; täglich × 16 Karten ≈ 480/Monat.
- **CompsAPI**: 1 Anfrage pro Tag ≈ 30/Monat (erster Lauf bis 3); Gratis-Plan 100/Monat, danach antwortet die API nur noch mit „quota_reached“ → keine Kosten.
- **The Card API**: ca. 50–200 Zeilen pro Tag; Gratis-Plan 2.000 Zeilen/Tag.
- **ReefAPI**: ca. 2 Credits pro Tag (1 Abfrage, 1× täglich) → die 1.000 Gratis-Credits reichen über ein Jahr. Kurz vor Ende schaltet sich Fanatics automatisch ab (Hinweis per Issue) – es entstehen nie Kosten.
- Geplante Läufe können sich bei GitHub zu Stoßzeiten um einige Minuten verspäten.

Angebote werden automatisch gefiltert (falscher Grade, Non-Holo, Unlimited, No Symbol, Japanisch, Konvolute …).
Vor dem Kauf trotzdem Bilder, Kartennummer, 1st-Edition-Symbol und PSA-Zertifikat prüfen.

PokeInvest: Median der letzten 90 Tage, stabil, ca. 4–5 Tage Verzögerung. PriceCharting: neueste Verkäufe meist 1–2 Tage alt. PriceCharting hat keine Gratis-API, deshalb wird die öffentliche Kartenseite einmal täglich gelesen (16 Aufrufe, mit Pause). Falls PriceCharting das blockiert, läuft alles andere normal weiter; abschalten mit `PRICECHARTING_AKTIV = False`.

Prices by [PokeInvest](https://www.pokeinvest.io) · Werte und Verkäufe: [PriceCharting](https://www.pricecharting.com).


## Chrome-Erweiterung „Last Sold“
Ordner [`chrome-erweiterung/`](chrome-erweiterung/): blendet auf eBay- und Fanatics-Angeboten von Jungle-1st-Edition-Holos
die letzten 5 PSA-9-Verkäufe, die Mediane und den Angebotspreis in % ein. Daten: `daten.json` auf der Webseite
(wird bei jedem Lauf neu erzeugt). Installation: siehe `chrome-erweiterung/ANLEITUNG.txt`.
