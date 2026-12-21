# Methodik

Version 1.3 · Stand 21.12.2026

Grundsatz: Rohdaten werden unverändert gespeichert. Alle Definitionen werden erst bei der
Auswertung angewendet und können daher geändert werden, ohne Daten zu verlieren. Jede
Änderung an dieser Datei steht im Änderungsprotokoll unten.

## Grundbegriffe

| Nr. | Begriff | Definition |
| --- | --- | --- |
| D1 | Ist-Verspätung | Letzter Stand der Schnittstelle einschließlich nachträglicher Korrekturen bis 10 Minuten (ab 27.10.2026) bzw. 30 Minuten (ab 02.11.2026) nach der Abfahrt. Daneben gespeichert: die letzte Prognose vor der Abfahrt (was Fahrgäste sahen) |
| D2 | Messpunkt | Abfahrt. Ankünfte liefert die Schnittstelle für unseren Zugang nicht; an Endstationen gilt die Abfahrt am vorletzten Halt plus Soll-Fahrzeit als Näherung |
| D3 | Ausfall | Fahrt als ausgefallen gekennzeichnet |
| D4 | Teilausfall | Ausfall ab einer bestimmten Station, z. B. Poppenbüttel-Teil ab Ohlsdorf |
| D5 | Fehlende Fahrt | Steht im Soll-Fahrplan, erscheint nie in den Echtzeitdaten; wird separat ausgewiesen |
| D6 | Datenlücke | Mehr als 5 Minuten ohne erfolgreiche Abfrage an einer Station; betroffene Fahrten gelten als „unbekannt“, nie als pünktlich |
| D7 | Anschluss erreicht | Ist-Ankunft S-Bahn + Mindest-Umsteigezeit ≤ Ist-Abfahrt des Busses |

## Standardansicht

Für alle weitergegebenen Zahlen gilt, sofern nicht anders angegeben:

- Pünktlich = weniger als 3:00 Minuten verspätet.
- Ausfälle zählen als unpünktlich.
- Datenlücken werden ausgeschlossen und mit ihrem Anteil ausgewiesen.
- Mindest-Umsteigezeit 3 Minuten.
- Daneben immer der Referenzwert nach S-Bahn-Definition: unter 6 Minuten, ohne Ausfälle.

## Fahrplan-Analysen (Stufe 1)

- **Quelle:** hvv-Soll-Fahrplan im GTFS-Format aus dem Transparenzportal Hamburg. Jede neue
  Version wird unverändert als GitHub Release archiviert (Prüfsumme SHA-256).
- **Fahrzeit:** Differenz der Soll-Zeiten in `stop_times.txt` zwischen zwei Halten derselben Fahrt.
- **Haltezeit:** Soll-Abfahrt minus Soll-Ankunft am selben Halt.
- **Geplante Umsteigezeit (F7):** Für jede planmäßige S1-Ankunft an einem Knoten die Zeit bis
  zur nächsten planmäßigen Abfahrt jeder Buslinie und Richtung an den Haltestellen dieses Knotens.
  Ein geplanter Anschluss gilt als nutzbar, wenn die Umsteigezeit mindestens 3 Minuten beträgt.
  Guter Anschluss: höchstens 6 Minuten; schlechter Anschluss: mehr als 12 Minuten.
- **Knoten-Haltestellen:** Bus-Haltestellen, deren Name mit „U S <Knoten>“ oder „S <Knoten>“ beginnt
  (offizielle hvv-Benennung). Hält eine Busfahrt an mehreren davon, zählt nur der erste Halt.
- **Geflügelte Züge:** Flughafen- und Poppenbüttel-Teil stehen als zwei Fahrten im Plan. Gleiche Richtung
  und gleiche Zeit am Knoten werden als ein Zug gezählt.
- **Zeitraum:** Anschluss-Analyse im Tagesverkehr 06–20 Uhr. Ankünfte in Betriebspausen des Anschlusses
  (über 60 Minuten ohne Abfahrt) zählen nicht.
- **Stichtage:** Je Tagestyp (Dienstag, Samstag, Sonntag) der künftige Tag mit dem häufigsten Fahrtenumfang
  von S1 und Knoten-Bussen. So fallen Feiertage, Ferien- und Baustellenfahrpläne heraus.
- **Zufällige Lage / Verschiebung:** Alle Abfahrten einer Buslinie werden rechnerisch um −10 bis +10 Minuten
  verschoben. Der Mittelwert über eine 20-Minuten-Spanne entspricht der Umsteigezeit ohne jede Abstimmung.
- **Schienenersatzverkehr** (z. B. „S1-SEV“) wird nicht als S-Bahn gezählt.

## Echtzeit-Erhebung (Stufe 2)

- **Quelle:** Geofox-Schnittstelle (`departureList` mit `useRealtime`, `getAnnouncements`), API-Version 63.
- **Umfang:** alle 31 regulären S1-Stationen, alle Linien am jeweiligen Knoten, 60 Minuten Vorausschau;
  Störungsmeldungen alle 5 Minuten.
- **Takt:** jede Station etwa einmal pro Minute, höchstens 0,8 Abfragen pro Sekunde, gleichmäßig verteilt.
- **Soll-Zeit:** Bezugszeit der Antwort plus `timeOffset` (Minuten). Ist-Verspätung aus `delay` (Sekunden).
- **Auflösung:** Die Schnittstelle liefert Verspätungen nur in ganzen Minuten. Schwellen unter 1 Minute sind daher nicht auswertbar.
- **Startbahnhöfe** (Wedel, Poppenbüttel, Flughafen): Vor der Abfahrt steht dort praktisch immer „pünktlich“; Abweichungen werden erst nach der Abfahrt bekannt (Beispiel: S1 7:28 ab Poppenbüttel am 27.10., +5 min erst ab Hoheneichen gemeldet). Ab 27.10. fragt der Sammler deshalb auch die letzten 10 Minuten ab (ab 02.11.: 30 Minuten), um nachträglich korrigierte Abfahrtszeiten zu erfassen.
- **Zu frühe Abfahrten** sind in den Daten nicht sichtbar: Unter den ersten 55.000 Beobachtungen ist keine einzige negative Verspätung. Frühabfahrten lassen sich nur über eigene Stichproben belegen.
- **Geflügelte Züge** erscheinen an Stationen vor Ohlsdorf zweimal (Ziel Flughafen und Ziel Poppenbüttel); in der Auswertung zählen sie als ein Zug.
- **Speicherung:** nur Änderungen je Fahrt und Station, mit vollständigem Rohdatensatz; jede Abfrage im
  Protokoll. Rohdaten in einem privaten Repository, nie veröffentlicht.

## Endstand-Tabelle

Für jeden abgeschlossenen Tag entsteht eine Tabelle mit einer Zeile pro beobachteter Abfahrt (Station,
Linie, Richtung, Soll-Zeit): letzter Stand (D1), letzte Prognose vor der Abfahrt, Ausfall, Gründe aus
`REALTIME_REASON`, Zahl der Beobachtungen. Sie ist die Grundlage aller Statistiken und bleibt dauerhaft
im privaten Repository; die Rohdaten jedes Monats liegen als geprüftes Archiv (SHA-256) in den Releases.

**Befund 27.10.2026:** Bei 116 von 196 abgefahrenen S1-Abfahrten änderte sich die Verspätung nach der
Abfahrt noch, meist um +1 bis +2 Minuten (Mittel +81 Sekunden, maximal +4 Minuten). Die letzte Prognose
vor der Abfahrt unterschätzt die tatsächliche Verspätung also systematisch. Negative Verspätungen
(Frühabfahrten) liefert die Schnittstelle weiterhin nicht.

**Fahrt-Identität (ab 02.11.2026, Endstand-Version 2):** Die Kennung `serviceId` der Schnittstelle
ist nicht stabil: Derselbe Zug erscheint unter wechselnden Kennungen. Eine Abfahrt ist deshalb definiert
über Station, Linie, Soll-Zeit und Fahrtrichtung (West/Ost entlang der Linie). Geflügelte Züge zählen
damit automatisch einmal. Alle Endstand-Tabellen ab 26.10. wurden aus den unveränderten Rohdaten neu
berechnet; Version 1 enthielt Doppelzählungen.

**Abfahrten ohne Echtzeitangabe:** Für einen Teil der S1-Abfahrten liefert die Schnittstelle bis zur
Abfahrt und danach keinen Verspätungswert (27.10.: 11 %, 29.10.–01.11.: 36–45 %). Diese Abfahrten zählen
als „ohne Echtzeit“ und gehen weder als pünktlich noch als verspätet in die Quoten ein; ihr Anteil wird
mit ausgewiesen. Ursache offen (fehlende Echtzeit im Datenfeed oder nicht verkehrende Fahrten). Ab
02.11. zählt der Sammler je Abfrage, wie viele S1-Züge der nächsten 20 Minuten ohne Wert geliefert werden
(Tageswert in `ergebnisse/datenqualitaet.csv`, Spalte `s1_ohne_echtzeit`).

**Analyse 03.11.2026 (ersetzt die erste Einschätzung vom 02.11.):** Am Sammler liegt es nicht: Jede
Station wurde lückenlos alle 60 Sekunden abgefragt, Protokoll und Rohdaten stimmen zeilengenau überein,
und der Einbruch liegt mitten in einem Sammel-Lauf ohne Codeänderung. Entscheidend ist, *wann* die
Schnittstelle den ersten Verspätungswert eines Zuges liefert (S1 ohne Startbahnhöfe):

| Zeitraum | Wert ≥ 20 min vor Abfahrt | erst nach Abfahrt | nie |
| --- | --- | --- | --- |
| 26.10. abends, 27.10. bis 14 Uhr | ~90 % | ~1 % | 0–9 % |
| ab 27.10. ca. 15 Uhr bis 01.11. | 16–37 % | 12–19 % | 12–46 % |
| 02.11. vormittags | 43 % | 16 % | 13 % |
| ab 02.11. nachmittags | 45–56 % | 15–19 % | 7 % |

Bis 27.10. mittags lieferte die Schnittstelle für fast jeden Zug schon eine Stunde vorher einen Wert.
Ab 27.10. gegen 15 Uhr kommen Werte offenbar erst, wenn der Zug unterwegs ist, und für viele Züge gar
nicht. Ursache liegt bei der Datenlieferung an die Schnittstelle (von außen nicht feststellbar). Ab
02.11. wurde es wieder deutlich besser, schon vor unserer Änderung. Der längere Rückblick (30 statt
10 Minuten) bringt zusätzlich rund 5 Prozentpunkte. Am schwächsten bleiben die ersten Halte nach dem
Startbahnhof Poppenbüttel (Wellingsbüttel, Kornweg, Hoheneichen: 11–13 % ohne Wert).

**Regel ab 03.11.2026:** Stunden, in denen für mehr als 25 % der S1-Abfahrten (mindestens 30 Abfahrten)
kein Wert vorliegt, gehen in keine Statistik ein; das Dashboard weist sie aus. Die Rohdaten bleiben
vollständig erhalten, die Regel lässt sich also jederzeit ändern. Die Erhebung wird bewusst nicht
pausiert: Auch in schwachen Stunden liefert sie die vorhandenen Werte und belegt die Datenlage.
Der Gesundheits-Check schlägt Alarm (E-Mail), wenn an einem Tag mehr als 15 % ohne Wert sind oder
mindestens 3 Stunden ausgeschlossen werden.

**Flattern (ab 05.11.2026, Endstand-Version 4):** Seit dem 05.11. morgens antwortet die Schnittstelle
abwechselnd aus einem aktuellen und einem veralteten Stand: Ganze Antworten einer Station springen
minütlich, z. B. Ohlsdorf 17:39 am 05.11.: +5, 0, +5, 0, +6, 0, +6, 0; ebenso „fällt aus“ und „fährt“.
Betroffen waren am 05.11. 42 % der S1-Abfahrten (vorher 1–5 % je Tag). Regel: Ein Sprung von mindestens
2 Minuten direkt auf 0 gilt als veraltete Antwort und wird verworfen; nach einer Ausfallmeldung gilt
„fährt“ erst bei einer Verspätung über 0. Die Rohdaten bleiben unverändert, verworfene Beobachtungen
werden je Abfahrt gezählt (Spalte `verworfen`). Wirkung auf die Tagesstatistik gering (04.11.:
Pünktlichkeit < 3 min 52,6 % ohne bzw. 51,9 % mit Regel), weil die Endstände meist aus Antworten nach
der Abfahrt stammen; für die Live-Anzeige ist die Regel wesentlich. Anteil je Tag im Gesundheits-Check
(`anteil_flattern`). Entscheidung: vorerst beobachten; der Gesundheits-Check meldet sich, wenn an 7 Tagen
in Folge mehr als 10 % der S1-Abfahrten flattern. Dann Meldung an die Hochbahn (Nutzungsbedingungen).

**Bauarbeiten (ab 08.11.2026, Endstand-Version 5):** Geplante Bauarbeiten mit Ersatzverkehr („Busse statt
S-Bahn zw. … u. …“) werden aus den gespeicherten hvv-Meldungen erkannt: geplante Meldung, Linie S1 betroffen,
Text enthält „statt S-Bahn“, „Sperrung“, „gesperrt“, „keine S-Bahn“, „Ersatz-“ oder „Pendelverkehr“
(Aufzüge, Umstiegshinweise u. ä. zählen nicht). Abfahrten in diesem Zeitraum bekommen in der
Endstand-Tabelle `bauarbeiten = true`. Stunden, in denen mindestens die Hälfte der S1-Abfahrten betroffen
ist, gelten als Sonderlage: Sie gehen standardmäßig nicht in die Pünktlichkeit ein (die S1 fährt dann nur
auf Teilstrecken, oft im 20-Minuten-Takt, und ist mit dem Regelbetrieb nicht vergleichbar), sind im
Dashboard zuschaltbar und werden je Tag ausgewiesen; die Prognose-Tabelle lernt nicht aus ihnen.
Bisher: 30.10.–02.11. (Altona–Sternschanze; für Oktober nicht nachträglich markierbar, da die Rohdaten
archiviert sind) und 07.–09.11. (Wandsbeker Chaussee–Barmbek, S1 Barmbek–Ohlsdorf im 20-Minuten-Takt,
Umstieg in Ohlsdorf). Ausfälle werden in dieser Zeit gegen den Baufahrplan gemessen, so wie ihn die
Schnittstelle liefert.

**Offener Punkt: Bruch in den DB-Echtzeitdaten ab 05.11.2026 (Analyse 19.11.):** Seit dem Morgen des 05.11.
(zeitgleich mit dem Beginn des Flatterns) liefert die Schnittstelle für alle DB-Züge (S1, S3, S7, RE, RB)
deutlich seltener „pünktlich“: S1 werktags 10–15 Uhr Anteil exakt 0 min 62 % (28.10.–04.11.) gegenüber 24 %
(05.–18.11.), unter 3 min 81 % gegenüber 61 %. Die U-Bahn-Linien der Hochbahn sind unverändert (U3: 93 % bzw.
98 %). Ob die S-Bahn tatsächlich schlechter fährt oder die Datenquelle/Rundung gewechselt hat, ist offen.
Werte ab 05.11. gelten bis zur Klärung als vorläufig. Klärung durch eine unabhängige Zweitquelle
(DB-Schnittstelle „Timetables“) geplant.

**Offener Punkt (05.11.2026):** Datenlücken können mit Störungen zusammenfallen (04.11., 7 Uhr: 22 % ohne
Wert bei Ø 5,4 min Verspätung und 15 Ausfällen). Läge eine solche Stunde über 25 %, würde die
Ausschlussregel ausgerechnet eine gestörte Stunde herausnehmen. Seit 03.11. ist keine Stunde betroffen.
Entscheidung: vorerst beobachten (Spalte `stunden_ausgeschlossen` in `ergebnisse/datenqualitaet.csv`);
falls es wieder auftritt, für lückenhafte Stunden eine Spanne ausweisen (fehlende Werte als pünktlich
bzw. als verspätet gerechnet) statt sie auszuschließen.

**Offener Punkt:** Rund 13 % der S1-Soll-Zeiten aus der Schnittstelle finden sich nicht im
Open-Data-Fahrplan (z. B. zusätzliche Abfahrten Richtung Wedel um :05/:15). Das bestand schon vor dem
Rückblick und wird in Stufe 3 geklärt (abweichende Fahrplanversion, Zusatzfahrten oder Baufahrplan).

## Live-Seite und Kurzfrist-Prognose (ab 03.11.2026)

**Zweck:** privat sehen, wie die S1 gerade läuft, und ob die nächsten Züge voraussichtlich später kommen
als angezeigt. Keine zusätzliche Abfrage bei der Hochbahn: Der Sammler rechnet den Live-Stand alle
2 Minuten aus den Daten, die er ohnehin abfragt.

**Lage der Linie:** je Richtung Mittelwert der zuletzt bekannten Verspätung aller S1-Abfahrten mit
Soll-Zeit in den letzten 20 Minuten (ohne Startbahnhöfe, mindestens 3 Abfahrten).

**Prognose:** Nachschlagetabelle, keine Black Box. Für jede Kombination aus Art des Halts (unterwegs /
Startbahnhof), Vorlauf (0, 5, 10, 15, 20, 30 Minuten), Anzeige der Schnittstelle (0, 1–2, 3–4, 5–7, >7 min)
und Lage der Linie (<1, 1–3, 3–6, >6 min): Mittelwert, 20 %- und 80 %-Quantil der tatsächlichen
Verspätung. Zellen mit weniger als 30 Fällen weichen auf gröbere Zellen aus. Die erwartete Verspätung
ist nie kleiner als die Anzeige. An Startbahnhöfen zählt die Lage der Gegenrichtung (der ankommende Zug
fährt zurück); als tatsächliche Verspätung gilt die am nächsten Halt. Die Tabelle wird täglich aus der
Endstand-Tabelle neu berechnet (`ergebnisse/prognose_tabelle.json`, nur Zählungen). Sie enthält eine
Gütemessung an den jeweils letzten 2 Tagen, die beim Berechnen nicht verwendet wurden.

**Befund 03.11.2026 (52.000 Abfahrten, geprüft an 01.–03.11.):** Von den Zügen, die am Ende mindestens
5 Minuten zu spät waren, zeigte die Schnittstelle 10 Minuten vorher nur bei 17 % mindestens +4; mit der
Lage der Linie werden 27 % erkannt, davon 74 % zu Recht. Selbst bei Abfahrt zeigt sie nur bei 36 % eine
nennenswerte Verspätung. Ist die Linie gestört (Ø über 6 min), kamen als pünktlich angezeigte Züge im
Mittel 5 Minuten zu spät. Das Signal reicht etwa 20–30 Minuten voraus, nach 45 Minuten ist es weg.

**Bewertung der Live-Prognose (ab 06.11.2026):** Jede Nacht rechnet `auswertung/prognose_bewertung.py`
für die Vortage nach, was die Live-Seite zu jedem Vorlauf erwartet hätte, mit der an diesem Tag gültigen
Tabelle aus dem Git-Verlauf (die den Tag selbst noch nicht kannte), und vergleicht mit dem Endstand.
Kennzahlen je Tag, Art des Halts und Vorlauf für App-Anzeige und Prognose: mittlere absolute Abweichung,
Bias, Anteil auf 2 Minuten genau, Anteil in der angezeigten Spanne, Warnungen (ab 6 min) erkannt und
berechtigt. Ergebnis `ergebnisse/prognose_bewertung.csv`; die Live-Seite zeigt die letzten 7 Tage.
Erste Werte (03.–05.11., 10 min Vorlauf, Halte unterwegs): Abweichung 2,6 min (App 3,2), Bias +0,8 min
(App +3,2), stark verspätete Züge erkannt 31 % (App 15 %), Warnungen zu 83 % berechtigt, 75 % in der
Spanne. Schwächen: an stark gestörten Tagen bleibt die Prognose zu optimistisch (04.11.: Bias +1,8 min);
ab Startbahnhof (Poppenbüttel) kein Vorteil gegenüber der App. Änderungen an der Berechnung werden nur
übernommen, wenn sie in dieser Bewertung über mehrere Wochen besser abschneiden.

**S1 seit 13.12.2026: Umstieg in Ohlsdorf (laut hvv bis vrsl. 2028).** Zwischen Ohlsdorf und Poppenbüttel
pendelt ein eigener Zug; der zusätzliche 5-Minuten-Takt Hasselbrook–Poppenbüttel entfällt; zum Flughafen fahren
weiter direkte Züge. Das ist der neue Regelbetrieb (keine Sonderlage). Anpassungen (Endstand-Versionen 6–8):
- *Startabfahrten aus der Herkunft des Zuges* (Schnittstelle `line.origin`) statt fester Liste. Startabfahrten
  (Wedel, Poppenbüttel, Flughafen, seit 13.12. auch Ohlsdorf Richtung Poppenbüttel sowie Kurzläufer ab
  Blankenese, Hasselbrook, Altona) gehen nicht in die Pünktlichkeit und die Lage der Linie ein; als
  tatsächliche Verspätung gilt die am nächsten Halt.
- *Soll-Minutensprung:* Die Schnittstelle meldet die Soll-Zeit derselben Abfahrt gelegentlich eine Minute
  später (rund 3 % der Einträge, meist einmalig und ohne Verspätungswert). Gleiche Station, Richtung und
  Ziel mit einer Minute Abstand gelten als dieselbe Abfahrt.
- *Ohlsdorf:* Pendelzug und Flughafen-Zug fahren dort oft in derselben Minute ab und sind zwei Fahrten
  (vorher wurden solche Einträge als Doppelmeldung eines gekoppelten Zuges zusammengefasst).

**Umstieg in Ohlsdorf (Auswertung ab 13.12.2026):** Je Ankunft in Ohlsdorf (Abfahrt am Halt davor plus
Plan-Fahrzeit aus dem Soll-Fahrplan; die Schnittstelle liefert keine Ankünfte) der planmäßige Anschluss
(erste Abfahrt laut Plan ≥ Ankunft laut Plan + Mindest-Umstiegszeit) und der tatsächliche Anschluss (erste
tatsächliche Abfahrt ≥ tatsächliche Ankunft + Umstiegszeit), für 1, 2 und 3 Minuten Umstiegszeit.
Kennzahlen: Wartezeit laut Plan und tatsächlich, Anteil verpasster planmäßiger Anschlüsse, um wie viel
später als geplant man Ohlsdorf verlässt. Planmäßige Wartezeiten über 30 Minuten (Betriebspause) zählen
nicht. Befund Soll-Fahrplan (Werktag 17.12.): Der Anschlusszug Richtung Stadt fährt bei 96 von 103
Pendelzug-Ankünften 30 Sekunden nach der Ankunft ab, der Pendelzug nach Poppenbüttel bei 94 von 111
Ankünften aus der Stadt 54 Sekunden nach der Ankunft. Erste Messung 13.–18.12. (2 min Umstiegszeit):
Wartezeit im Schnitt rund 9 Minuten in beide Richtungen; Richtung Poppenbüttel wird der planmäßige
Anschluss bei 12 % verpasst (bei 1 min Umstiegszeit 65 %), weil die Züge aus der Stadt verspätet
ankommen und der Pendelzug pünktlich abfährt. Ob Anschlüsse aufeinander warten, ist nicht bekannt.

Die Live-Seite zeigt für Strecken zwischen dem Poppenbüttel-Ast und Stadt/Flughafen Verbindungen mit
Umstieg in Ohlsdorf: erster Anschluss, der nach erwarteter Ankunft plus einstellbarer Mindest-
Umstiegszeit erwartet abfährt; „sicher“, wenn es auch im ungünstigen Fall (oberes Ende der Spanne des
Zubringers, unteres Ende des Anschlusses) reicht, sonst „knapp“.

**Freie Streckenwahl (ab 05.11.2026):** Der Live-Stand enthält die nächsten 60 Minuten für alle
Stationen und beide Richtungen; die Seite filtert im Browser auf Züge, die vom gewählten Start bis zum
Ziel fahren (Zuglauf aus dem Ziel des Zuges, Äste Poppenbüttel und Flughafen getrennt). Die Ankunft
wird geschätzt: Planzeit aus den typischen Fahrzeiten des Soll-Fahrplans (`auswertung/fahrzeiten.py`,
öffentlich) bzw. aus der Planzeit desselben Zuges am Ziel oder am Halt davor, wenn er in den Live-Daten
steht; erwartete Ankunft = Plan + erwartete Verspätung dieses Zuges dort. Die Schnittstelle liefert
keine Ankünfte, daher ±1 Minute Ungenauigkeit.

**Poppenbüttel-Teil (Befund 05.11.2026):** Für Züge, die in der Innenstadt mit Ziel Poppenbüttel
angezeigt werden, wurde geprüft, ob in Ohlsdorf zur passenden Zeit (Fahrzeit laut Soll-Fahrplan, ±2,5 min)
eine Abfahrt nach Poppenbüttel angekündigt war. Ab 02.11., 16 Uhr (vollständige Daten): von 444 Zügen ab
Stadthausbrücke fuhren 417 nachweislich weiter nach Poppenbüttel, 13 ohne Echtzeitangabe in Ohlsdorf,
2 mit als Ausfall gemeldetem Poppenbüttel-Teil (04.11., 18:35 und 18:55, Störung zwischen Barmbek und
Ohlsdorf; Status wechselte zwischen Ausfall und +35 min), 6 nur mit Flughafen-Teil. Letztere betreffen
werktags die ersten Züge gegen 4 Uhr: Laut Soll-Fahrplan fährt der ganze Zug zum Flughafen (der
Poppenbüttel-Teil verkehrt nur am Wochenende), die Schnittstelle zeigt in der Innenstadt trotzdem
„Poppenbüttel / Hamburg Airport“. Ansagen im Zug sind in den Daten nicht enthalten. Die Live-Seite
warnt bei Fahrten auf den Poppenbüttel-Ast, wenn in Ohlsdorf kein oder ein ausgefallener
Poppenbüttel-Teil angekündigt ist.

**Vertraulichkeit:** Einzelne Züge mit Live-Verspätung sind Rohdaten der Schnittstelle. Der Live-Stand
wird deshalb mit AES-256-GCM verschlüsselt (Schlüssel aus einem Passwort per PBKDF2-SHA256, 210.000
Runden) und nur als einzelne Datei im Zweig `live` abgelegt. Ohne Passwort ist er nicht lesbar; das
Passwort ist nur für den privaten Gebrauch bestimmt.

## Prognosemodell Version 2 (ab 21.12.2026)

Ersetzt auf der Live-Seite die Nachschlagetabelle; die Tabelle bleibt als Rückfallebene, wenn kein
Modell geladen werden kann. Code: `auswertung/prognose_merkmale.py`, Training `auswertung/prognose_modell.py`.

- **Fall**: eine S1-Abfahrt zu einem Vorlauf (0, 5, 10, 15, 20, 30 min vor Soll), aus der Endstand-Tabelle.
  Ausgeschlossen wie bisher: Ausfälle, Bauarbeiten mit Ersatzverkehr. Ziel: tatsächliche Verspätung
  (unter 0 zählt als 0), an Startbahnhöfen die am nächsten Halt.
- **Merkmale** (nur, was zum Vorlauf live bekannt ist): App-Anzeige (oder „keine“), Lage der Linie und
  Zahl der Abfahrten dahinter, Station, Richtung, Ast Flughafen, Startbahnhof ja/nein, Vorlauf,
  Uhrzeit, Tagesart (Werktag / Samstag / Sonn- und Feiertag), Betriebsphase (Pendel ab 13.12.),
  Datenbruch (ab 05.11.).
- **Verfahren**: Gradient Boosting (LightGBM). Quantilmodelle für 10/20/50/80/90 % und
  Wahrscheinlichkeitsmodelle für mindestens 3, 5 und 10 Minuten. Angezeigt werden der Median als
  „erwartet“ und die 10–90-%-Spanne auf ganze Minuten gerundet („meist X–Y“).
- **Training**: jede Nacht aus den letzten 8 Wochen; jüngere Tage zählen mehr (Gewicht halbiert sich alle
  10 Tage), damit sich das Modell an Betriebsänderungen anpasst. Das Modell bleibt privat (Release-Datei
  im Daten-Repository); öffentlich sind Zeitraum, Fallzahl und Gewicht der Merkmale
  (`ergebnisse/prognose_modell.json`).
- **Keine Untergrenze mehr**: Die Erwartung darf unter der App-Anzeige liegen. Seit dem Datenbruch
  meldet die App oft „+1“ bei praktisch pünktlichen Zügen; das Modell lernt diese Verzerrung heraus.
- **Bewertung**: täglich wie bisher, zusätzlich mit dem Modell, das am Vortag live galt
  (`*_modell`-Spalten in `ergebnisse/prognose_bewertung.csv`).

**Rückblickender Test** (`analysen/prognose_v2_test.py`): 07.–20.12.2026, 627.030 Fälle; alle 2 Tage neu
gelernt, jeweils nur aus früheren Tagen (wie im Betrieb).

| | App | Tabelle | Modell |
| --- | --- | --- | --- |
| mittlere Abweichung, alle Vorläufe | 2,29 min | 2,08 min | **1,71 min** |
| mittlere Abweichung, 10 min vorher | 2,30 min | 2,04 min | **1,69 min** |
| mittlere Abweichung, ab 13.12. | 1,81 min | 1,87 min | **1,49 min** |
| Brier-Score „mindestens 5 min“ (0 = perfekt) | 0,159 | 0,109 | **0,100** |
| Treffer in der angezeigten Spanne | – | 84 % (20–80 %) | 91 % (10–90 %, Soll 80 %) |

Kalibrierung „mindestens 5 min“: vorhergesagt 3 / 7 / 14 / 25 / 39 / 59 / 90 % → eingetreten
3 / 8 / 13 / 21 / 35 / 56 / 87 %. Im mittleren Bereich leicht zu pessimistisch. Die Spanne ist durch das
Runden auf ganze Minuten etwas breiter als nötig.

### Verteilung, Quoten und Anschluss-Wahrscheinlichkeit (ab 21.12.2026, Version 1.2)

- Das Modell schätzt je Abfahrt P(mindestens k Minuten) für k = 1, 2, 3, 4, 5, 6, 8, 10, 15 (je ein
  Klassifikationsmodell, danach monoton gemacht). Die Live-Seite füllt die Lücken geometrisch und erhält
  so eine Verteilung über 0–16 Minuten (16 = 16 und mehr).
- **Faire Quote** = 1 ÷ Wahrscheinlichkeit, ohne Marge; nur Anzeige.
- **Anschluss in Ohlsdorf**: P(Ankunftsverspätung − Abfahrtsverspätung ≤ geplanter Puffer nach Abzug
  der Umstiegszeit, in ganzen Minuten). Beide Züge werden als unabhängig behandelt; da Verspätungen oft
  beide treffen, ist der Wert eher vorsichtig. ✓ ab 90 %, sonst ⚠.
- **Nachkalibrierung geprüft und verworfen**: Isotone Regression auf Vorhersagen eines Hilfsmodells
  für die jeweils letzten 7 Tage. Test 07.–20.12. (zwei Blöcke, je 7 Tage): Brier-Score mindestens 3 / 5 /
  10 min ohne 0,1583 / 0,1007 / 0,0368, mit 0,1600 / 0,1025 / 0,0370. Der Betrieb ändert sich von Woche
  zu Woche stärker, als die Kalibrierung ausgleichen kann. Der Code bleibt (abgeschaltet).
- **Tägliche Quoten-Kontrolle**: `ergebnisse/quoten_kalibrierung.csv` – je Tag, Schwelle (3/5/10 min) und
  Klasse der Wahrscheinlichkeit: vorhergesagt gegen eingetreten. Die Live-Seite zeigt die letzten 14 Tage.
- Der Gesundheits-Check meldet, wenn die Live-Seite ohne Modell rechnet (Kennzeichen im Commit des
  Zweigs `live`, ohne Daten).

## Parametrische Pendler-Police (ab 21.12.2026, Version 1.3)

Gedankenexperiment, kein Angebot. Code `auswertung/versicherung.py`, Seite `dashboard/versicherung.html`,
neu gerechnet bei jeder Aktualisierung des Dashboards. Öffentlich sind nur Kennzahlen.

- **Produkt**: versichert ist jede S1-Fahrt werktags 6–9 und 16–19 Uhr (nicht am Startbahnhof), zwei je
  Arbeitstag. Auslöser: Abfahrt ≥ 10 min später als geplant oder Ausfall. Auszahlung 5 € je Fahrt.
  Ausgeschlossen: Bauarbeiten mit Ersatzverkehr und Stunden mit Messlücken (wie im Regelbetrieb).
  Der 10-Minuten-Auslöser ist vom Datenbruch am 05.11. kaum berührt (der betrifft kleine Verspätungen).
- **Häufigkeit**: Anteil ausgelöster Fahrten, 90-%-Spanne per Bootstrap über ganze Tage. Tageswerte nur
  für Tage mit mindestens 1000 gemessenen Fahrten.
- **Portfolio und Kumul**: 1000 Pendler, 250 Arbeitstage. 20.000 Jahre simuliert, indem 50 ganze
  gemessene Kalenderwochen gezogen werden und je Tag Binomial(2000, Tagesanteil) Auszahlungen anfallen.
  Vergleich: alle Fahrten unabhängig (gleicher Erwartungswert). Risikokapital = 99,5-%-Quantil −
  Erwartungswert; Prämie = (Erwartungswert + 6 % Kapitalkosten auf das Risikokapital) ÷ (1 − 25 %
  Kostenquote). Grenze: keine Woche schlimmer als je gemessen → Risikokapital eher zu niedrig.
- **Extremtage**: Tagesindex = Anteil ausgelöster Fahrten. Peaks over Threshold über dem 75-%-Quantil,
  verallgemeinerte Pareto-Verteilung; mit weniger als 20 Überschreitungen ist die Form ξ nicht schätzbar
  (die Schätzung setzte bei 9 Werten einen Deckel knapp über dem schlimmsten Tag, ξ ≈ −1,3) – dann
  vorsichtig ξ = 0. Wiederkehrwerte für 20, 50, 250 Arbeitstage mit Bootstrap-Spanne.
- **Linien**: gleicher Index für S1, S3, S7, U1, U3 an den Stationen dieses Projekts; Spearman-Korrelation
  der Tageswerte und gemeinsame Tage im obersten Zehntel.
- **Basisrisiko**: Umstieg Ohlsdorf (2 min Umstiegszeit, `aggregieren.umstieg_faelle`): Index = Verspätung
  des S1-Zugs bei Ankunft ≥ 10 min; Schaden = Ohlsdorf ≥ 10 min später verlassen als geplant.

**Erster Stand (38 Arbeitstage bis 18.12.2026)**: 13,9 % der Fahrten lösen aus (90 %: 11,3–16,7 %);
erwarteter Schaden 28,29 € und Prämie 38,04 € je Pendler und Monat. Kumul: Risikokapital 14,6-mal so
hoch wie bei unabhängigen Fahrten, Prämie nur 0,25 € höher (der Erwartungswert dominiert). Basisrisiko
am Umstieg Ohlsdorf: 43 % der Pendler mit ≥ 10 min Verlust bekämen nichts (335 Umstiege, 5 Tage).

## Änderungsprotokoll

| Datum | Version | Änderung |
| --- | --- | --- |
| 21.12.2026 | 1.3 | Parametrische Pendler-Police: Bepreisung, Kumul, Extremtage, Linien, Basisrisiko |
| 21.12.2026 | 1.2 | Verteilung je Abfahrt, faire Quoten, Anschluss-Wahrscheinlichkeit Ohlsdorf, tägliche Quoten-Kontrolle; Nachkalibrierung getestet und verworfen |
| 21.12.2026 | 1.1 | Prognosemodell Version 2 (Gradient Boosting, Spannen und Wahrscheinlichkeiten, tägliches Training) ersetzt die Tabelle auf der Live-Seite |
| 05.11.2026 | 0.9 | Flattern der Schnittstelle erkannt und bereinigt (Endstand Version 4); Poppenbüttel-Teil geprüft; freie Streckenwahl |
| 19.12.2026 | 1.0 | Fahrplanwechsel 13.12.: Startabfahrten aus Zugherkunft, Soll-Minutensprung, Ohlsdorf-Trennung (Endstand 6–8); Umstiegs-Auswertung Ohlsdorf; Live-Seite mit Umstieg |
| 03.11.2026 | 0.8 | Live-Seite mit Kurzfrist-Prognose; Endstand Version 3 (Prognose-Merkmale) |
| 03.11.2026 | 0.7 | Stunden mit > 25 % ohne Echtzeit ausgeschlossen; Alarm im Gesundheits-Check; Ursachenanalyse |
| 02.11.2026 | 0.6 | Rückblick 30 statt 10 Minuten (D1); Analyse fehlender Echtzeit |
| 02.11.2026 | 0.6 | Fahrt-Identität ohne `serviceId` (Endstand v2, neu berechnet); Abfahrten ohne Echtzeit getrennt ausgewiesen |
| 27.10.2026 | 0.5 | D1 neu: letzter Stand inkl. Korrekturen nach der Abfahrt; Endstand-Tabelle; Monatsarchive |
| 27.10.2026 | 0.4 | Hinweis: Frühabfahrten in den Daten nicht sichtbar |
| 26.10.2026 | 0.4 | Erste Echtzeitdaten: Ankünfte nicht verfügbar (D2 angepasst), Minuten-Auflösung, geflügelte Züge |
| 26.10.2026 | 0.3 | Schriftliche Zustimmung der Hochbahn zur statistischen Nutzung liegt vor (keine Methodikänderung) |
| 18.10.2026 | 0.3 | Echtzeit-Erhebung beschrieben (Sammler gebaut, noch ausgeschaltet) |
| 18.10.2026 | 0.2 | Fahrplan-Analysen präzisiert: Tagesverkehr, Betriebspausen, geflügelte Züge, Knoten-Haltestellen, Stichtage, Verschiebungs-Vorschau |
| 18.10.2026 | 0.1 | Erste Fassung: Grundbegriffe, Standardansicht, Fahrplan-Analysen |
