"""Experiment: lernendes Prognosemodell (LightGBM, Quantile + Wahrscheinlichkeiten) gegen
Nachschlagetabelle und App-Anzeige. Zeitlich getrennt: gelernt nur an Tagen vor dem Prüfzeitraum.

Aufruf: python analysen/prognose_v2_test.py --endstand <Ordner> [--pruef-ab 2026-12-07]
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

WURZEL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(WURZEL / "sammler"))
sys.path.insert(0, str(WURZEL / "auswertung"))
import lage as lg  # noqa: E402
import prognose_merkmale as pm  # noqa: E402
import prognose_tabelle as pt  # noqa: E402


def tabelle_vorhersage(lern: pd.DataFrame, pruef: pd.DataFrame) -> pd.DataFrame:
    """Bisheriges Verfahren: Zellen aus den Lerntagen, mit Ausweichen auf gröbere Zellen."""
    tab = {"zellen": pt.zellen_berechnen(lern.rename(columns={"y_roh": "y"})[["datum", "art", "vorlauf", "anzeige", "lage", "y"]])}
    erw, von, bis, p5 = [], [], [], []
    for a, L, an, la, am in zip(pruef["art"], pruef["vorlauf"], pruef["anzeige"], pruef["lage"], pruef["anzeige_min"]):
        z = None
        for schl in (lg.zelle(a, L, an, la), lg.zelle(a, L, an, "*"), lg.zelle(a, L, "*", la), lg.zelle(a, L, "*", "*")):
            k = tab["zellen"].get(schl)
            if k and k["n"] >= lg.MIN_FAELLE:
                z = k
                break
        z = z or {"erwartet": am, "von": am, "bis": am, "anteil_ab5": float(am >= 5)}
        erw.append(z["erwartet"]); von.append(z["von"]); bis.append(z["bis"]); p5.append(z["anteil_ab5"])
    return pd.DataFrame({"erwartet": erw, "von": von, "bis": bis, "p5": p5}, index=pruef.index)


def kennzahlen(y, mitte, von=None, bis=None, p5=None, q10=None, q90=None) -> dict:
    y = np.asarray(y)
    k = {"n": len(y), "abw_min": np.abs(y - mitte).mean(), "abw_median_min": np.median(np.abs(y - mitte))}
    if von is not None:
        k["trefferquote_spanne"] = ((y >= von) & (y <= bis)).mean()
        k["breite_spanne"] = np.mean(np.asarray(bis) - np.asarray(von))
    if q10 is not None:  # Verspätungen sind ganze Minuten: Spanne auf ganze Minuten runden
        lo, hi = np.floor(np.asarray(q10) + 0.5), np.ceil(np.asarray(q90) - 0.5)
        k["treffer_80"] = ((y >= lo) & (y <= hi)).mean()
        k["breite_80"] = np.mean(hi - lo)
    if p5 is not None:
        p5 = np.clip(np.asarray(p5, float), 0, 1)
        o = (y >= 5).astype(float)
        k["brier_ab5"] = np.mean((p5 - o) ** 2)
    return k


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--endstand", required=True)
    ap.add_argument("--pruef-ab", default="2026-12-07")
    ap.add_argument("--schritt", type=int, default=100, help="alle n Tage neu lernen (100 = einmal)")
    ap.add_argument("--halbwert", type=float, default=pm.HALBWERT_TAGE)
    a = ap.parse_args()
    f = pm.laden(Path(a.endstand))
    pruef = f[f["datum"] >= a.pruef_ab]
    tage = sorted(pruef["datum"].unique())
    vs, ts, roh_modelle = [], [], []
    # Rollend wie im Betrieb: alle `schritt` Tage neu lernen, nur mit Tagen davor
    for i in range(0, len(tage), a.schritt):
        block = tage[i:i + a.schritt]
        lern, p = f[f["datum"] < block[0]], pruef[pruef["datum"].isin(block)]
        print(f"lerne bis {block[0]} ({lern['datum'].nunique()} Tage), prüfe {block[0]}–{block[-1]}", flush=True)
        m_ = pm.trainieren(lern, a.halbwert or None)
        roh_modelle.append((m_, block))
        vs.append(pm.vorhersagen(m_, p))
        ts.append(tabelle_vorhersage(lern, p))
    v, t = pd.concat(vs).loc[pruef.index], pd.concat(ts).loc[pruef.index]
    modell = roh_modelle[0][0]
    y = pruef["y"].to_numpy()

    zeilen = []
    for name, mask in [("alle", np.ones(len(pruef), bool))] + [
            (f"vorlauf {L}", (pruef["vorlauf"] == L).to_numpy()) for L in lg.VORLAEUFE_MIN] + [
            ("unterwegs", (pruef["art"] == "unterwegs").to_numpy()), ("start", (pruef["art"] == "start").to_numpy()),
            ("ab 13.12.", (pruef["datum"] >= "2026-12-13").to_numpy())]:
        app = pruef["anzeige_min"].to_numpy()[mask]
        zeilen += [
            {"gruppe": name, "verfahren": "App", **kennzahlen(y[mask], app, p5=(app >= 5))},
            {"gruppe": name, "verfahren": "Tabelle", **kennzahlen(y[mask], t["erwartet"].to_numpy()[mask], t["von"].to_numpy()[mask],
                                                               t["bis"].to_numpy()[mask], t["p5"].to_numpy()[mask])},
            {"gruppe": name, "verfahren": "Modell", **kennzahlen(y[mask], v["mitte"].to_numpy()[mask], v["q10"].to_numpy()[mask],
                                                              v["q90"].to_numpy()[mask], v["p_ab5"].to_numpy()[mask],
                                                              v["q10"].to_numpy()[mask], v["q90"].to_numpy()[mask])}]
    e = pd.DataFrame(zeilen)
    pd.set_option("display.width", 200)
    print(e.round(3).to_string(index=False))

    vr = pd.concat([pm.vorhersagen(m_, pruef[pruef["datum"].isin(b)], roh=True) for m_, b in roh_modelle]).loc[pruef.index]
    for k in (3, 5, 10):
        print(f"Brier mindestens {k} min: ohne Nachkalibrierung {np.mean((vr[f'p_ab{k}'] - (y >= k)) ** 2):.4f}, "
              f"mit {np.mean((v[f'p_ab{k}'] - (y >= k)) ** 2):.4f}")
    for k in (3, 5, 10):  # Kalibrierung: vorhergesagt vs. eingetreten
        o, pk = (y >= k), v[f"p_ab{k}"]
        kl = pd.cut(pk, [0, .05, .1, .2, .3, .5, .7, 1.0], include_lowest=True)
        print(f"mindestens {k} min, Brier {np.mean((pk - o) ** 2):.4f}")
        print(pd.DataFrame({"klasse": kl, "p": pk, "o": o}).groupby("klasse", observed=True).agg(
            n=("o", "size"), vorhergesagt=("p", "mean"), eingetreten=("o", "mean")).round(3))
    imp = pd.Series(modell["mitte"].feature_importance("gain"), index=pm.MERKMALE).sort_values(ascending=False)
    print((imp / imp.sum()).round(3))
    return 0


if __name__ == "__main__":
    sys.exit(main())
