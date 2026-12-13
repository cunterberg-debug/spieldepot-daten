"""Baut depot.json für die iPhone-App aus den Collections des Dashboards.

Aufruf: python3 werkzeug/export.py <ordner>
<ordner> enthält die mit ArtifactData (out_dir) gespeicherten Collections,
also <ordner>/data/depot/positionen/*.json, .../tage, .../signale, .../journal,
.../trades, .../nachrichten (doc "aktuell") und .../indizes (je Index ein Dokument).
Ergebnis: depot.json im Hauptordner des Repositorys.
"""
import glob, json, os, sys

basis = os.path.join(sys.argv[1], "data", "depot")
ziel = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "depot.json")


def lade(c):
    return [json.load(open(f)) for f in sorted(glob.glob(os.path.join(basis, c, "*.json")))]


pos, tage, sig, jr, tr = (lade(c) for c in ["positionen", "tage", "signale", "journal", "trades"])
meta = {
    "Halten": ("Kaufen und Halten", "Kauft alles am ersten Tag und hält."),
    "Signal": ("Nach Signalen", "Handelt nur nach den Chartsignalen."),
    "Claude": ("Claudes Depot", "Von Claude frei geführt."),
    "ETF": ("Welt-ETF", "Amundi MSCI All Country World."),
}

depots = []
for k, (name, text) in meta.items():
    ps = [p for p in pos if p["depot"] == k]
    depots.append({
        "key": k, "name": name, "beschreibung": text,
        "verlauf": [{"datum": t["datum"], "wert": t["wert"]}
                    for t in sorted(tage, key=lambda x: x["datum"]) if t["depot"] == k],
        "bargeld": round(sum(p.get("cash_eur") or 0 for p in ps), 2),
        "positionen": [{"name": p["aktie"], "ticker": p["ticker"], "stueck": p["stueck"],
                        "einstand": p["einstand_eur"], "kurs": p["kurs_eur"], "wert": p["wert_eur"]}
                       for p in ps if p["ticker"] != "CASH"],
    })

nachrichten = []
f = os.path.join(basis, "nachrichten", "aktuell.json")
if os.path.exists(f):
    nachrichten = json.load(open(f)).get("items", [])

indizes = []
for i in lade("indizes"):
    rows = [r for r in i.get("rows", []) if r[0] >= "2026-12-07"]
    indizes.append({"name": i["name"], "verlauf": [{"datum": r[0], "wert": r[1]} for r in sorted(rows)]})

alle_tage = sorted({t["datum"] for t in tage})
daten = {
    "version": 1,
    "stand": alle_tage[-1] if alle_tage else "",
    "depots": depots,
    "signale": [{k: s.get(k) for k in ["aktie", "ticker", "waehrung", "schluss", "sma200", "k", "d", "lage", "datum"]}
                for s in sig],
    "journal": sorted([{"datum": j["datum"], "text": j["text"]} for j in jr], key=lambda x: x["datum"], reverse=True),
    "trades": sorted([{k: t.get(k) for k in ["datum", "depot", "aktie", "ticker", "seite", "kurs_eur", "stueck",
                                               "betrag_eur", "gebuehr_eur", "grund"]} for t in tr],
                     key=lambda x: x["datum"], reverse=True),
    "nachrichten": nachrichten,
    "indizes": indizes,
}

# Plausibilität: Pflichtfelder der App prüfen, sonst nichts schreiben
for t in daten["trades"]:
    assert all(t[k] is not None for k in t), f"Trade unvollständig: {t}"
for n in nachrichten:
    assert all(n.get(k) for k in ["symbol", "titel", "text", "auswirkung"]), f"Nachricht unvollständig: {n}"

json.dump(daten, open(ziel, "w"), ensure_ascii=False, indent=1)
print(f"{ziel}: Stand {daten['stand']}, {len(daten['trades'])} Orders, {len(indizes)} Indizes, {len(nachrichten)} Nachrichten")
