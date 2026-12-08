"""
Erzeugt die öffentliche Übersichtsseite (site/index.html) für GitHub Pages:
aktuelle Angebote, Preisübersicht, Verlauf je Karte (Verkäufe + Tageswerte)
und Verlauf der gemeldeten Angebote. Reines HTML/SVG, keine externen Abhängigkeiten.
"""

import datetime as dt
import html
import math
import re

E = html.escape

# Farben (validierte Standardpalette, Slots 1-3; Texte in Text-Tönen)
FARBE_VERKAUF = "#257de0"      # Einzelverkäufe (Punkte)
FARBE_MEDIAN = "#f47230"       # PokeInvest-Median (Linie)
FARBE_PC = "#00a888"           # PriceCharting-Wert (Linie)


def ebay_link(url):
    """eBay-Artikellink ohne Umleitung: beendete Angebote leitet eBay sonst auf die Produktseite (/p/...) um."""
    url = url or ""
    m = re.match(r"(https?://(?:www\.)?ebay\.[a-z.]+/itm/(?:[^/?#]+/)?\d+)", url)
    return f"{m.group(1)}?nordt=true" if m else url


def geld(x, dezimal=True):
    if x is None or x == "":
        return "—"
    x = float(x)
    return f"${x:,.2f}" if dezimal else f"${x:,.0f}"


def datum_de(d):
    try:
        return dt.date.fromisoformat(str(d)[:10]).strftime("%d.%m.%Y")
    except ValueError:
        return str(d)


def _schoene_schritte(lo, hi, n=4):
    if hi <= lo:
        hi = lo + 1
    roh = (hi - lo) / n
    mag = 10 ** math.floor(math.log10(roh))
    schritt = next(m * mag for m in (1, 2, 2.5, 5, 10) if m * mag >= roh)
    start = math.floor(lo / schritt) * schritt
    werte, v = [], start
    while v <= hi + schritt * 0.001:
        werte.append(v)
        v += schritt
    return werte


def diagramm(verkaeufe, median_reihe, pc_reihe, tage=180, breite=720, hoehe=240):
    """SVG: Punkte = Einzelverkäufe, Linien = Tageswerte. Tooltip beim Überfahren, Klick öffnet den Verkauf."""
    heute = dt.date.today()
    start = heute - dt.timedelta(days=tage)
    pkt = [(dt.date.fromisoformat(v["Verkaufsdatum"][:10]), float(v["Preis_USD"]), v)
           for v in verkaeufe if v.get("Preis_USD")]
    pkt = [p for p in pkt if p[0] >= start]
    med = [(dt.date.fromisoformat(d), w) for d, w in median_reihe if d >= start.isoformat()]
    pcr = [(dt.date.fromisoformat(d), w) for d, w in pc_reihe if d >= start.isoformat()]
    alle = [p[1] for p in pkt] + [w for _, w in med] + [w for _, w in pcr]
    if not alle:
        return '<p class="leise">Noch keine Daten im Zeitraum.</p>'
    lo, hi = min(alle), max(alle)
    rand = (hi - lo) * 0.08 or hi * 0.1
    ticks = _schoene_schritte(max(0, lo - rand), hi + rand)
    y0, y1 = ticks[0], ticks[-1]
    L, R, O, U = 58, 12, 10, 26
    pw, ph = breite - L - R, hoehe - O - U

    def x(d):
        return L + (d - start).days / tage * pw

    def y(w):
        return O + ph - (w - y0) / (y1 - y0) * ph

    teile = [f'<svg viewBox="0 0 {breite} {hoehe}" class="diagramm" role="img" '
             f'aria-label="Preisverlauf: {len(pkt)} Verkäufe in {tage} Tagen">']
    for t in ticks:   # Raster + y-Achse
        teile.append(f'<line x1="{L}" x2="{breite - R}" y1="{y(t):.1f}" y2="{y(t):.1f}" class="raster"/>'
                     f'<text x="{L - 8}" y="{y(t) + 4:.1f}" class="achse" text-anchor="end">{geld(t, False)}</text>')
    m = dt.date(start.year, start.month, 1)
    while m <= heute:   # Monate auf der x-Achse
        if m >= start:
            teile.append(f'<text x="{x(m):.1f}" y="{hoehe - 6}" class="achse" text-anchor="middle">'
                         f'{m.strftime("%m/%y")}</text>')
        m = dt.date(m.year + (m.month == 12), m.month % 12 + 1, 1)
    for reihe, farbe, name in ((med, FARBE_MEDIAN, "PokeInvest-Median"), (pcr, FARBE_PC, "PriceCharting")):
        if len(reihe) >= 2:
            pfad = " ".join(f"{x(d):.1f},{y(w):.1f}" for d, w in reihe)
            teile.append(f'<polyline points="{pfad}" fill="none" stroke="{farbe}" stroke-width="2" '
                         f'stroke-linejoin="round" stroke-linecap="round"/>')
        for d, w in reihe:
            teile.append(f'<circle cx="{x(d):.1f}" cy="{y(w):.1f}" r="{3 if len(reihe) >= 2 else 4}" fill="{farbe}"/>'
                         f'<circle cx="{x(d):.1f}" cy="{y(w):.1f}" r="7" class="ziel" '
                         f'data-tip="{E(name)}&#10;{datum_de(d.isoformat())}: {geld(w)}"/>')
    for d, w, v in pkt:
        bo = v.get("Best_Offer") == "ja"
        link = ebay_link(v.get("Link"))
        tip = (f'{datum_de(d.isoformat())} · {geld(w)}'
               + (f'&#10;Best Offer (gelistet {geld(v.get("Gelistet_USD"))})' if bo and v.get("Gelistet_USD")
                  else "&#10;Best Offer" if bo else "")
               + ("&#10;evtl. Best Offer – Angebotspreis" if v.get("Best_Offer") == "möglich" else "")
               + f'&#10;{E(v.get("Quelle", ""))}'
               + (f'&#10;{E((v.get("Titel") or "")[:90])}' if v.get("Titel") else "")
               + ("&#10;» Klick öffnet den Verkauf" if link else ""))
        fuell = "var(--flaeche)" if bo else FARBE_VERKAUF
        teile.append(f'<circle cx="{x(d):.1f}" cy="{y(w):.1f}" r="4.5" fill="{fuell}" stroke="{FARBE_VERKAUF}" '
                     f'stroke-width="2" class="pkt"/>'
                     f'<circle cx="{x(d):.1f}" cy="{y(w):.1f}" r="10" class="ziel{" link" if link else ""}" '
                     f'data-tip="{tip}"{f" data-link={chr(34)}{E(link)}{chr(34)}" if link else ""}/>')
    teile.append("</svg>")
    return "".join(teile)


def legende():
    return (f'<div class="legende"><span><i class="dot" style="background:{FARBE_VERKAUF}"></i>Verkauf PSA 9</span>'
            f'<span><i class="dot hohl" style="border-color:{FARBE_VERKAUF}"></i>Verkauf per Best Offer</span>'
            f'<span><i class="linie" style="background:{FARBE_MEDIAN}"></i>PokeInvest-Median (90 T.)</span>'
            f'<span><i class="linie" style="background:{FARBE_PC}"></i>PriceCharting-Wert</span></div>')


def rest_text(std):
    if std is None:
        return ""
    if std <= 0:
        return "beendet"
    if std < 1:
        return f"noch {std * 60:.0f} Min."
    if std < 48:
        h = int(std)
        return f"noch {h} Std. {int((std - h) * 60):02d} Min."
    return f"noch {std / 24:.0f} Tage"


def bald_klasse(std):
    if std is None:
        return ""
    return "gleich" if std <= 3 else "bald" if std <= 24 else ""


def auktion_zelle(e):
    """Zelle 'Endet' mit Auktions-Kennzeichen und Countdown (wird im Browser live aktualisiert)."""
    if not e:
        return '<td><span class="badge auktion">🔨 Auktion</span></td>', "", ""
    std = (e - dt.datetime.now(e.tzinfo)).total_seconds() / 3600
    kl = bald_klasse(std)
    badge = {"gleich": '<span class="badge gleich">⏰ endet gleich</span>',
             "bald": '<span class="badge bald">⏰ endet bald</span>'}.get(kl, "")
    iso = e.isoformat()
    return (f'<td class="r" data-sort="{e.timestamp():.0f}"><span class="badge auktion">🔨 Auktion</span> {badge}<br>'
            f'endet {e.strftime("%d.%m. %H:%M")}<br><span class="countdown leise">{rest_text(std)}</span></td>',
            kl, iso)


def prozent_klasse(p):
    if p is None:
        return ""
    return "gut" if p < 90 else "ok" if p < 100 else ""


def bauen(ziel, *, karten, angebots_nrn, preise, pc_werte, verkaeufe, angebote, verlauf,
          stand, vergleich_text, fanatics_stand=None, sets_angebote=(), sets_verkauft=()):
    """karten: [(nr, name, pokeinvest_url, pricecharting_url)], preise/pc_werte/verkaeufe/verlauf: CSV-Zeilen."""
    ziel.mkdir(parents=True, exist_ok=True)
    je_karte_verk = {}
    for v in verkaeufe:
        je_karte_verk.setdefault(int(v["Nr"]), []).append(v)
    for v in je_karte_verk.values():
        v.sort(key=lambda z: z["Verkaufsdatum"])
    med_reihe, letzter_med = {}, {}
    for z in preise:
        if z["Grade"] == "PSA 9" and z["Median_USD"]:
            med_reihe.setdefault(int(z["Nr"]), {})[z["Datum"]] = float(z["Median_USD"])
            letzter_med[int(z["Nr"])] = z
    pc_reihe = {}
    for z in pc_werte:
        if z["PSA9_USD"]:
            pc_reihe.setdefault(int(z["Nr"]), {})[z["Datum"]] = float(z["PSA9_USD"])

    # ---- Übersicht
    zeilen = []
    for nr, name, pi_url, pc_url in karten:
        mr = sorted(med_reihe.get(nr, {}).items())
        m = mr[-1][1] if mr else None
        vor = mr[-2][1] if len(mr) >= 2 else None
        delta = f'{(m - vor) / vor * 100:+.1f} %' if (m and vor) else ""
        pr = sorted(pc_reihe.get(nr, {}).items())
        pcw = pr[-1][1] if pr else None
        vk = je_karte_verk.get(nr, [])
        letzte = vk[-1] if vk else None
        letzte_txt = (f'{geld(letzte["Preis_USD"])} <span class="leise">{datum_de(letzte["Verkaufsdatum"])}</span>'
                      if letzte else "—")
        n90 = sum(1 for v in vk if v["Verkaufsdatum"] >= (dt.date.today() - dt.timedelta(days=90)).isoformat())
        zeilen.append(f'<tr><td><a href="#karte-{nr}">#{nr} {E(name)}</a></td><td class="r">{geld(m)}</td>'
                      f'<td class="r leise">{delta}</td><td class="r">{geld(pcw)}</td><td class="r">{letzte_txt}</td>'
                      f'<td class="r">{n90}</td><td class="c">{"✓" if nr in angebots_nrn else ""}</td></tr>')
    uebersicht = ("<table><thead><tr><th>Karte</th><th class='r'>PokeInvest-Median</th><th class='r'>ggü. Vortag</th>"
                  "<th class='r'>PriceCharting</th><th class='r'>Letzter Verkauf</th><th class='r'>Verkäufe 90 T.</th>"
                  "<th class='c'>Angebotssuche</th></tr></thead><tbody>" + "".join(zeilen) + "</tbody></table>")

    # ---- Aktuelle Angebote
    def ende_wert(a):
        e = a.get("ende_dt")
        if isinstance(e, str):
            try:
                e = dt.datetime.fromisoformat(e)
            except ValueError:
                e = None
        return e

    def geprueft_info(a):
        g = a.get("geprueft")
        if not g or a.get("quelle") != "Fanatics":
            return ""
        try:
            t = dt.datetime.fromisoformat(g)
        except ValueError:
            return ""
        return (f'<br><span class="leise geprueft" data-t="{E(g)}" title="Fanatics wird 1× täglich abgefragt">'
                f'geprüft {t.strftime("%d.%m. %H:%M")}</span>')

    def gebote_info(a):
        if not a.get("auktion") or a.get("gebote") is None:
            return geprueft_info(a)
        if not a["gebote"]:
            return ('<br><span class="badge start">Startpreis</span><br><span class="leise">noch keine Gebote</span>'
                    + geprueft_info(a))
        return f'<br><span class="leise">{a["gebote"]} Gebot{"e" if a["gebote"] != 1 else ""}</span>' + geprueft_info(a)

    def zusatz(a):
        return f'<div class="leise">{E(a["zusatz_text"])}</div>' if a.get("zusatz_text") else ""

    def weitere(a):
        if not a.get("weitere"):
            return zusatz(a)
        teile = " · ".join(f'<a href="{E(ebay_link(x["link"]))}" target="_blank" rel="noopener">{E(x["quelle"])} '
                           f'{geld(x.get("gesamt_usd"))}</a>' for x in a["weitere"])
        return (f'<div class="leise">Auch: {teile} <span title="{E(a.get("gleich_grund", ""))}">ⓘ</span></div>'
                + zusatz(a))

    def zeile(a, auktion=False):
        e = ende_wert(a)
        if auktion:
            spalte_art, klasse, iso = auktion_zelle(e)
            pk = prozent_klasse(a["prozent"]) if klasse else ""      # Preisfarbe erst in den letzten 24 Std.
        else:
            spalte_art, klasse, iso = f'<td>{E(a["typ"])}</td>', prozent_klasse(a["prozent"]), ""
            pk = ""
        return (f'<tr class="{klasse}"{f" data-ende={chr(34)}{iso}{chr(34)}" if iso else ""} '
                f'data-nr="{a["nr"]}" data-quelle="{E((a.get("quellen") or a["quelle"]).lower())}" '
                f'data-art="{"auktion" if auktion else "sofort"}" data-prozent="{a["prozent"]:.1f}">'
                f'<td class="r {pk}"><b>{a["prozent"]:.0f} %</b></td>'
                f'<td>{E(a.get("quellen") or a["quelle"])}</td><td><a href="#karte-{a["nr"]}">#{a["nr"]} {E(a["name"])}</a></td>'
                f'<td class="r"><b>{geld(a.get("gesamt_usd") or a["gesamt"])}</b>{gebote_info(a)}</td>'
                f'<td>{E(a.get("vergleich_text") or "")}</td>{spalte_art}'
                f'<td><a href="{E(ebay_link(a["link"]))}" target="_blank" rel="noopener">{E(a["titel"][:80])}</a>{weitere(a)}</td></tr>')

    mit_wert = [a for a in angebote if a.get("prozent") is not None]
    sofort = [a for a in mit_wert if not a.get("auktion") and a["prozent"] <= 130]
    auktionen = sorted([a for a in mit_wert if a.get("auktion")],
                       key=lambda a: ende_wert(a) or dt.datetime.max.replace(tzinfo=dt.timezone.utc))
    kopf = ("<table><thead><tr><th class='r'>% vom Vergleich</th><th>Quelle</th><th>Karte</th><th class='r'>{preis}</th>"
            "<th>Vergleich</th><th{r}>{art}</th><th>Angebot</th></tr></thead><tbody>")
    angebote_html = (
        "<h3>Sofortkauf / Buy Now (bis 130 %)</h3>"
        + ((kopf.format(preis="Preis inkl. Versand", r="", art="Art") + "".join(zeile(a) for a in sofort)
            + "</tbody></table>") if sofort else '<p class="leise">Zurzeit keine Sofortkauf-Angebote bis 130 %.</p>')
        + "<h3 style='margin-top:18px'>Laufende Auktionen <span class='leise'>(nach Ende sortiert, nächste zuerst)</span></h3>"
          "<p class='leise'>Aktuelles Gebot – steigt meist bis zum Ende. <span class='badge start'>Startpreis</span> = noch niemand hat geboten, "
          "der Preis ist das Mindestgebot (oft hoch angesetzt). <span class='badge bald'>⏰ endet bald</span> = "
          "unter 24 Std., <span class='badge gleich'>⏰ endet gleich</span> = unter 3 Std.; der Countdown läuft live, "
          "beendete Auktionen verschwinden. Preisfarbe (% vom Vergleich) erst in den letzten 24 Std.</p>"
        + ((kopf.format(preis="Gebot / Startpreis", r=" class='r'", art="Endet") + "".join(zeile(a, True) for a in auktionen)
            + "</tbody></table>") if auktionen else '<p class="leise">Zurzeit keine laufenden Auktionen.</p>'))
    fan_txt = f" · Fanatics-Angebote Stand {E(fanatics_stand)}" if fanatics_stand else ""

    # ---- Sets & Lots
    def set_zeile(a):
        e = ende_wert(a)
        if a.get("auktion"):
            art, klasse, iso = auktion_zelle(e)
        else:
            art, klasse, iso = f'<td>{E(a.get("typ", ""))}</td>', "", ""
        p = f'{a["prozent"]:.0f} %' if a.get("prozent") else "—"
        nrs = " ".join(str(n) for n in a.get("karten") or [])
        pz = f' data-prozent="{a["prozent"]:.1f}"' if a.get("prozent") else ""
        return (f'<tr class="{klasse}"{f" data-ende={chr(34)}{iso}{chr(34)}" if iso else ""} '
                f'data-nr="{nrs}" data-quelle="{E((a.get("quellen") or a["quelle"]).lower())}" '
                f'data-art="{"auktion" if a.get("auktion") else "sofort"}"'
                f'{pz}>'
                f'<td>{E(a.get("quellen") or a["quelle"])}</td><td class="r"><b>{geld(a.get("gesamt_usd"))}</b>{gebote_info(a)}</td>'
                f'<td>{E(a.get("karten_text", ""))}</td><td>{E(", ".join(a.get("grades") or []))}</td>'
                f'<td class="r">{p}</td><td>{E(a.get("vergleich_text") or "")}</td>{art}'
                f'<td><a href="{E(ebay_link(a["link"]))}" target="_blank" rel="noopener">{E(a["titel"][:90])}</a>{weitere(a)}</td></tr>')
    namen = {nr: name for nr, name, _, _ in karten}

    def karten_txt(z):
        nrn = [int(x) for x in (z.get("Karten") or "").split(",") if x.strip().isdigit()]
        if z.get("Komplett") == "ja" or len(nrn) == len(karten):
            return "komplettes Holo-Set (16)"
        return (f"{len(nrn)} Karten: " + ", ".join(f"#{n} {namen.get(n, '')}" for n in sorted(nrn))) if nrn else "—"
    sv = sorted(sets_verkauft, key=lambda z: z["Verkaufsdatum"], reverse=True)[:60]
    set_kopf = ("<table><thead><tr><th>Quelle</th><th class='r'>{preis}</th><th>Karten</th><th>Noten</th>"
                "<th class='r'>% der Summe</th><th>Vergleich</th><th>{art}</th><th>Angebot</th></tr></thead><tbody>")
    sets_sofort = sorted([a for a in sets_angebote if not a.get("auktion")], key=lambda a: a.get("gesamt_usd") or 0)
    sets_auktion = sorted([a for a in sets_angebote if a.get("auktion")],
                          key=lambda a: ende_wert(a) or dt.datetime.max.replace(tzinfo=dt.timezone.utc))
    sets_html = (
        "<h3>Sofortkauf / Buy Now</h3>"
        + ((set_kopf.format(preis="Preis", art="Art") + "".join(set_zeile(a) for a in sets_sofort)
            + "</tbody></table>") if sets_sofort else '<p class="leise">Zurzeit keine Sets/Lots zum Sofortkauf.</p>')
        + "<h3 style='margin-top:18px'>Laufende Auktionen <span class='leise'>(nach Ende sortiert)</span></h3>"
        + ((set_kopf.format(preis="Gebot / Startpreis", art="Endet") + "".join(set_zeile(a) for a in sets_auktion)
            + "</tbody></table>") if sets_auktion else '<p class="leise">Zurzeit keine Set-/Lot-Auktionen.</p>')
        + "<h3 style='margin-top:18px'>Verkaufte Sets/Lots</h3>"
        + (("<table><thead><tr><th>Datum</th><th class='r'>Preis</th><th>Karten</th><th>Noten</th><th>Art</th>"
            "<th>Quelle</th><th>Titel</th></tr></thead><tbody>"
            + "".join(f'<tr><td>{datum_de(z["Verkaufsdatum"])}</td><td class="r">{geld(z["Preis_USD"])}</td>'
                      f'<td>{E(karten_txt(z))}</td><td>{E(z.get("Grades", ""))}</td>'
                      f'<td>{"Best Offer" if z.get("Best_Offer") == "ja" else ""}</td><td>{E(z.get("Quelle", ""))}</td>'
                      f'<td><a href="{E(ebay_link(z.get("Link", "")))}" target="_blank" rel="noopener">{E(z.get("Titel", "")[:90])}</a></td></tr>'
                      for z in sv) + "</tbody></table>") if sv
           else '<p class="leise">Noch keine verkauften Sets/Lots erfasst.</p>'))

    # ---- Verlauf gemeldeter Angebote (mit späterem Endpreis, sobald bekannt)
    def schluessel(link):
        m = re.search(r"ebay\.[a-z.]+/itm/(?:[^/?#]+/)?(\d{9,})", link or "")
        if m:
            return f"ebay-{m.group(1)}"
        m = re.search(r"fanaticscollect\.com/[a-z-]+/([0-9a-f-]{36})", link or "")   # Lot-ID, ohne Namenszusatz
        return f"fc-{m.group(1)}" if m else (link or "").split("?")[0].rstrip("/")
    verkauft = {}
    for v in sorted(verkaeufe, key=lambda v: v.get("Verkaufsdatum", "")):
        for k in {v.get("ID"), schluessel(v.get("Link"))}:
            if k:
                verkauft.setdefault(k, []).append(v)

    def endverkauf(z):
        """Verkauf desselben Angebots frühestens am Tag der Meldung (ältere = früher schon einmal verkauft)."""
        ab = (dt.date.fromisoformat(z["Gemeldet"][:10]) - dt.timedelta(days=1)).isoformat()
        return next((v for v in verkauft.get(schluessel(z["Link"]), []) if v.get("Verkaufsdatum", "") >= ab), None)
    vz = []
    for z in sorted(verlauf, key=lambda z: z["Gemeldet"], reverse=True)[:100]:
        v = endverkauf(z)
        art = z.get("Art") or ""
        if v:
            try:
                diff = (float(v["Preis_USD"]) / float(z["Preis_USD"]) - 1) * 100
            except (ValueError, ZeroDivisionError):
                diff = 0
            pfeil = f' <span class="leise">({diff:+.0f} %)</span>' if abs(diff) >= 1 else ""
            end = (f'<b>{geld(v["Preis_USD"])}</b>{pfeil}<br><span class="leise">{datum_de(v["Verkaufsdatum"])}'
                   f'{" · Best Offer" if v.get("Best_Offer") == "ja" else ""}</span>')
        else:
            end = '<span class="leise">—</span>'
        badge = ('<span class="badge auktion">🔨 Auktion</span>' if art == "Auktion"
                 else '<span class="badge start">Sofortkauf</span>' if art == "Sofortkauf" else "")
        preis_hinweis = '<br><span class="leise">Gebot bei Meldung</span>' if art == "Auktion" else ""
        if z.get("Geprueft"):
            preis_hinweis += f'<br><span class="leise">geprüft {E(datum_de(z["Geprueft"][:10])[:6])} {E(z["Geprueft"][11:16])}</span>'
        vz.append(f'<tr data-nr="{E(z["Nr"])}" data-quelle="{E(z["Quelle"].lower())}" data-prozent="{E(z["Prozent"])}">'
                  f'<td>{E(z["Gemeldet"])}</td><td>{E(z["Quelle"])}</td><td>#{E(z["Nr"])} {E(z["Karte"])}</td>'
                  f'<td>{badge}</td><td class="r">{geld(z["Preis_USD"])}{preis_hinweis}</td><td class="r">{E(z["Prozent"])} %</td>'
                  f'<td class="r">{end}</td>'
                  f'<td>{E(z["Vergleich"])}</td><td><a href="{E(ebay_link(z["Link"]))}" target="_blank" rel="noopener">'
                  f'{E(z["Titel"][:70])}</a></td></tr>')
    verlauf_html = (("<table><thead><tr><th>Gemeldet</th><th>Quelle</th><th>Karte</th><th>Art</th>"
                     "<th class='r'>Preis bei Meldung</th><th class='r'>%</th><th class='r'>Verkauft für</th>"
                     "<th>Vergleich</th><th>Angebot</th></tr></thead><tbody>"
                     + "".join(vz) + "</tbody></table>") if vz else
                    '<p class="leise">Noch keine gemeldeten Angebote.</p>')

    # ---- Je Karte: Diagramm + letzte Verkäufe
    abschnitte = []
    for nr, name, pi_url, pc_url in karten:
        vk = je_karte_verk.get(nr, [])
        svg = diagramm(vk, sorted(med_reihe.get(nr, {}).items()), sorted(pc_reihe.get(nr, {}).items()))
        tz = "".join(
            f'<tr><td>{datum_de(v["Verkaufsdatum"])}</td><td class="r">{geld(v["Preis_USD"])}</td>'
            f'<td class="r leise">{geld(v["Gelistet_USD"]) if v.get("Gelistet_USD") else ""}</td>'
            f'<td>{"Best Offer" if v.get("Best_Offer") == "ja" else ("Best Offer möglich" if v.get("Best_Offer") == "möglich" else "")}</td><td>{E(v.get("Quelle", ""))}</td>'
            f'<td><a href="{E(ebay_link(v.get("Link", "")))}" target="_blank" rel="noopener">{E(v.get("Titel", "")[:70])}</a></td></tr>'
            for v in reversed(vk[-12:]))
        abschnitte.append(
            f'<section class="karte" id="karte-{nr}"><h3>#{nr} {E(name)} <span class="leise">PSA 9</span></h3>'
            f'<p class="leise"><a href="{E(pi_url)}" target="_blank" rel="noopener">PokeInvest</a> · '
            f'<a href="{E(pc_url)}" target="_blank" rel="noopener">PriceCharting</a> · {len(vk)} erfasste Verkäufe</p>'
            f'{svg}<details><summary>Letzte Verkäufe</summary><table><thead><tr><th>Datum</th><th class="r">Bezahlt</th>'
            f'<th class="r">Gelistet</th><th>Art</th><th>Quelle</th><th>Titel</th></tr></thead><tbody>{tz}</tbody>'
            f'</table></details></section>')

    seite = f"""<!DOCTYPE html>
<html lang="de"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex, nofollow">
<title>Jungle 1st Edition Holo – Preise & Angebote</title>
<style>
:root{{--flaeche:#ffffff;--text:#191919;--leise:#666666;--linie:#e6e6e6;--hell:#f6f7f9;--gut:#e3f4e6;--ok:#fff6d6;--a:#1b64be;
--bald:#fff1e5;--gleich:#fde8e6;--b-auk:#dbe9fb;--b-auk-t:#1b4f91;--b-bald:#ffdcc0;--b-bald-t:#8a3f00;--b-gl:#ffd0cc;--b-gl-t:#9b1c1c}}
@media (prefers-color-scheme:dark){{:root{{--flaeche:#191919;--text:#efefef;--leise:#9c9c9c;--linie:#333;--hell:#222;--gut:#173a20;--ok:#3a3216;--a:#84b9f3;
--bald:#3a2614;--gleich:#3d1a18;--b-auk:#1d3555;--b-auk-t:#b9d6fa;--b-bald:#5a3415;--b-bald-t:#ffc48f;--b-gl:#5c201c;--b-gl-t:#ffb4ad}}}}
*{{box-sizing:border-box}} body{{margin:0;background:var(--flaeche);color:var(--text);font:14px/1.45 system-ui,-apple-system,Segoe UI,Roboto,sans-serif}}
main{{max-width:1100px;margin:0 auto;padding:20px 16px 60px}} h1{{font-size:22px;margin:0 0 4px}} h2{{font-size:17px;margin:34px 0 10px}}
h3{{font-size:15px;margin:0 0 2px}} a{{color:var(--a)}} .leise{{color:var(--leise)}} .r{{text-align:right;white-space:nowrap}} .c{{text-align:center}}
nav a{{margin-right:14px}} .tabelle{{overflow-x:auto}} table{{border-collapse:collapse;width:100%;font-size:13px}}
th,td{{padding:6px 8px;border-bottom:1px solid var(--linie);text-align:left;vertical-align:top}} th{{background:var(--hell);font-weight:600}}
tr.gut td{{background:var(--gut)}} tr.ok td{{background:var(--ok)}} td.gut{{background:var(--gut)}} td.ok{{background:var(--ok)}}
tr.bald td{{background:var(--bald)}} tr.gleich td{{background:var(--gleich)}}
tr.bald td:first-child{{box-shadow:inset 4px 0 0 #f47230}} tr.gleich td:first-child{{box-shadow:inset 4px 0 0 #d93025}}
tr.bald td.gut,tr.gleich td.gut{{background:var(--gut)}} tr.bald td.ok,tr.gleich td.ok{{background:var(--ok)}}
.badge{{display:inline-block;padding:1px 7px;border-radius:10px;font-size:11px;font-weight:600;white-space:nowrap}}
.badge.auktion{{background:var(--b-auk);color:var(--b-auk-t)}} .badge.bald{{background:var(--b-bald);color:var(--b-bald-t)}}
.badge.gleich{{background:var(--b-gl);color:var(--b-gl-t)}} .badge.start{{background:var(--hell);color:var(--leise);border:1px solid var(--linie)}}
.karten{{display:grid;grid-template-columns:repeat(auto-fill,minmax(480px,1fr));gap:18px}}
.karte{{border:1px solid var(--linie);border-radius:10px;padding:14px}} .diagramm{{width:100%;height:auto;display:block;margin-top:6px}}
.diagramm .raster{{stroke:var(--linie);stroke-width:1}} .diagramm .achse{{fill:var(--leise);font-size:11px}}
th.sortierbar{{cursor:pointer;user-select:none;white-space:nowrap}} th.sortierbar:hover{{color:var(--a)}}
th.sortierbar::after{{content:" ⇅";color:var(--leise);font-weight:400;font-size:11px}}
th.sortierbar.auf::after{{content:" ▲";color:var(--a)}} th.sortierbar.ab::after{{content:" ▼";color:var(--a)}}
.diagramm .ziel{{fill:transparent;cursor:default}} .diagramm .ziel.link{{cursor:pointer}}
#tip{{position:fixed;z-index:50;pointer-events:none;background:var(--flaeche);color:var(--text);border:1px solid var(--linie);
  border-radius:8px;padding:7px 10px;font-size:12px;line-height:1.45;white-space:pre-line;max-width:320px;
  box-shadow:0 4px 14px rgba(0,0,0,.15);display:none}}
.filter{{display:flex;flex-wrap:wrap;gap:10px 16px;align-items:center;background:var(--hell);border:1px solid var(--linie);
  border-radius:10px;padding:10px 12px;font-size:13px}}
.filter select,.filter input,.filter button{{font:inherit;padding:4px 6px;border:1px solid var(--linie);border-radius:6px;
  background:var(--flaeche);color:var(--text)}} .filter button{{cursor:pointer}} .filter .suche input{{width:210px}} details{{margin-top:6px}} summary{{cursor:pointer;color:var(--a)}}
.legende{{display:flex;flex-wrap:wrap;gap:16px;margin:6px 0 12px;color:var(--leise);font-size:12px}}
.dot{{display:inline-block;width:10px;height:10px;border-radius:50%;margin-right:6px;vertical-align:-1px}}
.dot.hohl{{background:transparent;border:2px solid}} .linie{{display:inline-block;width:16px;height:2px;margin-right:6px;vertical-align:3px}}
@media (max-width:560px){{.karten{{grid-template-columns:1fr}}}}
</style></head><body><main>
<h1>Jungle 1st Edition Holo – Preise & Angebote</h1>
<p class="leise">Stand {E(stand)} · PSA 9 · Vergleichswert: {E(vergleich_text)}{fan_txt}</p>
<nav><a href="#angebote">Angebote</a><a href="#sets">Sets &amp; Lots</a><a href="#uebersicht">Übersicht</a><a href="#verlauf">Verlauf je Karte</a><a href="#gemeldet">Gemeldete Angebote</a></nav>

<h2 id="angebote">Aktuelle Angebote</h2>
<div class="filter" id="filter">
  <label>Karte <select id="f-karte"><option value="">alle</option>{"".join(f'<option value="{nr}">#{nr} {E(name)}</option>' for nr, name, _, _ in karten)}</select></label>
  <label>Quelle <select id="f-quelle"><option value="">alle</option><option value="ebay">eBay (alle)</option>
    <option value="ebay.de">eBay.de</option><option value="ebay.ch">eBay.ch</option><option value="fanatics">Fanatics</option></select></label>
  <label>Art <select id="f-art"><option value="">alle</option><option value="sofort">Sofortkauf</option><option value="auktion">Auktion</option></select></label>
  <label>bis <input id="f-prozent" type="number" min="0" step="5" placeholder="%" style="width:64px"> %</label>
  <label class="suche">Suche <input id="f-text" type="search" placeholder="z. B. venomoth, cert, verkäufer"></label>
  <button id="f-reset" type="button">Zurücksetzen</button>
  <span id="f-info" class="leise"></span>
</div>
<p class="leise" style="margin-top:4px">Filter gilt für Angebote, Sets &amp; Lots und gemeldete Angebote.</p>
<p class="leise">% = Preis im Verhältnis zum Vergleichswert. Grün = unter 90 %, gelb = unter 100 %. Fanatics-Auktionen inkl. 20 % Aufgeld.
eBay wird stündlich geprüft, Fanatics 1× täglich (Gratis-Credits) – bei Fanatics steht unter dem Preis, wann er zuletzt geprüft wurde.
eBay-Preise inkl. Versand. Fanatics: Karte liegt im Vault – Kartengebühr (2,9 %), Auslieferung (ca. 3 % des Werts + FedEx)
und ggf. Einfuhrabgaben kommen dazu und sind bei jedem Angebot vermerkt, aber nicht im % eingerechnet.</p>
<div class="tabelle">{angebote_html}</div>

<h2 id="sets">Sets &amp; Lots</h2>
<p class="leise">Mehrere Jungle-1st-Edition-Holos in PSA (jede Note) oder komplette Holo-Sets. Vergleich = Summe der
PSA-9-Vergleichswerte der im Titel erkannten Karten – bei anderen Noten nur zur Orientierung. Titel genau prüfen.</p>
<div class="tabelle">{sets_html}</div>

<h2 id="uebersicht">Übersicht</h2>
<div class="tabelle">{uebersicht}</div>

<h2 id="verlauf">Verlauf je Karte (letzte 180 Tage)</h2>
<p class="leise">Punkte = einzelne PSA-9-Verkäufe (bezahlter Preis), Linien = tägliche Werte. Maus über einen Punkt für Details,
Klick öffnet den Verkauf in einem neuen Tab.</p>
{legende()}
<div class="karten">{"".join(abschnitte)}</div>

<h2 id="gemeldet">Gemeldete Angebote</h2>
<p class="leise">Preis und % zum Zeitpunkt der Meldung – bei Auktionen das damalige Gebot. „Verkauft für“ = tatsächlicher Endpreis,
sobald der Verkauf bekannt ist (eBay meist am selben Tag, Fanatics ca. 1 Tag später).</p>
<div class="tabelle">{verlauf_html}</div>

<p class="leise" style="margin-top:40px">Daten: <a href="https://www.pokeinvest.io">Prices by PokeInvest</a> ·
<a href="https://www.pricecharting.com">PriceCharting</a> · eBay · Fanatics Collect. Automatisch erzeugt, keine Gewähr.</p>
</main>
<script>
// Countdown der Auktionen live aktualisieren; beendete Auktionen ausblenden
(function () {{
  function rest(std) {{
    if (std <= 0) return "beendet";
    if (std < 1) return "noch " + Math.round(std * 60) + " Min.";
    if (std < 48) {{ var h = Math.floor(std); var m = Math.floor((std - h) * 60); return "noch " + h + " Std. " + (m < 10 ? "0" : "") + m + " Min."; }}
    return "noch " + Math.round(std / 24) + " Tage";
  }}
  function tick() {{
    document.querySelectorAll("tr[data-ende]").forEach(function (tr) {{
      var std = (new Date(tr.getAttribute("data-ende")) - new Date()) / 3600000;
      if (std <= 0) {{ tr.style.display = "none"; return; }}
      var c = tr.querySelector(".countdown"); if (c) c.textContent = rest(std);
      tr.classList.toggle("gleich", std <= 3);
      tr.classList.toggle("bald", std > 3 && std <= 24);
      var b = tr.querySelector(".badge.bald, .badge.gleich");
      if (std <= 24) {{
        if (!b) {{ b = document.createElement("span"); var a = tr.querySelector(".badge.auktion"); if (a) a.after(" ", b); }}
        b.className = "badge " + (std <= 3 ? "gleich" : "bald");
        b.textContent = std <= 3 ? "⏰ endet gleich" : "⏰ endet bald";
      }}
    }});
  }}
  tick(); setInterval(tick, 60000);
  function vor() {{
    document.querySelectorAll(".geprueft[data-t]").forEach(function (el) {{
      var std = (new Date() - new Date(el.getAttribute("data-t"))) / 3600000;
      var t = std < 1 ? Math.round(std * 60) + " Min." : std < 48 ? Math.round(std) + " Std." : Math.round(std / 24) + " Tagen";
      el.textContent = el.textContent.split(" (vor")[0] + " (vor " + t + ")";
      el.style.color = std > 12 ? "#b0651a" : "";
    }});
  }}
  vor(); setInterval(vor, 60000);
}})();

// Diagramm: Tooltip beim Überfahren, Klick öffnet den Verkauf in neuem Tab
(function () {{
  var tip = document.createElement("div"); tip.id = "tip"; document.body.appendChild(tip);
  function zeigen(e, el) {{
    tip.textContent = el.getAttribute("data-tip"); tip.style.display = "block";
    var x = e.clientX + 14, y = e.clientY + 14, w = tip.offsetWidth, h = tip.offsetHeight;
    if (x + w > window.innerWidth - 8) x = e.clientX - w - 14;
    if (y + h > window.innerHeight - 8) y = e.clientY - h - 14;
    tip.style.left = x + "px"; tip.style.top = y + "px";
  }}
  document.querySelectorAll(".diagramm .ziel").forEach(function (el) {{
    el.addEventListener("mouseenter", function (e) {{ zeigen(e, el); }});
    el.addEventListener("mousemove", function (e) {{ zeigen(e, el); }});
    el.addEventListener("mouseleave", function () {{ tip.style.display = "none"; }});
    el.addEventListener("click", function () {{
      var l = el.getAttribute("data-link");
      if (l) window.open(l, "_blank", "noopener");
    }});
  }});
}})();

// Sortieren: Klick auf Spaltenüberschrift (nochmal = umgekehrt)
(function () {{
  function wert(td) {{
    if (!td) return {{n: null, t: ""}};
    if (td.hasAttribute("data-sort")) return {{n: parseFloat(td.getAttribute("data-sort")), t: ""}};
    var t = td.textContent.trim(), m;
    if ((m = t.match(/(\\d{{1,2}})\\.(\\d{{1,2}})\\.(\\d{{4}})(?:\\s+(\\d{{1,2}}):(\\d{{2}}))?/)))
      return {{n: new Date(+m[3], m[2] - 1, +m[1], +(m[4] || 0), +(m[5] || 0)).getTime(), t: t}};
    if ((m = t.match(/^#\\s*(\\d+)/))) return {{n: parseFloat(m[1]), t: t}};
    var z = t.replace(/[$€,\\s]|CHF|USD|EUR/g, "").match(/^-?\\d+(\\.\\d+)?/);
    if (z && /^[$€\\d\\-]|^(CHF|USD|EUR)/.test(t)) return {{n: parseFloat(z[0]), t: t}};
    return {{n: null, t: t.toLowerCase()}};
  }}
  document.querySelectorAll("table").forEach(function (tab) {{
    var kopf = tab.querySelectorAll("thead th"), body = tab.tBodies[0];
    if (!body || body.rows.length < 2) return;
    kopf.forEach(function (th, i) {{
      th.classList.add("sortierbar"); th.title = "Klicken zum Sortieren";
      th.addEventListener("click", function () {{
        var auf = !th.classList.contains("auf");
        kopf.forEach(function (x) {{ x.classList.remove("auf", "ab"); }});
        th.classList.add(auf ? "auf" : "ab");
        var zeilen = Array.prototype.slice.call(body.rows);
        zeilen.sort(function (a, b) {{
          var x = wert(a.cells[i]), y = wert(b.cells[i]), r;
          if (x.n !== null && y.n !== null) r = x.n - y.n;
          else if (x.n !== null) r = -1;
          else if (y.n !== null) r = 1;
          else r = x.t.localeCompare(y.t, "de");
          return auf ? r : -r;
        }});
        zeilen.forEach(function (z) {{ body.appendChild(z); }});
      }});
    }});
  }});
}})();

// Filter für Angebote, Sets & Lots und gemeldete Angebote
(function () {{
  var f = {{karte: document.getElementById("f-karte"), quelle: document.getElementById("f-quelle"),
           art: document.getElementById("f-art"), prozent: document.getElementById("f-prozent"),
           text: document.getElementById("f-text")}};
  if (!f.karte) return;
  var zeilen = Array.prototype.slice.call(document.querySelectorAll("#angebote ~ .tabelle tbody tr[data-nr]"));
  function anwenden() {{
    var k = f.karte.value, q = f.quelle.value, a = f.art.value, p = parseFloat(f.prozent.value),
        t = f.text.value.trim().toLowerCase(), sichtbar = 0, gesamt = 0;
    zeilen.forEach(function (tr) {{
      if (tr.getAttribute("data-ende") && new Date(tr.getAttribute("data-ende")) < new Date()) return;
      gesamt++;
      var ok = true;
      if (k && (" " + tr.getAttribute("data-nr") + " ").indexOf(" " + k + " ") < 0) ok = false;
      var qu = tr.getAttribute("data-quelle") || "";
      if (q === "ebay" && qu.indexOf("ebay") < 0) ok = false;
      if (q && q !== "ebay" && qu.indexOf(q) < 0) ok = false;
      if (a && tr.getAttribute("data-art") && tr.getAttribute("data-art") !== a) ok = false;
      if (!isNaN(p) && tr.hasAttribute("data-prozent") && parseFloat(tr.getAttribute("data-prozent")) > p) ok = false;
      if (t && tr.textContent.toLowerCase().indexOf(t) < 0) ok = false;
      tr.style.display = ok ? "" : "none";
      if (ok) sichtbar++;
    }});
    f.info = document.getElementById("f-info");
    f.info.textContent = (k || q || a || !isNaN(p) || t) ? sichtbar + " von " + gesamt + " Zeilen" : "";
    try {{ localStorage.setItem("jungle-filter", JSON.stringify({{k: k, q: q, a: a, p: f.prozent.value, t: f.text.value}})); }} catch (e) {{}}
  }}
  try {{
    var g = JSON.parse(localStorage.getItem("jungle-filter") || "{{}}");
    f.karte.value = g.k || ""; f.quelle.value = g.q || ""; f.art.value = g.a || ""; f.prozent.value = g.p || ""; f.text.value = g.t || "";
  }} catch (e) {{}}
  ["karte", "quelle", "art"].forEach(function (n) {{ f[n].addEventListener("change", anwenden); }});
  ["prozent", "text"].forEach(function (n) {{ f[n].addEventListener("input", anwenden); }});
  document.getElementById("f-reset").addEventListener("click", function () {{
    f.karte.value = f.quelle.value = f.art.value = f.prozent.value = f.text.value = ""; anwenden();
  }});
  anwenden();
}})();
</script>
</body></html>"""
    (ziel / "index.html").write_text(seite, encoding="utf-8")
