"""Prüft das lernende Prognosemodell: Training, Speichern/Laden und Einsatz auf der Live-Seite."""

import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd

WURZEL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(WURZEL / "sammler"))
sys.path.insert(0, str(WURZEL / "auswertung"))
import prognose_merkmale as pm  # noqa: E402
from live import LiveStand  # noqa: E402

CFG = json.loads((WURZEL / "sammler" / "konfig.json").read_text(encoding="utf-8"))
REIHE = [s["name"] for s in CFG["stationen"]]
JETZT = datetime(2026, 12, 21, 16, 0, tzinfo=timezone.utc)


def kuenstliche_faelle(n=4000, seed=0):
    """Tatsächliche Verspätung ≈ Anzeige + 1, wenn die Lage schlecht ist; sonst ≈ Anzeige."""
    r = np.random.default_rng(seed)
    anz = r.integers(0, 8, n).astype(float)
    lage = r.uniform(0, 8, n)
    y = np.clip(anz + (lage > 4) + r.normal(0, 0.5, n), 0, None)
    return pd.DataFrame({"datum": r.choice(["2026-12-14", "2026-12-15", "2026-12-16"], n),
                         "station": r.choice(["Barmbek", "Ohlsdorf"], n), "richtung_gruppe": "ost",
                         "ziel": "Poppenbüttel", "art": "unterwegs", "vorlauf": r.choice([0, 5, 10], n),
                         "stunde": r.uniform(5, 23, n), "anzeige_min_roh": anz, "lage_min": lage,
                         "lage_n": 10, "y": y})


def test_training_speichern_laden(tmp_path, monkeypatch):
    monkeypatch.setattr(pm, "RUNDEN", 30)
    monkeypatch.setitem(pm.PARAMS, "min_data_in_leaf", 20)
    f = kuenstliche_faelle()
    m = pm.trainieren(f)
    pfad = tmp_path / "m.json.gz"
    pfad.write_bytes(pm.speichern(m, {"tage": 3, "letzter_tag": "2026-12-16"}))
    m2 = pm.laden_modell(pfad)
    v = pm.vorhersagen(m2, f.head(200))
    assert (v["q10"] <= v["von"]).all() and (v["von"] <= v["mitte"]).all() and (v["bis"] <= v["q90"]).all()
    assert (v["p_ab10"] <= v["p_ab5"]).all() and (v["p_ab5"] <= v["p_ab3"]).all()
    # das Modell hat die eingebaute Regel gelernt: schlechte Lage → mehr Verspätung
    hoch = pm.vorhersagen(m2, f.head(50).assign(anzeige_min_roh=3.0, lage_min=7.0))["mitte"].mean()
    tief = pm.vorhersagen(m2, f.head(50).assign(anzeige_min_roh=3.0, lage_min=1.0))["mitte"].mean()
    assert hoch > tief + 0.5


def test_live_nutzt_modell(monkeypatch):
    monkeypatch.setattr(pm, "RUNDEN", 30)
    monkeypatch.setitem(pm.PARAMS, "min_data_in_leaf", 20)
    m = pm.trainieren(kuenstliche_faelle())
    m["meta"] = {"tage": 3, "erster_tag": "2026-12-14", "letzter_tag": "2026-12-16", "faelle": 4000}
    L = LiveStand(CFG["live"], REIHE, {}, m)
    for i, st in enumerate(["Barmbek", "Ohlsdorf"]):
        L.aufnehmen({"abfrage_station": st, "linie": "S1", "verkehrsmittel": "TRAIN", "richtung": "Poppenbüttel",
                     "soll_utc": JETZT + timedelta(minutes=10 + i), "verspaetung_s": 240, "ausfall": False})
    snap = L.schnappschuss(JETZT)
    x = snap["stationen"]["Barmbek"]["ost"][0]
    assert len(x) == 14 and x[7] == "modell" and x[6] is None
    assert 0 <= x[5] <= 1 and x[12] >= x[5] >= x[13]  # P(≥3) ≥ P(≥5) ≥ P(≥10)
    assert snap["modell"]["tage"] == 3
    # ohne Modell: Tabelle wie bisher, gleiche Feldzahl
    L2 = LiveStand(CFG["live"], REIHE, {})
    L2.aufnehmen({"abfrage_station": "Barmbek", "linie": "S1", "verkehrsmittel": "TRAIN", "richtung": "Poppenbüttel",
                  "soll_utc": JETZT + timedelta(minutes=10), "verspaetung_s": 240, "ausfall": False})
    y = L2.schnappschuss(JETZT)["stationen"]["Barmbek"]["ost"][0]
    assert len(y) == 14 and y[7] != "modell"
