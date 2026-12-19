"""Gemeinsame Regeln für „Lage der Linie“ und die Kurzfrist-Prognose.

Dieselben Definitionen gelten an drei Stellen, damit Live-Anzeige und Statistik zusammenpassen:
- im Sammler (Live-Stand alle 2 Minuten, sammler/live.py),
- in der Pflege (Endstand-Tabelle: was war zu jedem Vorlauf bekannt, sammler/pflege.py),
- in der Prognose-Tabelle (auswertung/prognose_tabelle.py).

Lage der Linie zum Zeitpunkt t, je Fahrtrichtung: Mittelwert der zuletzt bekannten Verspätung aller
S1-Abfahrten dieser Richtung mit Soll-Zeit in [t − 20 min, t], ohne Startbahnhöfe.

Prognose: Nachschlagetabelle nach (Art des Halts, Vorlauf, Anzeige der Schnittstelle, Lage der Linie).
An Startbahnhöfen zeigt die Schnittstelle vor der Abfahrt fast immer „pünktlich“; dort zählt die Lage
der Gegenrichtung (der ankommende Zug wird zum abfahrenden), und als tatsächliche Verspätung gilt die
Verspätung am nächsten Halt, weil die Abfahrt am Startbahnhof selbst meist nicht korrigiert wird.
"""

from __future__ import annotations

import json
from datetime import datetime

VORLAEUFE_MIN = [0, 5, 10, 15, 20, 30]
LAGE_FENSTER_MIN = 20
LAGE_MIN_ABFAHRTEN = 3
STARTBAHNHOEFE = {"Wedel", "Poppenbüttel", "Hamburg Airport (Flughafen)"}
ANZEIGE_KLASSEN = [("0", 0, 0), ("1-2", 1, 2), ("3-4", 3, 4), ("5-7", 5, 7), (">7", 8, 10**6)]
LAGE_KLASSEN = [("<1", -10**6, 1), ("1-3", 1, 3), ("3-6", 3, 6), (">6", 6, 10**6)]  # untere Grenze inklusive
MIN_FAELLE = 30  # weniger Fälle in einer Zelle: auf gröbere Zelle ausweichen


# Flattern (beobachtet ab 05.11.2026): Die Schnittstelle antwortet abwechselnd aus einem aktuellen und
# einem veralteten Stand. Dann springt dieselbe Abfahrt minütlich z. B. zwischen +5 und 0 oder zwischen
# „fällt aus“ und „fährt“. Regel: Ein Sprung von mindestens 2 Minuten Verspätung direkt auf 0 gilt als
# veraltete Antwort und wird ignoriert (echtes Aufholen geschieht schrittweise). Nach einer
# Ausfallmeldung gilt „fährt“ erst, wenn wieder eine Verspätung über 0 gemeldet wird.
FLATTERN_AB_S = 120


def plausibel(vorher_v: float | None, vorher_ausfall: bool, v: float | None, ausfall: bool) -> tuple[float | None, bool, bool]:
    """Bereinigter Stand (Verspätung, Ausfall) und ob die neue Beobachtung als veraltet verworfen wurde."""
    if ausfall:
        return v, True, False
    if vorher_ausfall and (v is None or v == 0):
        return None, True, True
    if v == 0 and vorher_v is not None and vorher_v >= FLATTERN_AB_S:
        return None, False, True
    return v, False, False


BAU_WOERTER = ("statt s-bahn", "sperrung", "gesperrt", "keine s-bahn", "keine s1", "ersatzverkehr", "pendelverkehr")


def ist_s1_bauarbeit(zusammenfassung: str | None, geplant: bool, linien: set[str]) -> bool:
    """Geplante Bauarbeit, die den S1-Zugverkehr unterbricht (z. B. „Busse statt S-Bahn zw. … u. …“).

    Aufzugsarbeiten, Umstiegshinweise oder Sperrungen anderer Linien zählen nicht.
    """
    text = zusammenfassung.lower() if isinstance(zusammenfassung, str) else ""
    return bool(geplant) and "S1" in linien and any(w in text for w in BAU_WOERTER)


NEBENSACHEN = ("barrierefrei", "aufzug", "aufzüge", "fahrstuhl", "rolltreppe", "fahrtreppe", "treppe", "zugang")


def ist_nebensache(zusammenfassung: str | None) -> bool:
    """Hinweise, die den Zugverkehr nicht betreffen (Barrierefreiheit, Aufzüge, Treppen, Zugänge)."""
    text = zusammenfassung.lower() if isinstance(zusammenfassung, str) else ""
    return any(w in text for w in NEBENSACHEN)


def linien_aus_orten(orte) -> set[str]:
    if not isinstance(orte, (str, list)):
        return set()
    if isinstance(orte, str):
        try:
            orte = json.loads(orte)
        except ValueError:
            return set()
    return {(o.get("line") or {}).get("name") for o in (orte or []) if isinstance(o, dict)} - {None}


def zeitraeume(gueltigkeit) -> list[tuple[datetime, datetime]]:
    if not isinstance(gueltigkeit, (str, list)):
        return []
    if isinstance(gueltigkeit, str):
        try:
            gueltigkeit = json.loads(gueltigkeit)
        except ValueError:
            return []
    erg = []
    for g in gueltigkeit or []:
        try:
            erg.append((datetime.strptime(g["begin"], "%Y-%m-%dT%H:%M:%S.%f%z"),
                        datetime.strptime(g["end"], "%Y-%m-%dT%H:%M:%S.%f%z")))
        except (KeyError, TypeError, ValueError):
            continue
    return erg


def anzeige_klasse(minuten: float | None) -> str:
    m = 0 if minuten is None or minuten != minuten else max(0, round(minuten))
    for name, a, b in ANZEIGE_KLASSEN:
        if a <= m <= b:
            return name
    return ANZEIGE_KLASSEN[-1][0]


def lage_klasse(minuten: float | None) -> str:
    if minuten is None or minuten != minuten:
        return "*"
    for name, a, b in LAGE_KLASSEN:
        if a <= minuten < b:
            return name
    return LAGE_KLASSEN[-1][0]


def vorlauf_klasse(minuten: float) -> int:
    """Nächstgelegener ausgewerteter Vorlauf (über 30 Minuten: 30)."""
    m = max(0.0, minuten)
    return min(VORLAEUFE_MIN, key=lambda v: abs(v - m))


# Streckenäste (für den nächsten Halt eines Zuges). Seit 13.12.2026 pendelt zwischen Ohlsdorf und
# Poppenbüttel ein eigener Zug; Startbahnhof ist deshalb nicht mehr nur Wedel/Poppenbüttel/Flughafen.
AST_POPPENBUETTEL = ["Kornweg (Klein Borstel)", "Hoheneichen", "Wellingsbüttel", "Poppenbüttel"]
AST_FLUGHAFEN = ["Hamburg Airport (Flughafen)"]


def zweig(richtung: str | None) -> str:
    """Ast des Zuges für die Fahrt-Identität: „P“ (nur Poppenbüttel), „A“ (Flughafen, auch gekoppelt
    „Poppenbüttel / Hamburg Airport“) oder leer. Seit 13.12.2026 fahren in Ohlsdorf Pendelzug und
    Flughafen-Zug oft in derselben Minute ab: Das sind zwei Fahrten, keine Doppelmeldung."""
    t = richtung if isinstance(richtung, str) else ""
    if "Airport" in t:
        return "A"
    return "P" if "Poppenbüttel" in t else ""


def zweig_schluessel(station: str, richtung: str | None) -> str:
    """Teil der Fahrt-Identität: nur in Ohlsdorf (dort trennen sich die Äste) zählen Poppenbüttel- und
    Flughafen-Abfahrt derselben Minute als zwei Fahrten. Auf der Stammstrecke sind „Poppenbüttel“ und
    „Hamburg Airport“ zur selben Minute derselbe gekoppelte Zug (bis 12.12.2026)."""
    return zweig(richtung) if station == "Ohlsdorf" else ""


def ist_start(station: str, herkunft: str | None = None) -> bool:
    """Beginnt der Zug an dieser Station? Aus der Herkunft des Zuges (Schnittstelle: line.origin), sonst
    aus der festen Liste. Dort meldet die Schnittstelle vor der Abfahrt fast immer „pünktlich“."""
    if isinstance(herkunft, str) and herkunft:
        return herkunft == station
    return station in STARTBAHNHOEFE


def art(station: str, herkunft: str | None = None) -> str:
    return "start" if ist_start(station, herkunft) else "unterwegs"


def zulauf(station: str, gruppe: str, herkunft: str | None = None) -> str:
    """Richtung, deren Lage für eine Abfahrt zählt (am Startbahnhof die des ankommenden Zuges)."""
    if ist_start(station, herkunft):
        return "ost" if gruppe == "west" else "west"
    return gruppe


def naechster_halt(station: str, gruppe: str, ziel: str | None, reihenfolge: list[str]) -> str | None:
    """Nächster Halt eines Zuges in Fahrtrichtung (Äste nach Poppenbüttel und zum Flughafen beachtet)."""
    stamm = [x for x in reihenfolge if x not in AST_POPPENBUETTEL + AST_FLUGHAFEN]
    ziel = ziel or ""
    if station in stamm:
        i = stamm.index(station)
        if gruppe == "west":
            return stamm[i - 1] if i > 0 else None
        if station == "Ohlsdorf":
            return AST_POPPENBUETTEL[0] if "Poppenbüttel" in ziel else AST_FLUGHAFEN[0] if "Airport" in ziel else None
        return stamm[i + 1] if i + 1 < len(stamm) else None
    if station in AST_POPPENBUETTEL:
        j = AST_POPPENBUETTEL.index(station)
        if gruppe == "west":
            return AST_POPPENBUETTEL[j - 1] if j > 0 else "Ohlsdorf"
        return AST_POPPENBUETTEL[j + 1] if j + 1 < len(AST_POPPENBUETTEL) else None
    if station in AST_FLUGHAFEN:
        return "Ohlsdorf" if gruppe == "west" else None
    return None


def zelle(art_: str, vorlauf: int, anzeige: str, lage: str) -> str:
    return f"{art_}|{vorlauf}|{anzeige}|{lage}"


def nachschlagen(tabelle: dict, station: str, vorlauf_min: float, anzeige_min: float | None,
                 lage_min: float | None, herkunft: str | None = None) -> dict | None:
    """Erwartete Verspätung aus der Prognose-Tabelle; weicht bei zu wenigen Fällen auf gröbere Zellen aus."""
    zellen = (tabelle or {}).get("zellen", {})
    a, v = art(station, herkunft), vorlauf_klasse(vorlauf_min)
    k_an, k_la = anzeige_klasse(anzeige_min), lage_klasse(lage_min)
    for schl in (zelle(a, v, k_an, k_la), zelle(a, v, k_an, "*"), zelle(a, v, "*", k_la), zelle(a, v, "*", "*")):
        z = zellen.get(schl)
        if z and z["n"] >= MIN_FAELLE:
            return {**z, "zelle": schl}
    return None
