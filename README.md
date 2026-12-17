# Spieldepot – Daten

Rein virtuelles Aktien-Experiment mit Spielgeld (keine echten Orders). Vier Depots mit je 10.000 € ab dem 7.12.2026:

| Depot | Regel |
|---|---|
| Kaufen und Halten | 10 Aktien à 1.000 € am Start gekauft, nie verkauft |
| Nach Signalen | dieselben 10 Aktien, je 1.000 € Budget, Handel nur nach Chartsignalen |
| Claudes Depot | von Claude frei geführt, 8–15 Einzelaktien, max. 20 % je Position |
| Welt-ETF | Amundi MSCI All Country World (LU1829220133), einmal gekauft |

Johnson & Johnson (JNJ) wird nur beobachtet, nie gehandelt.

## Aufbau

```
daten/                 die einzige Wahrheit (von Hand lesbar, per git versioniert)
  stammdaten.json      Depots, Wertpapiere, Regeln
  buchungen.csv        Kassenbuch aller Käufe/Verkäufe – Bestände und Bargeld werden daraus berechnet
  kurse/<TICKER>.csv   Tageskurse in Handelswährung (datum,hoch,tief,schluss)
  kurse/EURUSD.csv     EZB-Referenzkurse (Dollar je Euro)
  kurse/DAX.csv, SP500.csv
  auftraege.json       Claudes Aufträge (offen/ausgeführt/verworfen)
  journal.json         Claudes Lagebericht je Lauf
  nachrichten.json     Börsenlage für die App
  zustand.json         bis wann die Signalregeln angewendet wurden, letzter Lauf
werkzeug/
  kern.py              Indikatoren, Signalregeln, Kassenbuch, Bewertung
  depot.py             Befehle für den nächtlichen Lauf (Kurse eintragen, Aufträge, rechnen, prüfen)
app/depot.json         wird erzeugt – das liest die iPhone-App (öffentlich, ohne Schlüssel)
tests/                 python3 -m unittest discover -s tests
```

Grundsätze:

- **Gerechnet wird nur im Code.** Signale, Ausführungen und Depotwerte entstehen durch `python3 werkzeug/depot.py rechnen`, nicht im Kopf.
- **Bewertung wird jedes Mal komplett neu gerechnet.** Fehlt ein Kurs, fehlt der Tag nur, bis der Kurs nachgetragen ist.
- **Prüfung bei jedem Lauf.** `pruefen` stellt sicher, dass das Signal-Depot exakt aus den Regeln folgt, kein Bargeld negativ wird und alle Beträge stimmen.
- **Plausibilität beim Eintragen.** Tagesbewegungen über 12 % werden nur mit `--bestaetigt` angenommen.

## Signalregeln

- Kauf (ohne Position): Schluss über 200-Tage-Linie (Neulinge unter 200 Tagen: 20-Tage-Linie, mindestens 20 Tage Historie), %K am Vortag unter 20, %K über %D und über dem Vortag.
- Verkauf (mit Position): Schluss unter dem tiefsten Tief der 20 Tage davor **oder** %K am Vortag über 80 und %K unter %D und unter dem Vortag.
- Stochastik 14/3/3. Ausführung zum Schlusskurs des Signaltags in Euro (EZB), 1 € Gebühr je Order.

## Übergang (Dezember 2026)

`werkzeug/export.py`, `werkzeug/veroeffentlichen.sh` und `depot.json` im Hauptordner gehören zum alten Ablauf über das Dashboard und werden entfernt, sobald der neue Nachtlauf läuft.
