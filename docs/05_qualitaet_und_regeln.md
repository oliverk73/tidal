# 5 Qualität und Regeln

Diese Regeln stammen aus über einem Jahr Bestandspflege. Fast jede steht für einen Fehler, der
einmal tatsächlich passiert ist. Ausführliche Fallnotizen liegen in Claudes Projektgedächtnis und in
`harmonics/help/`.

## Güte messen

- **Gemessen schlägt gerechnet:** Die Güte eines Satzes zeigt sich nur an einer unabhängigen
  Messreihe. Ein Fit gegen eine Vorhersagetafel misst die Tafel, nicht die Wirklichkeit.
- **Gegenprobe gegen die eigene Reihe** muss 0 min Zeitversatz zeigen; sonst stimmt die Zeitbasis
  der Reihe nicht (Stundenmittel stempeln 30 min zu früh, Geräteuhren laufen falsch, IOC-Zeitstempel
  einzelner Pegel sind verschoben).
- **Jahresfits** brauchen SA/SSA, T2/R2 nach Rayleigh-Regel; Reihen unter 6 Monaten koppeln K2/P1
  an S2/K1.
- **Tagestiden** per Scheitelfit, nicht per Kosinus-Fit (der verliert M2).
- **FES ist ein Zeuge, kein Richter:** an offenen Küsten gut, in Buchten, Flüssen und Inselwelten
  schlecht. Dort sind Nachbarsätze die besseren Zeugen. Ein Abstand zu FES allein ist kein Löschgrund.
- **Landesquellen sind nicht unfehlbar**, ebenso wenig die Bücher (NOAA-Buch, ATT Part II):
  Zeitfehler von 20–60 min kamen vor. Entschieden wird regional (≤ 200 km), nicht über den
  Gruppenschnitt.

## Zeit und Zone

- Häufigster Fehlertyp: falscher Meridian bzw. fehlende Zonendifferenz (Fehler = Meridian × 60 min).
  TICON/CMEMS-Sätze haben UTC-Phasen; NOAA-Übertragungen über Zonengrenzen brauchen die Differenz.
- **Zeitprüfung über den Wasserweg:** Erlaubt sind 20 min + 2 min je km Umweg
  (Wasserweg minus Luftlinie).
- NOAA Table 2 legt **einen** Zeitversatz auf beide Bänder; Übertragungen erben die Tagestiden des
  oft fernen Bezugshafens.

## Dubletten

- Dublette heißt: ähnliche Kurve **und** schlechterer Rang. Es gibt keinen festen Mindestabstand.
- Eigene Pegel mit anderem Namen oder Ort sind keine Dubletten.
- Gleichnamige Bezugsorte verwechseln: Punta Gorda (Florida) ist nicht Punta Gorda (Belize).
- Beim Archivieren den besseren Namen bzw. die Namensteile in den bleibenden Satz übernehmen.
- Bei gleichwertigen Sätzen weicht ATT dem Altbestand (rechtliche Lage, Regel R4).

## Namen

- Ortsnamen in der **Landessprache**, so wie Einheimische sie nennen und wie man sie in Google Maps
  findet. Offensichtliches (Tippfehler, Schreibvarianten, GeoNames-Hauptname) selbst entscheiden.
- Format `Ort, Region, Land`. Die Region ist die amtliche Provinz bzw. das Föderationssubjekt
  (aus OSM/Nominatim, nicht Natural Earth).
- **Klammer-Regel:** Das Suchwort steht vor der Klammer, die Klammer gibt nur Kontext.
- Keine internen Codes im Namen (die gehören in den Satzkopf).
- Stromnamen nach der nächsten Landmarke oder Passage, nicht nach einem fernen Ort.
  „Tidenstation“ heißt immer Wasserstand, nie Strom.

## Positionen

- Unklare Position → Oliver fragen. Das nächste Wasser ist nicht automatisch der Hafen.
- Ungenaue Positionen nicht ans Ufer schieben; ob ein Satz binnen oder offen liegt, zeigt die Tide.
- Positionen an Land findet die Landmaske, aber ein Flusstest kann die Antwort umkehren.
- Strompositionen gehören genau an die Engstelle.
- Rasterpositionen (Buchwert auf volle Bogenminuten) sind ein Hinweis auf alte Abschriften.

## Arbeitsweise

- Löschen nur dokumentiert und rückholbar (Kapitel 2). Bei Abweichungen zwischen Kopien erst den
  Zeitstempel prüfen, nie blind überschreiben.
- Neue Sätze in die Prüfliste `harmonics/help/neu_pruefen_<datum>.csv`.
- Lückensätze: Handels-, Industrie- und Fährhäfen vor Orten. Aufwendige Suche nur bei
  signifikanter Tide, nicht in Mikrotide-Gebieten.
- Nordkorea nur bei groben Fehlern.
- Prüfwerkzeuge: `health_check.py` (Sperrliste, Struktur, Nachbarn, Namensgleiche),
  `region_vergleich.py`, `land_nachpruefung.py`, `bestand_aufraeumen.py` (Regeln mit Freigabedatum,
  sonst nur Probelauf), `flutrichtung_pruefen.py`.
