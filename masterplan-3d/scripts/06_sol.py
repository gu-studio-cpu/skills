# masterplan-3d · desarrollado por Gu Studio · https://www.gu.studio
"""Sol: horizonte del relieve y horas de sol directo.

- Horizonte de cada parcela (cada 2°), visto desde su punto interior a 1,6 m: el visor dibuja
  con él la carta solar y calcula las horas de sol en el navegador.
- Mapa de horas de sol directo el 21 de diciembre y el 21 de junio sobre el sector (malla de 15 m).
- Horas de sol en la fachada principal de cada volumen y planta, en las dos fechas.

Solo el relieve hace sombra aquí (MDT de 5 m). Las sombras entre volúmenes las dibuja el visor.

    python 06_sol.py proyecto.yaml

Escribe salida/web/sol.json.
"""

import datetime as dt

import numpy as np
from shapely.geometry import Point, Polygon
from shapely.ops import unary_union
from shapely.prepared import prep

import mp3d

AZ_STEP = 2.0


def main():
    P = mp3d.proyecto()
    dem = mp3d.MDT(P, sigma=0.6)
    enc = P.leer_json(P.web / "encaje.json")
    O = enc["origen_utm"]
    sector = unary_union([Polygon(np.array(r) + O) for r in enc["limites"]])
    c = sector.centroid
    lat, lon = P.a_wgs84(c.x, c.y)
    year = int(str(P.get("proyecto.fecha", dt.date.today().isoformat()))[:4])
    base = int(P.get("proyecto.utc_invierno", 1))
    dates = {"21 dic": (355, mp3d.utc_offset(355, year, base)), "21 jun": (172, mp3d.utc_offset(172, year, base))}
    tracks = {k: mp3d.day_track(d, off, lat, lon) for k, (d, off) in dates.items()}
    for k, (h, az, el) in tracks.items():
        mp3d.log(k, "sol astronómico", round(len(h) * 5 / 60, 2), "h, altura máxima", round(float(el.max()), 1), "°")

    horizons = {}
    for p in enc["parcelas"]:
        if not p.get("anillos") or p["uso"] == "viario_y_cauce":
            continue
        pt = Polygon(max(p["anillos"], key=lambda r: Polygon(r).area)).representative_point()
        x, y = pt.x + O[0], pt.y + O[1]
        z = float(dem.at(x, y)[0])
        hz = mp3d.horizon(dem, x, y, z + mp3d.EYE, AZ_STEP)
        horizons[p["ids"][0]] = {"punto": [round(pt.x, 1), round(pt.y, 1)], "cota": round(z, 1), "horizonte": [round(float(v), 1) for v in hz],
                                 **{f"horas_{k.replace(' ', '_')}": round(mp3d.sun_hours(hz, tr, AZ_STEP), 2) for k, tr in tracks.items()}}
    mp3d.log("horizontes de", len(horizons), "parcelas")

    def one_volume(v):
        if not v["viviendas"]:
            return None
        poly = Polygon(np.array(v["anillo"]) + O)
        cc = poly.centroid
        if v.get("casa"):
            pts = [(cc.x, cc.y, None)]
        else:  # punto de fachada: lado pendiente abajo del centro del bloque
            gx, gy = dem.gradient(cc.x, cc.y)
            down = np.array([-gx, -gy])
            n = np.linalg.norm(down)
            down = down / n if n > 1e-6 else np.array([0.0, -1.0])
            q = poly.exterior.interpolate(poly.exterior.project(Point(cc.x + down[0] * 10, cc.y + down[1] * 10)))
            pts = [(q.x + down[0] * 0.5, q.y + down[1] * 0.5, (np.degrees(np.arctan2(down[0], down[1])) + 360) % 360)]
        out = {k: [] for k in dates}
        for f in range(v["plantas"]):
            zf = v["z"] + f * enc["planta_m"] + mp3d.EYE
            for k, tr in tracks.items():
                out[k].append(round(float(np.mean([mp3d.sun_hours(mp3d.horizon(dem, x, y, zf, AZ_STEP), tr, AZ_STEP, fc) for x, y, fc in pts])), 2))
        return {"21_dic": out["21 dic"], "21_jun": out["21 jun"]}

    vols = {s["id"]: [one_volume(v) for v in s["volumenes"]] for s in enc["escenarios"]}

    # mapa del sector (misma malla que el de vistas, o una propia si no hay mar)
    x0, y0, x1, y1 = sector.bounds
    vm = enc.get("mapa_vistas") or {"x0": x0 + 7.5 - O[0], "y0": y0 + 7.5 - O[1], "paso": 15.0,
                                    "cols": len(np.arange(x0 + 7.5, x1, 15.0)), "filas": len(np.arange(y0 + 7.5, y1, 15.0))}
    zone = prep(sector.buffer(15))
    grid = {k: [] for k in dates}
    for j in range(vm["filas"]):
        for i in range(vm["cols"]):
            x, y = O[0] + vm["x0"] + i * vm["paso"], O[1] + vm["y0"] + j * vm["paso"]
            if not zone.contains(Point(x, y)):
                for k in dates:
                    grid[k].append(None)
                continue
            hz = mp3d.horizon(dem, x, y, float(dem.at(x, y)[0]) + mp3d.EYE, AZ_STEP, rmax=5000)
            for k, tr in tracks.items():
                grid[k].append(round(mp3d.sun_hours(hz, tr, AZ_STEP), 1))
    vals = [v for v in grid["21 dic"] if v is not None]
    mp3d.log("mapa 21 dic: mín", min(vals), "media", round(float(np.mean(vals)), 2), "máx", max(vals))
    P.escribir_json(P.web / "sol.json", {
        "lat": lat, "lon": lon, "paso_azimut": AZ_STEP, "anio": year, "utc_invierno": base,
        "fechas": {k: {"dia": d, "utc": off, "horas_sol_astronomico": round(len(tracks[k][0]) * 5 / 60, 2)} for k, (d, off) in dates.items()},
        "parcelas": horizons, "volumenes": vols,
        "mapa": {"x0": vm["x0"], "y0": vm["y0"], "paso": vm["paso"], "cols": vm["cols"], "filas": vm["filas"], "21_dic": grid["21 dic"], "21_jun": grid["21 jun"]},
    })


if __name__ == "__main__":
    main()
