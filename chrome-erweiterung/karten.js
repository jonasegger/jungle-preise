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
