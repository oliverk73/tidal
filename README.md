# Tide & Currents – Gezeiten, Strömungen und Wetter für Segler

Eigenes Projekt (seit August 2025) für Gezeiten- und Strömungsvorhersagen weltweit, eine
Wetterkarte und einen Routenplaner für Segelboote. Läuft lokal als Flask-App
(`venv/bin/python app.py`, dann http://127.0.0.1:5000).

**Stand 29.11.2026:** rund 22 000 harmonische Sätze (Pegel und Strömungen) in 45 Dateien,
etwa 900 Skripte in `py/`, gut 2 400 Commits.

## Dokumentation

| Datei | Inhalt |
|---|---|
| [docs/01_ueberblick.md](docs/01_ueberblick.md) | Was das Projekt kann, Bausteine, Datenfluss, Ordner |
| [docs/02_harmonics_bestand.md](docs/02_harmonics_bestand.md) | Die Harmonics-Dateien: Format, Quellen, Rangfolge, TCD-Bau |
| [docs/03_tidenrechnung.md](docs/03_tidenrechnung.md) | Eigene Tiden- und Stromrechnung (statt XTide), HW/NW-Modelle, Strom-Ellipsen |
| [docs/04_app_und_karte.md](docs/04_app_und_karte.md) | Flask-App, Seiten, API, Kartenebenen, Routenplaner |
| [docs/05_qualitaet_und_regeln.md](docs/05_qualitaet_und_regeln.md) | Prüfregeln und Lehren aus der Bestandspflege |
| [docs/06_werkzeuge.md](docs/06_werkzeuge.md) | Die wichtigsten Skripte nach Aufgabe |
| [AKTUALISIEREN.md](AKTUALISIEREN.md) | Betrieb: welche Daten wie aktualisiert werden |

Die Notizen in `harmonics/help/*.md`, `currents/*.md` und `docs/*.odt` sind Einzelrecherchen;
die Dateien hier sind der Gesamtüberblick.
