# 3 Tiden- und Stromrechnung

Seit dem 3.11.2026 rechnet die App selbst statt XTide aufzurufen. XTide bleibt als Rückfall.

## Modell

Wie XTide, je Kalenderjahr:

    h(t) = Z0 + Σ A_k · f_k(Jahr) · cos(E_k(Jahr) + ω_k · s − G_k),   G = κ − ω · Meridian

`s` = Stunden seit Jahresbeginn (UT), `f` Knotenfaktor, `E` Gleichgewichtsargument; beide aus dem
Kopf der Harmonics-Datei. Ereignisse (HW/NW, Max Flood/Ebb, Kenterung) = Nullstellen der Ableitung
bzw. von v(t), im 1-min-Raster gesucht und mit `brentq` auf < 1 s verfeinert.

Nachgebaute XTide-Eigenheiten: ±1 h Überblendung der Jahrestabellen am Jahreswechsel; Ereigniszeiten
sind bei XTide nur auf ~1 min genau.

Abgleich über den ganzen Bestand (Stufe 1): 34 754 von 34 784 Ereignissen gleich (±1 min/±1 cm);
der Rest sind entartete Doppelscheitel unter 1 cm.

## Module

| Modul | Aufgabe |
|---|---|
| `py/xtide_modell.py` | das Modell, Kopf lesen (auch für Scheitelfits) |
| `py/tiden_rechnung.py` | Kurve und Ereignisse eines Satzes |
| `py/tiden_vergleich.py` | Gesamtvergleich gegen `tide` → `harmonics/help/tiden_vergleich_<datum>.csv` |
| `py/tiden_dienst.py` | Schnittstelle für `app.py`: `svg()`, `info()`, `text()`; lädt Dateien bei Änderung neu |
| `py/tiden_grafik.py` | SVG-Kurve, Nachbau von XTide `Graph.cc`/`SVGGraph.cc` |
| `py/astro.py` | Sonne/Mond aus DE421 (Skyfield) |
| `py/strom_ellipsen.py` | Stromvektor, Ellipse, Stromrose (`/strom_rose.svg`) |

`TIDEN_RECHNUNG=xtide` erzwingt den alten Weg. Änderungen an `tiden_dienst` wirken erst nach
App-Neustart.

**Zeitzone:** Sätze mit `:UTC` zeigen die Ortszeit der Position. Auf See gilt die Zone der
nächsten Küste (Ringsuche bis ~300 km), nicht `Etc/GMT`.

## Strom-Ellipsen (Stufe 3)

Ein Stromsatz in XTide kennt nur die Hauptachse (Flood positiv). Für Richtung und Stromrose gibt
es die Ellipsen:

- NOAA: `py/noaa_strom_ellipsen_laden.py` (2 788 Sätze aus mdapi `harcon.json`)
- eigene Fits: `py/strom_ellipsen_eigen.py` aus den u/v-Rohreihen → `harmonics/ellipsen/eigen.json`
- Tafel-/Atlasströme (SHOM, HK-TSPS, CHS, CHM) ebenfalls als Ellipsen
- Nebenachse liegt +90° (im Uhrzeigersinn) zur Hauptachse
- Flutrichtung prüfen: `py/flutrichtung_pruefen.py` (UTide legt die Achse in 0–180° und
  vertauschte so mehrfach Flood und Ebb)

## HW/NW-Modelle (Stufe 4)

Für die deutschen Nordseepegel (`py/hwnw_alle.py`): Scheitel aus langen Minutenreihen
(Pegelonline/HPA), Eichung 2015–2024 bzw. 2021–2024 (nach der Elbvertiefung), Prüfung am Jahr 2025.
Je HW und NW gewinnt die beste Variante: harmonischer Satz, Satz + Ungleichheiten
(`hwnw_ungleichheiten.py`) oder Mondbasis (`hwnw_mondbasis.py`). Eine eigene Variante nur,
wenn sie mindestens 1 min besser ist. Ablage `harmonics/hwnw/*.json`.

## Weitere Rechenteile

- **Bore** (Gezeitenwellen in Flüssen): `py/bore_ereignisse.py`, Seite aus `templates/bore_template.html`
- **Windstau**: Pegelkurven aus NOAA STOFS und Copernicus (Ostsee, Mittelmeer, Schwarzes Meer;
  Nordsee per Modelltide-Abzug), `py/windstau*.py`
- **Flächige Gezeitenströme**: `py/tpxo_strom_karte.py` (TPXO10, 11 Tiden), dazu das Feinfeld
  `py/strom_feinfeld.py` (SSW-RS, AUSTEn, SHOM-/BSH-Atlanten) mit weichen Rändern zwischen den
  Modellen. FES2022-Ströme sind das beste Einzelmodell; der Wechsel des Grundfelds wartet auf die
  Lizenzklärung.
