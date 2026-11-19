# masterplan-3d · desarrollado por Gu Studio · https://www.gu.studio
"""Vistas al mar y sol proyectados sobre el suelo de cada parcela edificable.

Malla de 4 m dentro de cada parcela. En cada punto y a tres alturas de ojos (planta baja,
primera y segunda: 1,6 / 4,7 / 7,8 m sobre el terreno actual), un mismo haz de rayos cada 2°
da los grados de mar visibles mirando alrededor (hasta 16 km) y el horizonte del relieve, y con
él las horas de sol directo el 21 de diciembre, el 21 de junio y la media diaria del año.
Solo relieve (MDT de 5 m): ni edificios ni árboles.

Los valores van al visor como rejillas Uint8 en base64 por parcela (255 = fuera): mar en grados
(254 como máximo), sol en décimas de hora.

    python 08_parcelas.py proyecto.yaml

Escribe salida/web/parcelas.json.
"""

import base64
import datetime as dt
import time

import numpy as np
from scipy import ndimage
from shapely.geometry import Point, Polygon
from shapely.ops import unary_union
from shapely.prepared import prep

import mp3d

STEP = 4.0
AZ_STEP = 2.0
HEIGHTS = [mp3d.EYE, mp3d.EYE + mp3d.FLOOR, mp3d.EYE + 2 * mp3d.FLOOR]


def main():
    P = mp3d.proyecto()
    dem = mp3d.MDT(P, sigma=0.6)
    near = mp3d.MDT(P, sigma=1.1)
    enc = P.leer_json(P.web / "encaje.json")
    O = enc["origen_utm"]
    sea_on = bool(enc.get("hay_mar"))
    U = mp3d.usos(P)
    grid_uses = P.get("vistas.usos_malla") or [k for k, v in U.items() if v.get("lucrativo") or k in ("equipamiento", "ambito")]
    step = float(P.get("vistas.paso_malla_m", STEP))
    rmax = float(P.get("vistas.alcance_m", 16000))
    sector = unary_union([Polygon(np.array(r) + O) for r in enc["limites"]])
    lat, lon = P.a_wgs84(sector.centroid.x, sector.centroid.y)
    year = int(str(P.get("proyecto.fecha", dt.date.today().isoformat()))[:4])
    base = int(P.get("proyecto.utc_invierno", 1))

    tracks = {}
    for key, doy in (("dic", 355), ("jun", 172)):
        _, az, el = mp3d.day_track(doy, mp3d.utc_offset(doy, year, base), lat, lon, 5)
        tracks[key] = (az, el, 5 / 60)
    azs, els = [], []
    days = np.arange(4, 366, 7)
    for d in days:
        _, az, el = mp3d.day_track(int(d), mp3d.utc_offset(int(d), year, base), lat, lon, 10)
        azs.append(az)
        els.append(el)
    tracks["ano"] = (np.concatenate(azs), np.concatenate(els), 10 / 60 / len(days))

    AZ = np.arange(0, 360, AZ_STEP)
    R = mp3d.ray_set(rmax)
    DROP = R ** 2 / (2 * mp3d.EARTH_R) * (1 - mp3d.REFRACTION)
    SIN, COS = np.sin(np.radians(AZ))[:, None], np.cos(np.radians(AZ))[:, None]

    def node(x, y, z0):
        X, Y = x + SIN * R, y + COS * R
        inside = dem.inside(X, Y)
        row, col = dem.rc(X, Y)
        Z = ndimage.map_coordinates(dem.z, [row.ravel(), col.ravel()], order=1, mode="nearest").reshape(X.shape)
        sea, land = inside & (Z <= 0.5), inside & (Z > 0.5)
        Z = Z - DROP
        res = []
        for h in HEIGHTS:
            tan = (Z - (z0 + h)) / R
            run = np.maximum.accumulate(np.where(land, tan, -np.inf), axis=1)
            fan = 0.0
            if sea_on:
                prev = np.c_[np.full((len(AZ), 1), -np.inf), run[:, :-1]]
                fan = float((sea & (tan > prev)).any(axis=1).sum() * AZ_STEP)
            hz = np.r_[np.degrees(np.arctan(np.maximum(run[:, -1], 0)))]
            hz_c = np.r_[hz, hz[0]]
            sun = {k: float((el > np.interp(az, np.r_[AZ, 360.0], hz_c)).sum() * w) for k, (az, el, w) in tracks.items()}
            res.append((fan, sun))
        return res

    t0 = time.time()
    plots, total = [], 0
    for p in enc["parcelas"]:
        if p["uso"] not in grid_uses or not p.get("anillos"):
            continue
        g = unary_union([Polygon(np.array(r) + O) for r in p["anillos"]])
        x0, y0, x1, y1 = g.bounds
        xs, ys = np.arange(x0 + step / 2, x1, step), np.arange(y0 + step / 2, y1, step)
        if not len(xs) or not len(ys):
            continue
        pg = prep(g)
        layers = {f"{k}_{i}": np.full((len(ys), len(xs)), 255, np.uint8) for k in ("mar", "dic", "jun", "ano") for i in range(3)}
        n = 0
        for j, y in enumerate(ys):
            for i, x in enumerate(xs):
                if not pg.contains(Point(x, y)):
                    continue
                for k, (fan, sun) in enumerate(node(x, y, float(near.at(x, y)[0]))):
                    layers[f"mar_{k}"][j, i] = min(254, round(fan))
                    for key in ("dic", "jun", "ano"):
                        layers[f"{key}_{k}"][j, i] = min(254, round(sun[key] * 10))
                n += 1
        if not n:
            continue
        total += n
        m = layers["mar_2"][layers["mar_2"] < 255]
        d = layers["dic_0"][layers["dic_0"] < 255] / 10
        mp3d.log(f"{p['ids'][0]:8s} nodos {n:5d}  mar P2 media {m.mean():5.1f}° máx {m.max():3d}°  sol 21 dic PB {d.min():.1f}–{d.max():.1f} h   ({time.time() - t0:.0f} s)")
        plots.append({"ids": p["ids"], "uso": p["uso"], "x0": round(xs[0] - O[0], 2), "y0": round(ys[0] - O[1], 2), "paso": step,
                      "nx": len(xs), "ny": len(ys), "capas": {k: base64.b64encode(v.tobytes()).decode() for k, v in layers.items()}})
    P.escribir_json(P.web / "parcelas.json", {
        "paso": step, "alturas_m": HEIGHTS, "paso_azimut": AZ_STEP, "hay_mar": sea_on,
        "codificacion": {"mar": "grados de mar visibles (máx. 254)", "dic": "décimas de hora de sol directo el 21 de diciembre",
                         "jun": "décimas de hora el 21 de junio", "ano": "décimas de hora de sol al día, media del año", "fuera": 255},
        "parcelas": plots})
    mp3d.log("nodos", total, "en", round(time.time() - t0), "s")


if __name__ == "__main__":
    main()
