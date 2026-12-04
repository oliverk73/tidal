"""Build marker data for the Leaflet map.

Output:
  static/js/leaflet_markers_data.json  — columnar marker data (groups + stations)
  static/js/leaflet_markers.js         — small loader (fetch JSON, build markers
                                          chunked via requestIdleCallback)

The big-payload split is a SEO/perf win: the browser parses JSON ~10x faster
than equivalent JS code, and the loader spreads marker creation across idle
slots so the main thread stays responsive.
"""

import json
import re
import os
import glob
import unicodedata
from collections import OrderedDict, Counter

TCD_DIR = "/usr/share/xtide"
HARMONICS_DIRS = [
    "harmonics/classic",
    "harmonics/att",
    "harmonics/noaa",
    "harmonics/utide",
    "harmonics/ticon",
    "harmonics/bsh",
    "harmonics/ih",
]


TRANSLITERATION = {
    'ä': 'ae', 'ö': 'oe', 'ü': 'ue', 'ß': 'ss',
    'Ä': 'Ae', 'Ö': 'Oe', 'Ü': 'Ue',
    'ø': 'oe', 'Ø': 'Oe', 'å': 'aa', 'Å': 'Aa', 'æ': 'ae', 'Æ': 'Ae',
    'ł': 'l', 'Ł': 'L',
    'ð': 'd', 'Ð': 'D', 'þ': 'th', 'Þ': 'Th',
}


def normalize_filename(name: str) -> str:
    for char, repl in TRANSLITERATION.items():
        name = name.replace(char, repl)
    name = unicodedata.normalize('NFKD', name)
    name = name.encode('ascii', 'ignore').decode('ascii')
    name = re.sub(r"['\\\\/]", "", name)
    name = re.sub(r"[\s,]+", "_", name)
    return name.lower()


def to_slug(name: str) -> str:
    """Convert station name to SEO-friendly slug: 'Douala, Cameroon' → 'douala-cameroon'."""
    slug = name
    for char, repl in TRANSLITERATION.items():
        slug = slug.replace(char, repl)
    slug = unicodedata.normalize('NFKD', slug)
    slug = slug.encode('ascii', 'ignore').decode('ascii')
    slug = re.sub(r"['\\\\/]", "", slug)
    slug = re.sub(r"[^a-zA-Z0-9]+", "-", slug)
    slug = slug.strip("-").lower()
    return slug


def get_stations_from_txt(txt_path):
    """Parse station list directly from a harmonics TXT file.
    Returns list of (name, lat, lon, is_current) tuples."""
    stations = []
    with open(txt_path, 'r', encoding='iso-8859-1') as f:
        lines = f.readlines()

    lat = lon = None
    units = None
    for line in lines:
        line = line.rstrip()
        if line.startswith('# !latitude:'):
            lat = float(line.split(':', 1)[1].strip())
        elif line.startswith('# !longitude:'):
            lon = float(line.split(':', 1)[1].strip())
        elif line.startswith('# !units:'):
            units = line.split(':', 1)[1].strip().lower()
        elif not line.startswith('#') and line.strip() and lat is not None and lon is not None:
            is_current = (units == 'knots' or units == 'knots^2')
            stations.append((line.strip(), lat, lon, is_current))
            lat = lon = None
            units = None
    return stations


def find_txt_for_tcd(tcd_basename):
    txt_name = tcd_basename.replace('.tcd', '.txt')
    project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    for hdir in HARMONICS_DIRS:
        txt_path = os.path.join(project_root, hdir, txt_name)
        if os.path.exists(txt_path):
            return txt_path
    return None


PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

SUPERSEDED_TCDS = {
    'harmonics_utide_currents.tcd',  # split into current_observations + current_tables
}

tcd_files = sorted(glob.glob(os.path.join(TCD_DIR, "*.tcd")))
print(f"Gefunden: {len(tcd_files)} TCD-Dateien in {TCD_DIR}")

all_stations = []
for tcd_file in tcd_files:
    basename = os.path.basename(tcd_file)
    if basename in SUPERSEDED_TCDS:
        continue
    txt_path = find_txt_for_tcd(basename)
    if not txt_path:
        print(f"  {basename}: ÜBERSPRUNGEN (keine TXT-Datei gefunden)")
        continue
    stations = get_stations_from_txt(txt_path)
    for name, lat, lon, is_current in stations:
        all_stations.append((name, lat, lon, basename, is_current))
    print(f"  {basename}: {len(stations)} Stationen")

# Names appearing in multiple TCD files need source suffix in URLs
name_counter = Counter(name for name, _, _, _, _ in all_stations)
duplicate_names = {name for name, count in name_counter.items() if count > 1}

slug_to_names = {}
for name, _, _, _, _ in all_stations:
    slug = to_slug(name)
    slug_to_names.setdefault(slug, set()).add(name)
duplicate_slugs = {slug for slug, names in slug_to_names.items() if len(names) > 1}
for slug in duplicate_slugs:
    duplicate_names.update(slug_to_names[slug])
slug_counter = Counter(to_slug(name) for name, _, _, _, _ in all_stations)
for name, _, _, _, _ in all_stations:
    if slug_counter[to_slug(name)] > 1:
        duplicate_names.add(name)

print(f"Gesamt: {len(all_stations)} Stationen ({len(duplicate_names)} Namen mehrfach/Slug-Kollisionen)")

SOURCE_GROUPS = OrderedDict([
    ('Harmonics DWF 2025', {'color': '#2196F3', 'files': ['harmonics-dwf-20251228-free.tcd']}),
    ('Harmonics DWF 2010', {'color': '#607D8B', 'files': ['harmonics-dwf-20100529-nonfree_mod.tcd']}),
    ('Harmonics DWF 2007', {'color': '#795548', 'files': ['harmonics-dwf-20070318_mod.tcd']}),
    ('Harmonics 2004', {'color': '#4CAF50', 'files': ['harmonics-2004-06-14_mod.tcd']}),
    ('Harmonics 1997', {'color': '#9C27B0', 'files': ['harmonics-1997-05-25_mod.tcd']}),
    ('Harmonics TICON4', {'color': '#FF9800', 'files': ['harmonics_ticon4_worldwide.tcd']}),
    ('Harmonics Lavergne', {'color': '#E91E63', 'files': ['harmonics-pierre-lavergne-v10_mod.tcd']}),  # v9 am 20260916 aufgeloest, letzter Satz nach v10
    ('UTide TC', {'color': '#F44336', 'files': ['harmonics_utide_tidetables.tcd',
                                                'harmonics_utide_current_tables.tcd']}),
    ('UTide SL', {'color': '#E57373', 'files': ['harmonics_utide_observations.tcd',
                                                'harmonics_utide_current_observations.tcd']}),
    ('Harmonics Misc', {'color': '#009688', 'files': ['harmonics_puertos_spain.tcd',
                                                      'harmonics_literature.tcd',
                                                      'harmonics_mascaret_peniche.tcd']}),
    ('Harmonics BSH', {'color': '#212121', 'files': ['harmonics_bsh_germany.tcd']}),
    ('Harmonics IH', {'color': '#006400', 'files': ['harmonics_ih_tabelas.tcd']}),
    ('Harmonics FES2022', {'color': '#CDDC39', 'files': ['harmonics_fes2022.tcd']}),
    ('Harmonics ATT', {'color': '#0D47A1', 'files': ['harmonics_att_np202.tcd',
                                                     'harmonics_att_np202_secondary.tcd',
                                                     'harmonics_att_np203.tcd',
                                                     'harmonics_att_np203_secondary.tcd',
                                                     'harmonics_att_np207.tcd',
                                                     'harmonics_att_np204_secondary.tcd',
                                                     'harmonics_att_np208.tcd',
                                                     'harmonics_att_np208_secondary.tcd',
                                                     'harmonics_att_np160.tcd',
                                                     'harmonics_att_np202_2027.tcd', 'harmonics_att_np205_2027.tcd']}),
    ('Harmonics ATT Currents', {'color': '#0D47A1', 'files': ['harmonics_att_np203_currents.tcd', 'harmonics_att_np205_2027_currents.tcd',
                                                              'harmonics_att_np204_currents.tcd']}),
    ('Harmonics NOAA Currents', {'color': '#00BCD4', 'files': ['harmonics_noaa_currents.tcd',
                                                               'harmonics_noaa_nebenstroeme.tcd']}),
    ('Harmonics NOAA', {'color': '#00BCD4', 'files': ['harmonics_noaa_cptt.tcd',
                                                      'harmonics_noaa_eutt.tcd',
                                                      'harmonics_noaa_amtt.tcd',
                                                      'harmonics_noaa_refs.tcd',
                                                      'harmonics_noaa_censam.tcd',
                                                      'harmonics_noaa_carib.tcd',
                                                      'harmonics_noaa_pacif.tcd']}),
    # Oliver 21.11.2026: NOAA-Nebenorte 5-15 km vom naechsten Satz (py/luecken_amtlich.py --band 5 15), eigene Gruppe
    ('NOAA Nebenorte', {'color': '#5C6BC0', 'files': ['harmonics_noaa_nebenorte.tcd']}),
    # Oliver 18.10.2026: automatisch ans Ufer geholte NOAA-Saetze, bis er sie geprueft hat
    # (py/noaa_land_ans_ufer.py, Liste harmonics/help/noaa_auto_verschoben.csv)
    ('NOAA verschoben (prüfen)', {'color': '#FF00FF', 'files': []}),
    # Oliver 27.10.2026: Stroeme an Engstellen auf Buchminute bzw. an Land, Vorschlag Fahrwassermitte
    # (py/stroemung_fahrwasser.py, Liste harmonics/help/stroemung_position_pruefen.csv) -- nichts verschoben
    ('Strömung Position (prüfen)', {'color': '#FF6F00', 'files': []}),
    # Oliver 29.10.2026: auffaellige ungepruefte NOAA-Buchsaetze (an Land, Name unbekannt, Zeit/Hub
    # gegen gepruefte Nachbarn; py/noaa_restpruefung.py, Punkte >= 3) -- nichts verschoben
    ('NOAA auffällig (prüfen)', {'color': '#8E24AA', 'files': []}),
    # Oliver 30.10.2026: auffaellige, nie angefasste ATT-Saetze (py/att_pruefung.py, Punkte >= 4) -- nichts verschoben
    ('ATT auffällig (prüfen)', {'color': '#00897B', 'files': []}),
    # Oliver 1.11.2026: neue Saetze mit noch ungeprueften Namen/Positionen (harmonics/help/neu_pruefen_*.csv)
    ('Neu (prüfen)', {'color': '#D81B60', 'files': []}),
    # Oliver 15.11.2026: Stromsaetze mit fernem Bezugsort, Vorschlag naechste Landmarke (py/strom_namen_vorort.py --fern,
    # harmonics/help/strom_namen_vorschlag.csv) -- nichts umbenannt, Vorschlag steht hinter dem Namen
    ('Stromname Vorschlag (prüfen)', {'color': '#F9A825', 'files': []}),
    # Oliver 3.11.2026: Dubletten-Probelauf (py/bestand_aufraeumen.py, harmonics/help/aufraeumen_probelauf.csv),
    # beide Saetze jedes Paars -- Namens-/Lagefragen und geschuetzte Faelle
    ('Dublette Namensfrage (prüfen)', {'color': '#1E88E5', 'files': []}),
    ('Dublette geschützt (prüfen)', {'color': '#6D4C41', 'files': []}),
    # Oliver 5.11.2026: Bore-Stationen ohne Wasserstand, nur Ankunftszeit der Flutwelle (py/bore_ereignisse.py)
    ('Tidal bore', {'color': '#E65100', 'files': []}),
])

# Group order: predefined + 'Other' fallback (für nicht zugeordnete Quellen)
GROUP_NAMES = list(SOURCE_GROUPS.keys()) + ['Other']
GROUP_COLOR = {g: SOURCE_GROUPS[g]['color'] for g in SOURCE_GROUPS}
GROUP_COLOR['Other'] = '#999999'
GROUP_INDEX = {g: i for i, g in enumerate(GROUP_NAMES)}


def get_group_for_source(source_file):
    for group_name, info in SOURCE_GROUPS.items():
        if source_file in info['files']:
            return group_name
    # Muster-Fallbacks: neue Quellen einer Familie landen NICHT in 'Other'
    # (verhindert das wiederkehrende "Other"-Problem bei neuen ATT/NOAA-Bänden).
    if source_file.startswith('harmonics_att_'):
        return 'Harmonics ATT Currents' if 'current' in source_file else 'Harmonics ATT'
    if source_file.startswith('harmonics_noaa_'):
        return 'Harmonics NOAA'
    if source_file.startswith('harmonics_utide_'):
        return 'UTide TC' if 'tables' in source_file else 'UTide SL'
    return 'Other'


COUNTRY_BY_SOURCE = {
    'harmonics-dwf-20251228-free.tcd': 'USA',
}


def display_name_for(name, source_file):
    """Append country suffix for sources that lack it."""
    country = COUNTRY_BY_SOURCE.get(source_file)
    if country and not name.endswith(f", {country}"):
        return f"{name}, {country}"
    return name


AUTO_VERSCHOBEN = set()
_av = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'harmonics/help/noaa_auto_verschoben.csv')
if os.path.exists(_av):
    import csv as _csv
    AUTO_VERSCHOBEN = {(os.path.splitext(os.path.basename(z['datei']))[0] + '.tcd', z['name'])
                       for z in _csv.DictReader(open(_av, encoding='utf-8')) if z['aktion'] == 'verschoben'}

STROM_PRUEFEN = set()
_sp = os.path.join(os.path.dirname(_av), 'stroemung_position_pruefen.csv')
if os.path.exists(_sp):
    import csv as _csv
    STROM_PRUEFEN = {(os.path.splitext(os.path.basename(z['datei']))[0] + '.tcd', z['name'])
                     for z in _csv.DictReader(open(_sp, encoding='utf-8'))}

STROMNAME_VORSCHLAG = {}
_sv = os.path.join(os.path.dirname(_av), 'strom_namen_vorschlag.csv')
if os.path.exists(_sv):
    import csv as _csv
    STROMNAME_VORSCHLAG = {(os.path.splitext(z['datei'])[0] + '.tcd', z['name']): z['vorschlag']
                           for z in _csv.DictReader(open(_sv, encoding='utf-8'))}

NEU_PRUEFEN = set()
for _np in sorted(__import__('glob').glob(os.path.join(os.path.dirname(_av), 'neu_pruefen_*.csv'))):
    import csv as _csv
    NEU_PRUEFEN |= {(os.path.splitext(os.path.basename(z['datei']))[0] + '.tcd', z['name'])
                    for z in _csv.DictReader(open(_np, encoding='utf-8'))}

NOAA_AUFFAELLIG = set()
_nr = sorted(__import__('glob').glob(os.path.join(os.path.dirname(_av), 'noaa_restpruefung_*.csv')))
if _nr:
    import csv as _csv
    NOAA_AUFFAELLIG = {(os.path.splitext(z['datei'])[0] + '.tcd', z['name'])
                       for z in _csv.DictReader(open(_nr[-1], encoding='utf-8')) if int(z['punkte']) >= 3}

ATT_AUFFAELLIG = set()
_ap = sorted(__import__('glob').glob(os.path.join(os.path.dirname(_av), 'att_pruefung_*.csv')))
if _ap:
    import csv as _csv
    ATT_AUFFAELLIG = {(os.path.splitext(z['datei'])[0] + '.tcd', z['name'])
                      for z in _csv.DictReader(open(_ap[-1], encoding='utf-8')) if int(z['punkte']) >= 4}

DUBL_NAME, DUBL_SCHUTZ = set(), set()
_dp = os.path.join(os.path.dirname(_av), 'aufraeumen_probelauf.csv')
if os.path.exists(_dp):
    import csv as _csv
    for z in _csv.DictReader(open(_dp, encoding='utf-8')):
        ziel = (DUBL_NAME if z['regel'].endswith((':name', ':lage')) else
                DUBL_SCHUTZ if z['regel'].endswith(':geschuetzt') else None)
        if ziel is not None:
            for d, n in ((z['datei'], z['name']), (z['bleibt_datei'], z['bleibt'])):
                # Probelauf fuehrt Kurznamen ("dwf-20251228-free"), TCD heisst "harmonics-dwf-20251228-free.tcd"
                d = os.path.splitext(os.path.basename(d))[0]
                for k in (d, 'harmonics_' + d, 'harmonics-' + d):
                    ziel.add((k + '.tcd', n))

# Build columnar JSON payload
station_rows = []
for name, lat, lon, source_file, is_current in all_stations:
    display_name_raw = display_name_for(name, source_file)
    slug = to_slug(display_name_raw)
    needs_source = name in duplicate_names
    group_name = get_group_for_source(source_file)
    if (source_file, name) in STROMNAME_VORSCHLAG:          # Vorrang: konkrete Namensfrage (auch bei neuen Saetzen)
        group_name = 'Stromname Vorschlag (prüfen)'
    elif (source_file, name) in NEU_PRUEFEN:
        group_name = 'Neu (prüfen)'
    elif (source_file, name) in AUTO_VERSCHOBEN:
        group_name = 'NOAA verschoben (prüfen)'
    elif (source_file, name) in STROM_PRUEFEN:
        group_name = 'Strömung Position (prüfen)'
    elif (source_file, name) in NOAA_AUFFAELLIG:
        group_name = 'NOAA auffällig (prüfen)'
    elif (source_file, name) in ATT_AUFFAELLIG:
        group_name = 'ATT auffällig (prüfen)'
    elif (source_file, name) in DUBL_NAME:
        group_name = 'Dublette Namensfrage (prüfen)'
    elif (source_file, name) in DUBL_SCHUTZ:
        group_name = 'Dublette geschützt (prüfen)'
    group_idx = GROUP_INDEX[group_name]
    # Round coords to ~5m precision (5 decimals) — saves bytes vs full precision
    if group_name == 'Stromname Vorschlag (prüfen)':     # Slug bleibt am echten Namen
        display_name_raw = '%s  →  %s' % (display_name_raw, STROMNAME_VORSCHLAG[(source_file, name)])
    station_rows.append([
        display_name_raw,
        round(lat, 5),
        round(lon, 5),
        source_file,
        group_idx,
        1 if is_current else 0,
        slug,
        1 if needs_source else 0,
        name,  # original name (key for stationCoords/stationSources globals)
    ])

# Bore-Stationen (harmonics/bore/*.json): eigene Quelle 'bore', die App zeigt dafuer die Bore-Seite
for _f in sorted(glob.glob(os.path.join(PROJECT_ROOT, 'harmonics', 'bore', '*.json'))):
    _b = json.load(open(_f, encoding='utf-8'))
    if 'code' not in _b:                 # korrekturen.json
        continue
    station_rows.append([_b['name'], round(_b['lat'], 5), round(_b['lon'], 5), 'bore', GROUP_INDEX['Tidal bore'],
                         0, to_slug(_b['name']), 0, _b['name']])

payload = {
    "version": 1,
    "groups": [{"name": g, "color": GROUP_COLOR[g]} for g in GROUP_NAMES],
    "stations": station_rows,
}

json_path = os.path.join(PROJECT_ROOT, "static", "js", "leaflet_markers_data.json")
os.makedirs(os.path.dirname(json_path), exist_ok=True)
# Erst Zwischendatei, dann atomar umbenennen: sonst liest der Flask-Reloader (app.py, debug)
# eine halb geschriebene Datei und stuerzt ab (24.11.2026, JSONDecodeError beim Neustart).
_tmp = json_path + ".tmp"
with open(_tmp, "w", encoding="utf-8") as f:
    json.dump(payload, f, ensure_ascii=False, separators=(",", ":"))
os.replace(_tmp, json_path)

# Loader JS (small, static — does the heavy lifting client-side, chunked)
LOADER_JS = r"""// Auto-generated by py/build_tide_station_markers.py — do not edit by hand.
// Loads marker data from /static/js/leaflet_markers_data.json and builds
// markers in idle-time batches so the main thread stays responsive.
(function () {
  var DATA_URL = '/static/js/leaflet_markers_data.json?v=' + (window.MARKERS_VERSION || '');
  var BATCH_SIZE = 500;

  function start() {
    fetch(DATA_URL)
      .then(function (r) { return r.json(); })
      .then(buildAll)
      .catch(function (err) { console.error('Marker load failed:', err); });
  }

  function tideSvg(color) {
    return '<svg width="18" height="18" viewBox="0 0 18 18" xmlns="http://www.w3.org/2000/svg">' +
      '<line x1="9" y1="2" x2="9" y2="16" stroke="' + color + '" stroke-width="3" stroke-linecap="round"/>' +
      '<polyline points="5,5 9,2 13,5" fill="none" stroke="' + color + '" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/>' +
      '<polyline points="5,13 9,16 13,13" fill="none" stroke="' + color + '" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/>' +
      '</svg>';
  }
  function currentSvg(color) {
    return '<svg width="18" height="18" viewBox="0 0 18 18" xmlns="http://www.w3.org/2000/svg">' +
      '<line x1="2" y1="9" x2="16" y2="9" stroke="' + color + '" stroke-width="3" stroke-linecap="round"/>' +
      '<polyline points="5,5 2,9 5,13" fill="none" stroke="' + color + '" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/>' +
      '<polyline points="13,5 16,9 13,13" fill="none" stroke="' + color + '" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/>' +
      '</svg>';
  }
  function makeIcon(html) {
    return L.divIcon({ html: html, className: '', iconSize: [18, 18], iconAnchor: [9, 9], popupAnchor: [0, -9] });
  }

  function popupContent(layer) {
    var d = layer.options.sd;
    var ll = layer._preSpiderfyLatlng || layer.getLatLng();
    return '<b>' + d.n + '</b><br>' +
      '<a href="' + d.u + '">🌊 Show prediction</a><br>' +
      '<a href="#" onclick="enableDrag(this); return false;">📍 Correct position</a> ' +
      '<a href="#" onclick="setCoordinatesManual(this); return false;">📍 Enter coordinates</a><br>' +
      '<a href="#" onclick="renameStation(this); return false;">✏️ Rename</a> ' +
      '<a href="#" onclick="deleteStation(this); return false;">🗑️ Delete</a><br>' +
      (d.n.indexOf(' \u2192 ') >= 0 ? '<span class="vorschlag-knoepfe">Vorschlag: ' +
        '<a href="#" onclick="renameStation(this, \'ja\'); return false;">✅ Yes</a> ' +
        '<a href="#" onclick="vorschlagNein(this); return false;">❌ No</a></span><br>' : '') +
      '<small>📄 ' + d.s + '</small><br>' +
      // echte Position zum Kopieren, auch im aufgefaecherten Cluster (Spiderfy verschiebt den Marker)
      '<small>📌 <span style="user-select:all">' + ll.lat.toFixed(4) + ', ' + ll.lng.toFixed(4) + '</span></small>';
  }

  function buildAll(data) {
    var groups = data.groups;
    var stations = data.stations;
    // Fuer die Suche (static/js/suche.js): alle Saetze, auch gleichnamige.
    window.stationRows = stations;
    window.stationGroups = groups;

    // Pre-build one icon per (groupIdx, isCurrent). Shared by all markers.
    var tideIcons = [], currentIcons = [];
    for (var gi = 0; gi < groups.length; gi++) {
      tideIcons.push(makeIcon(tideSvg(groups[gi].color)));
      currentIcons.push(makeIcon(currentSvg(groups[gi].color)));
    }

    // Globals expected by templates/index.html and other scripts.
    window.stationCoords = {};
    window.stationSources = {};
    window.grp_all_tide = L.markerClusterGroup();
    window.grp_all_current = L.markerClusterGroup();
    window.markers = L.featureGroup();
    // Per-group marker arrays (used by the layer control toggle).
    var srcMarkers = []; // srcMarkers[groupIdx] = { tide: [], current: [] }
    var tideCounts = [], currentCounts = [];
    for (var i = 0; i < groups.length; i++) {
      srcMarkers.push({ tide: [], current: [] });
      tideCounts.push(0);
      currentCounts.push(0);
    }

    var idx = 0;
    var total = stations.length;

    function step(deadline) {
      var end = Math.min(idx + BATCH_SIZE, total);
      for (; idx < end; idx++) {
        var s = stations[idx];
        // [displayName, lat, lon, source, groupIdx, isCurrent, slug, needsSource, origName]
        var displayName = s[0], lat = s[1], lon = s[2], source = s[3];
        var gi = s[4], isCurrent = s[5] === 1, slug = s[6], needsSource = s[7] === 1, origName = s[8];

        var url = needsSource
          ? '/prediction/' + slug + '?source=' + source
          : '/prediction/' + slug;

        var icon = isCurrent ? currentIcons[gi] : tideIcons[gi];
        var m = L.marker([lat, lon], {
          icon: icon,
          title: displayName,
          alt: displayName,
          keyboard: true,
          sd: { n: displayName, u: url, s: source }
        });
        m.bindPopup(popupContent);

        if (isCurrent) {
          window.grp_all_current.addLayer(m);
          srcMarkers[gi].current.push(m);
          currentCounts[gi]++;
        } else {
          window.grp_all_tide.addLayer(m);
          srcMarkers[gi].tide.push(m);
          tideCounts[gi]++;
        }
        window.stationCoords[origName] = [lat, lon];
        window.stationSources[origName] = source;
        // Also key by display name (search/stationNames use the ", USA"-suffixed
        // display name, while origName may lack the country suffix) so the
        // "show on map" button resolves coords for those stations too.
        if (displayName !== origName) {
          window.stationCoords[displayName] = [lat, lon];
          window.stationSources[displayName] = source;
        }
      }

      if (idx < total) {
        scheduleNext(step);
      } else {
        finalize(groups, srcMarkers, tideCounts, currentCounts);
      }
    }

    scheduleNext(step);
  }

  function scheduleNext(fn) {
    if (window.requestIdleCallback) {
      requestIdleCallback(fn, { timeout: 500 });
    } else {
      setTimeout(fn, 0);
    }
  }

  function finalize(groups, srcMarkers, tideCounts, currentCounts) {
    if (typeof map === 'undefined') {
      // Map not yet initialized — defer.
      setTimeout(function () { finalize(groups, srcMarkers, tideCounts, currentCounts); }, 50);
      return;
    }

    map.addLayer(grp_all_tide);
    markers.addLayer(grp_all_tide);
    map.addLayer(grp_all_current);
    markers.addLayer(grp_all_current);

    var tideTotal = 0, currentTotal = 0;
    for (var i = 0; i < groups.length; i++) {
      tideTotal += tideCounts[i];
      currentTotal += currentCounts[i];
    }

    var tideGroups = [], currentGroups = [];
    for (var j = 0; j < groups.length; j++) {
      if (tideCounts[j] > 0) {
        tideGroups.push({
          name: groups[j].name, count: tideCounts[j], color: groups[j].color,
          markers: srcMarkers[j].tide, cluster: grp_all_tide
        });
      }
      if (currentCounts[j] > 0) {
        currentGroups.push({
          name: groups[j].name, count: currentCounts[j], color: groups[j].color,
          markers: srcMarkers[j].current, cluster: grp_all_current
        });
      }
    }

    addStationControl(tideGroups, currentGroups, tideTotal, currentTotal);

    if (!localStorage.getItem('mapView')) {
      try { map.fitBounds(markers.getBounds()); } catch (e) { /* empty */ }
    }
  }

  function addStationControl(tideGroups, currentGroups, tideTotal, currentTotal) {
    var tideHeaderSvg = '<svg width="16" height="16" viewBox="0 0 18 18" style="vertical-align:middle;margin-right:4px;"><line x1="9" y1="2" x2="9" y2="16" stroke="#333" stroke-width="3" stroke-linecap="round"/><polyline points="5,5 9,2 13,5" fill="none" stroke="#333" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/><polyline points="5,13 9,16 13,13" fill="none" stroke="#333" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/></svg>';
    var currentHeaderSvg = '<svg width="16" height="16" viewBox="0 0 18 18" style="vertical-align:middle;margin-right:4px;"><line x1="2" y1="9" x2="16" y2="9" stroke="#333" stroke-width="3" stroke-linecap="round"/><polyline points="5,5 2,9 5,13" fill="none" stroke="#333" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/><polyline points="13,5 16,9 13,13" fill="none" stroke="#333" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/></svg>';

    function dot(color) {
      return '<span style="display:inline-block;width:10px;height:10px;border-radius:50%;background:' + color + ';margin-right:5px;vertical-align:middle;border:1px solid #fff;"></span>';
    }

    function buildSection(masterLabel, masterSvg, groups, idPrefix) {
      // min-height + padding give a >=36px tap target on mobile without
      // visually enlarging the checkbox; aria-label provides an
      // accessible name for screen readers.
      var html = '<label style="display:flex;align-items:center;cursor:pointer;font-weight:bold;margin-bottom:2px;min-height:32px;padding:2px 0;">' +
        '<input type="checkbox" data-master="' + idPrefix + '" checked aria-label="Toggle all ' + idPrefix + ' stations" style="margin-right:6px;width:18px;height:18px;">' +
        masterSvg + ' ' + masterLabel + '</label>';
      for (var i = 0; i < groups.length; i++) {
        var g = groups[i];
        var groupLabel = g.name + ' (' + g.count + ')';
        html += '<label style="display:flex;align-items:center;cursor:pointer;margin-left:22px;margin-bottom:1px;min-height:32px;padding:2px 0;">' +
          '<input type="checkbox" data-group="' + idPrefix + '-' + i + '" checked aria-label="Toggle ' + groupLabel + '" style="margin-right:5px;width:18px;height:18px;">' +
          dot(g.color) + groupLabel + '</label>';
      }
      return html;
    }

    function toggleGroup(g, on) {
      var arr = g.markers, cl = g.cluster;
      for (var j = 0; j < arr.length; j++) {
        if (on) cl.addLayer(arr[j]);
        else cl.removeLayer(arr[j]);
      }
    }

    function setupMaster(root, idPrefix, groups) {
      var master = root.querySelector('[data-master="' + idPrefix + '"]');
      if (!master) return;
      var subs = [];
      for (var i = 0; i < groups.length; i++) {
        subs.push(root.querySelector('[data-group="' + idPrefix + '-' + i + '"]'));
      }
      master.addEventListener('change', function () {
        var on = this.checked;
        for (var i = 0; i < groups.length; i++) {
          subs[i].checked = on;
          toggleGroup(groups[i], on);
        }
      });
      for (var i = 0; i < groups.length; i++) {
        (function (idx) {
          subs[idx].addEventListener('change', function () {
            toggleGroup(groups[idx], this.checked);
            var allOn = true, allOff = true;
            for (var j = 0; j < subs.length; j++) {
              if (subs[j].checked) allOff = false;
              else allOn = false;
            }
            master.checked = allOn;
            master.indeterminate = !allOn && !allOff;
          });
        })(i);
      }
    }

    var tideHtml = buildSection('All (' + tideTotal + ')', tideHeaderSvg, tideGroups, 'tide');
    var currentHtml = buildSection('All (' + currentTotal + ')', currentHeaderSvg, currentGroups, 'current');

    // Primaer: zwei getrennte Panels "Tide Stations" / "Current Stations" (templates/index.html).
    var tideBody = document.getElementById('tide-stations-body');
    var currentBody = document.getElementById('current-stations-body');
    if (tideBody && currentBody) {
      tideBody.innerHTML = tideHtml;
      currentBody.innerHTML = currentHtml;
      setupMaster(tideBody, 'tide', tideGroups);
      setupMaster(currentBody, 'current', currentGroups);
      var tc = document.getElementById('tide-stations-count');
      if (tc) tc.textContent = '(' + tideTotal + ')';
      var cc = document.getElementById('current-stations-count');
      if (cc) cc.textContent = '(' + currentTotal + ')';
      return;
    }

    // Fallback: eine Box unten rechts, falls die Panels fehlen.
    var html = tideHtml + '<div style="border-top:1px solid rgba(0,0,0,0.15);margin:5px 0;"></div>' + currentHtml;
    var StationControl = L.Control.extend({
      options: { position: 'bottomright' },
      onAdd: function () {
        var div = L.DomUtil.create('div', 'leaflet-bar');
        div.style.cssText = 'background:rgba(255,255,255,0.25);backdrop-filter:blur(4px);-webkit-backdrop-filter:blur(4px);padding:8px 10px;font-size:13px;font-family:sans-serif;cursor:default;border-radius:6px;box-shadow:0 2px 6px rgba(0,0,0,.2);max-height:60vh;overflow-y:auto;';
        L.DomEvent.disableClickPropagation(div);
        L.DomEvent.disableScrollPropagation(div);
        div.innerHTML = html;
        setupMaster(div, 'tide', tideGroups);
        setupMaster(div, 'current', currentGroups);
        return div;
      }
    });
    new StationControl().addTo(map);
  }

  // Entry point — wait until the map is set up, then start.
  if (typeof map !== 'undefined') {
    start();
  } else if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', start);
  } else {
    start();
  }
})();
"""

loader_path = os.path.join(PROJECT_ROOT, "static", "js", "leaflet_markers.js")
with open(loader_path, "w", encoding="utf-8") as f:
    f.write(LOADER_JS)

json_size = os.path.getsize(json_path)
loader_size = os.path.getsize(loader_path)
print(f"Fertig:")
print(f"  {len(all_stations)} Stationen")
print(f"  {json_path}  ({json_size/1024:.1f} KiB)")
print(f"  {loader_path}  ({loader_size/1024:.1f} KiB)")
