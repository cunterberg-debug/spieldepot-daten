"""Tests für den Rechenkern. Start: python3 -m unittest discover -s tests"""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "werkzeug"))
import kern  # noqa: E402


def reihe(schluesse, spanne=1.0, start_tag=1):
    """Kursreihe (datum, hoch, tief, schluss) mit fortlaufenden Daten."""
    from datetime import date, timedelta
    d0 = date(2026, 1, 1)
    return [((d0 + timedelta(days=i)).isoformat(), s + spanne, s - spanne, s) for i, s in enumerate(schluesse)]


class Indikatoren(unittest.TestCase):
    def test_sma_und_stochastik(self):
        z = reihe([100 + i for i in range(220)])
        ind = kern.indikatoren(z)
        letzte = ind[-1]
        self.assertAlmostEqual(letzte["sma200"], sum(range(120, 320)) / 200)
        self.assertAlmostEqual(letzte["sma20"], sum(range(300, 320)) / 20)
        # stetig steigend: Schluss nahe Hoch -> Stochastik hoch
        self.assertGreater(letzte["k"], 80)
        self.assertIsNone(ind[14]["k"])
        self.assertIsNotNone(ind[15]["k"])
        self.assertIsNone(ind[16]["d"])
        self.assertIsNotNone(ind[17]["d"])

    def test_tief20_ohne_heutigen_tag(self):
        z = reihe([100] * 25)
        z[-1] = (z[-1][0], 100, 50, 60)   # heutiges Tief zählt nicht
        ind = kern.indikatoren(z)
        self.assertEqual(ind[-1]["tief20"], 99)


class Regeln(unittest.TestCase):
    def basis(self, **kw):
        i = {"schluss": 110, "sma200": 100, "sma20": 105, "k": 25, "d": 20, "k_vortag": 15, "tief20": 100}
        i.update(kw)
        return i

    def test_kauf(self):
        self.assertTrue(kern.kaufsignal(self.basis()))

    def test_kein_kauf_unter_200_tage_linie(self):
        self.assertFalse(kern.kaufsignal(self.basis(sma200=120)))

    def test_kein_kauf_ohne_wende(self):
        self.assertFalse(kern.kaufsignal(self.basis(k=14)))          # K fällt weiter
        self.assertFalse(kern.kaufsignal(self.basis(k_vortag=25)))   # nicht aus < 20
        self.assertFalse(kern.kaufsignal(self.basis(d=30)))          # K unter D

    def test_neuling_nutzt_20_tage_linie(self):
        self.assertTrue(kern.kaufsignal(self.basis(sma200=None, sma20=105)))
        self.assertFalse(kern.kaufsignal(self.basis(sma200=None, sma20=None)))

    def test_verkauf_unterstuetzung(self):
        ja, grund = kern.verkaufsignal(self.basis(schluss=99))
        self.assertTrue(ja)
        self.assertIn("20-Tage-Tief", grund)

    def test_verkauf_stochastik(self):
        self.assertTrue(kern.verkaufsignal(self.basis(k_vortag=85, k=80, d=82))[0])
        self.assertFalse(kern.verkaufsignal(self.basis(k_vortag=85, k=86, d=82))[0])


class Kassenbuch(unittest.TestCase):
    def test_bargeld_und_kosten(self):
        b = [
            {"datum": "2026-12-07", "depot": "X", "ticker": "A", "seite": "Kauf", "stueck": 2, "kurs_eur": 100,
             "betrag_eur": 200, "gebuehr_eur": 1},
            {"datum": "2026-12-08", "depot": "X", "ticker": "A", "seite": "Verkauf", "stueck": 1, "kurs_eur": 110,
             "betrag_eur": 110, "gebuehr_eur": 1},
        ]
        pos, bar = kern.bestand(b, "X")
        self.assertAlmostEqual(bar, -200 - 1 + 110 - 1)
        self.assertAlmostEqual(pos["A"]["stueck"], 1)
        self.assertAlmostEqual(pos["A"]["kosten"], 100)
        pos, bar = kern.bestand(b, "X", bis="2026-12-07")
        self.assertAlmostEqual(pos["A"]["stueck"], 2)


class EchteDaten(unittest.TestCase):
    """Die gespeicherten Daten müssen in sich stimmig sein."""

    def test_signal_depot_folgt_den_regeln(self):
        sys.path.insert(0, os.path.dirname(kern.__file__))
        import depot
        stamm = kern.lade_json("stammdaten.json")
        fehler = depot.pruefungen(stamm, kern.Markt(stamm), kern.lade_buchungen())
        self.assertEqual(fehler, [])

    def test_msft_trades_vom_dezember(self):
        stamm = kern.lade_json("stammdaten.json")
        b = [x for x in kern.lade_buchungen() if x["depot"] != "Signal"]
        neu, _ = kern.signal_schritt(stamm, kern.Markt(stamm), b, {}, [])
        msft = [(x["datum"], x["seite"]) for x in neu if x["ticker"] == "MSFT" and x["datum"] <= "2026-12-15"]
        self.assertEqual(msft, [("2026-12-07", "Kauf"), ("2026-12-10", "Verkauf")])


if __name__ == "__main__":
    unittest.main()
