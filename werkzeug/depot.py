#!/usr/bin/env python3
"""Werkzeug für den nächtlichen Lauf. Alle Änderungen an daten/ gehen hierüber.

  python3 werkzeug/depot.py fehlend                      welche Kurse fehlen?
  python3 werkzeug/depot.py kurs TICKER DATUM HOCH TIEF SCHLUSS [--bestaetigt]
  python3 werkzeug/depot.py kurs TICKER DATUM SCHLUSS    (nur Schlusskurs, z. B. ETF)
  python3 werkzeug/depot.py fx DATUM KURS                 EZB-Referenzkurs (Dollar je Euro)
  python3 werkzeug/depot.py index DAX|SP500 DATUM SCHLUSS
  python3 werkzeug/depot.py wertpapier TICKER "Name" EUR|USD BÖRSE
  python3 werkzeug/depot.py auftrag TICKER Kauf BETRAG_EUR "These"
  python3 werkzeug/depot.py auftrag TICKER Verkauf STÜCK|alle "These"
  python3 werkzeug/depot.py auftrag-verwerfen ID "Grund"
  python3 werkzeug/depot.py journal DATUM "Text"
  python3 werkzeug/depot.py nachrichten DATEI.json
  python3 werkzeug/depot.py rechnen                       Signale, Aufträge, Bewertung, app/depot.json
  python3 werkzeug/depot.py pruefen                       Prüft alle Daten, Exit-Code 1 bei Fehlern
"""
import json
import os
import re
import sys
from datetime import date, datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kern  # noqa: E402

DATUM_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def fehler(text):
    print(f"FEHLER: {text}")
    sys.exit(1)


def pruefe_datum(d):
    if not DATUM_RE.match(d):
        fehler(f"Datum {d} nicht im Format JJJJ-MM-TT")
    tag = date.fromisoformat(d)
    if tag > date.today() + timedelta(days=1):
        fehler(f"Datum {d} liegt in der Zukunft")
    if tag.weekday() >= 5:
        fehler(f"{d} ist ein Wochenende, dort gibt es keinen Schlusskurs")
    return d


def zahl(x, name):
    try:
        v = float(str(x).replace(",", "."))
    except ValueError:
        fehler(f"{name} '{x}' ist keine Zahl")
    if v <= 0:
        fehler(f"{name} muss positiv sein")
    return v


# ------------------------------------------------------------------ Kurse

def benoetigte_reihen(stamm):
    """Alle Kursreihen, die für die Rechnung gebraucht werden."""
    b = kern.lade_buchungen()
    gehalten = set()
    for dep in stamm["depots"]:
        gehalten |= set(kern.bestand(b, dep["key"])[0])
    auftraege = {a["ticker"] for a in kern.lade_json("auftraege.json", []) if a.get("status") == "offen"}
    aktien = sorted(set(stamm["signal_aktien"]) | set(stamm.get("beobachtung", [])) | gehalten | auftraege)
    return aktien, list(stamm["indizes"])


def werktage(von, bis):
    d = date.fromisoformat(von)
    ende = date.fromisoformat(bis)
    out = []
    while d <= ende:
        if d.weekday() < 5:
            out.append(d.isoformat())
        d += timedelta(days=1)
    return out


def cmd_fehlend(args):
    stamm = kern.lade_json("stammdaten.json")
    bis = args[0] if args else date.today().isoformat()
    aktien, indizes = benoetigte_reihen(stamm)
    print(f"Fehlende Kurse bis {bis} (Werktage; Feiertage der jeweiligen Börse einfach auslassen):")
    alles_da = True
    for t in aktien + indizes:
        zeilen = kern.lade_kurse(t)
        vorhanden = {z[0] for z in zeilen}
        ab = max(stamm["start"], (date.fromisoformat(bis) - timedelta(days=21)).isoformat())
        luecken = [d for d in werktage(ab, bis) if d not in vorhanden]
        if t not in stamm["wertpapiere"] and t not in stamm["indizes"]:
            print(f"  {t}: fehlt in den Stammdaten (erst 'wertpapier' anlegen)")
            alles_da = False
            continue
        info = stamm["wertpapiere"].get(t, {})
        art = f"{info.get('boerse', 'Index')}, {info.get('waehrung', 'Punkte')}"
        if luecken:
            alles_da = False
            print(f"  {t} ({art}): {', '.join(luecken)}")
    fx = {d for d, _ in kern.lade_fx()}
    luecken = [d for d in werktage(stamm["start"], bis) if d not in fx]
    if luecken:
        alles_da = False
        print(f"  EURUSD (EZB-Referenzkurs): {', '.join(luecken)}")
    if alles_da:
        print("  nichts – alle Reihen sind vollständig")


def cmd_kurs(args):
    stamm = kern.lade_json("stammdaten.json")
    bestaetigt = "--bestaetigt" in args
    args = [a for a in args if a != "--bestaetigt"]
    if len(args) not in (3, 5):
        fehler("Aufruf: kurs TICKER DATUM HOCH TIEF SCHLUSS  oder  kurs TICKER DATUM SCHLUSS")
    t = args[0].upper()
    if t not in stamm["wertpapiere"]:
        fehler(f"{t} fehlt in den Stammdaten. Erst: wertpapier {t} \"Name\" EUR|USD BÖRSE")
    d = pruefe_datum(args[1])
    if len(args) == 5:
        hoch, tief, schluss = (zahl(x, n) for x, n in zip(args[2:], ("hoch", "tief", "schluss")))
        if not (tief <= schluss <= hoch and tief <= hoch):
            fehler(f"unplausibel: tief {tief} ≤ schluss {schluss} ≤ hoch {hoch} verletzt")
    else:
        schluss = zahl(args[2], "schluss")
        hoch = tief = schluss
    _eintragen(t, d, hoch, tief, schluss, bestaetigt)


def _eintragen(t, d, hoch, tief, schluss, bestaetigt, nur_schluss=False):
    zeilen = kern.lade_kurse(t)
    alt = next((z for z in zeilen if z[0] == d), None)
    vorher = [z for z in zeilen if z[0] < d]
    if vorher and not bestaetigt:
        ref = vorher[-1][3]
        sprung = schluss / ref - 1
        if abs(sprung) > kern.SPRUNG_GRENZE:
            fehler(f"{t} {d}: Bewegung {sprung * 100:+.1f} % gegenüber {vorher[-1][0]} ({ref}). "
                   f"Mit einer zweiten Quelle prüfen und dann mit --bestaetigt eintragen.")
    if alt and abs(alt[3] - schluss) > 1e-9 and not bestaetigt:
        fehler(f"{t} {d} hat schon Schluss {alt[3]}. Zum Überschreiben --bestaetigt anhängen.")
    zeilen = [z for z in zeilen if z[0] != d] + [(d, hoch, tief, schluss)]
    kern.speichere_kurse(t, zeilen, nur_schluss=nur_schluss)
    print(f"ok {t} {d} {schluss}" + (" (ersetzt)" if alt else ""))


def cmd_fx(args):
    if len(args) != 2:
        fehler("Aufruf: fx DATUM KURS")
    d = pruefe_datum(args[0])
    k = zahl(args[1], "kurs")
    if not 0.8 < k < 1.5:
        fehler(f"EZB-Kurs {k} unplausibel (Dollar je Euro erwartet, z. B. 1,08)")
    rows = dict(kern.lade_fx())
    if d in rows and abs(rows[d] - k) > 1e-9 and "--bestaetigt" not in args:
        fehler(f"EURUSD {d} hat schon {rows[d]}")
    rows[d] = k
    with open(os.path.join(kern.KURSE, "EURUSD.csv"), "w", encoding="utf-8") as f:
        f.write("datum,kurs\n")
        for dd in sorted(rows):
            f.write(f"{dd},{kern.zahl_text(rows[dd])}\n")
    print(f"ok EURUSD {d} {k}")


def cmd_index(args):
    stamm = kern.lade_json("stammdaten.json")
    if len(args) < 3 or args[0] not in stamm["indizes"]:
        fehler(f"Aufruf: index {'|'.join(stamm['indizes'])} DATUM SCHLUSS")
    d = pruefe_datum(args[1])
    s = zahl(args[2], "schluss")
    _eintragen(args[0], d, s, s, s, "--bestaetigt" in args, nur_schluss=True)


def cmd_wertpapier(args):
    if len(args) != 4:
        fehler('Aufruf: wertpapier TICKER "Name" EUR|USD BÖRSE')
    t, name, w, boerse = args[0].upper(), args[1], args[2].upper(), args[3]
    if w not in ("EUR", "USD"):
        fehler("Nur EUR oder USD")
    stamm = kern.lade_json("stammdaten.json")
    if t in stamm["wertpapiere"]:
        print(f"{t} ist schon angelegt: {stamm['wertpapiere'][t]}")
        return
    stamm["wertpapiere"][t] = {"name": name, "waehrung": w, "boerse": boerse}
    stamm["wertpapiere"] = dict(sorted(stamm["wertpapiere"].items()))
    kern.speichere_json("stammdaten.json", stamm)
    print(f"ok {t} angelegt. Jetzt Kurse eintragen (mindestens den letzten Schlusskurs).")


# ------------------------------------------------------------------ Claudes Aufträge

def cmd_auftrag(args):
    if len(args) != 4:
        fehler('Aufruf: auftrag TICKER Kauf BETRAG "These"  oder  auftrag TICKER Verkauf STÜCK|alle "These"')
    t, seite, menge, these = args[0].upper(), args[1].capitalize(), args[2], args[3]
    stamm = kern.lade_json("stammdaten.json")
    if seite not in ("Kauf", "Verkauf"):
        fehler("Seite muss Kauf oder Verkauf sein")
    if t not in stamm["wertpapiere"]:
        fehler(f"{t} fehlt in den Stammdaten. Erst: wertpapier {t} \"Name\" EUR|USD BÖRSE")
    if t == "ANT":
        fehler("Anthropic-Aktie ist für Claudes Depot ausgeschlossen (Interessenkonflikt)")
    if stamm["wertpapiere"][t].get("art") == "ETF":
        fehler("Keine ETFs im Claude-Depot")
    if len(these.strip()) < 15:
        fehler("Bitte eine kurze These (mindestens ein Satz) angeben")
    heute = datetime.now(timezone.utc).date().isoformat()
    markt = kern.Markt(stamm)
    b = kern.lade_buchungen()
    tage = kern.handelstage(stamm, markt)
    pos, bar = kern.bestand(b, "Claude")
    bar += stamm["startkapital_eur"]
    auftraege = kern.lade_json("auftraege.json", [])
    offen_kauf = sum(float(a["betrag_eur"]) + 1 for a in auftraege if a.get("status") == "offen" and a["seite"] == "Kauf")
    a = {"id": f"{heute}_{t}_{seite}", "ausgabedatum": heute, "ticker": t, "aktie": stamm["wertpapiere"][t]["name"],
         "waehrung": stamm["wertpapiere"][t]["waehrung"], "boerse": stamm["wertpapiere"][t]["boerse"],
         "seite": seite, "status": "offen", "these": these}
    if seite == "Kauf":
        betrag = zahl(menge, "betrag")
        wert = kern.depot_wert_am(stamm, markt, b, "Claude", tage[-1])[0] if tage else stamm["startkapital_eur"]
        wert = wert or stamm["startkapital_eur"]
        bestehend = 0
        if t in pos:
            ls = markt.letzter_schluss_bis(t, tage[-1])
            bestehend = pos[t]["stueck"] * (markt.nach_eur(t, ls[1], tage[-1], exakt_fx=False) or 0)
        if betrag + bestehend > 0.2 * wert + 0.01:
            fehler(f"Regel verletzt: Position wäre {betrag + bestehend:.2f} € > 20 % von {wert:.2f} €")
        if betrag + 1 > bar - offen_kauf + 0.005:
            fehler(f"Nicht genug Bargeld: verfügbar {bar - offen_kauf - 1:.2f} € (nach offenen Käufen)")
        a["betrag_eur"] = round(betrag, 2)
    else:
        if t not in pos:
            fehler(f"{t} ist nicht im Claude-Depot")
        a["stueck"] = "alle" if menge == "alle" else zahl(menge, "stück")
    if any(x["id"] == a["id"] for x in auftraege):
        fehler(f"Auftrag {a['id']} existiert schon")
    auftraege.append(a)
    kern.speichere_json("auftraege.json", auftraege)
    print(f"ok Auftrag {a['id']} angelegt; Ausführung zum nächsten Schlusskurs nach {heute}")


def cmd_auftrag_verwerfen(args):
    if len(args) != 2:
        fehler('Aufruf: auftrag-verwerfen ID "Grund"')
    auftraege = kern.lade_json("auftraege.json", [])
    for a in auftraege:
        if a["id"] == args[0] and a.get("status") == "offen":
            a["status"] = "verworfen"
            a["bemerkung"] = args[1]
            kern.speichere_json("auftraege.json", auftraege)
            print(f"ok {args[0]} verworfen")
            return
    fehler(f"kein offener Auftrag {args[0]}")


# ------------------------------------------------------------------ Texte

def cmd_journal(args):
    if len(args) != 2:
        fehler('Aufruf: journal DATUM "Text"')
    d = args[0]
    if not DATUM_RE.match(d):
        fehler("Datum JJJJ-MM-TT")
    j = [x for x in kern.lade_json("journal.json", []) if x["datum"] != d]
    j.append({"datum": d, "text": args[1].strip()})
    kern.speichere_json("journal.json", sorted(j, key=lambda x: x["datum"]))
    print(f"ok Journal {d}")


SF_SYMBOLE = {"percent", "chart.line.uptrend.xyaxis", "chart.line.downtrend.xyaxis", "cpu", "shield", "bolt",
              "building.columns", "globe", "calendar", "dollarsign.circle", "eurosign.circle", "flame",
              "cross.case", "car", "bag", "exclamationmark.triangle", "newspaper"}


def cmd_nachrichten(args):
    if len(args) != 1:
        fehler("Aufruf: nachrichten DATEI.json  (Format: {\"datum\":..., \"items\":[{symbol,titel,text,auswirkung}]})")
    with open(args[0], encoding="utf-8") as f:
        n = json.load(f)
    if not DATUM_RE.match(n.get("datum", "")):
        fehler("datum fehlt")
    items = n.get("items", [])
    if not 3 <= len(items) <= 5:
        fehler("3 bis 5 Einträge erwartet")
    for i in items:
        for k in ("symbol", "titel", "text", "auswirkung"):
            if not i.get(k):
                fehler(f"Eintrag ohne {k}: {i}")
        if i["symbol"] not in SF_SYMBOLE:
            fehler(f"Symbol {i['symbol']} nicht erlaubt. Erlaubt: {', '.join(sorted(SF_SYMBOLE))}")
        if len(i["titel"].split()) > 5:
            fehler(f"Titel zu lang (max. 5 Wörter): {i['titel']}")
    kern.speichere_json("nachrichten.json", {"datum": n["datum"], "items": items})
    print("ok Nachrichten")


# ------------------------------------------------------------------ Rechnen und Prüfen

def cmd_rechnen(args):
    stamm = kern.lade_json("stammdaten.json")
    zustand = kern.lade_json("zustand.json", {})
    markt = kern.Markt(stamm)
    b = kern.lade_buchungen()
    auftraege = kern.lade_json("auftraege.json", [])
    hinweise = []

    neu_sig, stand = kern.signal_schritt(stamm, markt, b, zustand.get("signal_bis", {}), hinweise)
    b += neu_sig
    neu_auf = kern.auftraege_ausfuehren(stamm, markt, b, auftraege, hinweise)
    b += neu_auf

    zustand["signal_bis"] = stand
    zustand["letzter_lauf"] = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    kern.speichere_buchungen(b)
    kern.speichere_json("auftraege.json", auftraege)

    fehlerliste = pruefungen(stamm, markt, b)
    hinweise += [f"Prüfung: {f}" for f in fehlerliste]
    app = kern.baue_app_daten(stamm, markt, b, auftraege, hinweise, zustand)
    kern.speichere_json("zustand.json", zustand)
    os.makedirs(os.path.join(kern.WURZEL, "app"), exist_ok=True)
    with open(os.path.join(kern.WURZEL, "app", "depot.json"), "w", encoding="utf-8") as f:
        json.dump(app, f, ensure_ascii=False, separators=(",", ":"))

    print(f"Stand {app['stand']}")
    for x in neu_sig + neu_auf:
        print(f"  NEU {x['datum']} {x['depot']} {x['seite']} {x['ticker']} {x['stueck']} Stk. zu {x['kurs_eur']:.2f} € – {x['grund']}")
    for d in app["depots"]:
        print(f"  {d['rang']}. {d['name']}: {d['wert']:.2f} € ({d['rendite_prozent']:+.2f} %), Stand {d['stand']}")
    for s in app["signale"]:
        if s["signal_heute"]:
            print(f"  SIGNAL {s['ticker']}: {s['signal_heute']} ({s['lage']})")
    for h in hinweise:
        print(f"  HINWEIS {h}")
    if fehlerliste:
        sys.exit(1)


def pruefungen(stamm, markt, b):
    """Liste von Fehlertexten (leer = alles gut)."""
    fehl = []
    for x in b:
        if x["gebuehr_eur"] != stamm["gebuehr_eur"]:
            fehl.append(f"Gebühr {x['gebuehr_eur']} in {x['datum']} {x['depot']} {x['ticker']}")
        if x["stueck"] <= 0 or x["kurs_eur"] <= 0:
            fehl.append(f"Stück/Kurs nicht positiv: {x}")
        if abs(x["stueck"] * x["kurs_eur"] - x["betrag_eur"]) > max(0.05, 0.0002 * x["betrag_eur"]):
            fehl.append(f"Betrag passt nicht zu Stück × Kurs: {x['datum']} {x['depot']} {x['ticker']}")
    alle_tage = sorted({x["datum"] for x in b})
    for dep in stamm["depots"]:
        for tag in alle_tage:
            if dep["key"] == "Signal":
                for t in stamm["signal_aktien"]:
                    _, bar = kern.bestand(b, "Signal", bis=tag, ticker=t)
                    if bar + stamm["signal_budget_eur"] < -0.005:
                        fehl.append(f"Signal {t}: Bargeld negativ am {tag}")
            else:
                _, bar = kern.bestand(b, dep["key"], bis=tag)
                if bar + stamm["startkapital_eur"] < -0.005:
                    fehl.append(f"{dep['key']}: Bargeld negativ am {tag}")
    # Signal-Depot muss exakt aus den Regeln folgen
    hinweise = []
    soll, _ = kern.signal_schritt(stamm, markt, [x for x in b if x["depot"] != "Signal"], {}, hinweise)
    ist = [x for x in b if x["depot"] == "Signal"]
    key = lambda x: (x["datum"], x["ticker"], x["seite"], round(x["stueck"], 4))
    s1, s2 = {key(x) for x in soll}, {key(x) for x in ist}
    for k in sorted(s1 - s2):
        fehl.append(f"Signal-Regel verlangt, fehlt aber im Kassenbuch: {k}")
    for k in sorted(s2 - s1):
        fehl.append(f"Signal-Trade im Kassenbuch, aber nicht durch Regeln gedeckt (Kurse geändert?): {k}")
    return fehl


def cmd_pruefen(args):
    stamm = kern.lade_json("stammdaten.json")
    markt = kern.Markt(stamm)
    f = pruefungen(stamm, markt, kern.lade_buchungen())
    for x in f:
        print("FEHLER", x)
    if not f:
        print("ok – Kassenbuch und Signal-Depot sind konsistent")
    sys.exit(1 if f else 0)


BEFEHLE = {"fehlend": cmd_fehlend, "kurs": cmd_kurs, "fx": cmd_fx, "index": cmd_index, "wertpapier": cmd_wertpapier,
           "auftrag": cmd_auftrag, "auftrag-verwerfen": cmd_auftrag_verwerfen, "journal": cmd_journal,
           "nachrichten": cmd_nachrichten, "rechnen": cmd_rechnen, "pruefen": cmd_pruefen}

if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[1] not in BEFEHLE:
        print(__doc__)
        sys.exit(2)
    BEFEHLE[sys.argv[1]](sys.argv[2:])
