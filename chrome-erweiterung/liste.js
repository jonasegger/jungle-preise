// eBay-Suchergebnisse: kleiner Balken unter jedem Treffer zu einer der 16 Jungle-Holos.
// Grün = alle Kriterien erfüllt (Jungle 1st Ed. Holo, richtige Karte, PSA 9, Preis inkl. Versand unter dem
// Median der letzten 5 Verkäufe). Rot = mindestens ein Kriterium nicht erfüllt (Grund steht dabei).
(function () {
  "use strict";
  var daten = null;

  function geld(x) {
    return "$" + x.toLocaleString("en-US", { minimumFractionDigits: 0, maximumFractionDigits: 0 });
  }

  function text(el, sel) {
    var e = el.querySelector(sel);
    return e ? e.textContent.replace(/\s+/g, " ").trim() : "";
  }

  function titelLesen(el) {
    var e = el.querySelector(".s-item__title, .s-card__title");
    if (!e) return "";
    var t = e.cloneNode(true);
    t.querySelectorAll(".LIGHT_HIGHLIGHT, .clipped, .s-item__title--tagblock, [aria-hidden='true']")
      .forEach(function (x) { x.remove(); });
    return t.textContent.replace(/^(new listing|neues angebot|neu eingestellt)\s*/i, "").replace(/\s+/g, " ").trim();
  }

  function versandLesen(el) {
    var t = text(el, ".s-item__shipping, .s-item__logisticsCost, .s-item__freeXDays");
    if (!t) {
      el.querySelectorAll(".s-card__attribute-row, .su-styled-text").forEach(function (r) {
        var x = r.textContent;
        if (!t && /shipping|delivery|versand|lieferung|livraison/i.test(x)) t = x;
      });
    }
    if (!t) return { usd: null, bekannt: false };
    if (/free|kostenlos|gratis/i.test(t)) return { usd: 0, bekannt: true };
    var b = jungleBetrag(t);
    var u = jungleInUsd(b, daten.kurse);
    return { usd: u, bekannt: u != null };
  }

  function balken(gruen, inhalt, tipp, grau) {
    var d = document.createElement("div");
    d.className = "jls-balken";
    d.title = tipp;
    var rand = grau ? "#9aa0a6" : gruen ? "#1e8e3e" : "#d93025";
    d.style.cssText = "margin:4px 0 2px;padding:2px 7px;border-left:4px solid " + rand +
      ";background:" + (grau ? "rgba(128,128,128,.10)" : gruen ? "rgba(30,142,62,.10)" : "rgba(217,48,37,.08)") +
      ";font:600 11.5px/1.5 Arial,sans-serif;color:" + (grau ? "#5f6368" : gruen ? "#13652b" : "#a50e0e") +
      ";border-radius:3px;max-width:100%;box-sizing:border-box";
    d.textContent = inhalt;
    return d;
  }

  function bearbeiten(el) {
    if (el.getAttribute("data-jls")) return;
    el.setAttribute("data-jls", "1");
    var titel = titelLesen(el);
    var kr = jungleKriterien(titel);
    if (!kr) return;                                     // keine der 16 Karten -> nichts anzeigen
    var k = daten.karten[String(kr.nr)];
    var gruende = kr.gruende.slice();
    var preisRoh = jungleBetrag(text(el, ".s-item__price, .s-card__price"));
    var preis = jungleInUsd(preisRoh, daten.kurse);
    var versand = versandLesen(el);
    var auktion = /\d+\s*(bids?|gebote?|enchères?)/i.test(el.textContent);
    var proz = null, gesamt = null;
    if (preis == null) gruende.push("Preis nicht erkannt");
    else if (k && k.median5) {
      gesamt = preis + (versand.usd || 0);
      proz = gesamt / k.median5 * 100;
      if (proz >= 100) gruende.push(proz.toFixed(0) + " % vom Median");
    }
    var gekauft = (daten.gekauft || []).indexOf(kr.nr) >= 0;
    var gruen = gruende.length === 0 && !gekauft;
    var kopf = "#" + kr.nr + " " + kr.name + (kr.grader ? " · " + kr.grader + " " + kr.grade : "");
    var preisTeil = proz != null
      ? " · " + geld(gesamt) + (versand.bekannt ? "" : " (+ Versand?)") + " = " + proz.toFixed(0) + " %" +
        " (Median " + geld(k.median5) + ")" + (auktion ? " · Gebot" : "") +
        (preisRoh && preisRoh.waehrung !== "USD" ? " · aus " + preisRoh.waehrung + " umgerechnet" : "")
      : "";
    var inhalt = (gekauft ? "● " : gruen ? "✓ " : "✗ ") + kopf + (gekauft ? " · bereits gekauft" : "") + preisTeil +
                 (gruen ? "" : " — " + gruende.filter(function (g) { return !/% vom Median/.test(g); }).join(", "))
                   .replace(/ — $/, "");
    var tipp = gruen ? "Alle Kriterien erfüllt: Jungle 1st Edition Holo, PSA 9, Preis inkl. Versand unter dem " +
                       "Median der letzten 5 Verkäufe."
                     : "Nicht erfüllt: " + gruende.join(", ");
    var ziel = el.querySelector(".s-item__title, .s-card__title");
    if (gekauft) tipp = "Diese Karte hast du bereits gekauft – nicht mehr auf der Suchliste.";
    var b = balken(gruen, inhalt, tipp, gekauft);
    if (ziel && ziel.parentElement) ziel.parentElement.insertBefore(b, ziel.nextSibling);
    else el.insertBefore(b, el.firstChild);
  }

  function alle() {
    document.querySelectorAll("li.s-item, li.s-card, .srp-results li[data-listingid]").forEach(bearbeiten);
  }

  chrome.runtime.sendMessage({ typ: "daten" }, function (antwort) {
    if (chrome.runtime.lastError || !antwort || !antwort.ok) return;
    daten = antwort.daten;
    alle();
    var warte = null;
    new MutationObserver(function () {
      clearTimeout(warte);
      warte = setTimeout(alle, 300);
    }).observe(document.body, { childList: true, subtree: true });
  });
})();
