# 2 Der Harmonics-Bestand

Herzstück des Projekts sind die Textdateien `harmonics/**/harmonics*.txt` im XTide-Format.
Sie sind die einzige Wahrheit: Seiten, Widget, Karte und TCDs werden daraus erzeugt.
Aktiv ist jede `.txt` unter `harmonics/` außer in `backup/`, `classic_original/`, `template/`,
`help/` und `binary/` (`py/health_check.py: active_files()`).

## Format eines Satzes

Jede Datei beginnt mit dem Kopf: Konstituentenzahl (175), Winkelgeschwindigkeiten,
Gleichgewichtsargumente und Knotenfaktoren je Jahr. Danach folgen die Sätze:

```
# Kommentarzeilen: source, Quelle, Fitzeitraum, Hinweise …
Ortsname, Region, Land                 ← Name (Regeln siehe 05_qualitaet_und_regeln.md)
-1:00 :Europe/Berlin                   ← Meridian + Zeitzone  (an dieser Zeile erkennt der Code einen Satz)
1.234 meters                           ← Z0 und Einheit (bei Strömen: knots)
M2 1.0230 123.45                       ← je Konstituente Amplitude und Phase κ
…
```

Phasen sind auf den angegebenen Meridian bezogen (`G = κ − ω·Meridian`). Viele Fehler im Bestand
waren Meridian-/Zonenfehler; daher die Prüfregeln in Kapitel 5.

Dateien sind **ISO-8859-1** (XTide/libtcd). Geschrieben wird über `py/sicher_schreiben.py`.
Vorsicht: Steht irgendwo ein Zeichen außerhalb ISO-8859-1 (z. B. chinesische Schrift in einer
Notiz), entakzentuiert `schreiben()` die **ganze Datei** (Réunion → Reunion). Vorher
`text.encode('iso-8859-1')` prüfen und nach dem Schreiben den `diff` ansehen.
Die Umstellung auf UTF-8 kommt erst ganz am Schluss.

## Dateien nach Quellenart (Stand 29.11.2026)

| Ordner | Inhalt | Sätze |
|---|---|---|
| `utide/` | eigene UTide-Fits: Messreihen (`observations`, `current_observations`), Fits auf amtliche Tafeln (`tidetables`, `current_tables`, `big_srgi`, `pushidrosal_tables` …), FES2022-Lückensätze (`fes2022`) | ~10 600 |
| `noaa/` | NOAA-Bezugsorte und Übertragungen (Table 2: `nebenorte`, `nebenstroeme`), Tafelbücher `amtt/cptt/eutt/pacif`, `currents` | ~3 500 |
| `att/` | Admiralty Tide Tables: Part III-Konstanten (`np20x`), Part II-Nebenhäfen (`*_secondary`), Ströme, NP160 | ~1 850 |
| `classic/` | XTide-Altbestand 1997/2004, DWF-Sammlung 2025 (`dwf-20251228-free`), Lavergne, Literatur, Puertos del Estado | ~5 550 |
| `ticon/` | TICON-4 Messkonstanten | ~470 |
| `bsh/`, `ih/` | BSH Deutschland, IH Portugal (Tabelas de Marés) | ~145 |

Gesamt rund 22 000 Sätze, davon etwa 13 500 Wasserstand und 8 500 Strömung.
Achtung: In `harmonics-dwf-20251228-free.txt` stehen NOAA-Stationen in Fuß, nicht in Metern.

## Rangfolge der Quellen

Am selben Ort bleibt der bessere Satz (`py/bestand_aufraeumen.py`):

| Rang | Art | Beispiele |
|---|---|---|
| 0 | Messung | eigene UTide-Fits auf Pegelreihen, NOAA CO-OPS, TICON, Puertos del Estado |
| 1 | amtlich | kontinuierliche amtliche Vorhersagen (NMDIS, SHOM, CHS …), JMA-Tafeln, ATT Part III, Lavergne |
| 2 | Altbestand | XTide-Sammlungen 1997 und 2004 |
| 3 | Tafel-Fit | Fits auf Hoch-/Niedrigwassertafeln |
| 4 | Übertragung | NOAA Table 2, ATT Part II |
| 5 | Modell | FES2022 |

Das ist die grobe Ordnung, keine Garantie: Landesquellen lagen mehrfach falsch, Übertragungen
werden nach gemessenem Fehler gewählt (Kapitel 5).

## Wie Sätze entstehen

| Weg | Wann | Werkzeug (Beispiele) |
|---|---|---|
| UTide-Fit auf Messreihe | Pegel-/Stromreihe ≥ 1 Jahr ideal; kurze Reihen mit K2/P1-Kopplung | `utide_*`, `stroemung_kopplung_lauf.py`, `strom_ellipsen_eigen.py` |
| Fit auf Vorhersagetafel | stündliche amtliche Tafeln | diverse `*_tafel*.py`; RMS gegen Tafel ist keine Güte |
| Scheitelfit | nur HW/NW-Zeiten und -Höhen vorhanden (auch Tagestiden) | `py/scheitelfit.py` (rechnet mit `xtide_modell.py`) |
| Übertragung | Nebenhafen mit Zeit-/Höhendifferenzen | NOAA Table 2, ATT Part II, eigene Übertragungen (Wasserweg-Regel) |
| Abschrift | gedruckte Konstanten (ATT Part III, NOAA-Buch, Literatur) | `add_np203_*.py`, `att_*.py` |
| Modell | Lücken ohne bessere Quelle (Häfen vor Orten) | `fes2022`, TPXO nur als Zeuge |

Jeder neue oder umbenannte Satz kommt in `harmonics/help/neu_pruefen_<datum>.csv`.

## Ändern, Löschen, Zurückholen

- **Löschen** nur über Listen (`py/saetze_loeschen.py <liste.csv> [--schreiben]`) oder die
  freigegebenen Regeln in `py/bestand_aufraeumen.py`. Jeder gelöschte Satz landet mit Grund in
  `harmonics/backup/geloescht/<datei>`, `py/satz_zurueckholen.py` holt ihn zurück.
- **Namen/Positionen** ändert Oliver meist auf der Karte (Verschieben/Umbenennen in der App).
  Die App schreibt direkt in die Textdatei, baut die TCD und die Markerdatei.
  Gesperrte Positionen: `harmonics/help/positions_locked.csv`.
- **Vor jedem Schreiben** die Datei frisch lesen; Oliver ändert parallel über die Karte.
  Seine Änderungen werden in einem eigenen Commit vor dem eigenen mitcommittet.

## TCD-Bau und Auslieferung

```
venv/bin/python py/tcd_bauen.py            # nur veraltete TCDs
venv/bin/python py/tcd_bauen.py --pruefen  # nur anzeigen
venv/bin/python py/tcd_bauen.py --alle     # alles neu
```

- Veraltet = TCD fehlt, ist älter als die Textdatei oder hat eine andere Satzzahl.
- `build_tide_db` hängt an eine vorhandene TCD an, deshalb wird das Ziel vorher gelöscht.
- Gebaut wird nach `harmonics/binary/`, ausgeliefert nach `/usr/share/xtide` (per `pkexec`).
- Danach laufen `build_tide_station_markers.py` (Kartenmarker) und `hwnw_alle.py veraltet`.
- libtcd-Grenzen: Notizzeilen über ~255 Zeichen lassen Sätze verschwinden; die Datum-Tabelle
  ist voll (keine neuen Datum-Namen je Pegel).
