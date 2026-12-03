# 4 App und Karte

Start: `cd ~/weather && venv/bin/python app.py` → http://127.0.0.1:5000 (Flask, Debug-Modus).
Neue Datendateien liest die Karte sofort, ein Neuladen im Browser genügt. Python-Änderungen an
Modulen wie `tiden_dienst` brauchen einen App-Neustart.

## Seiten

| Route | Inhalt |
|---|---|
| `/` | Karte (`templates/index.html`) |
| `/prediction/<slug>` | Vorhersageseite eines Pegels/Stroms (Tabelle, Kurve, Stromrose, Messwerte, FAQ) |
| `/generate/<station>` | erzeugt die Seite (alter Einstieg) |
| `/stations/`, `/sitemap.xml`, `/robots.txt` | Stationsindex und Suchmaschinen |
| `/learn/`, `/learn/<slug>` | Lernartikel |
| `/widgets`, `/widget/<slug>`, `/widget.js` | einbettbares Gezeiten-Widget |
| `/att_review` | Prüfseite für ATT-Sätze |

## API (für die Karte)

| Route | Zweck |
|---|---|
| `/api/tidal_current` | flächiger Gezeitenstrom für den Kartenausschnitt (TPXO10 + Feinfeld, 10-min-Raster, Cache 1 h) |
| `/api/current_arrows` | Pfeile an den Stromsätzen (beste Quelle je 56-px-Zelle) |
| `/api/ocean_current_info` | Ozeanstrom an einem Punkt |
| `/api/wind_spot_forecast`, `/api/metar`, `/api/station_live`, `/api/pioupiou_*` | Wind: Spotvorhersage, Flughäfen, Live-Stationen |
| `/api/route`, `/api/route_boats` | Routenplaner |
| `/api/widget/*` | Widget-Daten, nächster Ort, Namensauflösung |
| `/strom_rose.svg` | Stromrose (ungecacht, damit der Jetzt-Pfeil stimmt) |

## Bearbeiten auf der Karte (POST)

`/update_coordinates`, `/update_station_name`, `/delete_station`, `/stromname_entscheid`.
Sie schreiben direkt in die Harmonics-Datei (atomar, mit `fsync`), bauen die TCD neu und ändern
`leaflet_markers_data.json`. Funktioniert Verschieben nicht, blockt Firefox die Dialoge →
Tab neu öffnen.

## Kartenebenen

| Ebene | Quelle | Erzeugt von | Daten |
|---|---|---|---|
| Tidenstationen (Marker) | Harmonics-Bestand | `build_tide_station_markers.py` | `static/js/leaflet_markers_data.json` |
| Wind | GFS 10 m | `download_wind_forecast.py` | `static/wind/` |
| Luftdruck, Isobaren, Fronten | GFS | `download_pressure_forecast.py` | `static/pressure/` |
| Niederschlag | GFS | `download_precip_forecast.py` | `static/precip/` |
| Wellen | GFS-Wave + regional | `download_wave_forecast.py`, `download_wave_regional.py` | `static/waves/` |
| Meeresströmung | HYCOM | `download_ocean_currents.py` | `static/ocean_currents/` |
| Gezeitenstrom (+ „Total current“) | TPXO10, Feinfeld, Copernicus GLO12 | `tpxo_strom_karte.py`, `download_ocean_cmems.py` | über API |
| Tide Forecast (Fläche) | FES2022 | `compute_tide_forecast.py` | `static/tides/` |
| Storm Surge / Windstau | STOFS, Copernicus | `windstau*.py` | `static/windstau/` |
| Wassertemperatur | Copernicus OSTIA (Rückfall NOAA OISST) | `download_sst.py` | `static/sst/` |
| Radar / Nowcast | DWD/KNMI, PySTEPS | `compute_radar_nowcast.py` | `static/nowcast/` |
| Weather Stations | DWD, KNMI, MeteoSwiss, GeoSphere, MET Norway, ARPA-Netze, NOAA NDBC/CO-OPS, METAR, Pioupiou, Coastal Monitoring England u. a. | `static/js/wind_stations.js` | `static/wind_stations/` |
| OpenSeaMap | Seezeichen | – | Kacheln |

Grundkarte: OpenFreeMap Positron (Vektor). Die JavaScript-Teile liegen in `static/js/`
(`*_layer.js` je Ebene, `tide_flow_layer.js` für den Gezeitenstrom, `suche.js`, `route_planner.js`).
Wie die Ebenen aktualisiert werden: [AKTUALISIEREN.md](../AKTUALISIEREN.md).

**Thermik-Korrektur:** Für 47 Reviere wird die Windvorhersage an Stationsmessungen korrigiert
(„Forecast with spot correction“), im Mittel −40 % Fehler.

## Routenplaner (Segeln)

Kartenmenü „Route Planner“ → `/api/route` → `py/segel_router.py`.

- **Verfahren:** zeitabhängiger Dijkstra auf einem Gitter (bis 360 Knoten je Achse), 32 Richtungen,
  Zustand Tag + Knoten + Bug; Wendezeit 60 s, Leistung 85 %, Motor wenn Segeln < 3 kn.
- **Boote:** ORC-Polaren (`py/orc_katalog.py`, `segel_polare.py`; 2 683 Klassen), Jollen und
  Katamarane per eigenem VPP (`jollen_polare.py`, geeicht am ILCA 7 und Yardstick).
- **Umwelt:** Wind aus eigenen Läufen (`py/wetter_dwd.py`, Timer alle 3 h: ICON-D2, ICON-EU, MEPS; Mittel D2+MEPS bzw. EU+MEPS, geprüft mit `py/modell_vergleich_segeln.py`), Wellen DWD CWAM/EWAM;
  Open-Meteo nur außerhalb Europas, jenseits 120 h oder bei zu alten Läufen (Kontingent, Cache 30 min). Strom aus
  `tpxo_strom_karte`, Tiefe EMODnet (`segel_tiefe.py`) plus Tide und Windstau (`segel_tide.py`),
  Land aus OSM-Landpolygonen (`segel_land.py`) und Flussflächen hinter der Küstenlinie
  (`segel_fluesse.py`), Verkehrstrennungsgebiete (`segel_tss.py`), Häfen für Nachtstopps
  (`segel_haefen.py`, 32 802 Liegeplätze).
- **Optionen:** Nachtfahrt vermeiden, Mehrtagestörns bis 1 000 km / 168 h, Warten auf Wasser.
- **Testserie:** `py/routing_test.py` (~40 Routen, automatische Prüfung; `--stand YYYYMMDDHH` für festes Wetter).
- Daten unter `quellen/routing/`.
