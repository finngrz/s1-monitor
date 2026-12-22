"""Bildfahrplan (Marey-Diagramm) der S1 Richtung Osten, Rissen bis Ohlsdorf.

Zwei Fassungen:
- öffentlich (`--oeffentlich`): „typischer Zug“ je Abfahrtsstunde ab Rissen, werktags im
  Regelbetrieb. Je Station die mittlere Verspätung der Abfahrten dieser Stunde, aufgetragen über die
  Plan-Fahrzeit. Eine Zusammenfassung über alle Tage, keine einzelnen Fahrten.
- privat (`--privat`): echte Züge des letzten Werktags im Feierabendverkehr. Enthält Einzeldaten der
  Schnittstelle und wird deshalb nur privat abgelegt (Release-Datei im Daten-Repository) und vom
  Sammler verschlüsselt auf die private Live-Seite gelegt.

Aufruf: python auswertung/bildfahrplan.py --endstand <Ordner> --oeffentlich site/bildfahrplan.json --privat x.json
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

WURZEL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(WURZEL / "auswertung"))
sys.path.insert(0, str(WURZEL / "sammler"))
import aggregieren as ag  # noqa: E402
import fahrzeiten as fz  # noqa: E402
import prognose_merkmale as pm  # noqa: E402

VON, BIS = "Rissen", "Ohlsdorf"   # Wedel ist Startbahnhof (meldet vor Abfahrt fast immer 0)
STUNDEN = list(range(6, 23))
FENSTER_PRIVAT = (16 * 60, 18 * 60)   # Abfahrt ab Rissen, Minuten nach Mitternacht
KURZ = {"Hamburg Hbf": "Hauptbahnhof", "Klein Flottbek (Botanischer Garten)": "Klein Flottbek", "Wandsbeker Chaussee": "Wandsb. Chaussee", "Alte Wöhr (Stadtpark)": "Alte Wöhr", "Rübenkamp (City Nord)": "Rübenkamp"}


def strecke() -> tuple[list[str], list[float]]:
    """Stationen und Plan-Minuten ab Stadthausbrücke (aus dem GTFS-Fahrplan)."""
    reihe = ag.stationsreihenfolge()
    st = reihe[reihe.index(VON):reihe.index(BIS) + 1]
    seg = fz.berechnen(pd.read_parquet(WURZEL / "ergebnisse" / "fahrplan" / "s1_halte.parquet"), reihe)["segment_s"]
    minuten = [0.0]
    for a, b in zip(st, st[1:]):
        minuten.append(minuten[-1] + seg.get(f"{a}|{b}", 120) / 60)
    return st, [round(m, 2) for m in minuten]


def typisch(endstand: pd.DataFrame) -> dict:
    st, plan = strecke()
    s = ag.vorbereiten(endstand, ag.stationsreihenfolge())
    s = ag.ohne_schwache_stunden(s, ag.echtzeit_qualitaet(s))
    s = s[(s["richtung_gruppe"] == "ost") & s["abfrage_station"].isin(st) & ~s["start"] & ~s["ausfall"]
          & s["verspaetung_s"].notna() & (s["datum"].map(pm.tagesart) == 0)]
    # Abfahrtsstunde des Zuges ab Rissen: Plan-Zeit an der Station minus Plan-Fahrzeit dorthin
    ab = {x: m for x, m in zip(st, plan)}
    lokal = s["soll_utc"].dt.tz_convert("Europe/Berlin")
    start_min = lokal.dt.hour * 60 + lokal.dt.minute - s["abfrage_station"].map(ab)
    s = s.assign(stunde_ab=(start_min // 60).astype(int), v=(s["verspaetung_s"] / 60).clip(lower=0))
    m = s.groupby(["stunde_ab", "abfrage_station"])["v"].agg(["mean", "size"]).reset_index()
    linien = []
    for h in STUNDEN:
        g = m[(m["stunde_ab"] == h) & (m["size"] >= 30)].set_index("abfrage_station")
        if len(g) < len(st) - 1:
            continue
        linien.append({"stunde": h, "v": [None if x not in g.index else round(float(g.loc[x, "mean"]), 2) for x in st]})
    return {"stationen": [KURZ.get(x, x) for x in st], "plan_min": plan, "linien": linien,
            "tage": int(s["datum"].nunique()), "erster_tag": s["datum"].min(), "letzter_tag": s["datum"].max()}


def echte_zuege(endstand: pd.DataFrame) -> dict:
    """Echte Fahrten des letzten Werktags: von Station zu Station über die Plan-Fahrzeit verknüpft."""
    st, plan = strecke()
    e = endstand[(endstand["linie"] == "S1") & (endstand["richtung_gruppe"] == "ost") & endstand["abfrage_station"].isin(st)].copy()
    e["t"] = pd.to_datetime(e["soll_utc"], utc=True).dt.tz_convert("Europe/Berlin")
    e["datum"] = e["t"].dt.strftime("%Y-%m-%d")
    tage = sorted(d for d in e["datum"].unique() if pm.tagesart(d) == 0)
    if not tage:
        return {}
    tag = tage[-1]
    e = e[e["datum"] == tag].sort_values("verspaetung_s").drop_duplicates(["abfrage_station", "t"], keep="last")
    je = {x: g.sort_values("t") for x, g in e.groupby("abfrage_station")}
    if VON not in je:
        return {}
    zuege = []
    for _, r in je[VON].iterrows():
        minute = r["t"].hour * 60 + r["t"].minute
        if not FENSTER_PRIVAT[0] <= minute < FENSTER_PRIVAT[1]:
            continue
        punkte, t = [], r["t"]
        for i, x in enumerate(st):
            if i:
                if x not in je:
                    break
                g = je[x]
                d = (g["t"] - (t + pd.Timedelta(minutes=plan[i] - plan[i - 1]))).abs()
                if d.min() > pd.Timedelta(minutes=2):
                    break
                r = g.loc[d.idxmin()]
                t = r["t"]
            v = r["verspaetung_s"]
            punkte.append([i, t.hour * 60 + t.minute, None if pd.isna(v) else round(float(v) / 60, 1), bool(r["ausfall"])])
        if len(punkte) >= 3:
            zuege.append(punkte)
    return {"datum": tag, "stationen": [KURZ.get(x, x) for x in st], "zuege": zuege}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--endstand", required=True)
    ap.add_argument("--oeffentlich")
    ap.add_argument("--privat")
    a = ap.parse_args()
    dateien = sorted(Path(a.endstand).rglob("*.parquet"))
    if not dateien:
        return 0
    if a.oeffentlich:
        endstand = pd.concat([pd.read_parquet(d) for d in dateien[-56:]], ignore_index=True)
        Path(a.oeffentlich).write_text(json.dumps(typisch(endstand), ensure_ascii=False), encoding="utf-8")
    if a.privat:
        endstand = pd.concat([pd.read_parquet(d) for d in dateien[-5:]], ignore_index=True)
        Path(a.privat).write_text(json.dumps(echte_zuege(endstand), ensure_ascii=False), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
