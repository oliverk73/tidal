#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Inland-ENC (elektronische Binnenkarten, S-57) fuer das Segel-Routing (2.12.2026, Oliver: Wasserstrassen-Infos).

Quelle Deutschland: ELWIS/WSV, 42 Bundeswasserstrassen als ZIP (https://www.elwis.de/DE/dynamisch/IENC/),
Nutzung nach GeoNutzV (Quellenvermerk: "Wasserstrassen- und Schifffahrtsverwaltung des Bundes (WSV)").
Nur Binnenwasserstrassen: Seeschifffahrtsstrassen (Unterelbe unterhalb Hamburg, NOK, Aussenweser/-ems) fehlen.
Rohdaten: quellen/routing/ienc/de/<WW..>.zip (+ entpackt). Lesen mit pyogrio (GDAL-Treiber S57).

Aufbereitet nach quellen/routing/ienc/ienc.pkl:
    bruecken   Linie/Flaeche, Name, Art (fest/beweglich), lichte Hoehe fest/geschlossen/geoeffnet (m), Breite
    leitungen  Freileitungen, lichte Hoehe (m)
    achsen     Fahrwasserachsen (wtwaxs) als Linien
    rinne      Fahrrinnen (FAIRWY) als Flaechen
    tiefe      Tiefenzonen (DEPARE) mit Mindesttiefe DRVAL1 (m, Bezug je Karte: meist GlW/RNW)
    schleusen  Schleusenkammern (lokbsn) mit nutzbarer Laenge/Breite
    tempo      Schifffahrtszeichen mit "km/h" im Text (Hoechstgeschwindigkeit)
Hoehen: VERCLR je Karte meist auf HSW (hoechster Schifffahrtswasserstand) bezogen, also die ungunstigste lichte Hoehe.

    venv/bin/python py/segel_ienc.py aufbereiten
    venv/bin/python py/segel_ienc.py info <lat> <lon> [km]    # Objekte im Umkreis
"""
import glob
import math
import os
import pickle
import re
import sys
import warnings

import numpy as np

BASIS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROH = os.path.join(BASIS, "quellen", "routing", "ienc")
DATEI = os.path.join(ROH, "ienc.pkl")
os.environ.setdefault("OGR_S57_OPTIONS", "SPLIT_MULTIPOINT=ON,RETURN_PRIMITIVES=OFF,LNAM_REFS=OFF,UPDATES=APPLY")
BEWEGLICH = {"2": "opening", "3": "swing", "4": "lifting", "5": "bascule", "6": "pontoon", "7": "draw", "8": "transporter"}
_D = {}


def _zahl(x):
    try:
        v = float(x)
        return v if math.isfinite(v) else None
    except (TypeError, ValueError):
        return None


def _liste(x):
    if x is None:
        return []
    if isinstance(x, (list, tuple, np.ndarray)):
        return [str(v) for v in x]
    return re.findall(r"\d+", str(x))


def _lesen(datei, layer):
    import pyogrio
    import shapely
    meta, _, geom, felder = pyogrio.raw.read(datei, layer=layer)
    namen = list(meta["fields"])
    for k in range(len(geom)):
        if geom[k] is None:
            continue
        g = shapely.from_wkb(geom[k])
        yield g, {n: felder[i][k] for i, n in enumerate(namen)}


def aufbereiten():
    import pyogrio
    warnings.filterwarnings("ignore")
    dateien = sorted(glob.glob(os.path.join(ROH, "*", "WW*", "**", "*.000"), recursive=True))
    D = {k: [] for k in ("bruecken", "leitungen", "achsen", "rinne", "tiefe", "schleusen", "tempo")}
    for f in dateien:
        ww = re.search(r"(WW\d+)", f).group(1)
        layer = {l for l, _ in pyogrio.list_layers(f)}
        if "bridge" in layer:
            for g, a in _lesen(f, "bridge"):
                art = _liste(a.get("catbrg"))
                bew = next((BEWEGLICH[c] for c in art if c in BEWEGLICH), None)
                D["bruecken"].append(dict(geom=g, ww=ww, name=(a.get("OBJNAM") or "").strip(), beweglich=bew,
                                          hoehe=_zahl(a.get("VERCLR")), hoehe_zu=_zahl(a.get("VERCCL")),
                                          hoehe_auf=_zahl(a.get("VERCOP")), breite=_zahl(a.get("HORCLR")),
                                          info=" ".join(str(a.get(k) or "").strip() for k in ("INFORM", "NINFOM")).strip()))
        if "cblohd" in layer:
            for g, a in _lesen(f, "cblohd"):
                D["leitungen"].append(dict(geom=g, ww=ww, name=(a.get("OBJNAM") or "").strip(), hoehe=_zahl(a.get("VERCLR"))))
        for L, k in (("wtwaxs", "achsen"), ("FAIRWY", "rinne")):
            if L in layer:
                for g, a in _lesen(f, L):
                    D[k].append(dict(geom=g, ww=ww, name=(a.get("OBJNAM") or "").strip()))
        if "DEPARE" in layer:
            for g, a in _lesen(f, "DEPARE"):
                if g.geom_type.endswith("Polygon"):
                    D["tiefe"].append(dict(geom=g, ww=ww, min_m=_zahl(a.get("DRVAL1")), max_m=_zahl(a.get("DRVAL2"))))
        if "lokbsn" in layer:
            for g, a in _lesen(f, "lokbsn"):
                D["schleusen"].append(dict(geom=g, ww=ww, name=(a.get("OBJNAM") or "").strip(),
                                           laenge=_zahl(a.get("horcll")) or _zahl(a.get("HORLEN")),
                                           breite=_zahl(a.get("horclw")) or _zahl(a.get("HORWID"))))
        if "notmrk" in layer:
            for g, a in _lesen(f, "notmrk"):
                txt = " ".join(str(a.get(k) or "") for k in ("INFORM", "NINFOM"))
                m = re.search(r"(\d+(?:[.,]\d+)?)\s*km\s*/\s*h", txt)
                if m:
                    D["tempo"].append(dict(geom=g, ww=ww, kmh=float(m.group(1).replace(",", ".")), text=txt.strip()))
    D["quelle"] = "Inland ENC: Wasserstrassen- und Schifffahrtsverwaltung des Bundes (WSV), ELWIS, GeoNutzV"
    D["dateien"] = len(dateien)
    with open(DATEI + ".tmp", "wb") as fh:
        pickle.dump(D, fh)
    os.replace(DATEI + ".tmp", DATEI)
    for k, v in D.items():
        if isinstance(v, list):
            print("%-10s %6d" % (k, len(v)))
    b = D["bruecken"]
    print("Bruecken mit Hoehe: %d, beweglich: %d" % (sum(x["hoehe"] is not None for x in b), sum(x["beweglich"] is not None for x in b)))


def daten():
    if "d" not in _D:
        with open(DATEI, "rb") as fh:
            _D["d"] = pickle.load(fh)
        import shapely
        _D["baum"] = {k: shapely.STRtree([x["geom"] for x in v]) for k, v in _D["d"].items() if isinstance(v, list) and v}
    return _D["d"]


def im_gebiet(art, s, n, w, e):
    """Objekte einer Art, deren Geometrie das Rechteck schneidet."""
    import shapely
    d = daten()
    if art not in _D["baum"]:
        return []
    return [d[art][i] for i in _D["baum"][art].query(shapely.box(w, s, e, n))]


def info(la, lo, km=1.0):
    dla, dlo = km / 111.2, km / (111.2 * math.cos(math.radians(la)))
    for art in ("bruecken", "leitungen", "schleusen", "tempo", "rinne", "achsen"):
        for x in im_gebiet(art, la - dla, la + dla, lo - dlo, lo + dlo):
            y = {k: v for k, v in x.items() if k != "geom" and v not in (None, "")}
            print(art, y)
    t = [x["min_m"] for x in im_gebiet("tiefe", la - dla, la + dla, lo - dlo, lo + dlo) if x["min_m"] is not None]
    if t:
        print("tiefe: %d Zonen, Mindesttiefen %s" % (len(t), sorted(set(t))[:12]))


if __name__ == "__main__":
    if sys.argv[1:2] == ["aufbereiten"]:
        aufbereiten()
    elif sys.argv[1:2] == ["info"]:
        info(float(sys.argv[2]), float(sys.argv[3]), float(sys.argv[4]) if len(sys.argv) > 4 else 1.0)
    else:
        print(__doc__)
