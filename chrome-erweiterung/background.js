// Holt die Verkaufsdaten von der Jungle-Preise-Webseite (wird stündlich aktualisiert)
// und gibt sie an die Angebotsseiten weiter. Zwischenspeicher: 30 Minuten.
const DATEN_URL = "https://jonasegger.github.io/jungle-preise/daten.json";
const CACHE_MINUTEN = 30;

async function datenHolen(neu) {
  const { cache } = await chrome.storage.local.get("cache");
  if (!neu && cache && Date.now() - cache.zeit < CACHE_MINUTEN * 60000) return cache.daten;
  try {
    const r = await fetch(DATEN_URL, { cache: "no-store" });
    if (!r.ok) throw new Error("HTTP " + r.status);
    const daten = await r.json();
    await chrome.storage.local.set({ cache: { zeit: Date.now(), daten } });
    return daten;
  } catch (e) {
    if (cache) return cache.daten;          // offline: letzter Stand
    throw e;
  }
}

chrome.runtime.onMessage.addListener((nachricht, _absender, antwort) => {
  if (nachricht && nachricht.typ === "daten") {
    datenHolen(nachricht.neu)
      .then((daten) => antwort({ ok: true, daten }))
      .catch((e) => antwort({ ok: false, fehler: String(e) }));
    return true;                            // Antwort kommt asynchron
  }
});
