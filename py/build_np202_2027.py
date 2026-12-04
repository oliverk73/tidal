#!/usr/bin/env python3
"""NP202 Ausgabe 2027, Part III -> harmonics/att/harmonics_att_np202_2027.txt

Nur Saetze, die der Zeugenabgleich (py/np202_2027_zeugen.py, harmonics/help/np202_2027_zeugen_20261203.csv)
als Gewinn belegt:
  * LUECKE: kein Gezeitensatz bis 3 km und der naechste deutlich weiter oder an anderer Stelle; Buch gegen
    FES2022 hoechstens 30 % (oder 6 cm) Vektorabstand M2/S2/K1/O1. Mikrotide der Ostsee nicht (zu klein),
    Virgin Gorda / Jost Van Dyke nicht (Buchwerte passen nicht zu den Nachbarn), Matamoros und Prudhoe
    Dock 1 nicht (Buchposition an Land), New Orleans nicht (Flusspegel, Tide nur bei Niedrigwasser).
  * ERSATZ_UEB: NP202-Part-II-Uebertragung (Ausgabe 2015) oder Part-III-Satz 2015 gleicher ATT-Nummer, fuer
    die 2027 eigene harmonische Konstanten druckt, und das Buch liegt gegen FES2022 mindestens 10 % naeher
    als der alte Satz (und FES taugt dort: Buchabstand < halbe Buchsumme). Die Uebertragungen tragen K1/O1
    des fernen Bezugshafens (Reykjavik, Narvik, Helgoland ...). Kola-Kueste (K1/O1 im Buch um 180 Grad
    gedreht, FES widerspricht) faellt damit von selbst heraus. Name und Position des alten Satzes bleiben.
  * ERSATZ_MESS: Oranjestad (IOC-Drucksensor, Amplituden 1/10 von Buch und FES bei gleichen Phasen).
Simplified Harmonic Method wie build_np160.py: M2/S2/K1/O1 aus dem Buch, N2/K2 inferiert, P1 = 0.33*K1,
M4/M6 aus den S.W.-Korrekturen; danach mit --fes FES2022-Nebentiden am Ort (Buch-M4/M6 bleiben).

    venv/bin/python py/build_np202_2027.py [--band np205] [--schreiben]
    venv/bin/python py/build_np202_2027.py [--band np205] --fes [--schreiben]
"""
import csv
import textwrap
import datetime as dt
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_np203_scs as B                                          # noqa: E402
import health_check as H                                             # noqa: E402
from np160_zeugen import nr_norm                                     # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HELP = os.path.join(ROOT, 'harmonics', 'help')
BAND = sys.argv[sys.argv.index('--band') + 1] if '--band' in sys.argv else 'np202'   # np202 | np205
BANDNAME = BAND.upper()
TSV = os.path.join(HELP, f'{BAND}_2027_part3.tsv')
ZEUGEN = os.path.join(HELP, {'np202': 'np202_2027_zeugen_20261203.csv',
                             'np205': 'np205_2027_zeugen_20261204.csv',
                             'np206': 'np206_2027_zeugen_20261204.csv'}[BAND])
OUT = os.path.join(ROOT, 'harmonics', 'att', f'harmonics_att_{BAND}_2027.txt')
ALT_DATEIEN = {'np202': ('harmonics/att/harmonics_att_np202_secondary.txt', 'harmonics/att/harmonics_att_np202.txt'),
               'np205': ('harmonics/att/harmonics_att_np203_scs.txt',
                         'harmonics/att/harmonics_att_np203_scs_secondary.txt'),
               'np206': ('harmonics/att/harmonics_att_np204_secondary.txt',)}[BAND]
ALT_AUSGABE = {'np202': 'NP202 Ausgabe 2015', 'np205': 'NP203 aeltere Ausgabe', 'np206': 'NP204 aeltere Ausgabe'}[BAND]
# Ersatz trotz Regel nicht: FES taugt dort nicht als Schiedsrichter (Amur-Liman, Buch 46 % gegen FES)
ERSATZ_NICHT = {'np206': {'8187'}}.get(BAND, set())

# nr -> (Name, Land, IANA-Zone, Begruendung); Position aus Part II 2027 (Bogenminuten), auf Wasser geprueft
LUECKE = {
    '2372a': ('Malmok Bay, Aruba', 'Aruba', 'America/Aruba', 'NW-Spitze Arubas, Oranjestad 9 km'),
    '2372b': ('Savaneta, Aruba', 'Aruba', 'America/Aruba', 'SE-Kueste Arubas, Oranjestad 15 km'),
    '2446b': ('Rodney Bay Marina (Gros Islet), Saint Lucia', 'Saint Lucia', 'America/St_Lucia', 'Castries 9 km'),
    '2457a': ('Oranjestad, Sint Eustatius', 'Caribbean Netherlands', 'America/Kralendijk',
              'Insel ohne Satz, Basseterre (St. Kitts) 35 km'),
    '2457b': ('Fort Bay, Saba', 'Caribbean Netherlands', 'America/Kralendijk', 'Insel ohne Satz, naechster 53 km'),
    '2457c': ('Great Bay (Philipsburg), Sint Maarten', 'Sint Maarten', 'America/Lower_Princes',
              'Suedkueste, Pointe Arago (frz. Seite) 10 km'),
    '2472a': ('La Romana, Dominican Republic', 'Dominican Republic', 'America/Santo_Domingo',
              'Hafen, Punta Cana 61 km'),
    '2498a': ('Newlands (Barcadere), Grand Cayman, Cayman Islands', 'Cayman Islands', 'America/Cayman',
              'North Sound, George Town 9 km'),
    '2498c': ('West End (Little Cayman), Cayman Islands', 'Cayman Islands', 'America/Cayman',
              'Insel ohne Satz, naechster 111 km'),
    '2499': ('West End (Cayman Brac), Cayman Islands', 'Cayman Islands', 'America/Cayman',
             'Insel ohne Satz, naechster 135 km'),
    '2499a': ('East End (Cayman Brac), Cayman Islands', 'Cayman Islands', 'America/Cayman',
              'Insel ohne Satz, naechster 147 km'),
    '2556a': ('Ocean Cay (Basin), Bahamas', 'Bahamas', 'America/Nassau', 'Hafenbecken, North Cat Cay 17 km'),
    '2567a': ('North Channel, Bermuda', 'Bermuda', 'Atlantic/Bermuda', 'Nordzufahrt, Ireland Island 11 km'),
    '2571': ('Somerset Bridge, Bermuda', 'Bermuda', 'Atlantic/Bermuda', 'Ely\'s Harbour, Ireland Island 5 km'),
    '2426a': ('Dangriga, Belize', 'Belize', 'America/Belize', 'Stadt an der Kueste, Carrie Bow Cay (FES) 22 km'),
    '2427': ('Buzzard Shoals (off Belize City), Belize', 'Belize', 'America/Belize', 'Belize City 25 km'),
}
# Buchposition (ganze Bogenminuten) liegt an Land -> Wasser vor dem Hafen/der Kueste des genannten Ortes
POS = {
    '2372a': (12.5960, -70.0545),    # vor Malmok Beach
    '2372b': (12.4420, -69.9420),    # vor Savaneta (Suedkueste, innerhalb des Riffs)
    '2446b': (14.0850, -60.9600),    # Rodney Bay vor der Marina-Einfahrt
    '2457a': (17.4800, -62.9900),    # Reede Oranjestad (Gallows Bay)
    '2457b': (17.6130, -63.2500),    # Fort Bay Hafen
    '2472a': (18.4050, -68.9600),    # Muendung Rio Dulce / Hafen La Romana
    '2498a': (19.3200, -81.3000),    # North Sound vor Newlands
    '2498c': (19.6600, -80.1120),    # West End Little Cayman (Reede)
    '2499': (19.6920, -79.8900),     # West End Cayman Brac (Reede)
    '2426a': (16.9650, -88.2120),    # vor Dangriga (Stann Creek)
}
# Messsatz mit belegtem Fehler -> Buchsatz gleicher Position und gleichen Namens
ERSATZ_MESS = {
    '2372': ('harmonics/utide/harmonics_utide_observations.txt', 'Oranjestad, Aruba',
             'IOC-Drucksensor (oran/prs): M2 0,004 m und K1 0,009 m, Buch und FES2022 0,04 und 0,09 m bei '
             'gleichen Phasen -> Amplituden um Faktor 10 zu klein (Einheit).'),
}
if BAND == 'np205':
    # 4.12.: 56 Buchorte ohne Satz bis 3 km; fast alle haben einen gleichnamigen Satz 3-25 km weiter (meist
    # BIG-SRGI-Fits, gegen FES naeher als das Buch). Echte Luecken nur offshore Widuri und Moutong (Tomini-Bucht).
    LUECKE = {
        '4844': ('Widuri Oilfield (Java Sea), Lampung, Indonesia', 'Indonesia', 'Asia/Jakarta',
                 'Oelfeld vor SO-Sumatra, naechster Satz 91 km; Buch gegen FES2022 7 %'),
        '5317': ('Moutong, Sulawesi Tengah, Indonesia', 'Indonesia', 'Asia/Makassar',
                 'Tomini-Bucht, naechster Satz 83 km (Malala, andere Kueste); Buch gegen FES2022 21 %'),
    }
    POS = {
        '4844': (-4.6700, 106.6300),     # nur Part III (keine Part-II-Zeile), Lage des Feldes
        '5317': (0.4550, 121.2330),      # vor Moutong (Buchposition 0 28 N / 121 14 E an Land)
    }
    ERSATZ_MESS = {}
if BAND == 'np206':
    # 4.12.: 99 Buchorte ohne Satz bis 3 km; fast alle Rundung der Bogenminuten neben gleichnamigen Saetzen
    # (Pearl Harbor: Buchbreite 22 21 ist Druckfehler fuer 21 21, dort 3 Saetze). Echte Luecken: Inseln und
    # Kaps ohne Satz bis 20 km mit Buch gegen FES2022 hoechstens 30 %, dazu zwei Seamounts im offenen Pazifik.
    LUECKE = {
        '7047': ('Denglou Jiao (Jiaowei), Guangdong, China', 'China', 'Asia/Shanghai',
                 'Westspitze der Leizhou-Halbinsel (Qiongzhou-Strasse West), naechster Satz 21 km; Buch gegen FES2022 27 %'),
        '7241': ('Nanjiushan (Jiushan Liedao), Zhejiang, China', 'China', 'Asia/Shanghai',
                 'Inselgruppe vor Xiangshan, naechster Satz 35 km; Buch gegen FES2022 23 %'),
        '7248': ('Xiazhi Dao, Zhejiang, China', 'China', 'Asia/Shanghai',
                 'Insel im Zhoushan-Archipel, naechster Satz 21 km; Buch gegen FES2022 17 %'),
        '8629': ('Surveyor Seamount (Gulf of Alaska), Alaska', 'United States', 'America/Anchorage',
                 'offener Golf von Alaska, naechster Satz 394 km; Buch gegen FES2022 2 % (ML inferiert)'),
        '9225': ('Cobb Seamount (NE Pacific), Washington', 'United States', 'America/Los_Angeles',
                 'offener Pazifik vor Washington, naechster Satz 345 km; Buch gegen FES2022 5 % (ML inferiert)'),
    }
    POS = {
        '7241': (29.4333, 122.1975),     # Buchposition 29 26 N / 122 12 E auf der Insel -> naechstes Wasser (0,2 km)
        '7248': (29.7308, 122.2858),     # Buchposition 29 44 N / 122 17 E auf der Insel -> naechstes Wasser (0,4 km)
    }
    ERSATZ_MESS = {}


def zahl(s):
    try:
        return float(s)
    except (ValueError, TypeError):
        return None


def konstanten(r):
    con = {}
    for k in ('M2', 'S2', 'K1', 'O1'):
        a, g = zahl(r[k.lower() + 'h']), zahl(r[k.lower() + 'g'])
        if a is not None and a > 0 and g is not None:
            con[k] = (a, g)
    for k, gk, hk, n in (('M4', 'f4', 'F4', 2), ('M6', 'f6', 'F6', 3)):
        f, F = zahl(r[gk]), zahl(r[hk])
        if f is not None and F is not None and 'M2' in con:
            con[k] = (round(F * con['M2'][0] ** n, 4), round((n * con['M2'][1] + f) % 360, 2))
    if 'M2' in con and 'S2' in con:
        con['N2'], con['K2'] = B.inferenz(con['M2'], con['S2'])
    if 'K1' in con:
        con['P1'] = (0.33 * con['K1'][0], con['K1'][1])
    return con


def meridian(zone):
    if zone in ('UT', '0', ''):
        return '+00:00'
    return f'{-int(zone[:3]):+03d}:{zone[3:]}'


def ersatz_uebertragungen():
    """Aus dem Zeugenabgleich: alte ATT-Saetze gleicher Nummer, gegen FES klar schwaecher als das Buch 2027."""
    aus = {}
    for z in csv.DictReader(open(ZEUGEN)):
        if z['luecke'] != '0' or z['gleiche_att'] != '1' or z['datei'] not in ALT_DATEIEN \
                or float(z['buch_satz_m']) <= 0.02:
            continue
        fb, fs, tot = float(z['fes_buch_m']), float(z['fes_satz_m']), float(z['tot_buch'])
        if fb <= 0.9 * fs and fb < 0.5 * tot and nr_norm(z['nr']) not in ERSATZ_NICHT:
            aus[nr_norm(z['nr'])] = (z['datei'], z['satz'], fb, fs)
    return aus


def p2_positionen():
    pos = {}
    def g(t):
        t = t.split()
        return (-1 if t[0].startswith('-') else 1) * (abs(int(t[0])) + int(t[1]) / 60.0)
    for r in csv.DictReader(open(os.path.join(HELP, f'{BAND}_2027_part2.tsv')), delimiter='\t'):
        try:
            pos[nr_norm(r['nr'])] = (g(r['lat']), g(r['lon']))
        except (ValueError, IndexError):
            pass
    return pos


def main(argv):
    schreiben = '--schreiben' in argv
    heute = dt.date.today().strftime('%Y%m%d')
    HEADER, ORDER = B.kopf()
    buch = {nr_norm(r['nr']): r for r in csv.DictReader(open(TSV), delimiter='\t')}
    pos = p2_positionen()
    recs = H.load_records()
    alt = {(r['file'], r['name']): r for r in recs}
    ueb = ersatz_uebertragungen()
    from osm_land import Land
    land_osm = Land([POS.get(n) or pos[n] for n in LUECKE])
    bloecke, loesch, neu = [], [], []
    arbeit = ([(n, 'luecke') for n in LUECKE] + [(n, 'mess') for n in ERSATZ_MESS]
              + [(n, 'ueb') for n in sorted(ueb)])
    for nr, art in arbeit:
        r = buch[nr]
        if art == 'luecke':
            name, land, tz, grund = LUECKE[nr]
            lat, lon = POS.get(nr) or pos[nr]
            if nr in POS and nr in pos:
                grund += f'; Buchposition {pos[nr][0]:.4f}/{pos[nr][1]:.4f} liegt an Land, gesetzt auf Wasser vor dem Ort'
            if land_osm.ist_land(lat, lon):
                print('  AN LAND, uebersprungen:', nr, name, lat, lon)
                continue
            grund = f'Luecke: {grund}. Position nach {BANDNAME} Part II 2027 (Bogenminuten).'
            neu.append(name)
        else:
            datei, name, *rest = (ERSATZ_MESS[nr] if art == 'mess' else ueb[nr])
            a = alt.get((datei, name))
            if a is None:                      # schon archiviert (frueherer Lauf)
                print('  nicht mehr im Bestand:', nr, name)
                continue
            lat, lon = a['lat'], a['lon']
            land = name.split(',')[-1].strip()
            zeilen = open(os.path.join(ROOT, datei), encoding='iso-8859-1').read().split('\n')
            tz = zeilen[a['line']].split(None, 1)[1].lstrip(':').strip()        # Zeile nach dem Namen: '+03:00 :Europe/Moscow'
            if art == 'mess':
                grund = f'Ersatz fuer den Messsatz gleichen Namens ({os.path.basename(datei)}, archiviert {heute}): {rest[0]}'
                loesch.append(dict(datei=datei, name=name, fehler_prozent='',
                                   begruendung=f'{BANDNAME} 2027 Nr. {r["nr"]}: {rest[0]} Ersetzt durch {os.path.basename(OUT)} ({heute})'))
            else:
                fb, fs = rest
                grund = (f'Ersatz fuer den ATT-Satz gleicher Nummer ({os.path.basename(datei)}, {ALT_AUSGABE}, archiviert '
                         f'{heute}): 2027 druckt eigene harmonische Konstanten; gegen FES2022 Vektorabstand M2/S2/K1/O1 '
                         f'Buch {fb:.2f} m, alter Satz {fs:.2f} m.')
                loesch.append(dict(datei=datei, name=name, fehler_prozent='',
                                   begruendung=f'{BANDNAME} 2027 Part III Nr. {r["nr"]} (S.{r["seite"]}) gegen FES2022 naeher '
                                               f'({fb:.2f} gegen {fs:.2f} m) -> ersetzt durch {os.path.basename(OUT)} ({heute})'))
        con = konstanten(r)
        if 'M2' not in con:
            print('  ohne M2, uebersprungen:', nr, name)
            continue
        sw = ' M4/M6 aus den S.W.-Korrekturen.' if 'M4' in con else ''
        marke = f' Buchmarke: {r["marke"]}.' if r['marke'] else ''
        b = ['# BEGIN HOT COMMENTS',
             f'# country: {land}',
             f'# source: ADMIRALTY Tide Tables {BANDNAME} (2027), Part III, Simplified Harmonic Method',   # libtcd: max. 90 Zeichen
             f'# att_number: {r["nr"]}',
             f'# note: {BANDNAME} 2027 S.{r["seite"]}, Buchname "{r["name"]}", Zone {r["zone"]}.{marke}',
             *[f'# note: {t}' for t in textwrap.wrap(grund, 180)],   # build_tide_db: Zeilen > ~255 verlieren Saetze
             f'# note: N2/K2 inferiert, P1 = 0.33*K1.{sw} Zeugenabgleich: py/np202_2027_zeugen.py --band {BAND}.',
             f'# date_imported: {heute}',
             '# datum: Chart Datum (Z0 = mean level above CD)',
             '# confidence: 5',
             '# !units: meters',
             f'# !longitude: {lon:.4f}',
             f'# !latitude: {lat:.4f}',
             name,
             f'{meridian(r["zone"])} :{tz}',
             f'{float(r["z0"]):.4f} meters']
        for c in ORDER:
            b.append(f'{c:<15s} {con[c][0]:.4f}  {con[c][1]:.2f}' if c in con else 'x 0 0')
        bloecke.append(b)
        print(f'{art:6s} {r["nr"]:6s} {name:58s} M2 {con["M2"][0]:.2f}/{con["M2"][1]:.0f}  {len(con)} Tiden')
    print(f'{len(bloecke)} Saetze, davon {len(neu)} neu, {len(loesch)} Ersatz')
    if not schreiben:
        return 0
    txt = '\n'.join(HEADER) + '\n' + '\n'.join('\n'.join(b) for b in bloecke) + '\n'
    open(OUT, 'w', encoding='iso-8859-1').write(txt)
    os.chmod(OUT, 0o600)
    liste = os.path.join(HELP, f'loeschen_{heute}_{BAND}_2027_ersatz.csv')
    with open(liste, 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=['datei', 'name', 'fehler_prozent', 'begruendung'])
        w.writeheader()
        w.writerows(loesch)
    pruef = os.path.join(HELP, f'neu_pruefen_{heute}.csv')
    alt_pruef = list(csv.DictReader(open(pruef))) if os.path.exists(pruef) else []
    with open(pruef, 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=['datei', 'name'])
        w.writeheader()
        w.writerows([dict(datei=x['datei'], name=x['name']) for x in alt_pruef])
        w.writerows([dict(datei=os.path.relpath(OUT, ROOT), name=n) for n in neu
                     if all(x['name'] != n for x in alt_pruef)])
    print(f'-> {os.path.relpath(OUT, ROOT)}; Loeschliste {os.path.relpath(liste, ROOT)}; Pruefliste {os.path.relpath(pruef, ROOT)}')
    return 0


def anreichern(schreiben):
    """FES2022-Nebentiden am Ort wie build_np160.anreichern, nur fuer OUT; Buch-M4/M6 bleiben."""
    import collections
    import netCDF4 as nc
    import att_anreichern as A
    import att_anreichern_quelle as Q
    import fes_kuestentyp as F
    import scheitelfit as SF
    import xtide_modell as X
    heute = dt.date.today().strftime('%Y%m%d')
    rel = os.path.relpath(OUT, ROOT)
    kand = []
    for r in H.load_records():
        if r['file'] == rel:
            z0, w, _, m = X.satz_lesen(OUT, r['name'])
            kand.append(dict(r, z0=z0, w=w, m=m))
    F.fes_dazu(kand)
    for fn, c in Q.FES_NAMEN.items():
        d = nc.Dataset(os.path.join(F.FES, f'{fn}_fes2022.nc'))
        for p in kand:
            i, j = p['ij']
            p.setdefault('voll', {})[c] = (float(d['amplitude'][i, j]) / 100.0, float(d['phase'][i, j]))
        d.close()
    zahl_ = collections.Counter()
    namen, speeds = X.kopf_lesen(OUT)[:2]
    for p in kand:
        if p['fes_wasser_km'] > 5:
            zahl_['FES-Wasser > 5 km'] += 1
            continue
        if F.typ(dict(lat=p['lat'], lon=p['lon'])) == 'binnen':
            zahl_['binnen'] += 1
            continue
        buch_sw = {c: v for c, v in p['w'].items() if c in ('M4', 'M6') and v[0] > 0}
        basis = {c: v for c, v in p['w'].items() if c not in buch_sw}
        wf = {c: v for c, v in p['voll'].items() if v[0] > 0 and c in speeds and c not in buch_sw}
        if not A.passt(basis, wf):
            zahl_['Buch/FES > Faktor 1,5'] += 1
            print('  nicht angereichert (Faktor 1,5):', p['name'])
            continue
        neu = A.ergaenzt(basis, p['m'], wf, 0.0, speeds)
        neu.update(buch_sw)
        zahl_['angereichert'] += 1
        if schreiben:
            SF.satz_schreiben(OUT, p['name'], p['z0'], neu, namen,
                              [f'{heute} angereichert (py/build_np202_2027.py --band {BAND} --fes): M2/S2/K1/O1 (und M4/M6) aus {BANDNAME} 2027',
                               f'unveraendert, uebrige {len(neu) - 4 - len(buch_sw)} aus FES2022 am Ort umgerechnet.'])
    print(dict(zahl_))


if __name__ == '__main__':
    if '--fes' in sys.argv:
        anreichern('--schreiben' in sys.argv)
        sys.exit(0)
    sys.exit(main(sys.argv[1:]))
