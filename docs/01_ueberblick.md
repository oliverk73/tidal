# 1 Überblick

## Was das Projekt kann

- **Gezeitenvorhersagen** (Hoch-/Niedrigwasser, Kurve, Sonne/Mond) für rund 13 500 Pegel weltweit,
  je Ort eine eigene Seite `/prediction/<slug>` mit Tabelle, SVG-Kurve und gemessenen Pegelwerten
  (IOC, Pegelonline, NOAA), sofern es welche gibt.
- **Gezeitenströme** für rund 8 500 Orte: Kenterzeiten, Max Flood/Ebb, Richtung und Stromrose
  (Ellipse), dazu eine flächige Kartenebene aus TPXO10 mit feinen Regionalmodellen.
- **Wetterkarte** (Leaflet) mit Wind, Druck/Fronten, Niederschlag, Wellen, Meeresströmung,
  Wassertemperatur, Regenradar/Nowcast, Windstau sowie Live-Wetterstationen.
- **Routenplaner für Segelboote**: schnellste Route aus Wind, Wellen, Strom, Tide und Tiefe,
  mit ORC-Polaren (2 683 Klassen) und eigenem VPP für Jollen und Katamarane.
- **Widgets, PWA, Lernseiten** (`/learn/`), Stationsindex und Sitemap für Suchmaschinen.

## Bausteine

```
 Quellen (Ämter, Messreihen,            quellen/<kategorie>/…
 Tafeln, Bücher, Modelle)                     │
          │  Import-/Fit-Skripte (py/)        │ UTide-Fit, Scheitelfit, Übertragung,
          ▼                                   │ Abschrift (ATT, NOAA-Buch …)
 harmonics/**/*.txt  ◄── Prüfung/Aufräumen (health_check, bestand_aufraeumen, …)
          │
          ├──► py/tiden_dienst.py ──► app.py: Seiten, Widget, API     (eigene Rechnung)
          │
          └──► py/tcd_bauen.py ──► /usr/share/xtide/*.tcd             (XTide als Rückfall)
                         └──► build_tide_station_markers.py ──► static/js/leaflet_markers_data.json

 Wetter-/Modellfelder: py/download_*.py, windstau*.py ──► static/<ebene>/ ──► Kartenebenen
 Sammler: GitHub Actions (tidal-sammler) ──► sammler_holen.py (Timer 8 Uhr) ──► quellen/
```

## Ordner

| Ordner | Inhalt |
|---|---|
| `app.py` | Flask-App (Seiten, API) |
| `py/` | Alle Skripte: Import, Fits, Prüfung, Rechnung, Downloads, Routing (`py/alt/` = abgelöste) |
| `harmonics/` | Der Bestand: aktive Harmonics-Dateien in Unterordnern je Quellenart, dazu `backup/` (Sicherungen und Archiv gelöschter Sätze `backup/geloescht/`), `help/` (Prüflisten, Lösch-/Bestätigt-Listen, Berichte), `binary/` (TCD-Zwischenspeicher), `ellipsen/`, `hwnw/` (HW/NW-Modelle), `bore/` |
| `quellen/` | Rohdaten nach Art: `water_levels/`, `tide_tables/`, `tidal_streams/`, `harmonics_sources/`, `ocean_currents/`, `kataloge/`, `literatur/`, `routing/`, `thermik/` |
| `currents/`, `tide_tables/`, `water_levels/` | nur noch relative Symlinks auf `quellen/` (Altpfade; **nicht löschen**, Skripte durchsuchen den Gesamtbaum) |
| `tide_models/` | FES2014/FES2022, TPXO9/10, Ephemeriden (DE421) |
| `static/`, `templates/` | Karte (`static/js/*.js`), Ebenendaten, HTML-Vorlagen |
| `cache/` | Zwischenspeicher der Downloads |
| `docs/` | diese Doku und ältere Recherchen (`.odt`) |
| `_papierkorb/` | aussortierte Dateien mit Liste und Grund; erst nach Olivers OK leeren |
| `e-mail/` | Anfrage-Mails an Ämter, bewusst nicht in Git |

Größe gut 240 GB, überwiegend Rohdaten in `quellen/` und Modelle in `tide_models/`.

## Externe Teile

- **GitHub** `oliverk73/tidal` (dieses Repo, privat) und `oliverk73/tidal-sammler`
  (privat; GitHub Actions sammeln täglich Daten mit kurzem Abruffenster: EA England,
  sjolag.is Island, IMI Connemara, DMI DKSS, Kuwait). Die sjolag-Daten nicht veröffentlichen.
- **systemd-User-Timer** `sammler-holen.timer` (täglich 8 Uhr) holt die gesammelten Daten.
- **XTide** (`tide`, `build_tide_db`) unter `/usr/share/xtide`; Schreiben dorthin per `pkexec`.
- **Sicherung** per `rsync --link-dest` auf die Kingston-SSD
  (`/media/oliver/Kingston XS1000/weather_<datum>`).
- **Zugänge**: Copernicus Marine (`~/.copernicusmarine`), AVISO/FES und weitere; Open-Meteo frei
  mit Kontingent (10 000 Punkte/Tag).
