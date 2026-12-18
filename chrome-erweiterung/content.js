// Blendet auf eBay- und Fanatics-Angebotsseiten die letzten 5 PSA-9-Verkäufe der erkannten Jungle-Karte ein.
(function () {
  "use strict";
  var WEBSEITE = "https://jonasegger.github.io/jungle-preise/";
  var ANZAHL = 5;

  function titelLesen() {
    var sel = ["h1.x-item-title__mainTitle", "h1[data-testid='x-item-title']", ".x-item-title h1", "h1"];
    for (var i = 0; i < sel.length; i++) {
      var el = document.querySelector(sel[i]);
      if (el && el.textContent.trim().length > 10) return el.textContent.trim();
    }
    return document.title || "";
  }

  function preisLesen(kurse) {
    var ergebnis = { preis: null, versand: null, hinweis: "", original: "" };
    if (/ebay\./.test(location.hostname)) {
      var p = document.querySelector(".x-price-primary, [data-testid='x-price-primary']");
      var b = p ? jungleBetrag(p.textContent) : null;
      ergebnis.preis = jungleInUsd(b, kurse);
      if (b && b.waehrung !== "USD") ergebnis.original = b.waehrung + " " + b.betrag.toFixed(2);
      if (p && /mwst|vat/i.test((p.parentElement || p).textContent)) ergebnis.hinweis = "inkl. MWST";
      var v = document.querySelector("[data-testid='ux-labels-values--shipping'], .ux-labels-values--shipping, " +
                                      "[data-testid='d-shipping-minview']");
      if (v) {
        var vt = v.textContent;
        if (/free|kostenlos|gratis/i.test(vt)) ergebnis.versand = 0;
        else ergebnis.versand = jungleInUsd(jungleBetrag(vt), kurse);
      }
    }
    return ergebnis;
  }

  function geld(x) {
    return x == null ? "–" : "$" + x.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  }
  function datum(iso) { var t = iso.split("-"); return t[2] + "." + t[1] + "." + t[0].slice(2); }
  function esc(s) { var d = document.createElement("div"); d.textContent = s == null ? "" : String(s); return d.innerHTML; }
  function link(url) {
    var m = (url || "").match(/^(https?:\/\/(?:www\.)?ebay\.[a-z.]+\/itm\/(?:[^/?#]+\/)?\d+)/);
    return m ? m[1] + "?nordt=true" : (url || "");
  }

  var STIL = [
    ":host{all:initial}",
    ".box{position:fixed;right:16px;bottom:16px;z-index:2147483647;width:360px;max-width:calc(100vw - 32px);",
    "font:13px/1.45 -apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Arial,sans-serif;color:#191919;background:#fff;",
    "border:1px solid #e1e1e1;border-radius:12px;box-shadow:0 8px 28px rgba(0,0,0,.18);overflow:hidden}",
    "@media (prefers-color-scheme:dark){.box{color:#efefef;background:#1f1f1f;border-color:#383838}",
    ".kopf{background:#262626!important} td,th{border-color:#333!important} .leise{color:#9c9c9c!important}",
    "a{color:#84b9f3!important} .gut{background:#173a20!important} .ok{background:#3a3216!important}",
    ".schlecht{background:#3d1a18!important}}",
    ".kopf{display:flex;align-items:center;gap:8px;padding:9px 12px;background:#f6f7f9;cursor:pointer}",
    ".titel{font-weight:700;flex:1}",
    ".x{border:0;background:none;font-size:16px;cursor:pointer;color:inherit;padding:0 2px;line-height:1}",
    ".inhalt{padding:8px 12px 10px}",
    ".zu .inhalt{display:none}",
    "table{width:100%;border-collapse:collapse;margin:6px 0;font:inherit;color:inherit}",
    "*{box-sizing:border-box}",
    "th,td{text-align:left;padding:4px 4px;border-bottom:1px solid #eee;vertical-align:top}",
    "th{font-size:11px;font-weight:600;color:#666}",
    ".r{text-align:right;white-space:nowrap}",
    ".leise{color:#666;font-size:11.5px}",
    ".angebot{padding:7px 9px;border-radius:8px;margin:2px 0 6px;font-weight:600}",
    ".gut{background:#e3f4e6} .ok{background:#fff6d6} .schlecht{background:#fde8e6}",
    ".warn{background:#fff1e5;border-radius:8px;padding:6px 8px;margin:2px 0 6px;font-size:12px}",
    "a{color:#1b64be;text-decoration:none} a:hover{text-decoration:underline}",
    ".zeilen{display:grid;grid-template-columns:auto 1fr;gap:1px 10px;margin-top:4px}"
  ].join("");

  function anzeigen(html, zu) {
    var alt = document.getElementById("jungle-last-sold");
    if (alt) alt.remove();
    var host = document.createElement("div");
    host.id = "jungle-last-sold";
    var root = host.attachShadow({ mode: "open" });
    root.innerHTML = "<style>" + STIL + "</style>" + html;
    document.documentElement.appendChild(host);
    var box = root.querySelector(".box");
    if (zu) box.classList.add("zu");
    root.querySelector(".kopf").addEventListener("click", function (e) {
      if (e.target.classList.contains("x")) { host.remove(); return; }
      box.classList.toggle("zu");
    });
  }

  function bauen(karte, daten, angebot) {
    var k = daten.karten[String(karte.nr)];
    if (!k) return;
    var v = k.verkaeufe.slice(0, ANZAHL);
    var stand = new Date(daten.stand);
    var gekauft = (daten.gekauft || []).indexOf(karte.nr) >= 0;
    var kopf = '<div class="kopf"><span class="titel">#' + karte.nr + " " + esc(karte.name) +
               ' · PSA 9 · Last sold' + (gekauft ? ' <span style="font-weight:600;font-size:11px;background:#e8eaed;' +
               'color:#5f6368;border-radius:9px;padding:1px 7px;margin-left:4px">bereits gekauft</span>' : "") +
               '</span><button class="x" title="Schließen">×</button></div>';
    var teile = [];

    if (karte.grader && (karte.grader !== "PSA" || karte.grade !== "9")) {
      teile.push('<div class="warn">⚠️ Dieses Angebot ist <b>' + esc(karte.grader + " " + (karte.grade || "")) +
                 "</b> – die Verkäufe unten sind <b>PSA 9</b>, deshalb kein Prozent-Vergleich.</div>");
    }
    var andererGrade = karte.grader && (karte.grader !== "PSA" || karte.grade !== "9");
    if (angebot.preis != null && k.median5 && !andererGrade) {
      var gesamt = angebot.preis + (angebot.versand || 0);
      var proz = gesamt / k.median5 * 100;
      var kl = proz < 90 ? "gut" : proz < 100 ? "ok" : proz > 115 ? "schlecht" : "";
      teile.push('<div class="angebot ' + kl + '">Dieses Angebot: ' + geld(gesamt) +
                 ' = <span style="font-size:15px">' + proz.toFixed(0) + " %</span> vom Median der letzten " +
                 Math.min(ANZAHL, k.verkaeufe.length) + '<br><span class="leise" style="font-weight:400">' +
                 geld(angebot.preis) + (angebot.original ? " (" + esc(angebot.original) + ")" : "") +
                 (angebot.hinweis ? " " + angebot.hinweis : "") +
                 (angebot.versand == null ? " · Versand nicht erkannt" :
                  angebot.versand === 0 ? " · Versand gratis" : " + " + geld(angebot.versand) + " Versand") +
                 "</span></div>");
    }

    var zeilen = v.map(function (s) {
      var art = s.best_offer ? "Best Offer" : /auktion/i.test(s.quelle) ? "Auktion" : "";
      var quelle = (s.quelle || "").replace(" (Auktion)", "");
      var url = link(s.link);
      return "<tr><td>" + datum(s.datum) + '</td><td class="r"><b>' + geld(s.preis) + "</b>" +
             (s.best_offer && s.gelistet ? '<br><span class="leise">gel. ' + geld(s.gelistet) + "</span>" : "") +
             "</td><td>" + art + "</td><td>" +
             (url ? '<a href="' + esc(url) + '" target="_blank" rel="noopener" title="' + esc(s.titel) + '">' +
                    esc(quelle || "Link") + " ↗</a>" : esc(quelle)) + "</td></tr>";
    }).join("");
    teile.push('<table><thead><tr><th>Verkauft</th><th class="r">Bezahlt</th><th>Art</th><th>Quelle</th></tr></thead>' +
               "<tbody>" + (zeilen || '<tr><td colspan="4" class="leise">Keine Verkäufe erfasst.</td></tr>') +
               "</tbody></table>");
    teile.push('<div class="zeilen"><span>Median letzte ' + Math.min(ANZAHL, k.verkaeufe.length) + "</span><b>" +
               geld(k.median5) + "</b><span>Median 90 Tage</span><span><b>" + geld(k.median90) + "</b>" +
               ' <span class="leise">(' + k.anzahl90 + " Verkäufe)</span></span></div>");
    teile.push('<div class="leise" style="margin-top:6px">Stand ' +
               stand.toLocaleString("de-CH", { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" }) +
               ' · <a href="' + WEBSEITE + "#karte-" + karte.nr + '" target="_blank" rel="noopener">Alle Verkäufe & Chart ↗</a></div>');

    anzeigen('<div class="box">' + kopf + '<div class="inhalt">' + teile.join("") + "</div></div>", false);
  }

  function start() {
    var titel = titelLesen();
    var karte = jungleKarteErkennen(titel);
    if (!karte) return;
    chrome.runtime.sendMessage({ typ: "daten" }, function (antwort) {
      if (chrome.runtime.lastError || !antwort) return;
      if (!antwort.ok) {
        anzeigen('<div class="box"><div class="kopf"><span class="titel">#' + karte.nr + " " + esc(karte.name) +
                 ' · Last sold</span><button class="x">×</button></div><div class="inhalt leise">Daten konnten nicht ' +
                 "geladen werden (" + esc(antwort.fehler) + ").</div></div>", false);
        return;
      }
      bauen(karte, antwort.daten, preisLesen(antwort.daten.kurse));
    });
  }

  // eBay lädt Preis/Versand teils nach – kurz warten; Fanatics ist eine Single-Page-App -> auf URL-Wechsel achten
  setTimeout(start, 800);
  var letzteUrl = location.href;
  setInterval(function () {
    if (location.href !== letzteUrl) {
      letzteUrl = location.href;
      var alt = document.getElementById("jungle-last-sold");
      if (alt) alt.remove();
      setTimeout(start, 1200);
    }
  }, 1000);
})();
