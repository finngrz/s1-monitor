"""Trainiert täglich das Prognosemodell (Version 2, siehe auswertung/prognose_merkmale.py).

Gelernt wird aus den letzten 8 Wochen der privaten Endstand-Tabelle; jüngere Tage zählen mehr.
Das Modell selbst bleibt privat (Release-Datei im Daten-Repository, lädt der Sammler). Öffentlich ist
nur eine Kurzbeschreibung: Zeitraum, Zahl der Fälle, Gewicht der Merkmale.

Aufruf: python auswertung/prognose_modell.py --endstand <Ordner> --modell <datei.json.gz> --info ergebnisse/prognose_modell.json
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import prognose_merkmale as pm  # noqa: E402

FENSTER_TAGE = 56


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--endstand", required=True)
    ap.add_argument("--modell", required=True)
    ap.add_argument("--info", required=True)
    a = ap.parse_args()
    f = pm.laden(Path(a.endstand))
    if f.empty:
        print("Keine Fälle.")
        return 0
    grenze = (pd.to_datetime(f["datum"].max()) - pd.Timedelta(days=FENSTER_TAGE - 1)).strftime("%Y-%m-%d")
    f = f[f["datum"] >= grenze]
    modell = pm.trainieren(f)
    meta = {"erzeugt_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"), "tage": int(f["datum"].nunique()),
            "erster_tag": f["datum"].min(), "letzter_tag": f["datum"].max(), "faelle": int(len(f)),
            "halbwert_tage": pm.HALBWERT_TAGE}
    Path(a.modell).write_bytes(pm.speichern(modell, meta))
    imp = pd.Series(modell["mitte"].feature_importance("gain"), index=pm.MERKMALE)
    info = {**meta, "merkmale_gewicht": (imp / imp.sum()).round(3).sort_values(ascending=False).to_dict()}
    Path(a.info).write_text(json.dumps(info, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"Modell: {meta['tage']} Tage, {meta['faelle']} Fälle, {Path(a.modell).stat().st_size / 1e6:.1f} MB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
