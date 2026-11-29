# 6 Werkzeuge

In `py/` liegen rund 900 Skripte. Die meisten sind Einmal-Importe einer Quelle (`add_*`,
`generate_*_harmonics`, `*_eintragen`, `download_*`). Hier stehen die, die immer wieder gebraucht
werden. Aufruf grundsätzlich aus `~/weather` mit `venv/bin/python py/<skript>.py`; fast alle
schreiben nur mit `--schreiben` und zeigen sonst einen Probelauf.

## Bestand bauen und ausliefern

| Skript | Aufgabe |
|---|---|
| `tcd_bauen.py` | veraltete TCDs bauen, nach `/usr/share/xtide` liefern, Marker und HW/NW-Modelle nachziehen |
| `build_tide_station_markers.py` | Kartenmarker `static/js/leaflet_markers_data.json` |
| `hwnw_alle.py` | HW/NW-Modelle (deutsche Nordsee) neu eichen |
| `sicher_schreiben.py` | Harmonics-Dateien in ISO-8859-1 schreiben (Vorsicht, siehe Kapitel 2) |

## Prüfen

| Skript | Aufgabe |
|---|---|
| `health_check.py` | Sperrliste, Struktur, Nachbarn, Namensgleiche, Konstituenten; Ausnahmen in `harmonics/help/geprueft.csv` |
| `region_vergleich.py` | Dubletten, Plausibilität, Positionen, Namen einer Region |
| `land_nachpruefung.py` | ein Land gegen FES2022: Kurve, Dubletten, Ausreißer |
| `messreihe_qualitaet.py` | Sätze gegen die Pegelreihen im Haus messen |
| `noaa_widerspruch_messreihen.py` | strittige NOAA-Fälle mit Pegelreihen entscheiden |
| `dubletten_zeugen.py`, `*_zeugen.py` | Zeugenabgleich zwischen Quellen |
| `flutrichtung_pruefen.py` | Flood/Ebb-Richtung der Stromsätze |
| `tiden_vergleich.py` | eigene Rechnung gegen XTide über den ganzen Bestand |

## Aufräumen und Rückholen

| Skript | Aufgabe |
|---|---|
| `bestand_aufraeumen.py` | Dubletten nach freigegebenen Regeln R1–R4 archivieren |
| `saetze_loeschen.py` | Sätze nach Löschliste (CSV mit Begründung) archivieren |
| `satz_zurueckholen.py` | archivierten Satz aus `harmonics/backup/geloescht/` zurückholen |
| `umbenennungen_nachziehen.py` | Olivers Umbenennungen in Hilfstabellen nachziehen (Vorsicht: Werkzeug verwechselte gleiche Fingerabdrücke) |

## Neue Sätze erzeugen

| Skript | Aufgabe |
|---|---|
| `scheitelfit.py` | Konstanten aus HW/NW-Zeiten und -Höhen |
| `stroemung_kopplung_lauf.py` | Stromfits aus kurzen Reihen mit K2/P1-Kopplung |
| `strom_ellipsen_eigen.py`, `noaa_strom_ellipsen_laden.py` | Strom-Ellipsen |
| `fes_neu_geeicht.py`, `fes_ersatz_*.py` | FES2022-Lückensätze, geeicht an nahen Mess-/Amtssätzen |
| `ea_messfit.py` | Fits auf gesammelte EA-Reihen |
| `tpxo.py`, `fes2022_strom.py` | Modellabfragen TPXO und FES |

## Namen und Positionen

| Skript | Aufgabe |
|---|---|
| `provinz_ergaenzen.py` | Region aus OSM/Nominatim |
| `stromnamen.py`, `stromnamen_kontext.py`, `osm_strom_landmarken.py` | Namensvorschläge für Ströme nach Landmarken |

## Daten holen

| Skript | Aufgabe |
|---|---|
| `sammler_holen.py` | GitHub-Sammler mit lokalen Daten vereinigen (Timer 8 Uhr) |
| `download_*.py` (Wetter) | Kartenebenen, siehe [AKTUALISIEREN.md](../AKTUALISIEREN.md) |
| `windstau*.py` | Windstau-Pegel und Kartenebene |
| `download_ioc_*.py` | IOC-Pegelreihen je Land |
| `thermik_korrektur.py`, `thermik_pruefung.py` | Windkorrektur je Revier |

## Routing

`segel_router.py` (Kern), `segel_polare.py`, `orc_katalog.py`, `jollen_polare.py`, `segel_land.py`,
`segel_fluesse.py`, `segel_tiefe.py`, `segel_tide.py`, `segel_tss.py`, `segel_haefen.py`,
`segel_kanaele.py`, `segel_sperr.py`.
