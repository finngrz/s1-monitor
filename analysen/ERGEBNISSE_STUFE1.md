# Ergebnisse Stufe 1: Fahrplan-Analysen

Automatisch erzeugt am 07.12.2026 aus dem hvv-Soll-Fahrplan (gültig 20261120–20271211, Prüfsumme a80555eef850). **Alle Zahlen sind Plan-Werte ohne Verspätungen.** Was davon in der Realität ankommt, zeigt erst die Echtzeit-Erhebung ab Stufe 2.

Untersuchte Stichtage (typischer Fahrplan, kein Feiertag oder Sonderfahrplan): Werktag = Dienstag, 15.12.2026, Samstag = Samstag, 19.12.2026, Sonntag = Sonntag, 13.12.2026.

## F1: Warum dauert Stadthausbrücke → Poppenbüttel mal länger, mal kürzer?

**Kurz:** Laut Plan dauert die direkte Fahrt am Dienstag, 15.12.2026 entweder **35 oder 39 Minuten**. Der Unterschied entsteht fast vollständig beim **Halt in Ohlsdorf**: Die längeren Fahrten stehen dort im Schnitt 2,9 Minuten, die kürzeren nur 0,9 Minuten.

- 3 Fahrten brauchen 39 Minuten, 6 Fahrten (46 %) brauchen 35 Minuten.
- Die 35-Minuten-Fahrten starten nur in diesen Zeitfenstern: 22:29–22:29, 22:49–22:49, 23:09–23:09, 23:59–23:59, 24:19–24:19, 24:39–24:39.
- Bis Ohlsdorf sind beide gleich schnell (27,1 bzw. 25,1 Minuten). Von Ohlsdorf bis Poppenbüttel brauchen beide fast gleich lang (9,1 bzw. 8,8 Minuten).
- Gegenrichtung Poppenbüttel → Stadthausbrücke: 4 Fahrten mit 34 Minuten, 7 Fahrten mit 38 Minuten.

**Einordnung:** In Ohlsdorf wird die S1 planmäßig geteilt: Ein Zugteil fährt zum Flughafen, der andere nach Poppenbüttel. Fahrten mit langem Halt in Ohlsdorf passen zu diesem Teilen. Die kürzeren Fahrten mit kurzem Halt liegen in den Hauptverkehrszeiten und passen zu zusätzlichen Zügen, die nicht geteilt werden. Das ist eine Deutung aus den Haltezeiten; der Fahrplan selbst nennt den Grund nicht.

Eine Differenz von 30 statt 35 Minuten in der App lässt sich mit dem Fahrplan allein nicht erklären: Die App rechnet vermutlich andere Verbindungen mit ein (z. B. mit Umstieg, Fußweg oder Echtzeit). Das prüfen wir, sobald Echtzeitdaten vorliegen.

![Fahrzeit je Fahrt](../ergebnisse/analysen/f1_fahrzeiten.png)

## F2: Planmäßige Fahr- und Haltezeiten je Abschnitt

Grundlage für die spätere Puffer-Analyse (Stufe 3): Wo der Plan mehr Zeit vorsieht als die Züge tatsächlich brauchen, steckt Puffer. Werte in Minuten, Durchschnitt über alle Fahrten des Werktags. Der Fahrplan rechnet in ganzen Minuten; Haltezeiten unter einer Minute erscheinen daher als 0.

| Halt | Fahrzeit vom vorigen Halt (39-min-Fahrten) | Haltezeit (39-min-Fahrten) | Fahrzeit vom vorigen Halt (35-min-Fahrten) | Haltezeit (35-min-Fahrten) |
| --- | --- | --- | --- | --- |
| Stadthausbrücke | – | – | – | – |
| Jungfernstieg | 1,2 | 0,7 | 1,2 | 0,7 |
| Hamburg Hbf | 2,3 | 0,8 | 2,3 | 0,8 |
| Berliner Tor | 1,9 | 0,5 | 1,9 | 0,5 |
| Landwehr | 2,2 | 3,4 | 2,2 | 1,8 |
| Hasselbrook | 1,7 | 0,5 | 1,4 | 0,5 |
| Wandsbeker Chaussee | 1,2 | 0,6 | 1,1 | 0,6 |
| Friedrichsberg | 1,3 | 0,4 | 1,3 | 0,4 |
| Barmbek | 1,6 | 0,5 | 1,9 | 0,5 |
| Alte Wöhr (Stadtpark) | 1,8 | 0,4 | 1,8 | 0,4 |
| Rübenkamp (City Nord) | 1,3 | 0,5 | 1,3 | 0,5 |
| Ohlsdorf | 2,3 | 2,9 | 2,0 | 0,9 |
| Kornweg (Klein Borstel) | 2,3 | 0,4 | 2,3 | 0,4 |
| Hoheneichen | 1,4 | 0,4 | 1,4 | 0,4 |
| Wellingsbüttel | 1,5 | 0,4 | 1,5 | 0,4 |
| Poppenbüttel | 2,7 | – | 2,4 | – |

## F7: Wie gut sind die Busse auf die S1 abgestimmt?

### Der 179er in Ohlsdorf (Richtung Poppenbüttel)

Für jede S1-Ankunft aus der Innenstadt in Ohlsdorf zwischen 06 und 20 Uhr: Wie lange dauert es bis zur nächsten Abfahrt des 179ers Richtung Poppenbüttel, wenn man mindestens 3 Minuten zum Umsteigen braucht?

- Die S1 kommt etwa alle 10 Minuten an, der 179er fährt etwa alle 20 Minuten.
- Mittlere Umsteigezeit heute: **17,0 Minuten**; guter Anschluss (≤ 6 Minuten) bei **4 %** der Ankünfte, mehr als 12 Minuten bei 96 %.
- Zum Vergleich: Läge der 179er rein zufällig zur S1, betrüge die mittlere Umsteigezeit etwa 13,1 Minuten. Die heutige Lage ist also **nicht besser als Zufall**.
- Die beste Verschiebung (+1 Minuten) brächte nur 8,4 Minuten weniger im Schnitt (8,6 Minuten, guter Anschluss bei 51 %).

**Wichtig:** Weil der Bus nur halb so oft fährt wie die S1, kann eine Verschiebung höchstens jeden zweiten Zug gut anbinden. Die übrigen Ankünfte warten zwangsläufig lange. Eine spürbare Verbesserung für alle bringt nur ein dichterer Takt. Das ist eine Frage an den hvv, der laut Hochbahn den Takt festlegt.

![Umsteigen S1 → 179 in Ohlsdorf](../ergebnisse/analysen/f7_ohlsdorf_179.png)

### Rangliste: am schlechtesten abgestimmte Bus-Anschlüsse (S1 → Bus)

Buslinien an Ohlsdorf, Barmbek und Berliner Tor, die mindestens alle 20 Minuten fahren, im Tagesverkehr 06–20 Uhr. Sortiert nach der möglichen Ersparnis: Wie viel kürzer wäre die mittlere Umsteigezeit, wenn der Bus um bis zu ±10 Minuten anders läge? „Zufällige Lage“ ist der Durchschnitt über alle Verschiebungen, also der Wert ohne jede Abstimmung. Unberücksichtigt bleibt, dass ein Bus auch andere Anschlüsse bedient. Das ist eine Vorschau auf F8, keine fertige Empfehlung.

Insgesamt liegen 56 % dieser Verbindungen besser als bei zufälliger Lage.

| Knoten | Bus | Bus Richtung | S1 kommend | Bus-Takt | Ø heute | Ø bei zufälliger Lage | Ø bei bester Lage | Mögliche Ersparnis |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Ohlsdorf | 179 | S Poppenbüttel (Wentzelplatz) | Richtung Poppenbüttel/Flughafen | 20 min | 17,0 min | 13,1 min | 8,6 min (+1 min) | 8,4 min |
| Barmbek | 17 | U Berne (Berner Heerweg) | Richtung Poppenbüttel/Flughafen | 10 min | 12,3 min | 8,3 min | 4,1 min (-9 min) | 8,2 min |
| Barmbek | 7 | Borchertring | Richtung Poppenbüttel/Flughafen | 10 min | 11,3 min | 8,3 min | 4,1 min (-8 min) | 7,2 min |
| Barmbek | 172 | Lentersweg | Richtung Innenstadt/Wedel | 20 min | 15,5 min | 12,5 min | 9,0 min (-9 min) | 6,6 min |
| Ohlsdorf | 174 | U Volksdorf | Richtung Innenstadt/Wedel | 10 min | 13,2 min | 10,4 min | 6,9 min (+3 min) | 6,2 min |
| Barmbek | 172 | Mundsburger Brücke | Richtung Poppenbüttel/Flughafen | 10 min | 10,3 min | 8,4 min | 4,1 min (-7 min) | 6,2 min |
| Barmbek | 17 | U Feldstraße | Richtung Innenstadt/Wedel | 10 min | 10,2 min | 7,5 min | 4,0 min (-7 min) | 6,2 min |
| Ohlsdorf | 179 | S Poppenbüttel (Wentzelplatz) | Richtung Innenstadt/Wedel | 20 min | 14,6 min | 12,9 min | 8,5 min (+4 min) | 6,1 min |
| Barmbek | 277 | U S Barmbek | Richtung Innenstadt/Wedel | 20 min | 13,3 min | 10,7 min | 7,3 min (+2 min) | 6,0 min |
| Barmbek | 177 | Owiesenstraße | Richtung Poppenbüttel/Flughafen | 10 min | 10,4 min | 8,7 min | 4,4 min (-6 min) | 6,0 min |
| Barmbek | 23 | Lufthansa-Basis (Haupteingang) | Richtung Poppenbüttel/Flughafen | 10 min | 11,5 min | 8,3 min | 5,5 min (-6 min) | 6,0 min |
| Barmbek | 171 | Thomas-Mann-Straße | Richtung Innenstadt/Wedel | 20 min | 15,2 min | 12,6 min | 9,5 min (+2 min) | 5,7 min |
| Barmbek | 18 | Hauptbahnhof/ZOB | Richtung Innenstadt/Wedel | 10 min | 9,7 min | 7,5 min | 4,0 min (-8 min) | 5,7 min |
| Barmbek | 37 | Im Grünen Grunde | Richtung Innenstadt/Wedel | 10 min | 9,5 min | 7,5 min | 4,3 min (-6 min) | 5,2 min |
| Barmbek | 261 | U Burgstraße | Richtung Poppenbüttel/Flughafen | 20 min | 16,0 min | 13,5 min | 10,8 min (+3 min) | 5,2 min |

Alle Verbindungen in beide Umsteigerichtungen: [f7_anschluesse_werktag.csv](../ergebnisse/analysen/f7_anschluesse_werktag.csv).

## Methodik und Grenzen

- Quelle: hvv-Soll-Fahrplan (GTFS), unverändert archiviert als GitHub Release. Datenquelle: Hamburger Verkehrsverbund GmbH (hvv), Transparenzportal Hamburg; Lizenz: Datenlizenz Deutschland – Namensnennung – Version 2.0 (https://www.govdata.de/dl-de/by-2-0).
- Umsteigezeit = Abfahrt des Anschlusses minus Ankunft, mindestens 3 Minuten (Methodik D7). Es zählt die nächste erreichbare Abfahrt.
- Bus-Haltestellen gehören zu einem Knoten, wenn ihr Name mit „U S <Knoten>“ bzw. „S <Knoten>“ beginnt (offizielle hvv-Benennung). Einstellbar in `aufbereitung/knoten.json`.
- Anschluss-Analyse im Tagesverkehr 06–20 Uhr; Ankünfte in Betriebspausen des Anschlusses (über 60 Minuten ohne Abfahrt) zählen nicht. Schienenersatzverkehr wird nicht als S-Bahn gezählt.
- Plan-Werte in ganzen Minuten, ohne Verspätungen, ohne Fußwegunterschiede zwischen Haltestellen.
