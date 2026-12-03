#!/usr/bin/env python3
"""
Windmodelle fuer den Segel-Router an Kuestenstationen vergleichen (3.12.2026): ICON-D2, ICON-EU, MEPS (Open-Meteo
"metno_nordic" = MET Nordic, aus MEPS nachbearbeitet) gegen Messungen (SMHI, DMI, DWD, KNMI, RWS aus quellen/thermik).

Open-Meteo Historical Forecast API (kurze Vorlaufzeiten aneinandergereiht), Sommer 2026 (Juni-September), alle Stunden.
Nur Stationen hoechstens KUESTE_KM vom Meer (OSM-Land) und im MEPS-Gebiet. Vergleich je Station nur auf Stunden, in
denen alle Modelle und die Messung Werte haben.

    venv/bin/python py/modell_vergleich_segeln.py [--max 45]
Ergebnis: harmonics/help/modell_vergleich_segeln.csv (je Station) + Zusammenfassung je Gebiet auf der Konsole.
Cache der Modellabrufe: quellen/thermik/modelle_segeln/.
"""
import argparse
import json
import math
import os
import sys
import time

import numpy as np
import pandas as pd
import requests

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import thermik_pruefung as TP  # noqa: E402
import segel_land  # noqa: E402
from scipy import ndimage  # noqa: E402

BASIS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODELLE = ["icon_d2", "icon_eu", "metno_nordic"]
VON, BIS = "2026-06-01", "2026-09-30"
KUESTE_KM = 2.0
NETZE = ["smhi", "dmi", "dwd_synop", "dwd", "knmi", "rws"]
CACHE = os.path.join(TP.Q, "modelle_segeln")
AUS = os.path.join(BASIS, "harmonics", "help", "modell_vergleich_segeln.csv")


def kuestenabstand_km(la, lo):
    """Abstand zum naechsten Meerpixel (OSM-Land, 50 m) im Umkreis ~5 km; inf, wenn keins."""
    d = 0.045
    kx = math.cos(math.radians(la))
    s, n, w, e = la - d, la + d, lo - d / kx, lo + d / kx
    ny = nx = 200
    L = segel_land.raster(s, n, w, e, ny, nx)
    if L.all():
        return float("inf")
    dist = ndimage.distance_transform_edt(L)
    return float(dist[ny // 2, nx // 2]) * (n - s) * 111.2 / ny


def gebiet(la, lo):
    if lo > 16.5 and la > 55.5:
        return "Ostsee Nord/Ost (Schweden Ostkueste, Gotland)"
    if la >= 56.0 and lo <= 13.0:
        return "Kattegat/Skagerrak/Westschweden"
    if la >= 54.4 and lo >= 8.0:
        return "Daenemark/Beltsee/Sund"
    if lo >= 9.8 and la < 54.8:
        return "Deutsche Ostsee"
    return "Nordsee (DE/NL/DK-West)"


def modelle(kenn, la, lo):
    pfad = os.path.join(CACHE, kenn.replace(":", "_") + ".json")
    if not os.path.exists(pfad):
        os.makedirs(CACHE, exist_ok=True)
        js = {}
        for versuch in range(6):
            js = requests.get("https://historical-forecast-api.open-meteo.com/v1/forecast", timeout=300, params=dict(
                latitude=la, longitude=lo, hourly="wind_speed_10m,wind_direction_10m", models=",".join(MODELLE),
                start_date=VON, end_date=BIS, wind_speed_unit="kn", timezone="GMT", cell_selection="nearest")).json()
            if "limit" not in str(js.get("reason", "")):
                break
            print("  Open-Meteo-Limit, warte", flush=True)
            time.sleep(70 * (versuch + 1))
        if "hourly" not in js:
            raise RuntimeError(str(js)[:200])
        json.dump(js, open(pfad, "w"))
    h = json.load(open(pfad))["hourly"]
    t = pd.to_datetime(h["time"]).tz_localize("UTC")
    aus = {}
    for m in MODELLE:                                          # ausserhalb eines Modellgebiets fehlt die Spalte
        sp, ri = h.get("wind_speed_10m_" + m), h.get("wind_direction_10m_" + m)
        if sp is not None and np.isfinite(np.array(sp, float)).mean() > 0.8:
            aus[m] = pd.DataFrame({"sp": np.array(sp, float), "ri": np.array(ri, float)}, index=t)
    return aus


def richtfehler(a, b):
    return np.abs(((a - b + 180) % 360) - 180)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--max", type=int, default=45)
    a = ap.parse_args()
    kat = pd.read_csv(os.path.join(TP.Q, "spotsuche", "stationen_alle.csv"), dtype={"id": str})
    kandidaten = []
    for netz in NETZE:
        d = os.path.join(TP.Q, netz)
        if not os.path.isdir(d):
            continue
        for f in sorted(os.listdir(d)):
            if not f.endswith(".csv"):
                continue
            kenn = TP.CSV_NETZE[netz] + f[:-4]
            try:
                la, lo = TP._katalog_ort(netz, kenn)
            except (IndexError, KeyError, ValueError):
                continue
            if not (53.3 <= la <= 66 and 3.0 <= lo <= 25):      # MEPS-Gebiet, Nord-/Ostsee
                continue
            kandidaten.append((netz, kenn, la, lo, f[:-4]))
    print("%d Stationen im Gebiet, Kuestenpruefung ..." % len(kandidaten), flush=True)
    kueste = []
    for k in kandidaten:
        km = kuestenabstand_km(k[2], k[3])
        if km <= KUESTE_KM:
            kueste.append(k + (km,))
    # gleichmaessig ueber die Gebiete verteilen
    nach = {}
    for k in kueste:
        nach.setdefault(gebiet(k[2], k[3]), []).append(k)
    wahl = []
    # zuerst alle ausserhalb ICON-D2 (43,2-58,1 N, -3,9-20,3 O): dort entscheidet MEPS gegen ICON-EU
    for g in list(nach):
        aussen = [k for k in nach[g] if k[2] > 58.0 or k[3] > 20.2]
        wahl += aussen
        nach[g] = [k for k in nach[g] if k not in aussen]
    while len(wahl) < a.max and any(nach.values()):
        for g in list(nach):
            if nach[g] and len(wahl) < a.max:
                wahl.append(nach[g].pop(0))
    print("%d Kuestenstationen, %d ausgewaehlt" % (len(kueste), len(wahl)), flush=True)
    zeilen = []
    for netz, kenn, la, lo, sid, km in wahl:
        try:
            obs = TP.messung((sid, "UTC", netz, kenn, la, lo))
        except Exception as x:                                    # noqa: BLE001
            print("  %s Messung: %s" % (kenn, x), flush=True)
            continue
        obs = obs[(obs.index >= VON) & (obs.index <= BIS + " 23:00")]
        sp_col = "sp" if "sp" in obs else "kn"
        ri_col = "ri" if "ri" in obs else "grad"
        if len(obs) < 500:
            continue
        try:
            M = modelle(kenn, la, lo)
        except Exception as x:                                    # noqa: BLE001
            print("  %s Modelle: %s" % (kenn, x), flush=True)
            continue
        df = pd.DataFrame({"o": obs[sp_col], "or": obs[ri_col]})
        for m, d in M.items():
            df[m] = d["sp"]
            df[m + "_r"] = d["ri"]
        da = [m for m in MODELLE if m in M]
        if len(da) < 2:
            continue
        df = df.dropna(subset=["o"] + da)
        if len(df) < 500:
            continue
        z = {"netz": netz, "station": kenn, "lat": la, "lon": lo, "kueste_km": round(km, 2), "gebiet": gebiet(la, lo),
             "stunden": len(df), "mess_mittel_kn": round(df["o"].mean(), 2)}
        stark = df["o"] >= 6
        z["ohne_d2"] = "icon_d2" not in M
        for m in da:
            z["mae_" + m] = round((df[m] - df["o"]).abs().mean(), 2)
            z["bias_" + m] = round((df[m] - df["o"]).mean(), 2)
            z["mae_ab8_" + m] = round((df[m] - df["o"])[df["o"] >= 8].abs().mean(), 2)
            z["richt_" + m] = round(richtfehler(df[m + "_r"][stark], df["or"][stark]).mean(), 1)
        zeilen.append(z)
        print("  %-14s %-42s %5d h  MAE " % (kenn, z["gebiet"][:42], len(df)) + "  ".join(
            "%s %.2f" % (m, z["mae_" + m]) for m in da) + " kn", flush=True)
    E = pd.DataFrame(zeilen)
    E.to_csv(AUS, index=False)
    print("\nMedian je Gebiet (MAE kn / Bias kn / Richtungsfehler ° bei >= 6 kn):")
    E["gebiet"] = np.where(E["ohne_d2"], "AUSSERHALB ICON-D2", E["gebiet"])
    for g, d in list(E.groupby("gebiet")) + [("ALLE mit D2", E[~E["ohne_d2"]])]:
        print("  %-46s n=%2d  " % (g, len(d)) + "  ".join(
            "%s %.2f/%+.2f/%.0f°" % ({"icon_d2": "D2", "icon_eu": "EU", "metno_nordic": "MEPS"}[m], d["mae_" + m].median(),
                                     d["bias_" + m].median(), d["richt_" + m].median()) for m in MODELLE if d["mae_" + m].notna().any()))
        sp_ = [c for c in ["mae_" + m for m in MODELLE] if d[c].notna().all()]
        print("      bestes Modell je Station:", dict(d[sp_].idxmin(axis=1).str[4:].value_counts()))
    print("Ergebnis:", AUS)


if __name__ == "__main__":
    main()
