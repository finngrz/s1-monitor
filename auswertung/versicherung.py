"""Parametrische Pendler-Police für die S1: Bepreisung, Kumul, Extremtage, Basisrisiko.

Gedankenexperiment, kein Angebot. Gerechnet nur mit eigenen, aggregierten Messdaten.

Produkt (Annahmen, unten als Konstanten):
- versichert ist jede S1-Fahrt eines Pendlers in der Hauptverkehrszeit (werktags 6–9 und 16–19 Uhr),
  zwei Fahrten je Arbeitstag, an einer beliebigen S1-Station (nicht am Startbahnhof),
- Auslöser (Index): Abfahrt mindestens 10 Minuten später als geplant oder Ausfall, gemessen von diesem
  Projekt; Auszahlung 5 € je ausgelöster Fahrt, automatisch, ohne Schadennachweis,
- ausgeschlossen: angekündigte Bauarbeiten mit Ersatzverkehr (bekanntes Risiko) und Stunden ohne
  verlässliche Messung (Index nicht feststellbar).

Rechnung:
1. Häufigkeit je Fahrt und Schwelle (5/10/15/20 min), Unsicherheit per Bootstrap über ganze Tage.
2. Portfolio von 1000 Pendlern: Jahresschaden simuliert, indem ganze Wochen aus den Messdaten gezogen
   werden (Störungen treffen alle Versicherten gleichzeitig). Vergleich mit der Annahme unabhängiger
   Fahrten → Kumulfaktor. Prämie = (erwarteter Schaden + Kapitalkosten auf das 99,5-%-Risikokapital)
   ÷ (1 − Kostenquote), wie unter Solvency II.
3. Extremtage: Anteil ausgelöster Fahrten je Tag; Wiederkehrperioden mit verallgemeinerter
   Pareto-Verteilung über einer Schwelle (Peaks over Threshold).
4. Kumul über Linien: Gleichlauf schlechter Tage bei S1, S3, S7, U1, U3.
5. Basisrisiko am Umstieg Ohlsdorf (seit 13.12.2026): zahlt die Police, wenn der Pendler wirklich
   10 Minuten verliert – und umgekehrt?

Aufruf: python auswertung/versicherung.py --endstand <Ordner> [--ausgabe ergebnisse/versicherung.json]
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

WURZEL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(WURZEL / "auswertung"))
sys.path.insert(0, str(WURZEL / "sammler"))
import aggregieren as ag  # noqa: E402
import prognose_merkmale as pm  # noqa: E402

SPITZEN = [(6, 9), (16, 19)]        # Ortszeit, [von, bis)
SCHWELLEN_MIN = [5, 10, 15, 20, 30]
VARIANTEN = [(10, 5.0), (15, 8.0), (20, 10.0), (30, 20.0)]   # (Schwelle min, Auszahlung €)
MIN_FAHRTEN_TAG = 1000               # Tage mit weniger gemessenen Fahrten (z. B. Starttag) nicht als Tageswert
MIN_UEBERSCHREITUNGEN = 20           # darunter: Schwanz exponentiell angenommen (ξ = 0), nicht geschätzt
SCHWELLE = 10                        # Auslöser des Produkts
AUSZAHLUNG_EUR = 5.0
FAHRTEN_TAG = 2
ARBEITSTAGE_JAHR = 250
WOCHEN_JAHR = 50
PORTFOLIO = 1000
KAPITALKOSTEN = 0.06                 # Kapitalkostensatz (Solvency-II-Risikomarge)
KOSTENQUOTE = 0.25                   # Vertrieb und Verwaltung, Anteil an der Prämie
SICHERHEIT = 0.995                   # Risikokapital: 1-in-200-Jahre
SIM_JAHRE = 20000
BOOT = 2000
LINIEN = ["S1", "S3", "S7", "U1", "U3"]
RNG = np.random.default_rng(20261221)


def spitze(stunde: pd.Series) -> pd.Series:
    return np.logical_or.reduce([(stunde >= a) & (stunde < b) for a, b in SPITZEN])


def fahrten_s1(endstand: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """Versicherte Fahrten: S1, Regelbetrieb, werktags, Hauptverkehrszeit, nicht am Startbahnhof."""
    s = ag.vorbereiten(endstand, ag.stationsreihenfolge())
    q = ag.echtzeit_qualitaet(s)
    roh = s[~s["start"] & spitze(s["stunde"]) & (s["datum"].map(pm.tagesart) == 0)]
    r = ag.ohne_schwache_stunden(roh, q)
    r = r[r["ausfall"] | r["verspaetung_s"].notna()]
    meta = {"fahrten_gemessen": int(len(roh)), "fahrten_versichert": int(len(r)),
            "ausgeschlossen_anteil": round(1 - len(r) / max(len(roh), 1), 3)}
    return r.assign(v_min=r["verspaetung_s"] / 60), meta


def tageswerte(r: pd.DataFrame, schwelle: int) -> pd.DataFrame:
    ausgeloest = r["ausfall"] | (r["v_min"] >= schwelle)
    t = (r.assign(k=ausgeloest).groupby("datum").agg(n=("k", "size"), k=("k", "sum")).reset_index()
         .assign(anteil=lambda d: d["k"] / d["n"]))
    return t[t["n"] >= MIN_FAHRTEN_TAG]


def bootstrap_anteil(t: pd.DataFrame) -> tuple[float, float]:
    idx = RNG.integers(0, len(t), size=(BOOT, len(t)))
    a = t["k"].to_numpy()[idx].sum(1) / t["n"].to_numpy()[idx].sum(1)
    return float(np.quantile(a, 0.05)), float(np.quantile(a, 0.95))


def haeufigkeit(r: pd.DataFrame) -> list[dict]:
    zeilen = []
    monat = FAHRTEN_TAG * ARBEITSTAGE_JAHR / 12
    for s in SCHWELLEN_MIN:
        t = tageswerte(r, s)
        p = t["k"].sum() / t["n"].sum()
        lo, hi = bootstrap_anteil(t)
        zeilen.append({"schwelle_min": s, "p": round(p, 4), "p_lo": round(lo, 4), "p_hi": round(hi, 4),
                       "fahrten_je_ausloesung": round(1 / p, 1) if p else None,
                       "schaden_monat_eur": round(p * monat * AUSZAHLUNG_EUR, 2)})
    return zeilen


def zeitraeume(r: pd.DataFrame) -> list[dict]:
    """Häufigkeit des Auslösers nach Zeitraum (Trend; der 10-Minuten-Auslöser ist vom Datenbruch am
    05.11. kaum berührt, weil der nur kleine Verspätungen betrifft)."""
    teile = [("bis 04.11.", r["datum"] < "2026-11-05"), ("05.11.–30.11.", (r["datum"] >= "2026-11-05") & (r["datum"] < "2026-12-01")),
             ("01.–12.12.", (r["datum"] >= "2026-12-01") & (r["datum"] < pm.PENDEL_AB)), ("ab 13.12.", r["datum"] >= pm.PENDEL_AB)]
    out = []
    for name, m in teile:
        t = tageswerte(r[m], SCHWELLE)
        if t.empty:
            continue
        out.append({"zeitraum": name, "tage": int(len(t)), "p": round(t["k"].sum() / t["n"].sum(), 4)})
    return out


def portfolio(t: pd.DataFrame, auszahlung: float = AUSZAHLUNG_EUR, verteilung: bool = True) -> dict:
    """Jahresschaden für PORTFOLIO Pendler: ganze Kalenderwochen ziehen (Störungen und Serien bleiben
    zusammen), je Tag Binomial(Fahrten, Tagesanteil). Vergleich: alle Fahrten unabhängig."""
    t = t.assign(woche=pd.to_datetime(t["datum"]).dt.strftime("%G-%V"))
    wochen = [g["anteil"].to_numpy() for _, g in t.groupby("woche")]
    fahrten_tag = FAHRTEN_TAG * PORTFOLIO
    jahre = np.empty(SIM_JAHRE)
    for i in range(SIM_JAHRE):
        w = RNG.integers(0, len(wochen), WOCHEN_JAHR)
        tage = np.concatenate([wochen[j] for j in w])
        jahre[i] = RNG.binomial(fahrten_tag, tage).sum() * ARBEITSTAGE_JAHR / len(tage)
    p = t["anteil"].mean()   # gleiche Gewichtung der Tage wie in der Simulation → gleicher erwarteter Schaden
    unabh = RNG.binomial(fahrten_tag * ARBEITSTAGE_JAHR, p, SIM_JAHRE).astype(float)

    def kennz(x: np.ndarray) -> dict:
        x = x * auszahlung
        el, var = x.mean(), np.quantile(x, SICHERHEIT)
        kapital = var - el
        praemie = (el + KAPITALKOSTEN * kapital) / (1 - KOSTENQUOTE)
        return {"erwartet_eur": round(el), "std_eur": round(x.std()), "var995_eur": round(var),
                "tvar995_eur": round(x[x >= var].mean()), "risikokapital_eur": round(kapital),
                "praemie_jahr_eur": round(praemie), "praemie_monat_je_pendler_eur": round(praemie / PORTFOLIO / 12, 2),
                **({"verteilung": np.histogram(x, bins=40)[0].tolist(),
                    "verteilung_kanten": np.histogram(x, bins=40)[1].round().tolist()} if verteilung else {})}

    k, u = kennz(jahre), kennz(unabh)
    return {"wochen_gemessen": len(wochen), "mit_kumul": k, "unabhaengig": u,
            "kumulfaktor_std": round(k["std_eur"] / u["std_eur"], 1) if u["std_eur"] else None,
            "kumulfaktor_kapital": round(k["risikokapital_eur"] / u["risikokapital_eur"], 1) if u["risikokapital_eur"] else None}


def varianten(r: pd.DataFrame) -> list[dict]:
    """Produktvarianten: höhere Schwelle, höhere Auszahlung → seltener, aber teurer je Fall."""
    out = []
    for schwelle, eur in VARIANTEN:
        t = tageswerte(r, schwelle)
        pf = portfolio(t, eur, verteilung=False)
        out.append({"schwelle_min": schwelle, "auszahlung_eur": eur, "p": round(t["k"].sum() / t["n"].sum(), 4),
                    "schaden_monat_eur": round(pf["mit_kumul"]["erwartet_eur"] / PORTFOLIO / 12, 2),
                    "praemie_monat_eur": pf["mit_kumul"]["praemie_monat_je_pendler_eur"],
                    "praemie_ohne_kumul_eur": pf["unabhaengig"]["praemie_monat_je_pendler_eur"],
                    "kumulfaktor_kapital": pf["kumulfaktor_kapital"]})
    return out


def extremtage(t: pd.DataFrame) -> dict:
    """Peaks over Threshold: Tagesanteil über dem 75-%-Quantil, verallgemeinerte Pareto-Verteilung.
    Mit weniger als MIN_UEBERSCHREITUNGEN Überschreitungen ist die Formschätzung ξ nicht belastbar
    (bei wenigen Daten schätzt sie oft einen Deckel knapp über dem schlimmsten gesehenen Tag); dann gilt
    vorsichtig ξ = 0 (exponentieller Schwanz, σ = mittlerer Überschuss)."""
    from scipy.stats import genpareto  # noqa: PLC0415

    x = np.sort(t["anteil"].to_numpy())
    u = float(np.quantile(x, 0.75))
    def wiederkehr(daten: np.ndarray) -> dict | None:
        ueber = daten[daten > u] - u
        if len(ueber) < 5:
            return None
        if len(ueber) >= MIN_UEBERSCHREITUNGEN:
            xi, _, sigma = genpareto.fit(ueber, floc=0)
        else:
            xi, sigma = 0.0, float(ueber.mean())
        zeta = len(ueber) / len(daten)
        out = {}
        for m in (20, 50, 250):
            mz = m * zeta
            out[m] = u + (sigma / xi * (mz ** xi - 1) if abs(xi) > 1e-6 else sigma * np.log(mz))
        return {"xi": xi, "sigma": sigma, **{f"{m}": v for m, v in out.items()}}

    punkt = wiederkehr(x)
    if not punkt:
        return {}
    boot = [wiederkehr(x[RNG.integers(0, len(x), len(x))]) for _ in range(300)]
    boot = [b for b in boot if b]
    rl = {}
    for m in ("20", "50", "250"):
        werte = np.clip([b[m] for b in boot], 0, 1)
        rl[m] = {"wert": round(float(min(max(punkt[m], 0), 1)), 4),
                 "lo": round(float(np.quantile(werte, 0.05)), 4), "hi": round(float(np.quantile(werte, 0.95)), 4)}
    emp = 1 - (np.arange(1, len(x) + 1) - 0.5) / len(x)   # Überschreitungswahrscheinlichkeit je Tag
    schlimmste = t.sort_values("anteil", ascending=False).head(5)
    return {"tage": int(len(x)), "schwelle": round(u, 4), "xi": round(float(punkt["xi"]), 3),
            "ueberschreitungen": int((x > u).sum()), "xi_geschaetzt": bool((x > u).sum() >= MIN_UEBERSCHREITUNGEN),
            "sigma": round(float(punkt["sigma"]), 4), "wiederkehr": rl,
            "empirisch": {"anteil": x.round(4).tolist(), "ueberschreitung": emp.round(4).tolist()},
            "median_tag": round(float(np.median(x)), 4),
            "schlimmste_tage": [{"datum": d, "anteil": round(a, 4), "fahrten": int(n)}
                                for d, a, n in zip(schlimmste["datum"], schlimmste["anteil"], schlimmste["n"])]}


def linien_kumul(endstand: pd.DataFrame, q: pd.DataFrame) -> dict:
    """Tagesanteil ausgelöster Fahrten je Linie (gleiche Definition wie oben, an unseren Stationen)."""
    e = endstand[endstand["linie"].isin(LINIEN) & (endstand["verkehrsmittel"] == "TRAIN")].copy()
    e["soll_utc"] = pd.to_datetime(e["soll_utc"], utc=True)
    lokal = e["soll_utc"].dt.tz_convert("Europe/Berlin")
    e["datum"], e["stunde"] = lokal.dt.strftime("%Y-%m-%d"), lokal.dt.hour
    e = e[spitze(e["stunde"]) & (e["datum"].map(pm.tagesart) == 0)]
    e["ausfall"] = e["ausfall"].fillna(False).astype(bool)
    if "bauarbeiten" in e:
        e = e[~e["bauarbeiten"].fillna(False).astype(bool)]
    luecke = q.loc[q["luecke"], ["datum", "stunde"]].assign(_weg=True)
    e = e.merge(luecke, on=["datum", "stunde"], how="left")
    e = e[e["_weg"].isna() & (e["ausfall"] | e["verspaetung_s"].notna())]
    e = e.drop_duplicates(["linie", "abfrage_station", "soll_utc", "richtung"])
    e["k"] = e["ausfall"] | (e["verspaetung_s"] >= SCHWELLE * 60)
    t = e.groupby(["datum", "linie"]).agg(n=("k", "size"), k=("k", "sum")).reset_index()
    t = t[t["n"] >= 30]
    breit = t.assign(a=t["k"] / t["n"]).pivot(index="datum", columns="linie", values="a").dropna()
    if len(breit) < 10:
        return {}
    korr = breit.rank().corr()   # Spearman
    schlecht = breit >= breit.quantile(0.9)
    paare = []
    for i, a in enumerate(breit.columns):
        for b in breit.columns[i + 1:]:
            beide = int((schlecht[a] & schlecht[b]).sum())
            erwartet = schlecht[a].mean() * schlecht[b].mean() * len(breit)
            paare.append({"a": a, "b": b, "spearman": round(float(korr.loc[a, b]), 2),
                          "beide_schlecht": beide, "erwartet_unabhaengig": round(float(erwartet), 2)})
    return {"tage": int(len(breit)), "linien": list(breit.columns),
            "p": {l: round(float(t.loc[t["linie"] == l, "k"].sum() / t.loc[t["linie"] == l, "n"].sum()), 4) for l in breit.columns},
            "korrelation": korr.round(2).to_dict(), "paare": paare}


def basisrisiko(endstand: pd.DataFrame, fahrplan: Path) -> dict:
    """Umstieg Ohlsdorf (2 min Umstiegszeit): Index = Verspätung des versicherten S1-Zugs bei Ankunft
    ≥ 10 min; tatsächlicher Schaden = Ohlsdorf mindestens 10 min später verlassen als geplant."""
    s = ag.vorbereiten(endstand, ag.stationsreihenfolge())
    s = ag.ohne_schwache_stunden(s, ag.echtzeit_qualitaet(s))
    d = ag.umstieg_faelle(s, fahrplan, 2)
    if d.empty:
        return {}
    d = d[spitze(d["stunde"]) & (d["datum"].map(pm.tagesart) == 0)]
    zahlt, schaden = d["an_versp"] >= SCHWELLE, d["verlust"] >= SCHWELLE
    n = len(d)
    out = {"faelle": int(n), "tage": int(d["datum"].nunique()),
           "zahlt_und_schaden": int((zahlt & schaden).sum()), "zahlt_ohne_schaden": int((zahlt & ~schaden).sum()),
           "schaden_ohne_zahlung": int((~zahlt & schaden).sum()), "weder_noch": int((~zahlt & ~schaden).sum())}
    out["basisrisiko"] = round(out["schaden_ohne_zahlung"] / max(schaden.sum(), 1), 3)
    # Variante: Index misst die Weiterfahrt ab Ohlsdorf (planmäßiger Anschluss, 2 min Umstieg) statt nur den Zug
    out["mit_umstiegsindex"] = "Index = Zeitverlust ab Ohlsdorf selbst: Basisrisiko 0, aber abhängig von der angenommenen Umstiegszeit"
    out["fehlzahlung"] = round(out["zahlt_ohne_schaden"] / max(zahlt.sum(), 1), 3)
    out["je_richtung"] = {r: {"faelle": int(len(g)), "schaden": int((g["verlust"] >= SCHWELLE).sum()),
                              "zahlt": int((g["an_versp"] >= SCHWELLE).sum()),
                              "schaden_ohne_zahlung": int(((g["verlust"] >= SCHWELLE) & (g["an_versp"] < SCHWELLE)).sum())}
                          for r, g in d.groupby("richtung")}
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--endstand", required=True)
    ap.add_argument("--fahrplan", default=str(WURZEL / "ergebnisse" / "fahrplan"))
    ap.add_argument("--ausgabe", default=str(WURZEL / "ergebnisse" / "versicherung.json"))
    a = ap.parse_args()
    dateien = sorted(Path(a.endstand).rglob("*.parquet"))
    if not dateien:
        print("Keine Endstand-Dateien.")
        return 1
    endstand = pd.concat([pd.read_parquet(d) for d in dateien], ignore_index=True)
    r, meta = fahrten_s1(endstand)
    t = tageswerte(r, SCHWELLE)
    s = ag.vorbereiten(endstand, ag.stationsreihenfolge())
    q = ag.echtzeit_qualitaet(s)
    erg = {
        "erzeugt_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "erster_tag": r["datum"].min(), "letzter_tag": r["datum"].max(), "arbeitstage": int(r["datum"].nunique()),
        "annahmen": {"spitzen": SPITZEN, "schwelle_min": SCHWELLE, "auszahlung_eur": AUSZAHLUNG_EUR,
                     "fahrten_tag": FAHRTEN_TAG, "arbeitstage_jahr": ARBEITSTAGE_JAHR, "portfolio": PORTFOLIO,
                     "kapitalkosten": KAPITALKOSTEN, "kostenquote": KOSTENQUOTE, "sicherheit": SICHERHEIT,
                     "sim_jahre": SIM_JAHRE},
        **meta,
        "haeufigkeit": haeufigkeit(r),
        "zeitraeume": zeitraeume(r),
        "portfolio": portfolio(t),
        "varianten": varianten(r),
        "extremtage": extremtage(t),
        "linien": linien_kumul(endstand, q),
        "basisrisiko": basisrisiko(endstand, Path(a.fahrplan)),
    }
    Path(a.ausgabe).write_text(json.dumps(erg, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
    p = erg["portfolio"]
    print(f"{erg['arbeitstage']} Arbeitstage; P(≥{SCHWELLE} min) = {erg['haeufigkeit'][1]['p']:.2%}; "
          f"Prämie {p['mit_kumul']['praemie_monat_je_pendler_eur']} €/Monat (ohne Kumul {p['unabhaengig']['praemie_monat_je_pendler_eur']} €)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
