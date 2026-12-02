# Jungle 1st Edition Holo – Preise & Angebote

Läuft automatisch in der Cloud (GitHub Actions), dein PC muss nicht an sein.

| Was | Wie oft | Quelle |
|---|---|---|
| PSA 8 / 9 / 10 Mediane aller 16 Holos | täglich 07:17 Uhr | [PokeInvest](https://www.pokeinvest.io) (kostenlos) |
| PSA-9-Wert + einzelne PSA-9-Verkäufe (inkl. echter Best-Offer-Preise) | täglich 07:17 Uhr | [PriceCharting](https://www.pricecharting.com) (Webseite, kostenlos) |
| Angebote PSA 9, 14 Karten (ohne Electrode, Victreebel) | stündlich | eBay Browse-API (kostenlos) |
| Angebote PSA 9 auf Fanatics Collect | täglich 07:17 Uhr | [ReefAPI](https://reefapi.com), nur Gratis-Credits: reicht über ein Jahr, schaltet sich vor Kosten selbst ab |

**Webseite (für dich und deinen Bruder):** https://jonasegger.github.io/jungle-preise/ – aktuelle Angebote, Preisübersicht, Verlauf aller PSA-9-Verkäufe je Karte und alle gemeldeten Angebote. Wird bei jedem Lauf aktualisiert.

**Ergebnisse**
- **Neue Angebote unter dem neuesten bekannten Verkaufspreis** → **E-Mail an alle Empfänger** (z. B. dich und deinen Bruder) + Issue als Archiv. Jedes Angebot wird nur einmal gemeldet; ohne neue Angebote keine E-Mail.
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

### 4. E-Mail-Versand (an beliebig viele Adressen)

**Variante A – Mailgun (wie im Projekt `jan-pdf-scraper`):** drei Secrets anlegen
- `MAILGUN_DOMAIN` = deine Mailgun-Domain (z. B. `sandboxXXXX.mailgun.org`)
- `MAILGUN_API_KEY` = dein Mailgun-API-Key
- `MAIL_AN` = alle Empfänger, mit Komma getrennt, z. B. `ich@example.com, bruder@example.com`
- nur bei EU-Konto zusätzlich `MAILGUN_REGION` = `eu`

Bei einer **Sandbox-Domain** liefert Mailgun nur an bestätigte Empfänger: neue Adressen (z. B. deines Bruders)
in Mailgun unter *Sending → Domains → Sandbox → Authorized Recipients* eintragen; der Empfänger muss die
Bestätigungs-Mail einmal anklicken.

**Variante B – Gmail/SMTP:**
1. Im Google-Konto die **Bestätigung in zwei Schritten** einschalten.
2. Unter **myaccount.google.com/apppasswords** ein **App-Passwort** erstellen (16 Zeichen).
3. Drei Secrets anlegen:
   - `MAIL_ABSENDER` = die Gmail-Adresse
   - `MAIL_PASSWORT` = das App-Passwort (nicht das normale Passwort)
   - `MAIL_AN` = alle Empfänger, mit Komma getrennt, z. B. `ich@example.com, bruder@example.com`
4. Test: **Actions → Preise und Angebote → Run workflow →** Haken bei *Nur eine Test-E-Mail* → **Run workflow**.

Weitere Empfänger später: einfach das Secret `MAIL_AN` bearbeiten. Die Empfänger sehen sich gegenseitig nicht (Bcc).
Anderer Anbieter statt Gmail: zusätzlich `MAIL_SERVER` (z. B. `mail.gmx.net`) und ggf. `MAIL_PORT` (465 oder 587) setzen.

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
| `MELDEN_UNTER_PROZENT` | E-Mail nur für Angebote unter diesem % des Vergleichswerts (100 = günstiger als der letzte Verkauf) |
| `AUKTION_MELDEN_STUNDEN` | Auktionen nur melden, wenn sie in dieser Zeit enden (jetzt 24 Stunden) |
| `EBAY_MARKT` / `EBAY_LIEFERLAND` | z. B. `"EBAY_DE"` bzw. `"DE"` für Lieferung nach Deutschland |
| `FANATICS_AKTIV` | Fanatics an/aus (läuft einmal täglich; Credits werden in `daten/reef_credits.txt` mitgezählt) |

Die Uhrzeiten stehen in [`.github/workflows/jungle.yml`](.github/workflows/jungle.yml) (in UTC).

## Kosten & Grenzen
- **GitHub Actions** (privates Repo): 2.000 Gratis-Minuten/Monat. Stündlich + täglich ≈ 750–800 Minuten.
- **eBay**: 5.000 Abfragen/Tag; stündlich × 14 Karten = 336/Tag.
- **PokeInvest**: 1.000 Abfragen/Monat; täglich × 16 Karten ≈ 480/Monat.
- **ReefAPI**: ca. 2 Credits pro Tag (1 Abfrage, 1× täglich) → die 1.000 Gratis-Credits reichen über ein Jahr. Kurz vor Ende schaltet sich Fanatics automatisch ab (Hinweis per Issue) – es entstehen nie Kosten.
- Geplante Läufe können sich bei GitHub zu Stoßzeiten um einige Minuten verspäten.

Angebote werden automatisch gefiltert (falscher Grade, Non-Holo, Unlimited, No Symbol, Japanisch, Konvolute …).
Vor dem Kauf trotzdem Bilder, Kartennummer, 1st-Edition-Symbol und PSA-Zertifikat prüfen.

PokeInvest: Median der letzten 90 Tage, stabil, ca. 4–5 Tage Verzögerung. PriceCharting: neueste Verkäufe meist 1–2 Tage alt. PriceCharting hat keine Gratis-API, deshalb wird die öffentliche Kartenseite einmal täglich gelesen (16 Aufrufe, mit Pause). Falls PriceCharting das blockiert, läuft alles andere normal weiter; abschalten mit `PRICECHARTING_AKTIV = False`.

Prices by [PokeInvest](https://www.pokeinvest.io) · Werte und Verkäufe: [PriceCharting](https://www.pricecharting.com).
