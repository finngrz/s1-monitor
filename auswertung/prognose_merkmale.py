"""Lernendes Prognosemodell (Version 2) für die S1: Merkmale, Training, Vorhersage.

Ein Fall = eine S1-Abfahrt zu einem Vorlauf (0–30 Minuten vor Soll). Merkmale sind nur Dinge, die zu
diesem Zeitpunkt live bekannt sind (Anzeige der Schnittstelle, Lage der Linie, Station, Richtung,
Uhrzeit, Tagesart, Betriebsphase). Ziel: tatsächliche Verspätung in Minuten (unter 0 zählt als 0);
an Startbahnhöfen die Verspätung am nächsten Halt (Regeln in sammler/lage.py).

Modelle (LightGBM, Gradient Boosting):
- Quantile 10/50/90 % → „erwartet“ (Median) und Spanne,
- Wahrscheinlichkeiten für mindestens 1, 2, 3, 4, 5, 6, 8, 10 und 15 Minuten (Verteilung für Quoten und
  Anschlüsse). Eine Nachkalibrierung (isotone Regression auf den letzten 7 Tagen) ist eingebaut, aber
  abgeschaltet: Im Test (07.–20.12.2026) machte sie die Wahrscheinlichkeiten etwas schlechter
  (Brier-Score „mindestens 5 min“ 0,1025 statt 0,1007), weil sich der Betrieb von Woche zu Woche ändert.
"""

from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

WURZEL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(WURZEL / "sammler"))
import lage as lg  # noqa: E402

PENDEL_AB = "2026-12-13"   # Fahrplanwechsel: Pendel Ohlsdorf–Poppenbüttel
BRUCH_AB = "2026-11-05"    # Datenbruch der Bahn-Daten (seltener „pünktlich“)
QUANTILE = {"q10": 0.1, "mitte": 0.5, "q90": 0.9}
SCHWELLEN = {f"p_ab{k}": k for k in (1, 2, 3, 4, 5, 6, 8, 10, 15)}
NACHKALIBRIEREN = False  # siehe oben; die tägliche Quoten-Kontrolle zeigt, ob sich das ändert
KALIB_TAGE = 7          # Tage für die Nachkalibrierung
KALIB_GITTER = np.linspace(0, 1, 101)
MERKMALE = ["vorlauf", "anzeige_min", "anzeige_fehlt", "lage_min", "lage_n", "start", "station", "west",
            "ziel_flughafen", "stunde", "tagesart", "pendel", "nach_bruch"]
# Gesetzliche Feiertage Hamburg (gelten wie Sonntage)
FEIERTAGE = {"2026-10-03", "2026-10-31", "2026-12-25", "2026-12-26", "2027-01-01", "2027-03-26", "2027-03-29",
             "2027-05-01", "2027-05-06", "2027-05-17", "2027-10-03", "2027-10-31", "2027-12-25", "2027-12-26"}
PARAMS = {"learning_rate": 0.05, "num_leaves": 31, "min_data_in_leaf": 200, "feature_fraction": 0.9,
          "bagging_fraction": 0.8, "bagging_freq": 1, "verbose": -1, "seed": 1, "num_threads": 2}
RUNDEN = 300
HALBWERT_TAGE = 10  # jüngere Tage zählen mehr: Gewicht halbiert sich alle 10 Tage


def tagesart(datum: str) -> int:
    """0 = Werktag, 1 = Samstag, 2 = Sonn- und Feiertag."""
    if datum in FEIERTAGE:
        return 2
    wd = date.fromisoformat(datum).weekday()
    return 2 if wd == 6 else 1 if wd == 5 else 0


def merkmale(df: pd.DataFrame, stationen: list[str]) -> pd.DataFrame:
    """Merkmalsmatrix in fester Reihenfolge; Station als Kategorie mit fester Liste."""
    x = pd.DataFrame(index=df.index)
    x["vorlauf"] = df["vorlauf"].astype(float)
    x["anzeige_min"] = df["anzeige_min_roh"].astype(float)
    x["anzeige_fehlt"] = df["anzeige_min_roh"].isna().astype(int)
    x["lage_min"] = df["lage_min"].astype(float)
    x["lage_n"] = df["lage_n"].astype(float)
    x["start"] = (df["art"] == "start").astype(int)
    x["station"] = pd.Categorical(df["station"], categories=stationen)
    x["west"] = (df["richtung_gruppe"] == "west").astype(int)
    x["ziel_flughafen"] = df["ziel"].fillna("").str.contains("Airport").astype(int)
    x["stunde"] = df["stunde"].astype(float)
    x["tagesart"] = df["datum"].map(tagesart).astype(int)
    x["pendel"] = (df["datum"] >= PENDEL_AB).astype(int)
    x["nach_bruch"] = (df["datum"] >= BRUCH_AB).astype(int)
    return x[MERKMALE]


def faelle(endstand: pd.DataFrame) -> pd.DataFrame:
    """Eine Zeile je S1-Abfahrt und Vorlauf (Endstand-Tabelle ab Version 3)."""
    if "anzeige_0_s" not in endstand:
        return pd.DataFrame()
    s = endstand[(endstand["linie"] == "S1") & (endstand["verkehrsmittel"] == "TRAIN")
                 & endstand["richtung_gruppe"].isin(["west", "ost"]) & ~endstand["ausfall"].fillna(False).astype(bool)]
    s = s[s["anzeige_0_s"].notna() | s["lage_0_s"].notna()]
    if "bauarbeiten" in s:
        s = s[~s["bauarbeiten"].fillna(False).astype(bool)]
    fest = s["abfrage_station"].isin(lg.STARTBAHNHOEFE)
    start = (s["start"].where(s["start"].notna(), fest) if "start" in s else fest).astype(bool)
    y = np.where(start, s["verspaetung_folgehalt_s"], s["verspaetung_s"]) / 60
    soll = pd.to_datetime(s["soll_utc"], utc=True).dt.tz_convert("Europe/Berlin")
    stunde = (soll.dt.hour + soll.dt.minute / 60).to_numpy()
    teile = []
    for L in lg.VORLAEUFE_MIN:
        roh = s[f"anzeige_{L}_s"] / 60
        lage_min = (s[f"lage_{L}_s"] / 60).where(s[f"lage_{L}_n"] >= lg.LAGE_MIN_ABFAHRTEN)
        teile.append(pd.DataFrame({
            "datum": s["datum"].astype(str).to_numpy(), "station": s["abfrage_station"].to_numpy(),
            "richtung_gruppe": s["richtung_gruppe"].to_numpy(), "ziel": s["richtung"].to_numpy(),
            "art": np.where(start, "start", "unterwegs"), "vorlauf": L, "stunde": stunde,
            "anzeige_min_roh": roh.to_numpy(), "anzeige_min": roh.fillna(0).to_numpy(),
            "anzeige": [lg.anzeige_klasse(v if v == v else None) for v in roh],
            "lage_min": lage_min.to_numpy(), "lage_n": s[f"lage_{L}_n"].to_numpy(),
            "lage": [lg.lage_klasse(v) for v in lage_min], "y": np.clip(y, 0, None)}))
    f = pd.concat(teile, ignore_index=True)
    return f[f["y"].notna()]


def laden(endstand_ordner: Path) -> pd.DataFrame:
    teile = [faelle(pd.read_parquet(d)) for d in sorted(Path(endstand_ordner).rglob("*.parquet"))]
    teile = [t for t in teile if len(t)]
    return pd.concat(teile, ignore_index=True) if teile else pd.DataFrame()


def kalibrierung(f: pd.DataFrame, halbwert: float | None) -> dict:
    """Je Schwelle: Gitter 0…1 → kalibrierte Wahrscheinlichkeit (isotone Regression, außerhalb der Stichprobe)."""
    from sklearn.isotonic import IsotonicRegression  # noqa: PLC0415

    tage = sorted(f["datum"].unique())
    if len(tage) < 3 * KALIB_TAGE:
        return {}
    grenze = tage[-KALIB_TAGE]
    hilf = trainieren(f[f["datum"] < grenze], halbwert, kalibrieren=False, nur_schwellen=True)
    pr = f[f["datum"] >= grenze]
    roh = vorhersagen(hilf, pr, roh=True)
    kal = {}
    for n, k in SCHWELLEN.items():
        iso = IsotonicRegression(y_min=0, y_max=1, out_of_bounds="clip").fit(roh[n], (pr["y"] >= k).astype(float))
        kal[n] = [round(float(v), 5) for v in iso.predict(KALIB_GITTER)]
    return kal


def trainieren(f: pd.DataFrame, halbwert: float | None = HALBWERT_TAGE, kalibrieren: bool | None = None,
               nur_schwellen: bool = False) -> dict:
    import lightgbm as lgb  # noqa: PLC0415

    stationen = sorted(f["station"].unique())
    x = merkmale(f, stationen)
    y = f["y"].to_numpy()
    alter = (pd.to_datetime(f["datum"].max()) - pd.to_datetime(f["datum"])).dt.days.to_numpy()
    w = 0.5 ** (alter / halbwert) if halbwert else None
    kalibrieren = NACHKALIBRIEREN if kalibrieren is None else kalibrieren
    modell = {"stationen": stationen, "kalib": kalibrierung(f, halbwert) if kalibrieren else {}}
    for name, q in ({} if nur_schwellen else QUANTILE).items():
        modell[name] = lgb.train({**PARAMS, "objective": "quantile", "alpha": q},
                                 lgb.Dataset(x, y, weight=w, categorical_feature=["station"]), RUNDEN)
    for name, s in SCHWELLEN.items():
        modell[name] = lgb.train({**PARAMS, "objective": "binary"},
                                 lgb.Dataset(x, (y >= s).astype(int), weight=w, categorical_feature=["station"]), RUNDEN)
    return modell


def vorhersagen(modell: dict, f: pd.DataFrame, roh: bool = False) -> pd.DataFrame:
    x = merkmale(f, modell["stationen"])
    erg = pd.DataFrame(index=f.index)
    if all(n in modell for n in QUANTILE):
        q = np.column_stack([modell[n].predict(x) for n in QUANTILE])
        q = np.sort(np.clip(q, 0, None), axis=1)  # Quantile dürfen sich nicht kreuzen
        erg = pd.DataFrame(q, columns=list(QUANTILE), index=f.index)
    kal = {} if roh else modell.get("kalib", {})
    namen = [n for n in SCHWELLEN if n in modell]
    p = np.column_stack([np.interp(modell[n].predict(x), KALIB_GITTER, kal[n]) if n in kal else modell[n].predict(x)
                         for n in namen])
    p = np.minimum.accumulate(p, axis=1)  # P(≥15) ≤ … ≤ P(≥1)
    for i, n in enumerate(namen):
        erg[n] = p[:, i]
    return erg


# ---------------------------------------------------------------------- Speichern und Laden (Betrieb)
def speichern(modell: dict, meta: dict) -> bytes:
    """Modell als gzip-JSON (LightGBM-Textformat); liegt privat als Release-Datei im Daten-Repository."""
    import gzip  # noqa: PLC0415
    import json  # noqa: PLC0415

    paket = {**meta, "version": 2, "merkmale": MERKMALE, "stationen": modell["stationen"],
             "schwellen": SCHWELLEN, "kalib": modell.get("kalib", {}),
             "modelle": {n: modell[n].model_to_string() for n in [*QUANTILE, *SCHWELLEN]}}
    return gzip.compress(json.dumps(paket).encode("utf-8"))


def laden_modell(pfad: Path, streng: bool = True) -> dict | None:
    """streng=False lädt auch ältere Modelle mit weniger Schwellen (für die Bewertung des Vortags)."""
    import gzip  # noqa: PLC0415
    import json  # noqa: PLC0415

    try:
        import lightgbm as lgb  # noqa: PLC0415

        paket = json.loads(gzip.decompress(Path(pfad).read_bytes()))
        if paket.get("merkmale") != MERKMALE or (streng and paket.get("schwellen") != SCHWELLEN):
            return None  # Modell passt nicht zum Code: lieber Tabelle nehmen
        modell = {n: lgb.Booster(model_str=s) for n, s in paket.pop("modelle").items()}
        return {**modell, "stationen": paket["stationen"], "kalib": paket.pop("kalib", {}), "meta": paket}
    except Exception as e:  # noqa: BLE001 — ohne Modell läuft die Live-Seite mit der Tabelle weiter
        print(f"Prognosemodell nicht geladen: {e}")
        return None


def live_faelle(zeilen: list[dict]) -> pd.DataFrame:
    """Live-Abfahrten → dieselben Spalten wie faelle(). Erwartet je Zeile: station, richtung_gruppe, ziel,
    start (bool), vorlauf_min, app_min (None = keine Anzeige), lage_min, lage_n, soll (datetime, UTC)."""
    df = pd.DataFrame(zeilen)
    soll = pd.to_datetime(df["soll"], utc=True).dt.tz_convert("Europe/Berlin")
    return pd.DataFrame({
        "datum": soll.dt.strftime("%Y-%m-%d"), "station": df["station"], "richtung_gruppe": df["richtung_gruppe"],
        "ziel": df["ziel"], "art": np.where(df["start"], "start", "unterwegs"),
        "vorlauf": df["vorlauf_min"].clip(0, max(lg.VORLAEUFE_MIN)), "stunde": soll.dt.hour + soll.dt.minute / 60,
        "anzeige_min_roh": pd.to_numeric(df["app_min"], errors="coerce"),
        "lage_min": pd.to_numeric(df["lage_min"], errors="coerce"), "lage_n": df["lage_n"]})
