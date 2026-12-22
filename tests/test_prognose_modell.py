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
    tage = [f"2026-11-{d:02d}" for d in range(10, 31)] + [f"2026-12-{d:02d}" for d in range(1, 5)]
    return pd.DataFrame({"datum": r.choice(tage, n),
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
    assert (v["q10"] <= v["mitte"]).all() and (v["mitte"] <= v["q90"]).all()
    p = v[list(pm.SCHWELLEN)].to_numpy()
    assert (np.diff(p, axis=1) <= 1e-12).all()  # mehr Minuten → nie wahrscheinlicher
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
    assert len(x) == 13 and x[7] == "modell" and x[6] is None
    assert len(x[12]) == len(pm.SCHWELLEN) and sorted(x[12], reverse=True) == x[12]
    assert x[12][list(pm.SCHWELLEN).index("p_ab5")] == round(x[5] * 1000)
    assert snap["modell"]["tage"] == 3
    # ohne Modell: Tabelle wie bisher, gleiche Feldzahl
    L2 = LiveStand(CFG["live"], REIHE, {})
    L2.aufnehmen({"abfrage_station": "Barmbek", "linie": "S1", "verkehrsmittel": "TRAIN", "richtung": "Poppenbüttel",
                  "soll_utc": JETZT + timedelta(minutes=10), "verspaetung_s": 240, "ausfall": False})
    y = L2.schnappschuss(JETZT)["stationen"]["Barmbek"]["ost"][0]
    assert len(y) == 13 and y[7] != "modell" and y[12] is None


def test_kalibrierung(monkeypatch):
    import pytest  # noqa: PLC0415

    pytest.importorskip("sklearn")  # Nachkalibrierung ist abgeschaltet; scikit-learn nur für Versuche nötig
    monkeypatch.setattr(pm, "RUNDEN", 30)
    monkeypatch.setitem(pm.PARAMS, "min_data_in_leaf", 20)
    m = pm.trainieren(kuenstliche_faelle(6000), kalibrieren=True)
    assert set(m["kalib"]) == set(pm.SCHWELLEN)
    for werte in m["kalib"].values():
        assert len(werte) == 101 and all(a <= b + 1e-9 for a, b in zip(werte, werte[1:]))


def test_oeffentlich_ohne_rohdaten(monkeypatch):
    from live import oeffentlich  # noqa: PLC0415

    monkeypatch.setattr(pm, "RUNDEN", 30)
    monkeypatch.setitem(pm.PARAMS, "min_data_in_leaf", 20)
    m = pm.trainieren(kuenstliche_faelle())
    m["meta"] = {"tage": 3, "erster_tag": "2026-12-14", "letzter_tag": "2026-12-16", "faelle": 4000}
    L = LiveStand(CFG["live"], REIHE, {}, m)
    for i, ausfall in enumerate([False, True]):
        L.aufnehmen({"abfrage_station": "Barmbek", "linie": "S1", "verkehrsmittel": "TRAIN", "richtung": "Poppenbüttel",
                     "soll_utc": JETZT + timedelta(minutes=10 + 5 * i), "verspaetung_s": 240, "ausfall": ausfall})
    snap = L.schnappschuss(JETZT)
    snap["meldungen"] = ["Störung XY"]
    o = oeffentlich(snap)
    liste = o["stationen"]["Barmbek"]["ost"]
    assert len(liste) == 1 and liste[0][1] is None and liste[0][8] == 0   # keine App-Anzeige, kein Ausfall
    assert o["meldungen"] == [] and o["ansichten"] == []
    # ohne Modell: keine Abfahrten
    snap["modell"] = None
    assert oeffentlich(snap)["stationen"] == {}
