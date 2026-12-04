#!/usr/bin/env python3
"""NP202 Ausgabe 2027, Part III (harmonische Konstanten), gegen den Bestand.

Abschrift: harmonics/help/np202_2027_part3.tsv (804 Haefen, am Scan gelesen). Positionen
aus Part II derselben Ausgabe (np202_2027_part2.tsv, gleiche Nummer), sonst aus Part II
2015 (np202_part2_stationen.tsv), sonst ueber '# att_number:' eines Bestandssatzes.

Je Hafen alle Gezeitensaetze bis RADIUS_KM (M2, S2, K1, O1 in UTC-Phase), wie np160_zeugen.py.
Ausgabe: harmonics/help/np202_2027_zeugen_<datum>.csv (eine Zeile je Paar, Luecken mit luecke=1).

    venv/bin/python py/np202_2027_zeugen.py [--radius 3]
"""
import cmath
import csv
import math
import os
import sys
from datetime import date

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from health_check import load_records, km, ROOT, SPEED  # noqa: E402
from fes_kuestentyp import fes_dazu  # noqa: E402
from np160_zeugen import nr_norm, zone_stunden, zahl, att_nummern, rang, vergleich, KONST  # noqa: E402

HELP = os.path.join(ROOT, 'harmonics', 'help')
BAND = sys.argv[sys.argv.index('--band') + 1] if '--band' in sys.argv else 'np202'   # np202 | np205
P3 = os.path.join(HELP, f'{BAND}_2027_part3.tsv')
SAISON = os.path.join(HELP, f'{BAND}_2027_seasonal.tsv')
P2 = os.path.join(HELP, f'{BAND}_2027_part2.tsv')
P2_2015 = os.path.join(HELP, 'np202_part2_stationen.tsv') if BAND == 'np202' else None
# Part-III-Haefen ohne Part-II-Zeile (Position von Hand, nur fuer die Zeugensuche)
HAND = {'np205': {'4844': (-4.67, 106.63, 'Hand Widuri Oilfield (Java Sea)'),
                  '6983': (18.77, 105.77, 'Hand Cua Hoi (Song Lam)')}}


def grad(s):
    """'62 15' bzw. '-6 31' -> Dezimalgrad."""
    t = s.split()
    v = -1 if t[0].startswith('-') else 1
    return v * (abs(int(t[0])) + int(t[1]) / 60.0)


def saison_v():
    """v-Werte (Spalte im Buch nur als Jahresgang): Mittel der 12 Monate je (nr, Spalte)."""
    aus = {}
    for r in csv.DictReader(open(SAISON), delimiter='\t'):
        b = r['bemerkung']
        groesse = r.get('groesse', '')
        if groesse in ('m2h', 'm2g', 's2h', 's2g') and r['von'] == r['bis']:
            w = [float(r[m]) for m in ('jan1', 'feb1', 'mar1', 'apr1', 'may1', 'jun1', 'jul1', 'aug1',
                                         'sep1', 'oct1', 'nov1', 'dec1')]
            if groesse.endswith('g'):
                aus[(nr_norm(r['von']), groesse)] = math.degrees(cmath.phase(sum(cmath.rect(1, math.radians(x)) for x in w))) % 360
            else:
                aus[(nr_norm(r['von']), groesse)] = sum(w) / 12
            continue
        if r['von'] == r['bis'] and (b.startswith('M2 H') or b.startswith('M2 g')):
            w = [float(r[m]) for m in ('jan1', 'feb1', 'mar1', 'apr1', 'may1', 'jun1', 'jul1', 'aug1',
                                         'sep1', 'oct1', 'nov1', 'dec1')]
            if b.startswith('M2 g'):        # Phasen zirkular mitteln
                aus[(nr_norm(r['von']), 'm2g')] = math.degrees(cmath.phase(sum(cmath.rect(1, math.radians(x))
                                                                               for x in w))) % 360
            else:
                aus[(nr_norm(r['von']), 'm2h')] = sum(w) / 12
    return aus


def buch():
    vw = saison_v()
    aus = []
    for r in csv.DictReader(open(P3), delimiter='\t'):
        n = nr_norm(r['nr'])
        h = zone_stunden(r['zone'] if r['zone'] != 'UT' else '0')
        z = {}
        for c in KONST:
            gk, hk = c.lower() + 'g', c.lower() + 'h'
            a = zahl(r[hk]) if r[hk] not in ('', 'v') else vw.get((n, hk))
            g = zahl(r[gk]) if r[gk] not in ('', 'v') else vw.get((n, gk))
            if a is None:
                z[c] = None
                continue
            if g is None:
                g = 0.0
            z[c] = cmath.rect(a, -math.radians((g - SPEED[c] * h) % 360))
        aus.append(dict(r, z=z, nrn=n, buchseite=r['seite']))
    return aus


def positionen():
    pos = dict(HAND.get(BAND, {}))
    for r in (csv.DictReader((z for z in open(P2_2015) if not z.startswith('#')), delimiter='\t',
                            fieldnames=['nr', 'name', 'lat', 'lon']) if P2_2015 else []):
        try:
            pos[nr_norm(r['nr'])] = (grad(r['lat']), grad(r['lon']), 'Part II 2015 ' + r['name'])
        except (ValueError, IndexError, AttributeError):
            pass
    for r in csv.DictReader(open(P2), delimiter='\t'):     # 2027 hat Vorrang
        try:
            pos[nr_norm(r['nr'])] = (grad(r['lat']), grad(r['lon']), 'Part II 2027 ' + r['name'])
        except (ValueError, IndexError):
            pass
    return pos


def abw(za, zb):
    """Summe der Vektorabstaende M2+S2+K1+O1 in m (nur wo za einen Wert hat)."""
    return sum(abs(za[c] - zb[c]) for c in KONST if za.get(c) is not None and zb.get(c) is not None)


def main(argv):
    radius = float(argv[argv.index('--radius') + 1]) if '--radius' in argv else 3.0
    bk = buch()
    pos = positionen()
    recs = [r for r in load_records() if not r['current'] and r['lat'] is not None]
    att = att_nummern(recs)
    zeilen, ohne, mit = [], [], []
    for b in bk:
        p = pos.get(b['nrn'])
        if p is None and b['nrn'] in att:
            s = att[b['nrn']][0]
            p = (s['lat'], s['lon'], 'att_number ' + s['name'])
        if p is None:
            ohne.append(b)
            continue
        b['lat'], b['lon'], b['pq'] = p
        mit.append(b)
    fes_dazu(mit)                                  # einmal fuer alle: netCDF je Tide nur einmal lesen
    for b in mit:
        lat, lon, quelle = b['lat'], b['lon'], b['pq']
        nah = [(d, r) for d, r in ((km({'lat': lat, 'lon': lon}, r), r) for r in recs) if d <= radius]
        for r in att.get(b['nrn'], []):
            if all(r is not x for _, x in nah):
                nah.append((km({'lat': lat, 'lon': lon}, r), r))
        nah.sort(key=lambda x: x[0])
        basis = dict(nr=b['nr'], name=b['name'], seite=b['seite'], zone=b['zone'], marke=b['marke'],
                     lat=round(lat, 4), lon=round(lon, 4), pos_quelle=quelle)
        fz = b['fes_rec']['z']
        basis.update(fes_ersatz_km=round(b['fes_ersatz_km'], 1), fes_buch_m=round(abw(b['z'], fz), 3),
                     tot_buch=round(sum(abs(b['z'][c]) for c in KONST if b['z'][c] is not None), 3))
        if not nah:
            zeilen.append(dict(basis, luecke=1))
            continue
        for d, r in nah:
            v, vek = vergleich(b, r)
            z = dict(basis, fes_satz_m=round(abw(r['z'], fz), 3), buch_satz_m=round(abw(b['z'], r['z']), 3),
                     satz=r['name'], datei=r['file'], rang=rang(r['file']), km=round(d, 2),
                     gleiche_att=int(r.get('att') == b['nrn']), luecke=0,
                     vektorfehler=round(vek, 3) if vek is not None else '')
            for c in KONST:
                ab, ar, dg = v[c]
                z[c + '_buch'] = '' if ab is None else round(ab, 3)
                z[c + '_satz'] = '' if ar is None else round(ar, 3)
                z[c + '_dg'] = '' if dg is None else round(dg, 1)
            zeilen.append(z)
    aus = os.path.join(HELP, '%s_2027_zeugen_%s.csv' % (BAND, date.today().strftime('%Y%m%d')))
    felder = list(dict.fromkeys(k for z in zeilen for k in z))
    with open(aus, 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=felder)
        w.writeheader()
        w.writerows(zeilen)
    print('Part-III-Haefen %d, ohne Position %d, Paare %d, Luecken %d' % (
        len(bk), len(ohne), sum(1 for z in zeilen if not z['luecke']), sum(1 for z in zeilen if z['luecke'])))
    if ohne:
        print('ohne Position:', ', '.join('%s %s' % (b['nr'], b['name']) for b in ohne))
    print('->', os.path.relpath(aus, ROOT))


if __name__ == '__main__':
    main(sys.argv[1:])
