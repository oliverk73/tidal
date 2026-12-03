#!/usr/bin/env python3
"""
Eigene Wetterdaten fuer den Segel-Router (3.12.2026) statt Open-Meteo: DWD Open Data (frei, keine Anmeldung).

  Wind   ICON-D2  43,2-58,1 N, 3,9 W-20,3 O, 0,02° (2,2 km), Laeufe alle 3 h, 0-48 h stuendlich
         ICON-EU  29,5-70,5 N, 23,5 W-62,5 O, 0,0625° (~7 km), Laeufe 00/06/12/18, 0-78 h stuendlich, bis 120 h 3-stuendlich
  Wellen CWAM     Deutsche Bucht + westl. Ostsee, ~0,9 km, Laeufe 00/12, 0-78 h stuendlich (signifikante Hoehe, mittlere Richtung)
         EWAM     30-66 N, 10,5 W-42 O, 0,05 x 0,1°, Laeufe 00/12, 0-78 h stuendlich

    venv/bin/python py/wetter_dwd.py laden            # neueste vollstaendige Laeufe aller Modelle holen (Timer alle 6 h)
    venv/bin/python py/wetter_dwd.py laden icon-d2    # nur ein Modell
    venv/bin/python py/wetter_dwd.py stand            # gespeicherte Laeufe

Ablage quellen/routing/wetter/<modell>/<YYYYMMDDHH>/: meta.json + je Variable ein int16-Array (T, nla, nlo) als .npy
(memmap; Wind kn x 100, Hoehe m x 100, Richtung Grad x 10, fehlend -32768). Ein Lauf wird erst nach vollstaendigem
Download aus <lauf>.tmp umbenannt. Behalten: die 2 neuesten Laeufe je Modell + alle in behalten.txt (Zeilen "modell lauf").

Router: wind()/wellen() fuellen je Stunde aus dem feinsten Modell, das Gebiet und Stunde ganz abdeckt; Stunden ohne
Abdeckung bleiben NaN (der Router fragt dafuer Open-Meteo), ebenso Laeufe aelter als max_alter_h (D2 12 h, EU 18 h,
Wellen 30 h). Umgebungsvariable SEGEL_WETTER_STAND=YYYYMMDDHH: je
Modell der neueste gespeicherte Lauf <= diesem Zeitpunkt (Testserie mit festem Wetter).
"""
import bz2
import concurrent.futures as cf
import datetime as dt
import json
import os
import shutil
import sys
import tempfile
import time

import numpy as np
import requests
from scipy import ndimage

BASIS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ORDNER = os.path.join(BASIS, "quellen", "routing", "wetter")
DWD = "https://opendata.dwd.de"
KN = 1.0 / 0.514444
FEHLT = -32768

MODELLE = {
    "icon-d2": dict(art="wind", laeufe=list(range(0, 24, 3)), schritte=list(range(0, 49)),
                    url=DWD + "/weather/nwp/icon-d2/grib/{hh}/{v}/icon-d2_germany_regular-lat-lon_single-level_{lauf}_{fff}_2d_{v}.grib2.bz2",
                    var={"u": "u_10m", "v": "v_10m"}, name="DWD ICON-D2 (2.2 km)", max_alter_h=12),
    "icon-eu": dict(art="wind", laeufe=[0, 6, 12, 18], schritte=list(range(0, 79)) + list(range(81, 121, 3)),
                    url=DWD + "/weather/nwp/icon-eu/grib/{hh}/{v}/icon-eu_europe_regular-lat-lon_single-level_{lauf}_{fff}_{V}.grib2.bz2",
                    var={"u": "u_10m", "v": "v_10m"}, name="DWD ICON-EU (7 km)", max_alter_h=18),
    "cwam": dict(art="wellen", laeufe=[0, 12], schritte=list(range(0, 79)),
                 url=DWD + "/weather/maritime/wave_models/cwam/grib/{hh}/{v}/CWAM_{V}_{lauf}_{fff}.grib2.bz2",
                 var={"hs": "swh", "ri": "mwd"}, name="DWD CWAM coastal wave model (0.9 km)", max_alter_h=30),
    "ewam": dict(art="wellen", laeufe=[0, 12], schritte=list(range(0, 79)),
                 url=DWD + "/weather/maritime/wave_models/ewam/grib/{hh}/{v}/EWAM_{V}_{lauf}_{fff}.grib2.bz2",
                 var={"hs": "swh", "ri": "mwd"}, name="DWD EWAM European wave model (5 km)", max_alter_h=30),
}
WIND_REIHE = ["icon-d2", "icon-eu"]
WELLEN_REIHE = ["cwam", "ewam"]
SKALA = {"u": 100.0, "v": 100.0, "hs": 100.0, "ri": 10.0}


def _url(m, lauf, schritt, var):
    M = MODELLE[m]
    v = M["var"][var]
    return M["url"].format(hh=lauf[-2:], v=v, V=v.upper(), lauf=lauf, fff="%03d" % schritt)


def _da(url):
    try:
        return requests.head(url, timeout=30).status_code == 200
    except requests.RequestException:
        return False


def neuester_lauf(m):
    """Neuester Lauf, dessen letzter Zeitschritt fuer alle Variablen schon auf dem Server liegt."""
    M = MODELLE[m]
    jetzt = dt.datetime.now(dt.timezone.utc)
    t = jetzt.replace(minute=0, second=0, microsecond=0)
    for _ in range(48):
        if t.hour in M["laeufe"]:
            lauf = t.strftime("%Y%m%d%H")
            if all(_da(_url(m, lauf, M["schritte"][-1], v)) for v in M["var"]):
                return lauf
        t -= dt.timedelta(hours=1)
    return None


def _grib_lesen(daten):
    """bz2-GRIB-Bytes -> (werte [nla, nlo] float32, Breiten aufsteigend, Laengen aufsteigend)."""
    import xarray as xr
    with tempfile.NamedTemporaryFile(suffix=".grib2", delete=False) as f:
        f.write(bz2.decompress(daten))
        pfad = f.name
    try:
        ds = xr.open_dataset(pfad, engine="cfgrib", backend_kwargs={"indexpath": ""})
        a = ds[list(ds.data_vars)[0]].values.astype(np.float32)
        la = ds.latitude.values.astype(np.float64)
        lo = ds.longitude.values.astype(np.float64)
        ds.close()
    finally:
        os.remove(pfad)
    if la[0] > la[-1]:
        la, a = la[::-1], a[::-1]
    lo = np.where(lo > 180, lo - 360, lo)
    if lo[0] > lo[-1]:
        lo, a = lo[::-1], a[:, ::-1]
    return a, la, lo


def _holen(url):
    for versuch in range(4):
        try:
            r = requests.get(url, timeout=120)
            if r.status_code == 200:
                return r.content
        except requests.RequestException:
            pass
        time.sleep(10 * (versuch + 1))
    raise RuntimeError("nicht ladbar: " + url)


def laden_modell(m, lauf=None):
    M = MODELLE[m]
    lauf = lauf or neuester_lauf(m)
    if lauf is None:
        print(m, "kein vollstaendiger Lauf gefunden", flush=True)
        return None
    ziel = os.path.join(ORDNER, m, lauf)
    if os.path.exists(os.path.join(ziel, "meta.json")):
        print(m, lauf, "schon vorhanden", flush=True)
        return lauf
    tmp = ziel + ".tmp"
    shutil.rmtree(tmp, ignore_errors=True)
    os.makedirs(tmp)
    uhr = time.time()
    auftraege = [(v, k, s) for v in M["var"] for k, s in enumerate(M["schritte"])]
    arrays, meta = {}, None
    with cf.ThreadPoolExecutor(6) as ex:
        zukunft = {ex.submit(_holen, _url(m, lauf, s, v)): (v, k) for v, k, s in auftraege}
        for z in cf.as_completed(zukunft):
            v, k = zukunft[z]
            a, la, lo = _grib_lesen(z.result())
            if meta is None:
                meta = {"modell": m, "lauf": lauf, "name": M["name"], "art": M["art"], "schritte": M["schritte"],
                        "la0": float(la[0]), "dla": float((la[-1] - la[0]) / (len(la) - 1)), "nla": len(la),
                        "lo0": float(lo[0]), "dlo": float((lo[-1] - lo[0]) / (len(lo) - 1)), "nlo": len(lo),
                        "skala": {x: SKALA[x] for x in M["var"]}}
            if v not in arrays:
                arrays[v] = np.lib.format.open_memmap(os.path.join(tmp, v + ".npy"), mode="w+", dtype=np.int16,
                                                      shape=(len(M["schritte"]), meta["nla"], meta["nlo"]))
                arrays[v][:] = FEHLT
            if v in ("u", "v"):
                a = a * KN                                    # m/s -> kn
            q = np.round(a * SKALA[v])
            arrays[v][k] = np.where(np.isfinite(q), np.clip(q, -32767, 32767), FEHLT).astype(np.int16)
    for a in arrays.values():
        a.flush()
    del arrays
    meta["geladen"] = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    with open(os.path.join(tmp, "meta.json"), "w") as f:
        json.dump(meta, f)
    os.replace(tmp, ziel)
    print("%s %s: %d Dateien in %.0f s" % (m, lauf, len(auftraege), time.time() - uhr), flush=True)
    aufraeumen(m)
    return lauf


def _behalten():
    p = os.path.join(ORDNER, "behalten.txt")
    if not os.path.exists(p):
        return set()
    return {tuple(z.split()[:2]) for z in open(p) if len(z.split()) >= 2 and not z.startswith("#")}


def laeufe(m):
    d = os.path.join(ORDNER, m)
    if not os.path.isdir(d):
        return []
    return sorted(x for x in os.listdir(d) if x.isdigit() and os.path.exists(os.path.join(d, x, "meta.json")))


def aufraeumen(m, anzahl=2):
    alle = laeufe(m)
    beh = _behalten()
    for x in alle[:-anzahl]:
        if (m, x) not in beh:
            shutil.rmtree(os.path.join(ORDNER, m, x), ignore_errors=True)
    d = os.path.join(ORDNER, m)
    for x in os.listdir(d):                                   # abgebrochene Downloads
        if x.endswith(".tmp") and time.time() - os.path.getmtime(os.path.join(d, x)) > 6 * 3600:
            shutil.rmtree(os.path.join(d, x), ignore_errors=True)


# ------------------------------------------------------------------ Lesen (Router)
_META = {}


def _lauf_fuer(m):
    alle = laeufe(m)
    stand = os.environ.get("SEGEL_WETTER_STAND")
    if stand:
        alle = [x for x in alle if x <= stand]
    return alle[-1] if alle else None


def _meta(m, lauf):
    k = (m, lauf)
    if k not in _META:
        with open(os.path.join(ORDNER, m, lauf, "meta.json")) as f:
            _META[k] = json.load(f)
    return _META[k]


def _auf_knoten(feld, la_src, lo_src, LAT, LON):
    """(T, nla, nlo) -> (T, ny, nx) bilinear; fehlende Werte (Land bei Wellen) vorher naechstwertig fuellen."""
    feld = feld.copy()
    for k in range(feld.shape[0]):
        f = feld[k]
        m = ~np.isfinite(f)
        if m.all():
            feld[k] = np.nan
        elif m.any():
            idx = ndimage.distance_transform_edt(m, return_distances=False, return_indices=True)
            feld[k] = f[tuple(idx)]
    yi = (LAT - la_src[0]) / (la_src[1] - la_src[0])
    xi = (LON - lo_src[0]) / (lo_src[1] - lo_src[0])
    return np.stack([ndimage.map_coordinates(feld[k], [yi, xi], order=1, mode="nearest") for k in range(feld.shape[0])])


def _modell_felder(m, s, n, w, e, zeiten, LAT, LON, variablen, offen):
    """Felder des Modells m fuer die Stunden mit offen=True, soweit Lauf und Gebiet sie abdecken.
    -> (dict var -> (T, ny, nx) mit NaN ausserhalb, abgedeckt bool[T], Beschreibung) oder None."""
    lauf = _lauf_fuer(m)
    if lauf is None:
        return None
    M = _meta(m, lauf)
    la_end = M["la0"] + (M["nla"] - 1) * M["dla"]
    lo_end = M["lo0"] + (M["nlo"] - 1) * M["dlo"]
    if s < M["la0"] or n > la_end or w < M["lo0"] or e > lo_end:
        return None
    t_lauf = dt.datetime.strptime(lauf, "%Y%m%d%H").replace(tzinfo=dt.timezone.utc).timestamp()
    # zu alter Lauf (3.12.2026: DWD-Server ohne ICON-D2 06-12 UTC, lokal nur 03 UTC) -> lieber Open-Meteo (frischer);
    # mit SEGEL_WETTER_STAND (Testserie mit festem Wetter) keine Altersgrenze
    if not os.environ.get("SEGEL_WETTER_STAND") and time.time() - t_lauf > MODELLE[m]["max_alter_h"] * 3600:
        return None
    st = np.array(M["schritte"], float) * 3600.0 + t_lauf
    abgedeckt = offen & (zeiten >= st[0]) & (zeiten <= st[-1])
    if not abgedeckt.any():
        return None
    # Fenster (mit 2 Zellen Rand)
    i0 = max(0, int(np.floor((s - M["la0"]) / M["dla"])) - 2)
    i1 = min(M["nla"], int(np.ceil((n - M["la0"]) / M["dla"])) + 3)
    j0 = max(0, int(np.floor((w - M["lo0"]) / M["dlo"])) - 2)
    j1 = min(M["nlo"], int(np.ceil((e - M["lo0"]) / M["dlo"])) + 3)
    la_src = M["la0"] + M["dla"] * np.arange(i0, i1)
    lo_src = M["lo0"] + M["dlo"] * np.arange(j0, j1)
    zt = zeiten[abgedeckt]
    k = np.clip(np.searchsorted(st, zt, side="right") - 1, 0, len(st) - 2)
    f = ((zt - st[k]) / (st[k + 1] - st[k])).astype(np.float32)
    benoetigt = np.unique(np.r_[k, k + 1])
    aus = {}
    for v in variablen:
        A = np.load(os.path.join(ORDNER, m, lauf, v + ".npy"), mmap_mode="r")
        roh = {int(q): A[q, i0:i1, j0:j1].astype(np.float32) for q in benoetigt}
        for q in roh:
            r_ = roh[q]
            r_[r_ == FEHLT] = np.nan
            roh[q] = r_ / M["skala"][v]
        # 3.12.2026 Loire: das regular-lat-lon-Rechteck von ICON-D2 hat in den Ecken keine Werte -> Wind mit Luecke im
        # Ausschnitt = Modell deckt das Gebiet nicht (naechstes Modell); Wellen: Luecken = Land, nur ganz leer zaehlt
        leer = [np.isnan(r_).all() if M["art"] == "wellen" else np.isnan(r_).any() for r_ in roh.values()]
        if any(leer):
            return None
        quelle = np.stack([roh[int(a)] * (1 - b) + roh[int(a) + 1] * b for a, b in zip(k, f)])
        if v == "ri":                                      # Richtung ueber Komponenten interpolieren
            r0 = np.stack([np.radians(roh[int(a)]) for a in k])
            r1 = np.stack([np.radians(roh[int(a) + 1]) for a in k])
            fb = f[:, None, None]
            sn = np.sin(r0) * (1 - fb) + np.sin(r1) * fb
            cs = np.cos(r0) * (1 - fb) + np.cos(r1) * fb
            S_ = _auf_knoten(sn, la_src, lo_src, LAT, LON)
            C_ = _auf_knoten(cs, la_src, lo_src, LAT, LON)
            knoten = np.degrees(np.arctan2(S_, C_)) % 360
        else:
            knoten = _auf_knoten(quelle, la_src, lo_src, LAT, LON)
        voll = np.full((len(zeiten),) + LAT.shape, np.nan, np.float32)
        voll[abgedeckt] = knoten
        aus[v] = voll
    return aus, abgedeckt, "%s run %s UTC" % (M["name"], dt.datetime.strptime(lauf, "%Y%m%d%H").strftime("%d.%m. %H"))


def _fuellen(reihe, s, n, w, e, zeiten, LAT, LON, variablen):
    zeiten = np.asarray(zeiten, float)
    offen = np.ones(len(zeiten), bool)
    erg = {v: np.full((len(zeiten),) + LAT.shape, np.nan, np.float32) for v in variablen}
    info = []
    for m in reihe:
        if not offen.any():
            break
        try:
            r = _modell_felder(m, s, n, w, e, zeiten, LAT, LON, variablen, offen)
        except (OSError, ValueError, KeyError) as x:                 # unvollstaendige Ablage -> naechstes Modell
            print("wetter_dwd", m, x, file=sys.stderr)
            r = None
        if r is None:
            continue
        felder, abg, txt = r
        for v in variablen:
            erg[v][abg] = felder[v][abg]
        offen &= ~abg
        info.append("%s (%d h)" % (txt, int(abg.sum())))
    return erg, offen, info


def wind(s, n, w, e, zeiten, LAT, LON):
    """-> (ue, vn) in kn (Vektor wohin), (T, ny, nx), NaN in Stunden ohne lokales Modell; fehlt bool[T]; Infotexte."""
    erg, offen, info = _fuellen(WIND_REIHE, s, n, w, e, zeiten, LAT, LON, ["u", "v"])
    return erg["u"], erg["v"], offen, info


def wellen(s, n, w, e, zeiten, LAT, LON):
    """-> (hs m, ri Grad woher), (T, ny, nx), NaN ohne lokales Modell; fehlt bool[T]; Infotexte."""
    erg, offen, info = _fuellen(WELLEN_REIHE, s, n, w, e, zeiten, LAT, LON, ["hs", "ri"])
    return erg["hs"], erg["ri"], offen, info


def stand():
    for m in MODELLE:
        ls = laeufe(m)
        if not ls:
            print("%-8s -" % m)
            continue
        groesse = sum(os.path.getsize(os.path.join(ORDNER, m, x, f)) for x in ls for f in os.listdir(os.path.join(ORDNER, m, x)))
        print("%-8s %s  (%.0f MB)" % (m, ", ".join(ls), groesse / 1e6))


if __name__ == "__main__":
    if sys.argv[1:2] == ["laden"]:
        welche = sys.argv[2:] or list(MODELLE)
        fehler = 0
        for m in welche:
            try:
                laden_modell(m)
            except Exception as x:                              # noqa: BLE001 - andere Modelle trotzdem laden
                fehler += 1
                print(m, "FEHLER", x, flush=True)
        stand()
        sys.exit(1 if fehler else 0)
    elif sys.argv[1:2] == ["stand"]:
        stand()
    else:
        print(__doc__)
