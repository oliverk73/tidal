#!/usr/bin/env python3
"""
Windebene der Karte fuer die Router-Modelle (Oliver 5.12.2026): ICON-D2, ICON-EU, MEPS und die Router-Mischung,
im selben Binaerformat wie die GFS-Ebene (py/download_wind_forecast.py, static/js/wind_layer.js).

Quelle sind die von py/wetter_dwd.py gespeicherten Laeufe (quellen/routing/wetter/<modell>/<lauf>/); es wird nichts
geladen. Je Modell der neueste gespeicherte Lauf.

Ausgabe static/wind/<id>/wind_meta.json + wind_fNNN.bin (int16 LE, u-Block dann v-Block, 0,01 m/s, Zeile 0 = Norden,
-32768 = kein Wert). meta.grid.regional = true: Laengen -180..180, kein Umlauf.

  icon-d2  0,04°  (jede 2. Zelle des 0,02°-Gitters), stuendlich
  icon-eu  0,125° (jede 2. Zelle des 0,0625°-Gitters), bis 48 h stuendlich, dann 3-stuendlich
  meps     0,05° x 0,10° aus dem Lambert-Gitter (bilinear), bis 48 h stuendlich, dann 3-stuendlich
  mix      0,06° x 0,10°, 43-72 N, 12 W-35 O: je Zelle und Stunde wie der Router (wetter_dwd.wind):
           Mittel ICON-D2+MEPS, sonst Mittel ICON-EU+MEPS, sonst ICON-D2, MEPS, ICON-EU; Zeitachse ab dem neuesten Lauf

    venv/bin/python py/wind_ebene_modelle.py [icon-d2 icon-eu meps mix]
"""
import datetime as dt
import json
import os
import sys

import numpy as np
from scipy import ndimage

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wetter_dwd as W                                              # noqa: E402

ZIEL = os.path.join(W.BASIS, "static", "wind")
KN_MS = 0.514444
MODELLE = ["icon-d2", "icon-eu", "meps"]
MIX_BOX = (43.0, 72.0, -12.0, 35.0, 0.06, 0.10)                     # s, n, w, e, dlat, dlon


def _stunden(maxh):
    return [h for h in range(0, maxh + 1) if h <= 48 or h % 3 == 0]


def _lauf_zeit(lauf):
    return dt.datetime.strptime(lauf, "%Y%m%d%H").replace(tzinfo=dt.timezone.utc)


class Modell:
    def __init__(self, m):
        self.m = m
        self.lauf = W.laeufe(m)[-1]
        self.M = W._meta(m, self.lauf)
        self.t0 = _lauf_zeit(self.lauf)
        self.schritte = np.array(self.M["schritte"], float)
        d = os.path.join(W.ORDNER, m, self.lauf)
        self.U = np.load(os.path.join(d, "u.npy"), mmap_mode="r")
        self.V = np.load(os.path.join(d, "v.npy"), mmap_mode="r")
        self._idx = {}

    def roh(self, k):
        """Zeitschritt k -> (u, v) in m/s auf dem Modellgitter, NaN = kein Wert."""
        aus = []
        for A in (self.U, self.V):
            a = A[k].astype(np.float32)
            a[a == W.FEHLT] = np.nan
            aus.append(a / self.M["skala"]["u"] * KN_MS)
        return aus

    def zu_zeit(self, t):
        """Gueltige Zeit t (datetime) -> (u, v) auf dem Modellgitter, zeitlich linear; None ausserhalb des Laufs."""
        h = (t - self.t0).total_seconds() / 3600.0
        if h < self.schritte[0] or h > self.schritte[-1]:
            return None
        k = int(np.clip(np.searchsorted(self.schritte, h, side="right") - 1, 0, len(self.schritte) - 2))
        f = (h - self.schritte[k]) / (self.schritte[k + 1] - self.schritte[k])
        if f < 1e-6:
            return self.roh(k)
        if f > 1 - 1e-6:
            return self.roh(k + 1)
        (u0, v0), (u1, v1) = self.roh(k), self.roh(k + 1)
        return u0 * (1 - f) + u1 * f, v0 * (1 - f) + v1 * f

    def auf_gitter(self, uv, LAT, LON):
        """Modellfeld bilinear auf das Ziel-Gitter (LAT/LON 2-D), NaN ausserhalb."""
        key = LAT.shape
        if key not in self._idx:
            self._idx[key] = W._indizes(self.M, LAT, LON)
        yi, xi = self._idx[key]
        return [ndimage.map_coordinates(a, [yi, xi], order=1, mode="constant", cval=np.nan) for a in uv]


def _i16(a):
    q = np.round(a * 100)
    return np.where(np.isfinite(q), np.clip(q, -32767, 32767), W.FEHLT).astype("<i2")


def _schreiben(name, titel, t0, frames, grid, quelle):
    """frames: Liste (stunde, u, v) mit u/v (ny, nx) in m/s, Zeile 0 = Norden."""
    ordner = os.path.join(ZIEL, name)
    os.makedirs(ordner, exist_ok=True)
    liste = []
    for h, u, v in frames:
        datei = "wind_f%03d.bin" % h
        with open(os.path.join(ordner, datei), "wb") as f:
            f.write(_i16(u).tobytes())
            f.write(_i16(v).tobytes())
        liste.append({"file": datei, "hour": h, "label": "+%dh" % h})
    meta = {"model": titel, "source": quelle, "date": t0.strftime("%Y%m%d"), "cycle": t0.strftime("%H"),
            "generated": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), "grid": grid,
            "unit": "0.01 m/s", "missing": int(W.FEHLT), "layout": "u block then v block, int16 LE", "frames": liste}
    with open(os.path.join(ordner, "wind_meta.json"), "w") as f:
        json.dump(meta, f, indent=1)
    behalten = {x["file"] for x in liste}
    for f in os.listdir(ordner):
        if f.startswith("wind_f") and f.endswith(".bin") and f not in behalten:
            os.remove(os.path.join(ordner, f))
    groesse = sum(os.path.getsize(os.path.join(ordner, x)) for x in behalten) / 1e6
    print("%-8s %s: %d Bilder, %dx%d, %.0f MB" % (name, quelle, len(liste), grid["nx"], grid["ny"], groesse), flush=True)


def _grid(la_n, lo_w, dla, dlo, ny, nx):
    return {"nx": int(nx), "ny": int(ny), "la1": round(float(la_n), 4), "la2": round(float(la_n - (ny - 1) * dla), 4),
            "lo1": round(float(lo_w), 4), "lo2": round(float(lo_w + (nx - 1) * dlo), 4),
            "dx": round(float(dlo), 4), "dy": round(float(dla), 4), "regional": True}


def _quelle(md):
    return "%s, run %s UTC" % (md.M["name"], md.t0.strftime("%d.%m.%Y %H"))


def regulaer(m, schritt):
    """ICON-D2/EU: jede schritt-te Zelle des regulaeren Gitters (Breiten aufsteigend gespeichert -> umdrehen)."""
    md = Modell(m)
    M = md.M
    frames = []
    for h in _stunden(int(md.schritte[-1])):
        k = int(np.where(md.schritte == h)[0][0]) if h in md.schritte else None
        if k is None:
            continue
        u, v = md.roh(k)
        frames.append((h, u[::schritt, ::schritt][::-1], v[::schritt, ::schritt][::-1]))
    ny, nx = frames[0][1].shape
    la_s = M["la0"]
    la_n = la_s + (len(range(0, M["nla"], schritt)) - 1) * M["dla"] * schritt
    _schreiben(m, M["name"], md.t0, frames, _grid(la_n, M["lo0"], M["dla"] * schritt, M["dlo"] * schritt, ny, nx),
               _quelle(md))


def _zielgitter(s, n, w, e, dla, dlo):
    la = np.arange(n, s - 1e-9, -dla)
    lo = np.arange(w, e + 1e-9, dlo)
    LON, LAT = np.meshgrid(lo, la)
    return LAT, LON, _grid(la[0], lo[0], dla, dlo, len(la), len(lo))


def meps():
    md = Modell("meps")
    LAT, LON, grid = _zielgitter(49.7, 75.3, -18.2, 54.3, 0.05, 0.10)
    frames = []
    for h in _stunden(int(md.schritte[-1])):
        if h not in md.schritte:
            continue
        u, v = md.auf_gitter(md.roh(int(np.where(md.schritte == h)[0][0])), LAT, LON)
        frames.append((h, u, v))
    _schreiben("meps", md.M["name"], md.t0, frames, grid, _quelle(md))


def mix():
    mds = {m: Modell(m) for m in MODELLE}
    LAT, LON, grid = _zielgitter(*MIX_BOX)
    t0 = max(md.t0 for md in mds.values())
    ende = max(md.t0 + dt.timedelta(hours=float(md.schritte[-1])) for md in mds.values())
    frames = []
    for h in _stunden(int((ende - t0).total_seconds() // 3600)):
        t = t0 + dt.timedelta(hours=h)
        F = {}
        for m, md in mds.items():
            r = md.zu_zeit(t)
            if r is not None:
                F[m] = md.auf_gitter(r, LAT, LON)
        if not F:
            continue
        U = np.full(LAT.shape, np.nan, np.float32)
        V = np.full(LAT.shape, np.nan, np.float32)
        offen = np.ones(LAT.shape, bool)
        for a, b in W.WIND_PAARE:                                    # Router: gepruefte Paare mitteln
            if a in F and b in F:
                beide = offen & np.isfinite(F[a][0]) & np.isfinite(F[b][0])
                U[beide], V[beide] = W._mittel(F[a][0][beide], F[a][1][beide], F[b][0][beide], F[b][1][beide])
                offen &= ~beide
        for m in W.WIND_REIHE:                                       # sonst feinstes Modell
            if m in F:
                nur = offen & np.isfinite(F[m][0])
                U[nur], V[nur] = F[m][0][nur], F[m][1][nur]
                offen &= ~nur
        frames.append((h, U, V))
    quelle = "; ".join("%s %s" % (md.m.upper(), md.t0.strftime("%d.%m. %H")) for md in mds.values()) + " UTC"
    _schreiben("mix", "Router mix (ICON-D2/MEPS/ICON-EU)", t0, frames, grid, "runs " + quelle)


def main(argv):
    welche = argv or ["icon-d2", "icon-eu", "meps", "mix"]
    for w in welche:
        if w == "icon-d2":
            regulaer("icon-d2", 2)
        elif w == "icon-eu":
            regulaer("icon-eu", 2)
        elif w == "meps":
            meps()
        elif w == "mix":
            mix()
        else:
            print("unbekannt:", w)
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
