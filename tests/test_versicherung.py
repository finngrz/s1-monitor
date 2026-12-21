"""Prüft die Bausteine der Versicherungsrechnung mit künstlichen Daten."""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

WURZEL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(WURZEL / "auswertung"))
import versicherung as vs  # noqa: E402


def tage(anteile, n=2000):
    d = pd.date_range("2026-11-02", periods=len(anteile), freq="B").strftime("%Y-%m-%d")
    return pd.DataFrame({"datum": d, "n": n, "k": (np.array(anteile) * n).astype(int), "anteil": anteile})


def test_kumul_erhoeht_risikokapital(monkeypatch):
    monkeypatch.setattr(vs, "SIM_JAHRE", 2000)
    ruhig = tage([0.1] * 40)
    wild = tage([0.02] * 30 + [0.34] * 10)         # gleicher Mittelwert, aber Störungstage treffen alle
    a, b = vs.portfolio(ruhig, verteilung=False), vs.portfolio(wild, verteilung=False)
    assert abs(a["mit_kumul"]["erwartet_eur"] - b["mit_kumul"]["erwartet_eur"]) / a["mit_kumul"]["erwartet_eur"] < 0.05
    assert b["kumulfaktor_kapital"] > 5 * max(a["kumulfaktor_kapital"], 1)
    k = b["mit_kumul"]
    assert k["praemie_jahr_eur"] > k["erwartet_eur"] / (1 - vs.KOSTENQUOTE)


def test_extremtage_vorsichtig_bei_wenigen_daten():
    r = np.random.default_rng(1)
    e = vs.extremtage(tage(list(r.uniform(0.05, 0.3, 30))))
    assert not e["xi_geschaetzt"] and e["xi"] == 0.0
    w = e["wiederkehr"]
    assert w["20"]["wert"] <= w["50"]["wert"] <= w["250"]["wert"]


def test_tageswerte_ausloeser():
    r = pd.DataFrame({"datum": ["2026-12-01"] * 1200, "ausfall": [False] * 1199 + [True],
                      "v_min": [0.0] * 1000 + [12.0] * 199 + [np.nan]})
    t = vs.tageswerte(r, 10)
    assert int(t["k"].iloc[0]) == 200 and int(t["n"].iloc[0]) == 1200
