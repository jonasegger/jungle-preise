// Kartenerkennung am Titel – dieselben Regeln wie im Script (jungle.py):
// Jungle + 1st Edition, genau eine der 16 Holo-Karten, keine falsche Nummer, keine Non-Holo-Nummer (Nr. + 16).
var JUNGLE_KARTEN = [
  [1, "Clefable"], [2, "Electrode"], [3, "Flareon"], [4, "Jolteon"], [5, "Kangaskhan"], [6, "Mr. Mime"],
  [7, "Nidoqueen"], [8, "Pidgeot"], [9, "Pinsir"], [10, "Scyther"], [11, "Snorlax"], [12, "Vaporeon"],
  [13, "Venomoth"], [14, "Victreebel"], [15, "Vileplume"], [16, "Wigglytuff"]
];

var JUNGLE_AUSSCHLUSS = ["unlimited", "japanese", "japan", "german", "deutsch", "italian", "italienisch", "french",
  "français", "spanish", "español", "korean", "chinese", "non-holo", "non holo", "nonholo", "no holo", "non-foil",
  "proxy", "reprint", "custom", "fake", "replica", "orica", "lot of", "set of", "bundle", "shadowless"];

function jungleNamensMuster(name) {
  var n = name.toLowerCase().replace(/\./g, "\\.?").replace(/ /g, "\\s*");
  return new RegExp("\\b" + n + "\\b");
}

function jungleKarteErkennen(titel) {
  var t = " " + (titel || "").toLowerCase() + " ";
  if (!/jungle|dschungel/.test(t)) return null;
  if (!/\b(1st|first)\b|\b1\.\s?(ed|auflage)|erste\s+(edition|auflage)/.test(t)) return null;
  if (JUNGLE_AUSSCHLUSS.some(function (w) { return t.indexOf(w) >= 0; })) return null;
  var treffer = JUNGLE_KARTEN.filter(function (k) { return jungleNamensMuster(k[1]).test(t); });
  if (treffer.length !== 1) return null;                 // keine oder mehrere Karten -> kein Einzelangebot
  var nr = treffer[0][0], name = treffer[0][1];
  var nummern = [], m, re1 = /(?:^|[^\d])0?(\d{1,2})\s*\/\s*64(?!\d)/g, re2 = /#\s*0?(\d{1,2})\b/g,
      re3 = /\b(?:no|nr|number|card)\.?\s*#?\s*0?(\d{1,2})\b/g;
  [re1, re2, re3].forEach(function (re) { while ((m = re.exec(t))) nummern.push(+m[1]); });
  if (nummern.length && nummern.indexOf(nr) < 0) return null;            // falsche Kartennummer
  if (nummern.indexOf(nr) < 0 && new RegExp("(^|[^\\d.,/$])0?" + (nr + 16) + "(?![\\d.,%$])").test(t))
    return null;                                                          // Non-Holo-Nummer
  var g = t.match(/\b(psa|bgs|cgc|sgc|tag|ace)\b[^\d]{0,15}(10|[1-9](?:\.5)?)\b/);
  return { nr: nr, name: name, grader: g ? g[1].toUpperCase() : null, grade: g ? g[2] : null };
}


// Alle Titel-Kriterien prüfen und Gründe sammeln (für die Suchergebnisliste).
// Rückgabe: null = keine der 16 Karten im Titel; sonst {nr, name, grader, grade, gruende: [...]}
function jungleKriterien(titel) {
  var t = " " + (titel || "").toLowerCase() + " ";
  var treffer = JUNGLE_KARTEN.filter(function (k) { return jungleNamensMuster(k[1]).test(t); });
  if (!treffer.length) return null;
  var gruende = [];
  var nr = treffer[0][0], name = treffer[0][1];
  if (treffer.length > 1) gruende.push("mehrere Karten (Lot/Set)");
  if (!/jungle|dschungel/.test(t)) gruende.push("nicht Jungle");
  if (!/\b(1st|first)\b|\b1\.\s?(ed|auflage)|erste\s+(edition|auflage)/.test(t)) gruende.push("nicht 1st Edition");
  var aus = JUNGLE_AUSSCHLUSS.filter(function (w) { return t.indexOf(w) >= 0; });
  if (aus.length) gruende.push(aus[0]);
  var nummern = [], m, re1 = /(?:^|[^\d])0?(\d{1,2})\s*\/\s*64(?!\d)/g, re2 = /#\s*0?(\d{1,2})\b/g,
      re3 = /\b(?:no|nr|number|card)\.?\s*#?\s*0?(\d{1,2})\b/g;
  [re1, re2, re3].forEach(function (re) { while ((m = re.exec(t))) nummern.push(+m[1]); });
  if (nummern.length && nummern.indexOf(nr) < 0) gruende.push("falsche Nr. #" + nummern[0]);
  else if (nummern.indexOf(nr) < 0 && new RegExp("(^|[^\\d.,/$])0?" + (nr + 16) + "(?![\\d.,%$])").test(t))
    gruende.push("Non-Holo (#" + (nr + 16) + ")");
  var g = t.match(/\b(psa|bgs|cgc|sgc|tag|ace|beckett)\b[^\d]{0,15}(10|[1-9](?:\.5)?)\b/);
  var grader = g ? g[1].toUpperCase() : null, grade = g ? g[2] : null;
  if (!g) gruende.push("kein Grade");
  else if (grader !== "PSA" || grade !== "9") gruende.push(grader + " " + grade);
  return { nr: nr, name: name, grader: grader, grade: grade, gruende: gruende };
}

// "US $684.00" / "CHF 638.03" / "EUR 1.150,00" / "£500" -> {betrag, waehrung}; Spannen ("bis"/"to") -> null
function jungleBetrag(text) {
  if (!text) return null;
  var t = text.replace(/ /g, " ");
  if (/\b(to|bis)\b/i.test(t)) return null;
  var m = t.match(/(US\s?\$|USD|C\s?\$|AU\s?\$|\$|EUR|€|CHF|GBP|£)\s?([\d.,']+)|([\d.,']+)\s?(EUR|€|CHF)/);
  if (!m) return null;
  var sym = (m[1] || m[4] || "").replace(/\s/g, ""), z = (m[2] || m[3] || "").replace(/'/g, "");
  if (/^C\$|^AU\$/.test(sym)) return null;
  var w = /€|EUR/.test(sym) ? "EUR" : /CHF/.test(sym) ? "CHF" : /£|GBP/.test(sym) ? "GBP" : "USD";
  if (/,\d{2}$/.test(z)) z = z.replace(/\./g, "").replace(",", ".");
  else z = z.replace(/,/g, "");
  var b = parseFloat(z);
  return isNaN(b) ? null : { betrag: b, waehrung: w };
}

function jungleInUsd(x, kurse) {
  if (!x) return null;
  if (x.waehrung === "USD") return x.betrag;
  var k = kurse && kurse[x.waehrung];
  return k ? x.betrag * k : null;
}
