"""Echtzeit-Sammler: fragt reihum alle S1-Stationen ab und speichert jede Änderung.

Ablauf eines Laufs (z. B. 24 Minuten auf GitHub Actions):
1. Stations-IDs prüfen (nur beim allerersten Mal, danach aus stationen_geprueft.json).
2. Letzten bekannten Stand laden, damit nur echte Änderungen gespeichert werden.
3. Bis zum Laufende: Stationen gleichmäßig verteilt abfragen (höchstens 0,8 Abfragen pro Sekunde,
   die Hochbahn sperrt ab durchschnittlich 1 pro Sekunde), alle 5 Minuten Störungsmeldungen holen.
4. Alle 5 Minuten und am Ende: neue Daten als Teil-Dateien schreiben.

Bei Fehlern pausiert der Sammler mit wachsender Wartezeit; bei falschen Zugangsdaten bricht er ab.
Im (öffentlichen) Protokoll des Laufs erscheinen nur Zähler, nie die Daten selbst.

Aufruf:
  GTI_USER=... GTI_PASS=... python sammler/sammler.py --daten <Ordner> --dauer-min 24
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

HIER = Path(__file__).resolve().parent
sys.path.insert(0, str(HIER))

from gti import GTI, GTIFehler  # noqa: E402
from live import LiveStand, LiveVeroeffentlichung, modell_laden, tabelle_laden  # noqa: E402
from speicher import BERLIN, Speicher, abfahrt_zu_zeile, gti_zeit, meldung_zu_zeile  # noqa: E402

SCHREIB_INTERVALL_S = 300


def jetzt() -> datetime:
    return datetime.now(timezone.utc)


def pruefe_stationen(gti: GTI, cfg: dict, datei: Path, speicher: Speicher) -> list[dict]:
    """Ordnet jeder Station die GTI-Stations-ID zu (über checkName) und merkt sich das Ergebnis."""
    bekannt = json.loads(datei.read_text(encoding="utf-8")) if datei.exists() else {}
    ergebnis = []
    for st in cfg["stationen"]:
        if st["name"] in bekannt:
            ergebnis.append({**st, **bekannt[st["name"]]})
            continue
        t0 = jetzt()
        try:
            antw = gti.anfrage("checkName", {"theName": {"name": st["name"], "type": "STATION"}, "maxList": 10,
                                             "coordinateType": "EPSG_4326"})
        except GTIFehler as f:
            speicher.protokolliere(zeit_utc=t0, methode="checkName", station=st["name"], art=None,
                                   http_status=f.http_status, return_code=f.return_code, anzahl=None,
                                   dauer_ms=None, fehler=str(f))
            if f.dauerhaft:
                raise
            continue
        treffer = antw.daten.get("results") or []
        speicher.protokolliere(zeit_utc=t0, methode="checkName", station=st["name"], art=None,
                               http_status=antw.http_status, return_code="OK", anzahl=len(treffer),
                               dauer_ms=antw.dauer_ms, fehler=None)
        stationen = [t for t in treffer if t.get("type") == "STATION"]
        wahl, guete = None, None
        for t in stationen:  # 1. beste Wahl: gleiche globale ID wie im Fahrplan
            if t.get("globalId") == st["ifopt"]:
                wahl, guete = t, "globale ID"
                break
        if wahl is None:
            for t in stationen:  # 2. gleiche Nummer wie die Fahrplan-ID
                if str(t.get("id", "")).split(":")[-1] == st["ifopt"].split(":")[-1]:
                    wahl, guete = t, "ID-Nummer"
                    break
        if wahl is None:
            for t in stationen:  # 3. gleicher Name
                if (t.get("name") or "").lower() == st["name"].lower():
                    wahl, guete = t, "Name"
                    break
        if wahl is None:
            print(f"::warning title=Sammler::Keine eindeutige Station für '{st['name']}' gefunden, wird übersprungen.")
            continue
        eintrag = {"gti": {k: wahl.get(k) for k in ("name", "city", "id", "globalId", "type")}, "zuordnung": guete}
        bekannt[st["name"]] = eintrag
        ergebnis.append({**st, **eintrag})
        time.sleep(1.5)
    datei.write_text(json.dumps(bekannt, ensure_ascii=False, indent=2), encoding="utf-8")
    return ergebnis


def abfrage_stationen(gti: GTI, cfg: dict, station: dict, art: str, speicher: Speicher, live=None) -> None:
    """Eine departureList-Abfrage (Abfahrten oder Ankünfte) für eine Station."""
    t0 = jetzt()
    # Abfrage beginnt einige Minuten in der Vergangenheit: So sehen wir bereits abgefahrene Züge
    # mit ihrer nachträglich korrigierten Abfahrtszeit (falls die Schnittstelle sie liefert).
    rueckblick = cfg.get("rueckblick_min", 0)
    lokal = (t0 - timedelta(minutes=rueckblick)).astimezone(BERLIN)
    nutzlast = {
        "station": {k: v for k, v in station["gti"].items() if v is not None},
        "time": {"date": lokal.strftime("%d.%m.%Y"), "time": lokal.strftime("%H:%M")},
        "maxList": cfg["max_eintraege"],
        "maxTimeOffset": cfg["vorausschau_min"] + rueckblick,
        "allStationsInChangingNode": cfg["alle_haltestellen_im_knoten"],
        "useRealtime": True,
        "departure": art == "ab",
    }
    antw = gti.anfrage("departureList", nutzlast)
    bezug = gti_zeit(antw.daten["time"]) if antw.daten.get("time") else lokal.replace(second=0, microsecond=0)
    abfahrten = antw.daten.get("departures") or []
    neu = 0
    # Diagnose (nur Zählungen im Protokoll): Wie viele S1-Züge der nächsten 20 Minuten stehen in
    # dieser Antwort, und wie viele davon ohne Echtzeitangabe? Klärt, ob Züge ohne Verspätungswert
    # weiter geliefert werden (nur unverändert, daher nicht neu gespeichert) oder aus der Antwort fallen.
    s1_20 = s1_20_ohne = 0
    for dep in abfahrten:
        zeile = abfahrt_zu_zeile(dep, bezug, station["name"], art, t0)
        neu += speicher.nimm_auf("abfahrten", zeile)
        if live is not None:
            live.aufnehmen(zeile)
        if zeile["linie"] == "S1" and 0 <= (zeile["soll_utc"] - t0).total_seconds() <= 20 * 60:
            s1_20 += 1
            s1_20_ohne += zeile["verspaetung_s"] is None and not zeile["ausfall"]
    speicher.protokolliere(zeit_utc=t0, methode="departureList", station=station["name"], art=art,
                           http_status=antw.http_status, return_code="OK", anzahl=len(abfahrten),
                           dauer_ms=antw.dauer_ms, fehler=None, neu=neu, s1_20=s1_20, s1_20_ohne=int(s1_20_ohne))


def abfrage_meldungen(gti: GTI, cfg: dict, speicher: Speicher, live=None) -> None:
    t0 = jetzt()
    nutzlast = {"full": True, "filterPlanned": "NO_FILTER"}
    if cfg.get("meldungen_linien"):  # leer = alle hvv-Meldungen (Auswahl erst in der Auswertung)
        nutzlast["names"] = cfg["meldungen_linien"]
    antw = gti.anfrage("getAnnouncements", nutzlast)
    meldungen = antw.daten.get("announcements") or []
    neu = sum(speicher.nimm_auf("meldungen", meldung_zu_zeile(m, t0)) for m in meldungen)
    if live is not None:
        live.meldungen_aufnehmen(meldungen, t0)
    speicher.protokolliere(zeit_utc=t0, methode="getAnnouncements", station=None, art=None,
                           http_status=antw.http_status, return_code="OK", anzahl=len(meldungen),
                           dauer_ms=antw.dauer_ms, fehler=None, neu=neu)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--daten", required=True, help="Ordner des (privaten) Daten-Repositorys")
    parser.add_argument("--dauer-min", type=float, default=24.0)
    parser.add_argument("--konfig", default=str(HIER / "konfig.json"))
    args = parser.parse_args()

    benutzer, passwort = os.environ.get("GTI_USER"), os.environ.get("GTI_PASS")
    if not benutzer or not passwort:
        print("Keine Zugangsdaten (GTI_USER / GTI_PASS) gesetzt. Der Sammler startet nicht.")
        return 1

    cfg = json.loads(Path(args.konfig).read_text(encoding="utf-8"))
    daten = Path(args.daten)
    daten.mkdir(parents=True, exist_ok=True)
    start = jetzt()
    lauf_id = start.strftime("%Y%m%dT%H%M%SZ")
    speicher = Speicher(daten, lauf_id)
    speicher.lade_zustand(start.astimezone(BERLIN).date())
    gti = GTI(benutzer, passwort, cfg["api_basis"], cfg["api_version"])

    try:
        stationen = pruefe_stationen(gti, cfg, daten / "stationen_geprueft.json", speicher)
    except GTIFehler as f:
        print(f"::error title=Sammler::Abbruch beim Prüfen der Stationen (HTTP {f.http_status}, {f.return_code}).")
        speicher.schreibe()
        return 2

    # Live-Seite (optional): nur mit Passwort und Schreibrecht auf dieses Repository
    live = sender = None
    lcfg = cfg.get("live", {})
    if os.environ.get("LIVE_PASSWORT") and os.environ.get("LIVE_TOKEN") and os.environ.get("GITHUB_REPOSITORY"):
        live = LiveStand(lcfg, [s["name"] for s in cfg["stationen"]],
                         tabelle_laden(HIER.parent / "ergebnisse" / "prognose_tabelle.json"), modell_laden())
        sender = LiveVeroeffentlichung(os.environ["LIVE_PASSWORT"], os.environ["GITHUB_REPOSITORY"],
                                       os.environ["LIVE_TOKEN"])
    naechster_live = time.monotonic() + 60  # erst eine volle Abfragerunde abwarten

    aufgaben = [(st, "ab") for st in stationen] + [(st, "an") for st in stationen if st.get("ankuenfte")]
    # Jeder Abschnitt beginnt an einer anderen Station: Am Abschnittsende fällt sonst immer derselbe
    # Streckenast (Ende der Liste) eine Runde aus, und dessen Abdeckung liegt dauerhaft niedriger.
    versatz = int(time.time() // 60) % max(len(aufgaben), 1)
    aufgaben = aufgaben[versatz:] + aufgaben[:versatz]
    abstand = max(cfg["zyklus_s"] / max(len(aufgaben), 1), 1.0 / cfg["max_abfragen_pro_s"])
    ende = time.monotonic() + args.dauer_min * 60
    naechste_meldung = time.monotonic()
    schreib_intervall = cfg.get("schreib_intervall_s", SCHREIB_INTERVALL_S)
    naechstes_schreiben = time.monotonic() + schreib_intervall
    fehler_in_folge = 0
    abgebrochen = meldungen_aus = ankuenfte_aus = False
    print(f"Lauf {lauf_id}: {len(stationen)} Stationen, {len(aufgaben)} Abfragen je Runde, "
          f"Abstand {abstand:.1f} s, Dauer {args.dauer_min:.0f} min.")

    takt = time.monotonic()
    i = 0
    while time.monotonic() < ende:
        if time.monotonic() >= naechste_meldung:
            aufgabe = ("meldungen", None)
            naechste_meldung = time.monotonic() + cfg["meldungen_alle_s"]
        else:
            aufgabe = aufgaben[i % len(aufgaben)]
            i += 1
        try:
            if aufgabe[0] == "meldungen":
                abfrage_meldungen(gti, cfg, speicher, live)
            else:
                abfrage_stationen(gti, cfg, aufgabe[0], aufgabe[1], speicher, live)
            fehler_in_folge = 0
        except GTIFehler as f:
            name = None if aufgabe[0] == "meldungen" else aufgabe[0]["name"]
            speicher.protokolliere(zeit_utc=jetzt(), methode="getAnnouncements" if name is None else "departureList",
                                   station=name, art=None if name is None else aufgabe[1],
                                   http_status=f.http_status, return_code=f.return_code, anzahl=None,
                                   dauer_ms=None, fehler=str(f), neu=None)
            if name is None and f.dauerhaft:
                # Meldungen sind für diesen Zugang nicht freigegeben: nur die Meldungen abschalten,
                # Abfahrten weiter sammeln.
                meldungen_aus = True
                naechste_meldung = float("inf")
                print(f"::warning title=Sammler::Störungsmeldungen nicht verfügbar (HTTP {f.http_status}, {f.return_code}); "
                      "sammle ohne Meldungen weiter.")
                continue
            if name is not None and aufgabe[1] == "an" and f.dauerhaft:
                # Ankünfte sind für diesen Zugang nicht freigegeben: nur die Ankunfts-Abfragen streichen.
                aufgaben = [a for a in aufgaben if a[1] != "an"]
                ankuenfte_aus = True
                print(f"::warning title=Sammler::Ankünfte nicht verfügbar (HTTP {f.http_status}); "
                      "sammle nur Abfahrten.")
                continue
            fehler_in_folge += 1
            if f.dauerhaft or fehler_in_folge >= cfg["max_fehler_in_folge_bis_abbruch"]:
                print(f"::error title=Sammler::Abbruch nach Fehler (HTTP {f.http_status}, {f.return_code}).")
                abgebrochen = True
                break
            pausen = cfg["pause_nach_fehler_s"]
            pause = pausen[min(fehler_in_folge - 1, len(pausen) - 1)]
            print(f"Fehler (HTTP {f.http_status}, {f.return_code}); Pause {pause} s.")
            time.sleep(min(pause, max(0.0, ende - time.monotonic())))
            takt = time.monotonic()
            continue

        if live is not None and time.monotonic() >= naechster_live:
            live.aufraeumen(jetzt())
            sender.senden(live.schnappschuss(jetzt()))
            naechster_live = time.monotonic() + lcfg.get("intervall_s", 120)

        if time.monotonic() >= naechstes_schreiben:
            speicher.schreibe()
            naechstes_schreiben = time.monotonic() + schreib_intervall

        takt += abstand
        time.sleep(max(0.0, takt - time.monotonic()))

    speicher.schreibe()
    if sender is not None:
        sender.beenden()
        print(f"Live-Seite: {sender.erfolge} Stände veröffentlicht, {sender.fehler} Fehler"
              + (f" (zuletzt {sender.letzter_fehler})" if sender.fehler else ""))
        if sender.fehler and not sender.erfolge:
            print(f"::warning title=Live-Seite::Kein Live-Stand veröffentlicht ({sender.letzter_fehler})")
    z = speicher.zaehler
    print(f"::notice title=Sammler::Lauf beendet: {z['abfragen']} Abfragen, {z['fehler']} Fehler, "
          f"{z.get('abfahrten_neu', 0)} neue/geänderte Abfahrten, {z.get('meldungen_neu', 0)} neue Meldungen"
          + (", Meldungen nicht verfügbar" if meldungen_aus else "")
          + (", Ankünfte nicht verfügbar" if ankuenfte_aus else "") + ".")
    if abgebrochen:
        return 4  # früh abgebrochen: Lauf soll auf GitHub rot erscheinen
    return 0 if z["abfragen"] > z["fehler"] else 3


if __name__ == "__main__":
    sys.exit(main())
