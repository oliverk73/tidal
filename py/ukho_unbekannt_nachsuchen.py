#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""UKHO-Index V2: Zeilen mit Status 'unbekannt' nachsuchen, nachdem Oliver/Claude am 5.12.2026 das Land in den Namen
geschrieben haben ("Bahia Sholl, Chile"). Der Hauptlauf (py/ukho_index_abgleich.py, 4.12.) hatte sie nicht verortet;
der erste Lauf verlor mitten im Nominatim-Teil das Netz, der zweite lief nur aus dem Cache.

Je Zeile:
  1. Lage aus den Nummernnachbarn desselben Bandes, deren Position die CSV schon kennt (+-40 Nummern).
  2. Name (ohne Land) unscharf im Bestand, <= 400 km von den Nachbarn -> 'name'
  3. Nominatim "Name, Land" mit countrycodes, Treffer an der Kueste (<= 3 km), <= 400 km von den Nachbarn -> 'geo'
     (bei "(?)"-Laendern ohne countrycodes). Cache wie der Hauptlauf (cache/UKHO_index_nominatim.json).
Danach naechster Wasserstands-Satz: <= 5 km gedeckt, 5-15 km nah, > 15 km Luecke.
Schreibt die Zeilen in harmonics/help/ukho_index_v2_abgleich.csv zurueck (Name bleibt), Liste der Aenderungen auf stdout.

Usage: venv/bin/python py/ukho_unbekannt_nachsuchen.py [--schreiben]
"""
import csv
import difflib
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import health_check as H                                           # noqa: E402
import osm_land                                                    # noqa: E402
from ukho_index_abgleich import CACHE, ROOT, kern, km, norm, varianten   # noqa: E402

CSV = os.path.join(ROOT, 'harmonics/help/ukho_index_v2_abgleich.csv')
CC = {'India': 'in', 'Bahrain': 'bh', 'UAE': 'ae', 'Oman': 'om', 'Tanzania': 'tz', 'Mozambique': 'mz', 'Iraq': 'iq',
      'Pakistan': 'pk', 'Seychelles': 'sc', 'Saudi Arabia': 'sa', 'Réunion': 're', 'Kiribati': 'ki', 'Papua New Guinea': 'pg',
      'Vanuatu': 'vu', 'Australia': 'au', 'New Caledonia': 'nc', 'Cook Islands': 'ck', 'Chile': 'cl', 'Ecuador': 'ec',
      'Peru': 'pe', 'Costa Rica': 'cr', 'Panama': 'pa', 'Solomon Islands': 'sb', 'New Zealand': 'nz', 'Antarctica': 'aq',
      'China': 'cn', 'Fiji': 'fj', 'French Polynesia': 'pf', 'Samoa': 'ws', 'Tuvalu': 'tv', 'Marshall Islands': 'mh',
      'USA': 'us,um', 'Colombia': 'co', 'American Samoa': 'as', 'Tonga': 'to'}
MAX_KM = 400.0
# Landesnamen im Bestand, wo sie vom Index-Land abweichen (Bestandstreffer muss im selben Land liegen: "(OUTER)" fand sonst Katar)
LAND_BESTAND = {'UAE': 'United Arab Emirates', 'USA': 'United States', 'Antarctica': 'Antarctica'}


def nr_int(nr):
    m = re.match(r'(\d+)([a-z]?)', nr)
    return int(m.group(1)) + ((ord(m.group(2)) - 96) / 30 if m.group(2) else 0)


def main(argv):
    zeilen = list(csv.DictReader(open(CSV, encoding='utf-8', newline='')))
    felder = list(zeilen[0].keys())
    R = [r for r in H.load_records() if r['lat'] is not None and not r['current']]
    cache = json.load(open(CACHE)) if os.path.exists(CACHE) else {}
    letzte = [0.0]
    laender = {}

    def kueste(la, lo):
        k = (int(la // 1), int(lo // 1))
        if k not in laender:
            laender[k] = osm_land.Land([(la, lo)])
        return laender[k].kueste_km(la, lo, rmax=5)

    def nominatim(q, cc):
        key = 'V2nach|' + q + '|' + (cc or '')
        if key not in cache:
            time.sleep(max(0.0, 1.1 - (time.time() - letzte[0])))
            par = dict(q=q, format='jsonv2', limit=8)
            if cc:
                par['countrycodes'] = cc
            u = 'https://nominatim.openstreetmap.org/search?' + urllib.parse.urlencode(par)
            try:
                cache[key] = json.load(urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'weather-tides/1.0'}), timeout=40))
            except Exception as e:                                # noqa: BLE001
                print('   Nominatim-Fehler %s: %s' % (q, e), flush=True)
                return []
            letzte[0] = time.time()
            if len(cache) % 10 == 0:
                json.dump(cache, open(CACHE, 'w'))
        return cache[key]

    bekannt = [(z['np'], nr_int(z['nr']), (float(z['lat']), float(z['lon']))) for z in zeilen if z['lat']]
    neu = 0
    for z in zeilen:
        if z['status'] != 'unbekannt':
            continue
        teile = z['name'].rsplit(',', 1)
        if len(teile) < 2:
            continue
        ort, land = teile[0].strip(), teile[1].strip()
        unsicher = '(?)' in land
        land = land.replace('(?)', '').strip()
        n = nr_int(z['nr'])
        nb = [p for v, k, p in bekannt if v == z['np'] and abs(k - n) <= 40]
        if not nb:
            print('ohne Nachbarn:', z['nr'], z['name'])
            continue
        med = min(nb, key=lambda q: sum(km(q, p) for p in nb))
        nb = [p for p in nb if km(med, p) <= 1500]
        nahe = lambda p: min(km(p, q) for q in nb) <= MAX_KM              # noqa: E731
        vs = varianten(ort)
        # 2. Bestand
        best = None
        for r in R:
            p = (r['lat'], r['lon'])
            if not nahe(p):
                continue
            if not unsicher and LAND_BESTAND.get(land, land).lower() not in r['name'].lower() \
                    and not (land == 'USA' and 'Minor Outlying' in r['name']):
                continue
            rn = [r['name'].split(',')[0]] + re.findall(r'\(([^)]*)\)', r['name'])
            for v in vs:
                for x in rn:
                    a, b = kern(v), kern(re.sub(r'\(.*?\)', '', x))
                    a2, b2 = norm(v).replace(' ', ''), norm(re.sub(r'\(.*?\)', '', x)).replace(' ', '')
                    s = difflib.SequenceMatcher(None, a, b).ratio() if a and b else 0
                    if len(a2) >= 5 and a2 == b2:
                        s = 1.0
                    if s >= 0.88 and (best is None or s > best[0]):
                        best = (s, r)
        pos = None
        if best:
            pos, methode, treffer = (best[1]['lat'], best[1]['lon']), 'name', best[1]['name']
        else:
            # 3. Nominatim
            cc = None if unsicher else CC.get(land)
            woerter = {w for v in vs for w in kern(v).split() if len(w) >= 3}
            # Hauptname muss im OSM-Namen stehen: "(Fishing Rock)" allein legte Raoul Island nach Taranaki
            haupt = {w for w in kern(vs[0]).split() if len(w) >= 3} if vs else set()
            kand = []
            for v in vs:
                for x in nominatim(v, cc):
                    p = (float(x['lat']), float(x['lon']))
                    osm = set(kern(x['display_name']).split())
                    treff = len(woerter & osm)
                    if not treff or (haupt and not haupt & osm) or not nahe(p) or kueste(*p) > 3.0:
                        continue
                    if treff:
                        kand.append((treff, -min(km(p, q) for q in nb), p, x['display_name'][:120]))
            if kand:
                _, _, pos, treffer = max(kand)
                methode = 'geo'
        if pos is None:
            continue
        d, r = min(((km(pos, (r['lat'], r['lon'])), r) for r in R), key=lambda x: x[0])
        z.update(methode=methode, treffer=treffer, lat='%.4f' % pos[0], lon='%.4f' % pos[1], satz=r['name'],
                 satz_km='%.1f' % d, status='gedeckt' if d <= 5 else ('nah' if d <= 15 else 'luecke'))
        neu += 1
        print('%s %-6s %-45s %-5s %-8s %6.1f km  %s' % (z['np'], z['nr'], z['name'][:45], methode, z['status'], d, r['name'][:60]), flush=True)
    json.dump(cache, open(CACHE, 'w'))
    print('verortet: %d, weiter unbekannt: %d' % (neu, sum(1 for z in zeilen if z['status'] == 'unbekannt')))
    if '--schreiben' in argv:
        with open(CSV, 'w', encoding='utf-8', newline='') as fh:
            w = csv.DictWriter(fh, fieldnames=felder)
            w.writeheader()
            w.writerows(zeilen)
        print('->', os.path.relpath(CSV, ROOT))


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
