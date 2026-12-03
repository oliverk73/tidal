#!/usr/bin/env python3
"""
Testserie fuer den Segel-Router (3.12.2026): viele Routen rechnen und jede automatisch pruefen.

    python3 py/routing_test.py                     # alle Faelle, Abfahrt morgen 06:00 UTC
    python3 py/routing_test.py --nur elbe,nok      # nur Faelle, deren Name das enthaelt
    python3 py/routing_test.py --t0 2026-12-04T06:00 --pause 20

Pruefungen je Route (Fehler = F, Warnung = W):
  land     F  Strecke ueber Land (OSM-Land minus OSM-Fluesse minus Kanaele), Probe alle ~40 m, 40-m-Raster je Kachel
  sperr    W  Strecke in OpenSeaMap-Sperrgebieten
  wind     F  Segelpunkt mit |TWA| < Wendewinkel der Polare - 3° (Router prueft Wind ueber Wasser, Punkt hat Wind ueber Grund)
  tiefe    F  Punkt in Fahrt mit Wassertiefe < Tiefgang + Reserve (nur wo der Router die Tiefe kennt)
  zeit     F  Zeiten nicht aufsteigend
  nacht    F  mit „Nachtfahrt vermeiden“ mehr als 15 min Fahrt bei Nacht
  grenzen  W  Fahrt bei Wind > max_wind oder Welle > max_welle
  umweg    W  Strecke > 2,5 x Luftlinie (Fjorde/Fluesse koennen das zu Recht)
  tempo    W  Luftlinie / Fahrzeit < 1 kn
  kanal    F  erwarteter Kanal nicht benutzt / nicht erwarteter benutzt
  erwartung F Fall sollte scheitern und rechnet / sollte rechnen und scheitert

Ergebnis: quellen/routing/tests/<lauf>/ mit je Fall <name>.json (ganze Route, fuer die Karte), bericht.json, bericht.txt;
Vergleich mit dem vorigen Lauf (Dauer > 10 % anders) nur aussagekraeftig bei gleicher Abfahrt und Vorhersage.
Wetter seit 3.12.2026 aus eigenen DWD-Laeufen (py/wetter_dwd.py), Open-Meteo nur ausserhalb/als Reserve (10 000
Gitterpunkte/Tag frei -> Pausen; Cache 30 min). Reproduzierbar: --stand YYYYMMDDHH (Laeufe werden aufbewahrt).
    python3 py/routing_test.py --stand 2026120300 --pause 2      # festes Wetter, Vergleich mit Vorlauf aussagekraeftig
    python3 py/routing_test.py --wetter openmeteo                # alter Weg zum Vergleich
"""
import argparse
import datetime as dt
import glob
import json
import math
import os
import sys
import time
import traceback

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import segel_router as R  # noqa: E402
import segel_land  # noqa: E402
import segel_fluesse  # noqa: E402
import segel_kanaele  # noqa: E402
import segel_sperr  # noqa: E402
import segel_polare  # noqa: E402

BASIS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ORDNER = os.path.join(BASIS, "quellen", "routing", "tests")
PROBE_KM = 0.04
KACHEL = 0.25          # Grad
RAND_KM = 0.3          # am Start/Ziel (Eingabe liegt oft im Hafenbecken/an Land) nicht pruefen

# name, start, ziel, boot, optionen, erwartung
# erwartung: kanal=[Name-Teil] (muss benutzt werden), scheitern=True, scheitern_monate=[..] (nur dann),
# kein_kanal=True, bekannt="Grund" (bekannte Schwaeche: Fehler werden als BEKANNT gezaehlt, nicht als neu)
FAELLE = [
    # --- Ostsee
    ("kiel_strande_laboe", (54.435, 10.175), (54.410, 10.225), "bavaria-37", {}, {}),
    ("kiel_heiligenhafen", (54.435, 10.175), (54.378, 11.000), "bavaria-37", {}, {}),
    ("marstal_aeroeskoebing", (54.855, 10.520), (54.892, 10.418), "bavaria-37", {}, {}),
    ("rostock_gedser", (54.183, 12.090), (54.570, 11.930), "bavaria-37", {}, {}),
    ("stralsund_hiddensee", (54.318, 13.100), (54.545, 13.115), "bavaria-37", {},
     {"bekannt": "schmale gebaggerte Bodden-Rinnen fehlen (EMODnet flachster Wert je Zelle)"}),
    ("kiel_kopenhagen_nacht", (54.380, 10.190), (55.690, 12.600), "bavaria-37", {"nacht_meiden": True}, {}),
    ("kiel_goeteborg_langedrag", (54.380, 10.190), (57.670, 11.850), "bavaria-37", {}, {}),
    ("strande_bremerhaven_nok", (54.430, 10.170), (53.540, 8.570), "bavaria-37", {}, {"kanal": ["Kiel"]}),
    ("strande_bremerhaven_ohne_motor", (54.430, 10.170), (53.540, 8.570), "bavaria-37", {"motor": False},
     {"kein_kanal": True, "bekannt": "um Skagen, 3,5-km-Gitter: Engstellen (Belte) nur grob, Reste ueber Land"}),
    # --- Nordsee / Wattenmeer / Tidefluesse
    ("helgoland_cuxhaven_watt", (54.180, 7.890), (53.870, 8.710), "bavaria-37", {}, {}),
    ("cuxhaven_hamburg_elbe", (53.870, 8.710), (53.543, 9.970), "bavaria-37", {}, {}),
    ("harlingen_terschelling", (53.172, 5.410), (53.360, 5.220), "bavaria-37", {}, {}),
    ("ijmuiden_scheveningen", (52.465, 4.570), (52.100, 4.260), "bavaria-37", {}, {}),
    ("vlissingen_antwerpen_schelde", (51.440, 3.580), (51.240, 4.400), "bavaria-37", {}, {}),
    ("lehavre_rouen_seine", (49.480, 0.100), (49.440, 1.080), "bavaria-37", {}, {}),
    ("saintnazaire_paimboeuf_loire", (47.270, -2.200), (47.290, -2.030), "bavaria-37", {}, {}),
    ("royan_bordeaux_gironde", (45.620, -1.030), (44.860, -0.550), "bavaria-37", {}, {}),
    # --- Aermelkanal / Bretagne / Irische See
    ("lymington_cowes_solent", (50.755, -1.535), (50.765, -1.297), "bavaria-37", {}, {}),
    ("lymington_yarmouth_ohne_motor", (50.738, -1.512), (50.708, -1.500), "bavaria-37", {"motor": False}, {}),
    ("cowes_cherbourg", (50.770, -1.300), (49.645, -1.620), "bavaria-37", {}, {}),
    ("dover_calais_vtg", (51.110, 1.330), (50.970, 1.860), "bavaria-37", {}, {}),
    ("lehavre_cowes_nacht", (49.480, 0.100), (50.770, -1.300), "bavaria-37", {"nacht_meiden": True},
     {"scheitern_monate": [10, 11, 12, 1, 2, 3]}),   # Winter: 100 sm ohne Hafen > Tageslicht
    ("plymouth_falmouth", (50.355, -4.140), (50.150, -5.060), "bavaria-37", {}, {}),
    ("roscoff_brest", (48.720, -3.970), (48.380, -4.490), "bavaria-37", {}, {}),
    ("holyhead_dunlaoghaire", (53.315, -4.630), (53.300, -6.130), "bavaria-37", {}, {}),
    # --- Norwegen / Schottland
    ("bergen_haugesund", (60.395, 5.315), (59.412, 5.270), "bavaria-37", {}, {}),
    ("inverness_fortwilliam_caledonian", (57.490, -4.230), (56.820, -5.110), "bavaria-37", {}, {"kanal": ["Caledonian"]}),
    # --- Mittelmeer / Kanaele weltweit
    ("marseille_porquerolles", (43.290, 5.360), (43.000, 6.200), "bavaria-37", {}, {}),
    ("lido_chioggia", (45.420, 12.430), (45.230, 12.300), "bavaria-37", {}, {}),
    ("korinth_kanal", (37.985, 22.950), (37.910, 23.010), "bavaria-37", {}, {"kanal": ["Corinth", "Korinth"]}),
    ("panama_colon_balboa", (9.360, -79.900), (8.950, -79.560), "bavaria-37", {}, {"kanal": ["Panama"]}),
    ("gota_mem_sjoetorp", (58.479, 16.418), (58.838, 13.985), "bavaria-37", {}, {"kanal": ["Göta"]}),
    ("gota_mem_motala_nacht", (58.479, 16.418), (58.540, 15.040), "bavaria-37", {"nacht_meiden": True}, {"kanal": ["Göta"]}),
    # --- ausserhalb EMODnet (keine Tiefe)
    ("annapolis_baltimore", (38.970, -76.480), (39.265, -76.580), "bavaria-37", {}, {}),
    # --- andere Boote
    ("jolle_ilca7_kieler_foerde", (54.420, 10.200), (54.470, 10.250), "jolle-ilca-7", {}, {}),
    ("kat_hobie16_warnemuende", (54.185, 12.085), (54.150, 11.760), "jolle-hobie-16", {}, {}),
    ("hanse_kiel_heiligenhafen_regatta", (54.435, 10.175), (54.378, 11.000), "hanse-320",
     {"ohne_spi": False, "reffen_ab": 0, "leistung": 0.95}, {}),
    # --- muss scheitern
    ("zu_weit", (54.380, 10.190), (43.300, 5.360), "bavaria-37", {}, {"scheitern": True}),
]


def _km(la1, lo1, la2, lo2):
    return R._km(la1, lo1, la2, lo2)


def _proben(punkte):
    """Probepunkte (la, lo, idx) alle ~PROBE_KM laengs der Route, ohne die ersten/letzten RAND_KM und ohne Liegeplatz."""
    out = []
    ges = sum(_km(a["la"], a["lo"], b["la"], b["lo"]) for a, b in zip(punkte, punkte[1:]))
    s = 0.0
    for i, (a, b) in enumerate(zip(punkte, punkte[1:])):
        d = _km(a["la"], a["lo"], b["la"], b["lo"])
        if a.get("modus") in ("nacht", "warten") and d < 0.05:
            s += d
            continue
        n = max(1, int(d / PROBE_KM))
        for k in range(n):
            f = k / n
            pos = s + d * f
            if RAND_KM < pos < ges - RAND_KM:
                out.append((a["la"] + (b["la"] - a["la"]) * f, a["lo"] + (b["lo"] - a["lo"]) * f, i))
        s += d
    return out


def _pruef_raster(proben):
    """je Probe: (land, sperr) als bool-Arrays; Raster je 0,25°-Kachel mit ~40 m."""
    P = np.array([(p[0], p[1]) for p in proben]) if proben else np.zeros((0, 2))
    land = np.zeros(len(P), bool)
    sperr = np.zeros(len(P), bool)
    if not len(P):
        return land, sperr
    ki = np.floor(P[:, 0] / KACHEL).astype(int)
    kj = np.floor(P[:, 1] / KACHEL).astype(int)
    for a, b in sorted(set(zip(ki.tolist(), kj.tolist()))):
        m = (ki == a) & (kj == b)
        s, n, w, e = a * KACHEL, (a + 1) * KACHEL, b * KACHEL, (b + 1) * KACHEL
        ny = int(math.ceil(KACHEL * 111.2 / PROBE_KM))
        nx = int(math.ceil(KACHEL * 111.2 * math.cos(math.radians((s + n) / 2)) / PROBE_KM))
        L = segel_land.raster(s, n, w, e, ny, nx)
        F = segel_fluesse.raster(s, n, w, e, ny, nx)
        K = segel_kanaele.raster(s, n, w, e, ny, nx, breite_px=3)[0]
        W = L & ~F & ~K
        S = segel_sperr.raster(s, n, w, e, ny, nx)[0] & ~K
        ii = np.clip(((n - P[m, 0]) / (n - s) * ny).astype(int), 0, ny - 1)
        jj = np.clip(((P[m, 1] - w) / (e - w) * nx).astype(int), 0, nx - 1)
        land[m] = W[ii, jj]
        sperr[m] = S[ii, jj]
    return land, sperr


def pruefen(name, r, boot, opt, erw):
    o = r["optionen"]
    pk = r["punkte"]
    F, W = [], []
    # land / sperr
    pr = _proben(pk)
    land, sperr = _pruef_raster(pr)
    land_km = float(land.sum()) * PROBE_KM
    if land_km > 0.2:
        idx = sorted({pr[i][2] for i in np.where(land)[0]})
        erste = pr[int(np.where(land)[0][0])]
        F.append("land %.2f km über Land (Punkte %s…, erster bei %.4f, %.4f)" % (land_km, idx[:5], erste[0], erste[1]))
    sperr_km = float(sperr.sum()) * PROBE_KM
    if sperr_km > 0.2:
        erste = pr[int(np.where(sperr)[0][0])]
        W.append("sperr %.2f km im Sperrgebiet (erster bei %.4f, %.4f)" % (sperr_km, erste[0], erste[1]))
    # wind
    P = segel_polare.polare(boot, ohne_spi=o["ohne_spi"])
    gegen = [p for p in pk if p.get("modus") in ("stb", "bb") and abs(p.get("twa", 180)) < float(P.wendewinkel(p["tws"])) - 3]
    if gegen:
        p = min(gegen, key=lambda q: abs(q["twa"]))
        F.append("wind %d Segelpunkte gegen den Wind (schlimmster TWA %d° bei TWS %.1f, Wendewinkel %.0f°)"
                 % (len(gegen), p["twa"], p["tws"], P.wendewinkel(p["tws"])))
    # tiefe
    try:
        tg = float(r["boot"].get("tiefgang") or 2.0)
    except (TypeError, ValueError):
        tg = 2.0
    brauch = tg + o["reserve_m"]
    flach = [p for p in pk if "tiefe" in p and p.get("modus") not in ("nacht", "warten") and -50 < p["tiefe"] < brauch - 0.05]
    if flach:
        p = min(flach, key=lambda q: q["tiefe"])
        F.append("tiefe %d Punkte zu flach (min %.1f m < %.1f m bei %.4f, %.4f)" % (len(flach), p["tiefe"], brauch, p["la"], p["lo"]))
    # zeit
    rueck = [i for i in range(len(pk) - 1) if pk[i + 1]["t"] < pk[i]["t"]]
    if rueck:
        F.append("zeit %d Rücksprünge (erster nach Punkt %d)" % (len(rueck), rueck[0]))
    # nacht
    if o.get("nacht_meiden"):
        nh = sum(pk[i + 1]["t"] - pk[i]["t"] for i in range(len(pk) - 1)
                 if pk[i].get("nacht") and pk[i].get("modus") not in ("nacht", "warten")) / 3600
        if nh > 0.25:
            F.append("nacht %.1f h Fahrt bei Nacht trotz „Nachtfahrt vermeiden“" % nh)
    # grenzen
    fahrt = [p for p in pk if p.get("modus") not in ("nacht", "warten")]
    zu = [p for p in fahrt if p["tws"] > o["max_wind"] + 1 or p.get("hs", 0) > o["max_welle"] + 0.1]
    if zu:
        W.append("grenzen %d Punkte über Wind-/Wellengrenze (max TWS %.1f, Hs %.1f)"
                 % (len(zu), max(p["tws"] for p in zu), max(p.get("hs", 0) for p in zu)))
    # umweg / tempo
    if r["luftlinie_sm"] > 0 and r["strecke_sm"] / r["luftlinie_sm"] > 2.5:
        W.append("umweg Strecke %.1f sm = %.1f x Luftlinie" % (r["strecke_sm"], r["strecke_sm"] / r["luftlinie_sm"]))
    if r["fahrt_h"] > 0 and r["luftlinie_sm"] / r["fahrt_h"] < 1.0:
        W.append("tempo nur %.2f kn auf der Luftlinie" % (r["luftlinie_sm"] / r["fahrt_h"]))
    # kanal
    kan = [h for h in r.get("hinweise", []) if h in _kanal_hinweise()]
    if erw.get("kanal") and not any(any(x.lower() in h.lower() for x in erw["kanal"]) for h in kan):
        F.append("kanal erwarteter Kanal %s nicht benutzt" % "/".join(erw["kanal"]))
    if erw.get("kein_kanal") and kan:
        F.append("kanal Kanal benutzt, obwohl nicht erwartet: %s" % kan[0][:80])
    return F, W, {"land_km": round(land_km, 2), "sperr_km": round(sperr_km, 2), "proben": len(pr)}


def _kanal_hinweise():
    return {k[4]["hinweis"] for k in segel_kanaele.KANAELE}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--nur", default="")
    ap.add_argument("--t0", default="")
    ap.add_argument("--pause", type=float, default=20.0)
    ap.add_argument("--stand", default="", help="YYYYMMDDHH: festes Wetter (je Modell neuester DWD-Lauf <= Stand), "
                                                "Laeufe werden in behalten.txt eingetragen; Abfahrt dann Stand + 6 h")
    ap.add_argument("--wetter", default="dwd", choices=["dwd", "openmeteo"])
    a = ap.parse_args()
    os.environ["SEGEL_WETTER"] = a.wetter
    if a.stand:
        import wetter_dwd
        os.environ["SEGEL_WETTER_STAND"] = a.stand
        beh = os.path.join(wetter_dwd.ORDNER, "behalten.txt")
        alt_ = set(open(beh).read().split("\n")) if os.path.exists(beh) else set()
        with open(beh, "a") as f:
            for m in wetter_dwd.MODELLE:
                l_ = wetter_dwd._lauf_fuer(m)
                if l_ and "%s %s" % (m, l_) not in alt_:
                    f.write("%s %s\n" % (m, l_))
    if a.t0:
        t0 = dt.datetime.fromisoformat(a.t0).replace(tzinfo=dt.timezone.utc)
    elif a.stand:
        t0 = dt.datetime.strptime(a.stand, "%Y%m%d%H").replace(tzinfo=dt.timezone.utc) + dt.timedelta(hours=6)
    else:
        t0 = (dt.datetime.now(dt.timezone.utc) + dt.timedelta(days=1)).replace(hour=6, minute=0, second=0, microsecond=0)
    nur = [x for x in a.nur.split(",") if x]
    faelle = [f for f in FAELLE if not nur or any(x in f[0] for x in nur)]
    lauf = dt.datetime.now().strftime("%Y%m%d_%H%M")
    ziel = os.path.join(ORDNER, lauf)
    os.makedirs(ziel, exist_ok=True)
    vorige = sorted(d for d in glob.glob(os.path.join(ORDNER, "*", "bericht.json")) if not d.startswith(ziel))
    alt = {}
    for vp in reversed(vorige):                     # Vergleich nur mit gleichem Wetter (Stand und Quelle)
        with open(vp) as f:
            vb = json.load(f)
        if vb.get("stand", "") == a.stand and vb.get("wetter", "openmeteo") == a.wetter:
            alt = {x["name"]: x for x in vb["faelle"]}
            break
    print("Lauf %s, Abfahrt %s UTC, %d Fälle" % (lauf, t0.strftime("%Y-%m-%d %H:%M"), len(faelle)), flush=True)
    erg = []
    for n_, (name, start, ende, boot, opt, erw) in enumerate(faelle):
        if erw.get("scheitern_monate"):
            erw = dict(erw, scheitern=t0.month in erw["scheitern_monate"])
        if n_:
            time.sleep(a.pause)
        uhr = time.time()
        e = {"name": name, "boot": boot, "optionen": opt, "start": start, "ziel": ende}
        try:
            r = R.route(start, ende, t0.timestamp(), boot=boot, **opt)
        except R.Fehler as x:
            e.update(status="scheitert", meldung=str(x), F=[] if erw.get("scheitern") else ["erwartung Route scheitert: %s" % x], W=[])
        except Exception as x:                                       # noqa: BLE001
            e.update(status="absturz", meldung="%s: %s" % (type(x).__name__, x), F=["absturz %s" % traceback.format_exc(limit=3)], W=[])
        else:
            F, W, mess = pruefen(name, r, boot, opt, erw)
            if erw.get("scheitern"):
                F.append("erwartung sollte scheitern, rechnet aber")
            e.update(status="ok", F=F, W=W, mess=mess, dauer_h=r["dauer_h"], fahrt_h=r["fahrt_h"], strecke_sm=r["strecke_sm"],
                     luftlinie_sm=r["luftlinie_sm"], motor_h=r["motor_h"], warten_h=r["warten_h"], wenden=r["wenden"],
                     hinweise=r["hinweise"], wind=r["quellen"]["wind"], wellen=r["quellen"]["wellen"])
            with open(os.path.join(ziel, name + ".json"), "w") as f:
                json.dump(r, f, ensure_ascii=False)
            if name in alt and alt[name].get("dauer_h") and abs(r["dauer_h"] / alt[name]["dauer_h"] - 1) > 0.10:
                e["W"].append("vergleich Dauer %.1f h statt %.1f h im vorigen Lauf" % (r["dauer_h"], alt[name]["dauer_h"]))
        e["rechenzeit_s"] = round(time.time() - uhr, 1)
        if erw.get("bekannt") and e["F"]:
            e["bekannt"] = erw["bekannt"]
            e["W"] = ["BEKANNT (%s): %s" % (erw["bekannt"], x.splitlines()[0]) for x in e["F"]] + e["W"]
            e["F"] = []
        erg.append(e)
        kurz = ("%.1f h, %.1f sm" % (e["dauer_h"], e["strecke_sm"])) if e["status"] == "ok" else e["meldung"][:70]
        print("%-36s %-9s %-5s %s  [%.0f s]" % (name, e["status"], "FEHLER" if e["F"] else ("warn" if e["W"] else "ok"), kurz,
                                               e["rechenzeit_s"]), flush=True)
        for x in e["F"]:
            print("    F " + x.splitlines()[0] if x.startswith("absturz") else "    F " + x, flush=True)
        for x in e["W"]:
            print("    W " + x, flush=True)
        with open(os.path.join(ziel, "bericht.json"), "w") as f:
            json.dump({"lauf": lauf, "t0": t0.isoformat(), "wetter": a.wetter, "stand": a.stand, "faelle": erg}, f,
                  ensure_ascii=False, indent=1)
    nF = sum(1 for e in erg if e["F"])
    nW = sum(1 for e in erg if e["W"] and not e["F"])
    zeilen = ["Lauf %s, Abfahrt %s UTC, Wetter %s%s: %d Fälle, %d mit Fehlern, %d nur Warnungen"
              % (lauf, t0.isoformat(), a.wetter, " Stand " + a.stand if a.stand else "", len(erg), nF, nW), ""]
    for e in erg:
        zeilen.append("%-36s %s" % (e["name"], "FEHLER" if e["F"] else ("warn" if e["W"] else "ok")))
        zeilen += ["    F " + x.splitlines()[0] for x in e["F"]] + ["    W " + x for x in e["W"]]
    with open(os.path.join(ziel, "bericht.txt"), "w") as f:
        f.write("\n".join(zeilen) + "\n")
    print("\n".join(zeilen[:1]))
    print("Bericht:", os.path.join(ziel, "bericht.txt"))


if __name__ == "__main__":
    main()
