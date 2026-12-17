"""Rechenkern des Spieldepots.

Grundsatz: Die Dateien unter daten/ sind die einzige Wahrheit.
- daten/buchungen.csv ist das Kassenbuch. Bestände und Bargeld werden daraus
  jedes Mal neu berechnet, es gibt keine gespeicherten Positionen, die
  auseinanderlaufen könnten.
- daten/kurse/<TICKER>.csv enthält Tageskurse in Handelswährung.
- Die Bewertung aller Tage wird bei jedem Lauf komplett neu gerechnet;
  fehlende Tage heilen sich also selbst, sobald die Kurse nachgetragen sind.

Konvention: Kauf -> Bargeld -= betrag + gebühr; Verkauf -> Bargeld += betrag - gebühr.
"""
import csv
import json
import math
import os
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone

WURZEL = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATEN = os.path.join(WURZEL, "daten")
KURSE = os.path.join(DATEN, "kurse")
BUCHUNG_FELDER = ["datum", "depot", "ticker", "seite", "stueck", "kurs_eur", "betrag_eur", "gebuehr_eur", "grund"]
MAX_KURSALTER_TAGE = 5      # älterer letzter Kurs gilt als veraltet
SPRUNG_GRENZE = 0.12        # Tagesbewegung, ab der ein Kurs bestätigt werden muss


# ---------------------------------------------------------------- Laden/Speichern

def lade_json(name, standard=None):
    p = os.path.join(DATEN, name)
    if not os.path.exists(p):
        return standard
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def speichere_json(name, inhalt):
    p = os.path.join(DATEN, name)
    with open(p, "w", encoding="utf-8") as f:
        json.dump(inhalt, f, ensure_ascii=False, indent=1)
        f.write("\n")


def lade_kurse(ticker):
    """Liste von (datum, hoch, tief, schluss), aufsteigend. Leere Liste, wenn nicht vorhanden."""
    p = os.path.join(KURSE, f"{ticker}.csv")
    if not os.path.exists(p):
        return []
    zeilen = []
    with open(p, encoding="utf-8") as f:
        r = csv.DictReader(f)
        for z in r:
            s = float(z["schluss"])
            zeilen.append((z["datum"], float(z.get("hoch") or s), float(z.get("tief") or s), s))
    zeilen.sort()
    return zeilen


def speichere_kurse(ticker, zeilen, nur_schluss=False):
    p = os.path.join(KURSE, f"{ticker}.csv")
    with open(p, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if nur_schluss:
            w.writerow(["datum", "schluss"])
            for z in sorted(zeilen):
                w.writerow([z[0], zahl_text(z[3])])
        else:
            w.writerow(["datum", "hoch", "tief", "schluss"])
            for z in sorted(zeilen):
                w.writerow([z[0]] + [zahl_text(x) for x in z[1:]])


def lade_fx():
    p = os.path.join(KURSE, "EURUSD.csv")
    if not os.path.exists(p):
        return []
    with open(p, encoding="utf-8") as f:
        return sorted((z["datum"], float(z["kurs"])) for z in csv.DictReader(f))


def lade_buchungen():
    p = os.path.join(DATEN, "buchungen.csv")
    with open(p, encoding="utf-8") as f:
        out = []
        for z in csv.DictReader(f):
            for k in ("stueck", "kurs_eur", "betrag_eur", "gebuehr_eur"):
                z[k] = float(z[k])
            out.append(z)
    return out


def speichere_buchungen(buchungen):
    p = os.path.join(DATEN, "buchungen.csv")
    buchungen = sorted(buchungen, key=lambda b: (b["datum"], b["depot"], b["ticker"], b["seite"]))
    with open(p, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=BUCHUNG_FELDER)
        w.writeheader()
        for b in buchungen:
            z = dict(b)
            for k in ("stueck", "kurs_eur", "betrag_eur", "gebuehr_eur"):
                z[k] = zahl_text(z[k])
            w.writerow(z)


def zahl_text(x):
    """Zahl ohne überflüssige Nachkommastellen (1.0 -> 1)."""
    if float(x).is_integer():
        return str(int(x))
    return repr(round(float(x), 6))


def abrunden(x, stellen=4):
    f = 10 ** stellen
    return math.floor(x * f + 1e-9) / f


def r2(x):
    return round(x + 0.0, 2)


# ---------------------------------------------------------------- Kurse in Euro

class Markt:
    """Kurszugriff mit Euro-Umrechnung. Lädt Dateien nur einmal."""

    def __init__(self, stamm):
        self.stamm = stamm
        self._kurse = {}
        self.fx = lade_fx()
        self.fx_dict = dict(self.fx)

    def kurse(self, ticker):
        if ticker not in self._kurse:
            self._kurse[ticker] = lade_kurse(ticker)
        return self._kurse[ticker]

    def waehrung(self, ticker):
        wp = self.stamm["wertpapiere"].get(ticker)
        if wp is None:
            raise KeyError(f"{ticker} fehlt in daten/stammdaten.json (wertpapiere)")
        return wp["waehrung"]

    def fx_am(self, datum, exakt=True):
        if exakt:
            return self.fx_dict.get(datum)
        kandidaten = [k for d, k in self.fx if d <= datum]
        return kandidaten[-1] if kandidaten else None

    def nach_eur(self, ticker, betrag, datum, exakt_fx=True):
        w = self.waehrung(ticker)
        if w == "EUR":
            return betrag
        if w != "USD":
            raise ValueError(f"Währung {w} von {ticker} wird nicht unterstützt")
        fx = self.fx_am(datum, exakt=exakt_fx)
        return None if fx is None else betrag / fx

    def schluss_am(self, ticker, datum):
        for d, _h, _t, s in self.kurse(ticker):
            if d == datum:
                return s
        return None

    def letzter_schluss_bis(self, ticker, datum):
        """(kursdatum, schluss) des letzten Kurses am oder vor datum."""
        letzter = None
        for z in self.kurse(ticker):
            if z[0] <= datum:
                letzter = (z[0], z[3])
            else:
                break
        return letzter


# ---------------------------------------------------------------- Indikatoren und Signalregeln

def indikatoren(zeilen):
    """Für jede Zeile ein dict mit sma200, sma20, k, d, tief20 (None, wo nicht berechenbar)."""
    n = len(zeilen)
    schluss = [z[3] for z in zeilen]
    roh = [None] * n
    for i in range(13, n):
        fenster = zeilen[i - 13:i + 1]
        hh = max(z[1] for z in fenster)
        tt = min(z[2] for z in fenster)
        roh[i] = 50.0 if hh == tt else (schluss[i] - tt) / (hh - tt) * 100
    k = [None] * n
    for i in range(15, n):
        k[i] = sum(roh[i - 2:i + 1]) / 3
    d = [None] * n
    for i in range(17, n):
        d[i] = sum(k[i - 2:i + 1]) / 3
    out = []
    for i in range(n):
        out.append({
            "datum": zeilen[i][0],
            "schluss": schluss[i],
            "sma200": sum(schluss[i - 199:i + 1]) / 200 if i >= 199 else None,
            "sma20": sum(schluss[i - 19:i + 1]) / 20 if i >= 19 else None,
            "k": k[i],
            "d": d[i],
            "k_vortag": k[i - 1] if i >= 1 else None,
            "tief20": min(z[2] for z in zeilen[i - 20:i]) if i >= 20 else None,
            "anzahl": i + 1,
        })
    return out


def trendfilter(ind):
    """(erfüllt, text). Unter 200 Handelstagen gilt ersatzweise die 20-Tage-Linie (Börsenneulinge wie ANT)."""
    if ind["sma200"] is not None:
        return ind["schluss"] > ind["sma200"], "200-Tage-Linie"
    if ind["sma20"] is not None:
        return ind["schluss"] > ind["sma20"], "20-Tage-Linie (zu wenig Historie für 200 Tage)"
    return False, "zu wenig Historie"


def kaufsignal(ind):
    if ind["k"] is None or ind["d"] is None or ind["k_vortag"] is None:
        return False
    trend, _ = trendfilter(ind)
    return trend and ind["k_vortag"] < 20 and ind["k"] > ind["d"] and ind["k"] > ind["k_vortag"]


def verkaufsignal(ind):
    """(signal, grund)."""
    if ind["tief20"] is not None and ind["schluss"] < ind["tief20"]:
        return True, f"Schluss {fmt(ind['schluss'])} unter 20-Tage-Tief {fmt(ind['tief20'])}"
    if ind["k"] is not None and ind["d"] is not None and ind["k_vortag"] is not None:
        if ind["k_vortag"] > 80 and ind["k"] < ind["d"] and ind["k"] < ind["k_vortag"]:
            return True, f"%K {fmt(ind['k_vortag'], 1)} → {fmt(ind['k'], 1)} unter %D, Wende aus über 80"
    return False, ""


def lage_text(ind, beobachtung=False):
    teile = []
    k, kv, d = ind["k"], ind["k_vortag"], ind["d"]
    if k is None or d is None:
        teile.append("zu wenig Historie für Stochastik")
    elif k < 20:
        teile.append("überverkauft, " + ("dreht nach oben" if (kv is not None and k > kv and k > d) else "wartet auf Wende"))
    elif k > 80:
        teile.append("überkauft, " + ("dreht nach unten" if (kv is not None and k < kv and k < d) else "noch kein Abwärtsdreh"))
    else:
        teile.append("neutral")
    trend, art = trendfilter(ind)
    if art.startswith("zu wenig"):
        teile.append("kein Trendfilter möglich")
    else:
        teile.append(("über " if trend else "unter ") + art.split(" (")[0])
    if beobachtung:
        teile.append("nur beobachtet, kein Handel")
    return ", ".join(teile)


def fmt(x, stellen=2):
    return f"{x:,.{stellen}f}".replace(",", "X").replace(".", ",").replace("X", ".")


# ---------------------------------------------------------------- Bestände aus dem Kassenbuch

def bestand(buchungen, depot, bis=None, ticker=None):
    """Bestände und Bargeld eines Depots aus dem Kassenbuch.

    Rückgabe: (positionen {ticker: {stueck, kosten}}, bargeld).
    Beim Signal-Depot mit ticker=... nur das Teilbudget dieser Aktie.
    """
    stamm_start = None
    pos = defaultdict(lambda: {"stueck": 0.0, "kosten": 0.0})
    bargeld = 0.0
    for b in buchungen:
        if b["depot"] != depot or (bis and b["datum"] > bis):
            continue
        if ticker and b["ticker"] != ticker:
            continue
        p = pos[b["ticker"]]
        if b["seite"] == "Kauf":
            p["stueck"] = round(p["stueck"] + b["stueck"], 4)
            p["kosten"] += b["betrag_eur"]
            bargeld -= b["betrag_eur"] + b["gebuehr_eur"]
        elif b["seite"] == "Verkauf":
            anteil = b["stueck"] / p["stueck"] if p["stueck"] else 1
            p["kosten"] -= p["kosten"] * min(anteil, 1)
            p["stueck"] = round(p["stueck"] - b["stueck"], 4)
            bargeld += b["betrag_eur"] - b["gebuehr_eur"]
        else:
            raise ValueError(f"Unbekannte Seite {b['seite']}")
    pos = {t: p for t, p in pos.items() if p["stueck"] > 1e-9}
    return pos, bargeld


def startkapital(stamm, depot, ticker=None):
    if depot == "Signal" and ticker:
        return stamm["signal_budget_eur"]
    return stamm["startkapital_eur"]


# ---------------------------------------------------------------- Signal-Depot fortschreiben

def signal_schritt(stamm, markt, buchungen, ab_exklusiv, hinweise, buchen=True):
    """Wendet die Signalregeln auf alle Handelstage nach ab_exklusiv[ticker] an.

    Gibt (neue_buchungen, neuer_stand {ticker: letzter_verarbeiteter_tag}) zurück.
    """
    neu = []
    stand = dict(ab_exklusiv)
    for t in stamm["signal_aktien"]:
        zeilen = markt.kurse(t)
        if not zeilen:
            hinweise.append(f"{t}: keine Kurse vorhanden")
            continue
        ind = indikatoren(zeilen)
        for i in ind:
            dtag = i["datum"]
            if dtag < stamm["start"] or dtag <= stand.get(t, ""):
                continue
            kurs_eur = markt.nach_eur(t, i["schluss"], dtag)
            if kurs_eur is None:
                hinweise.append(f"{t}: EZB-Kurs für {dtag} fehlt, Signalprüfung ab hier ausgesetzt")
                break
            pos, bar = bestand(buchungen + neu, "Signal", ticker=t)
            bar += startkapital(stamm, "Signal", t)
            gebuehr = stamm["gebuehr_eur"]
            if t in pos:
                ja, grund = verkaufsignal(i)
                if ja:
                    st = pos[t]["stueck"]
                    neu.append({"datum": dtag, "depot": "Signal", "ticker": t, "seite": "Verkauf",
                                "stueck": st, "kurs_eur": round(kurs_eur, 4), "betrag_eur": r2(st * kurs_eur),
                                "gebuehr_eur": gebuehr, "grund": grund})
            elif kaufsignal(i):
                st = abrunden((bar - gebuehr) / kurs_eur)
                if st > 0:
                    _, art = trendfilter(i)
                    grund = (f"%K {fmt(i['k_vortag'], 1)} → {fmt(i['k'], 1)} über %D {fmt(i['d'], 1)}, "
                             f"Kurs über {art.split(' (')[0]}")
                    neu.append({"datum": dtag, "depot": "Signal", "ticker": t, "seite": "Kauf",
                                "stueck": st, "kurs_eur": round(kurs_eur, 4), "betrag_eur": r2(st * kurs_eur),
                                "gebuehr_eur": gebuehr, "grund": grund})
            stand[t] = dtag
    return neu, stand


# ---------------------------------------------------------------- Claudes Aufträge ausführen

def auftraege_ausfuehren(stamm, markt, buchungen, auftraege, hinweise):
    neu = []
    for a in sorted(auftraege, key=lambda a: (a["ausgabedatum"], 0 if a["seite"] == "Verkauf" else 1)):
        if a.get("status") != "offen":
            continue
        t = a["ticker"]
        if t not in stamm["wertpapiere"]:
            hinweise.append(f"Auftrag {a['id']}: {t} fehlt in den Stammdaten")
            continue
        tag = next((z for z in markt.kurse(t) if z[0] > a["ausgabedatum"]), None)
        if tag is None:
            continue  # Ausführungstag noch ohne Schlusskurs
        kurs_eur = markt.nach_eur(t, tag[3], tag[0])
        if kurs_eur is None:
            hinweise.append(f"Auftrag {a['id']}: EZB-Kurs für {tag[0]} fehlt, Ausführung wartet")
            continue
        alle = buchungen + neu
        pos, bar = bestand(alle, "Claude", bis=tag[0])
        bar += startkapital(stamm, "Claude")
        gebuehr = stamm["gebuehr_eur"]
        if a["seite"] == "Kauf":
            betrag = min(float(a["betrag_eur"]), bar - gebuehr)
            if betrag < float(a["betrag_eur"]) - 0.005:
                hinweise.append(f"Auftrag {a['id']}: Betrag auf {fmt(betrag)} € gekürzt (Bargeld)")
            st = abrunden(betrag / kurs_eur)
            if st <= 0:
                a["status"] = "verworfen"
                a["bemerkung"] = "kein Bargeld"
                continue
            b = {"datum": tag[0], "depot": "Claude", "ticker": t, "seite": "Kauf", "stueck": st,
                 "kurs_eur": round(kurs_eur, 4), "betrag_eur": r2(st * kurs_eur), "gebuehr_eur": gebuehr,
                 "grund": a.get("these", "")}
        else:
            vorhanden = pos.get(t, {}).get("stueck", 0)
            st = vorhanden if a.get("stueck") in ("alle", None) else min(float(a["stueck"]), vorhanden)
            if st <= 0:
                a["status"] = "verworfen"
                a["bemerkung"] = "keine Stücke im Bestand"
                continue
            b = {"datum": tag[0], "depot": "Claude", "ticker": t, "seite": "Verkauf", "stueck": st,
                 "kurs_eur": round(kurs_eur, 4), "betrag_eur": r2(st * kurs_eur), "gebuehr_eur": gebuehr,
                 "grund": a.get("these", "")}
        neu.append(b)
        a["status"] = "ausgeführt"
        a["ausgefuehrt_am"] = tag[0]
    return neu


# ---------------------------------------------------------------- Bewertung

def handelstage(stamm, markt, bis=None):
    """US-Handelstage ab Start: Tage, an denen mindestens drei US-Werte der Signal-Liste einen Kurs haben."""
    zaehler = defaultdict(int)
    for t in stamm["signal_aktien"] + stamm.get("beobachtung", []):
        if markt.waehrung(t) != "USD":
            continue
        for z in markt.kurse(t):
            zaehler[z[0]] += 1
    tage = sorted(d for d, n in zaehler.items() if n >= 3 and d >= stamm["start"])
    return [d for d in tage if not bis or d <= bis]


def depot_wert_am(stamm, markt, buchungen, depot, tag):
    """(wert, bargeld, positionen, problem). problem ist None oder ein Text."""
    pos, bar = bestand(buchungen, depot, bis=tag)
    bar += startkapital(stamm, depot)
    wert = bar
    details = []
    for t, p in sorted(pos.items()):
        ls = markt.letzter_schluss_bis(t, tag)
        if ls is None:
            return None, bar, [], f"{t}: kein Kurs bis {tag}"
        alter = (date.fromisoformat(tag) - date.fromisoformat(ls[0])).days
        if alter > MAX_KURSALTER_TAGE:
            return None, bar, [], f"{t}: letzter Kurs vom {ls[0]} ist zu alt für {tag}"
        k_eur = markt.nach_eur(t, ls[1], tag, exakt_fx=False)
        if k_eur is None:
            return None, bar, [], f"EZB-Kurs bis {tag} fehlt"
        wert += p["stueck"] * k_eur
        details.append({"ticker": t, "stueck": p["stueck"], "kosten": p["kosten"], "kurs_eur": k_eur, "kursdatum": ls[0]})
    return wert, bar, details, None


# ---------------------------------------------------------------- App-Datei

def baue_app_daten(stamm, markt, buchungen, auftraege, hinweise, zustand):
    tage = handelstage(stamm, markt)
    depots = []
    for dep in stamm["depots"]:
        key = dep["key"]
        verlauf = []
        letzte = None
        for tag in tage:
            if not any(b["depot"] == key and b["datum"] <= tag for b in buchungen) and key != "Signal":
                continue  # Depot hat noch nicht gekauft (z. B. vor dem ersten Kauf)
            wert, bar, details, problem = depot_wert_am(stamm, markt, buchungen, key, tag)
            if problem:
                if tag == tage[-1]:
                    hinweise.append(f"{dep['name']} am {tag} nicht bewertet: {problem}")
                continue
            verlauf.append({"datum": tag, "wert": r2(wert)})
            letzte = (tag, wert, bar, details)
        positionen = []
        if letzte:
            for p in letzte[3]:
                wp = stamm["wertpapiere"][p["ticker"]]
                einstand = p["kosten"] / p["stueck"] if p["stueck"] else 0
                positionen.append({
                    "ticker": p["ticker"], "name": wp["name"], "waehrung": wp["waehrung"],
                    "stueck": round(p["stueck"], 4), "einstand_eur": round(einstand, 4),
                    "kurs_eur": round(p["kurs_eur"], 4), "kursdatum": p["kursdatum"],
                    "wert_eur": r2(p["stueck"] * p["kurs_eur"]),
                    "gewinn_prozent": round((p["kurs_eur"] / einstand - 1) * 100, 2) if einstand else 0,
                })
            positionen.sort(key=lambda p: -p["wert_eur"])
            alt = [f"{p['ticker']} ({p['kursdatum']})" for p in positionen if p["kursdatum"] < letzte[0]]
            if alt:
                hinweise.append(f"{dep['name']} am {letzte[0]} teils mit älteren Kursen bewertet: {', '.join(alt)}")
        start = stamm["startkapital_eur"]
        wert = letzte[1] if letzte else start
        depots.append({
            **dep,
            "stand": letzte[0] if letzte else None,
            "wert": r2(wert),
            "bargeld": r2(letzte[2]) if letzte else start,
            "rendite_prozent": round((wert / start - 1) * 100, 2),
            "verlauf": verlauf,
            "positionen": positionen,
        })
    depots.sort(key=lambda d: -d["wert"])
    for i, d in enumerate(depots, 1):
        d["rang"] = i

    # Signale
    signale = []
    imsignal = {t for t in bestand(buchungen, "Signal")[0]}
    for t in stamm["signal_aktien"] + stamm.get("beobachtung", []):
        zeilen = markt.kurse(t)
        if not zeilen:
            continue
        ind = indikatoren(zeilen)
        akt = ind[-1]
        beob = t in stamm.get("beobachtung", [])
        signal = None
        if t in imsignal and verkaufsignal(akt)[0]:
            signal = "Verkauf"
        elif t not in imsignal and kaufsignal(akt):
            signal = "Kauf"
        rnd = lambda x, n=2: None if x is None else round(x, n)
        signale.append({
            "ticker": t, "name": stamm["wertpapiere"][t]["name"], "waehrung": markt.waehrung(t),
            "beobachtung": beob, "im_signaldepot": t in imsignal, "signal_heute": signal,
            "datum": akt["datum"], "schluss": akt["schluss"], "sma200": rnd(akt["sma200"]), "sma20": rnd(akt["sma20"]),
            "k": rnd(akt["k"]), "d": rnd(akt["d"]), "tief20": rnd(akt["tief20"]),
            "lage": lage_text(akt, beob),
            "verlauf": [{"datum": x["datum"], "schluss": x["schluss"], "sma200": rnd(x["sma200"]),
                         "k": rnd(x["k"], 1), "d": rnd(x["d"], 1)} for x in ind[-130:]],
        })

    indizes = []
    for key, name in stamm["indizes"].items():
        zeilen = [z for z in markt.kurse(key) if z[0] >= stamm["start"]]
        indizes.append({"key": key, "name": name, "verlauf": [{"datum": z[0], "wert": z[3]} for z in zeilen]})

    trades = [{**b, "name": stamm["wertpapiere"].get(b["ticker"], {}).get("name", b["ticker"])}
              for b in sorted(buchungen, key=lambda b: (b["datum"], b["depot"]), reverse=True)]
    journal = sorted(lade_json("journal.json", []), key=lambda j: j["datum"], reverse=True)
    stand = max((d["stand"] for d in depots if d["stand"]), default=None)
    return {
        "version": 2,
        "erstellt": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        "stand": stand,
        "start": stamm["start"],
        "startkapital_eur": stamm["startkapital_eur"],
        "lauf": {"status": "warnung" if hinweise else "ok", "hinweise": hinweise,
                 "letzter_lauf": zustand.get("letzter_lauf")},
        "depots": depots,
        "signale": signale,
        "indizes": indizes,
        "trades": trades,
        "auftraege": [a for a in auftraege if a.get("status") == "offen"],
        "journal": journal,
        "nachrichten": lade_json("nachrichten.json", {"datum": None, "items": []}),
    }
