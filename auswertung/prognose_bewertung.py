"""Wie gut lag die Live-Prognose? Tägliche Bewertung gegen die tatsächlichen Verspätungen.

Für jeden Tag mit Endstand-Tabelle (Version ≥ 3) wird nachgerechnet, was die Live-Seite zu jedem Vorlauf
(0, 5, 10, 15, 20, 30 Minuten vor Abfahrt) erwartet hätte, und zwar mit der Prognose-Tabelle, die an
diesem Tag galt (aus dem Git-Verlauf). Die Tabelle eines Tages wird immer nur aus früheren Tagen
berechnet, die Bewertung ist also ehrlich (kein Tag bewertet sich selbst). Dieselben Regeln wie live
(sammler/lage.py): gröbere Zelle bei weniger als 30 Fällen, Erwartung nie unter der App-Anzeige.

Kennzahlen je Tag, Art des Halts und Vorlauf, jeweils für die App-Anzeige und für unsere Erwartung:
- abw_*: mittlere absolute Abweichung in Minuten
- bias_*: mittlere Abweichung (tatsächlich − angezeigt/erwartet); positiv = zu optimistisch
- treffer2_*: Anteil mit höchstens 2 Minuten Abweichung
- in_spanne: Anteil innerhalb der angezeigten Spanne „meist X–Y“ (Soll: etwa 60 %)
- warn_*: Warnungen (ab 6 Minuten erwartet/angezeigt): erkannt = Anteil der tatsächlich ≥ 6 min
  verspäteten Züge mit Warnung, berechtigt = Anteil der Warnungen, die sich bestätigt haben

Ab Version 2 (lernendes Modell, auswertung/prognose_merkmale.py) zusätzlich *_modell: dieselben
Kennzahlen für das Modell, das an diesem Tag live galt (vom Workflow aus dem privaten Daten-Repository
geholt, gelernt nur aus früheren Tagen), dazu in_spanne_modell (Spanne 10–90 %, Soll etwa 80 %) und
brier5_modell (Güte der Wahrscheinlichkeit für mindestens 5 Minuten; 0 = perfekt).

Quoten-Kontrolle: ergebnisse/quoten_kalibrierung.csv – je Tag, Schwelle (mindestens 3/5/10 min) und
Wahrscheinlichkeitsklasse: Zahl der Fälle, mittlere vorhergesagte Wahrscheinlichkeit, Anteil eingetreten.
Eine Quote stimmt, wenn beide Werte nah beieinander liegen.

Ergebnis: ergebnisse/prognose_bewertung.csv (nur Zählungen und Mittelwerte, keine Einzelfahrten).

Aufruf:  python auswertung/prognose_bewertung.py --endstand <Ordner>
"""

from __future__ import annotations

import argparse
import json
import subprocess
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

TABELLE = "ergebnisse/prognose_tabelle.json"
WARN_AB_MIN = 6


def tabelle_fuer_tag(tag: str) -> dict | None:
    """Prognose-Tabelle, die am Tag galt: letzter Stand im Git-Verlauf bis 12 Uhr UTC dieses Tages."""
    try:
        sha = subprocess.run(["git", "log", "-1", f"--before={tag}T12:00:00Z", "--format=%H", "--", TABELLE],
                             cwd=WURZEL, capture_output=True, text=True, check=True).stdout.strip()
        if not sha:
            return None
        inhalt = subprocess.run(["git", "show", f"{sha}:{TABELLE}"], cwd=WURZEL, capture_output=True, text=True,
                                check=True).stdout
        return json.loads(inhalt)
    except (subprocess.CalledProcessError, ValueError):
        return None


def zelle(tab: dict, art: str, vorlauf: int, anzeige: str, lage: str) -> dict | None:
    for schl in (lg.zelle(art, vorlauf, anzeige, lage), lg.zelle(art, vorlauf, anzeige, "*"),
                 lg.zelle(art, vorlauf, "*", lage), lg.zelle(art, vorlauf, "*", "*")):
        z = tab["zellen"].get(schl)
        if z and z["n"] >= lg.MIN_FAELLE:
            return z
    return None


def vorhersagen(f: pd.DataFrame, tab: dict) -> pd.DataFrame:
    cache: dict = {}
    erw, von, bis = [], [], []
    for a, v, an, la, am in zip(f["art"], f["vorlauf"], f["anzeige"], f["lage"], f["anzeige_min"]):
        k = (a, v, an, la)
        if k not in cache:
            cache[k] = zelle(tab, a, int(v), an, la)
        z = cache[k]
        erw.append(max(z["erwartet"], am) if z else am)
        von.append(z["von"] if z else np.nan)
        bis.append(z["bis"] if z else np.nan)
    return f.assign(erwartet=erw, von=von, bis=bis)


def kennzahlen(g: pd.DataFrame) -> dict:
    y, app, prog = g["y"].clip(lower=0).to_numpy(), g["anzeige_min"].to_numpy(), g["erwartet"].to_numpy()
    gross = y >= WARN_AB_MIN

    def warn(w):
        return (round(float((w & gross).sum() / max(gross.sum(), 1)), 3),
                round(float((w & gross).sum() / w.sum()), 3) if w.sum() else None)

    mit_spanne = g["von"].notna().to_numpy()
    wa, wp = warn(app >= WARN_AB_MIN), warn(prog >= WARN_AB_MIN)
    return {
        "n": len(g), "anteil_ab6": round(float(gross.mean()), 3),
        "abw_app": round(float(np.abs(y - app).mean()), 2), "abw_prognose": round(float(np.abs(y - prog).mean()), 2),
        "bias_app": round(float((y - app).mean()), 2), "bias_prognose": round(float((y - prog).mean()), 2),
        "treffer2_app": round(float((np.abs(y - app) <= 2).mean()), 3),
        "treffer2_prognose": round(float((np.abs(y - prog) <= 2).mean()), 3),
        "in_spanne": round(float(((y >= g["von"]) & (y <= g["bis"])).to_numpy()[mit_spanne].mean()), 3)
        if mit_spanne.any() else None,
        "warn_app_erkannt": wa[0], "warn_app_berechtigt": wa[1],
        "warn_prognose_erkannt": wp[0], "warn_prognose_berechtigt": wp[1],
    }


def kennzahlen_modell(g: pd.DataFrame) -> dict:
    y, m = g["y"].clip(lower=0).to_numpy(), g["m_erwartet"].to_numpy()
    gross, w = y >= WARN_AB_MIN, m >= WARN_AB_MIN
    return {
        "abw_modell": round(float(np.abs(y - m).mean()), 2), "bias_modell": round(float((y - m).mean()), 2),
        "treffer2_modell": round(float((np.abs(y - m) <= 2).mean()), 3),
        "in_spanne_modell": round(float(((y >= g["m_von"]) & (y <= g["m_bis"])).mean()), 3),
        "warn_modell_erkannt": round(float((w & gross).sum() / max(gross.sum(), 1)), 3),
        "warn_modell_berechtigt": round(float((w & gross).sum() / w.sum()), 3) if w.sum() else None,
        "brier5_modell": round(float(np.mean((g["m_p5"].to_numpy() - (y >= 5)) ** 2)), 4),
        "brier5_tabelle": round(float(np.mean((g["t_p5"].to_numpy() - (y >= 5)) ** 2)), 4)}


KLASSEN = [0, .02, .05, .1, .2, .3, .5, .7, .9, 1.0]


def quoten_kontrolle(endstand: pd.DataFrame, modell: dict) -> list[dict]:
    mf = pm.faelle(endstand)
    if mf.empty:
        return []
    v = pm.vorhersagen(modell, mf)
    zeilen = []
    for k in (3, 5, 10):
        n = f"p_ab{k}"
        if n not in v:
            continue
        d = pd.DataFrame({"p": v[n].to_numpy(), "o": (mf["y"] >= k).to_numpy(),
                          "klasse": pd.cut(v[n], KLASSEN, include_lowest=True).astype(str).to_numpy()})
        for kl, g in d.groupby("klasse"):
            zeilen.append({"datum": mf["datum"].iloc[0], "mindestens_min": k, "klasse": kl, "n": len(g),
                           "vorhergesagt": round(float(g["p"].mean()), 4), "eingetreten": round(float(g["o"].mean()), 4)})
    return zeilen


def bewerten(endstand: pd.DataFrame, tab: dict, modell: dict | None = None) -> list[dict]:
    f = pt.faelle(endstand)
    if f.empty:
        return []
    f = vorhersagen(f, tab)
    if modell:
        mf = pm.faelle(endstand)
        if len(mf) == len(f):  # gleiche Fälle in gleicher Reihenfolge
            v = pm.vorhersagen(modell, mf)
            f = f.assign(m_erwartet=v["mitte"].to_numpy(), m_von=np.round(v["q10"].to_numpy()),
                         m_bis=np.maximum(np.round(v["q90"].to_numpy()), np.round(v["q10"].to_numpy())),
                         m_p5=v["p_ab5"].to_numpy())
            t_p5 = [((zelle(tab, a, int(L), an, la) or {}).get("anteil_ab5", float(am >= 5)))
                    for a, L, an, la, am in zip(f["art"], f["vorlauf"], f["anzeige"], f["lage"], f["anzeige_min"])]
            f["t_p5"] = t_p5
        else:
            modell = None
    zeilen = []
    for (datum, art, vorlauf), g in f.groupby(["datum", "art", "vorlauf"]):
        zeilen.append({"datum": datum, "art": art, "vorlauf": int(vorlauf),
                       "tabelle_tage": tab.get("tage"), "tabelle_bis": tab.get("letzter_tag"), **kennzahlen(g),
                       **({"modell_bis": modell["meta"]["letzter_tag"], **kennzahlen_modell(g)} if modell else {})})
    return zeilen


def zusammenfassung(df: pd.DataFrame, tage: int = 7) -> dict | None:
    """Kurzfassung der letzten Tage für die Live-Seite (Halte unterwegs, 10 Minuten Vorlauf)."""
    d = df[(df["art"] == "unterwegs") & (df["vorlauf"] == 10)].sort_values("datum").tail(tage)
    if d.empty:
        return None
    w = d["n"] / d["n"].sum()
    mittel = lambda sp: round(float((d[sp] * w).sum()), 3)  # noqa: E731
    return {"tage": len(d), "von": d["datum"].min(), "bis": d["datum"].max(), "abfahrten": int(d["n"].sum()),
            **{sp: mittel(sp) for sp in ("abw_app", "abw_prognose", "bias_app", "bias_prognose", "treffer2_app",
                                         "treffer2_prognose", "in_spanne", "warn_app_erkannt",
                                         "warn_prognose_erkannt", "warn_prognose_berechtigt")},
            **modell_zusammenfassung(df, tage)}


def modell_zusammenfassung(df: pd.DataFrame, tage: int = 7) -> dict:
    """Wie zusammenfassung(), aber nur über Tage, an denen das Modell live war."""
    if "abw_modell" not in df:
        return {}
    d = df[(df["art"] == "unterwegs") & (df["vorlauf"] == 10) & df["abw_modell"].notna()].sort_values("datum").tail(tage)
    if d.empty:
        return {}
    w = d["n"] / d["n"].sum()
    return {"modell_tage": len(d), **{sp: round(float((d[sp] * w).sum()), 3) for sp in (
        "abw_modell", "abw_app", "abw_prognose", "treffer2_modell", "in_spanne_modell",
        "warn_modell_erkannt", "warn_modell_berechtigt", "brier5_modell")}}


def quoten_zusammenfassung(q: pd.DataFrame, tage: int = 14) -> list[dict]:
    """Quoten-Kontrolle der letzten Tage: je Schwelle und Klasse vorhergesagt vs. eingetreten."""
    q = q[q["datum"] >= sorted(q["datum"].unique())[-tage:][0]]
    q = q.assign(pv=q["n"] * q["vorhergesagt"], ev=q["n"] * q["eingetreten"])
    g = q.groupby(["mindestens_min", "klasse"], as_index=False)[["n", "pv", "ev"]].sum()
    g = g[g["n"] >= 100].sort_values(["mindestens_min", "pv"])
    return [{"min": int(r.mindestens_min), "n": int(r.n), "vorhergesagt": round(r.pv / r.n, 3),
             "eingetreten": round(r.ev / r.n, 3)} for r in g.itertuples()]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--endstand", required=True)
    parser.add_argument("--ausgabe", default=str(WURZEL / "ergebnisse" / "prognose_bewertung.csv"))
    parser.add_argument("--neu", action="store_true", help="alle Tage neu bewerten")
    parser.add_argument("--modell", help="Modell, das live galt (gzip-JSON); bewertet nur Tage danach")
    args = parser.parse_args()
    aus = Path(args.ausgabe)
    alt = pd.read_csv(aus, dtype={"datum": str}) if aus.exists() and not args.neu else pd.DataFrame(columns=["datum"])
    erledigt = set(alt["datum"])
    modell = pm.laden_modell(Path(args.modell), streng=False) if args.modell and Path(args.modell).exists() else None
    neu, quoten = [], []
    for datei in sorted(Path(args.endstand).rglob("*.parquet")):
        tag = datei.stem
        if tag in erledigt:
            continue
        tab = tabelle_fuer_tag(tag)
        if not tab or tab.get("letzter_tag", "9999") >= tag:
            continue  # keine Tabelle oder Tabelle kennt den Tag schon: keine ehrliche Bewertung möglich
        m = modell if modell and modell["meta"]["letzter_tag"] < tag else None
        endst = pd.read_parquet(datei)
        zeilen = bewerten(endst, tab, m)
        neu += zeilen
        if m and zeilen:
            quoten += quoten_kontrolle(endst, m)
        if zeilen:
            print(f"{tag}: bewertet mit Tabelle bis {tab.get('letzter_tag')}" + (f" und Modell bis {m['meta']['letzter_tag']}" if m else ""))
    if not neu:
        print("Nichts Neues zu bewerten.")
        return 0
    erg = pd.concat([alt, pd.DataFrame(neu)], ignore_index=True).sort_values(["datum", "art", "vorlauf"])
    aus.parent.mkdir(parents=True, exist_ok=True)
    erg.to_csv(aus, index=False)
    if quoten:
        qa = aus.parent / "quoten_kalibrierung.csv"
        alt_q = pd.read_csv(qa, dtype={"datum": str}) if qa.exists() and not args.neu else pd.DataFrame()
        pd.concat([alt_q, pd.DataFrame(quoten)], ignore_index=True).to_csv(qa, index=False)
    return 0


if __name__ == "__main__":
    sys.exit(main())
