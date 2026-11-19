# masterplan-3d · desarrollado por Gu Studio · https://www.gu.studio
"""Encaje volumétrico: el techo de cada parcela repartido en volúmenes, en uno o varios escenarios.

Cada escenario de proyecto.yaml asigna una tipología a cada uso (u ordenanza):

- filas_paralelas: bloques o adosados en filas paralelas al lado largo de la parcela; se busca
  el paso entre filas que llega al techo y luego se recortan los bloques a lo justo;
- filas_curvas:    bloques a lo largo de las curvas de nivel (laderas), con el intervalo que
  mejor se ajusta al techo;
- casas:           una casa por vivienda, repartidas por k-means y giradas según la pendiente;
- caja:            un único volumen que encoge la parcela hasta cuadrar con el techo.

Cada volumen guarda los grados de mar que se ven desde cada planta (si hay mar): rayos cada
grado hasta 16 km desde la fachada que mira pendiente abajo, solo con el relieve del MDT.

    python 05_encaje.py proyecto.yaml

Escribe salida/web/encaje.json y salida/control/encaje.png.
"""

import numpy as np
from scipy.cluster.vq import kmeans2
from shapely import affinity
from shapely.geometry import LineString, Point, Polygon, box as sbox, shape
from shapely.ops import substring
from shapely.prepared import prep

import mp3d

PARAMS = {"fondo": "depth", "plantas": "floors", "tramo": "seg", "separacion": "gap", "separaciones": "gaps",
          "paso_extra_max": "max_pitch_extra", "retranqueo": "setback", "tipo": "kind"}
KIND = {"filas_paralelas": "parallel", "filas_curvas": "rows", "casas": "houses", "caja": "box"}
DEFAULT = {"depth": 12.0, "floors": 2, "seg": 36.0, "gap": 8.0, "setback": 3.0}


def typology(t):
    out = dict(DEFAULT)
    for k, v in (t or {}).items():
        out[PARAMS.get(k, k)] = v
    out["kind"] = KIND.get(out.get("kind"), out.get("kind"))
    return out


# ---------------------------------------------------------------- tipologías


def contours(dem, poly, interval, offset):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    x0, y0, x1, y1 = poly.bounds
    xs, ys = np.arange(x0 - 4, x1 + 4, 2.0), np.arange(y0 - 4, y1 + 4, 2.0)
    X, Y = np.meshgrid(xs, ys)
    Z = dem.at(X.ravel(), Y.ravel()).reshape(X.shape)
    levels = np.arange(Z.min() + offset, Z.max(), interval)
    if len(levels) == 0:
        return []
    fig = plt.figure()
    cs = plt.contour(X, Y, Z, levels=levels)
    plt.close(fig)
    return [LineString(s) for segs in cs.allsegs for s in segs if len(s) >= 2]


def row_blocks(dem, poly, techo, t):
    inner = poly.buffer(-t["setback"])
    target = techo / t["floors"]
    best = None
    for interval in np.arange(3.0, 24.0, 0.5):
        for offset in (0.25, 0.5, 0.75):
            blocks, taken = [], Polygon()
            for line in contours(dem, poly, interval, offset * interval):
                clipped = line.intersection(inner.buffer(-t["depth"] / 2 + 0.5))
                for piece in getattr(clipped, "geoms", [clipped]):
                    if not isinstance(piece, LineString) or piece.length < 12:
                        continue
                    n = max(1, int(round((piece.length + t["gap"]) / (t["seg"] + t["gap"]))))
                    seg = (piece.length - (n - 1) * t["gap"]) / n
                    for k in range(n):
                        a = k * (seg + t["gap"])
                        axis = substring(piece, a, a + seg)
                        if axis.length < 10:
                            continue
                        b = axis.buffer(t["depth"] / 2, cap_style=2, join_style=2).intersection(inner)
                        if b.area < 80 or b.intersects(taken):
                            continue
                        blocks.append((axis, b))
                        taken = taken.union(b.buffer(5.0))
            area = sum(b.area for _, b in blocks)
            score = (0, area - target) if area >= target else (1, target - area)  # mejor pasarse y recortar
            if best is None or score < best[0]:
                best = (score, blocks, area)
    _, blocks, area = best
    if area > target:  # cada bloque se acorta a lo largo de su eje hasta cuadrar con el techo
        f = target / area
        out = []
        for axis, b in blocks:
            (x0, y0), (x1, y1) = axis.coords[0], axis.coords[-1]
            ang = np.degrees(np.arctan2(y1 - y0, x1 - x0))
            c = b.centroid
            bb = affinity.rotate(affinity.scale(affinity.rotate(b, -ang, origin=c), xfact=f, yfact=1.0, origin=c), ang, origin=c)
            ax = affinity.rotate(affinity.scale(affinity.rotate(axis, -ang, origin=c), xfact=f, yfact=1.0, origin=c), ang, origin=c)
            out.append((ax, bb))
        blocks = out
        area = sum(b.area for _, b in blocks)
    return blocks, area, 1.0


def parallel_rows(poly, techo, t):
    inner = poly.buffer(-t["setback"])
    r = poly.minimum_rotated_rectangle
    c = np.array(r.exterior.coords)[:4]
    _, i = max((np.linalg.norm(c[(i + 1) % 4] - c[i]), i) for i in range(4))
    ang = np.degrees(np.arctan2(*(c[(i + 1) % 4] - c[i])[::-1]))
    cen = poly.centroid
    rot = affinity.rotate(inner, -ang, origin=cen)
    x0, y0, x1, y1 = rot.bounds
    target = techo / t["floors"]
    best = None
    for gap in t.get("gaps") or [t["gap"]]:
        for pitch in np.arange(t["depth"] + 4, t["depth"] + t.get("max_pitch_extra", 40), 0.5):
            for off in (0.0, 0.33, 0.66):
                blocks = []
                y = y0 + t["depth"] / 2 + off * (pitch - t["depth"])
                while y + t["depth"] / 2 <= y1 + 0.01:
                    strip = sbox(x0 - 1, y - t["depth"] / 2, x1 + 1, y + t["depth"] / 2).intersection(rot)
                    for part in mp3d.poly_parts(strip):
                        px0, _, px1, _ = part.bounds
                        L = px1 - px0
                        if L < 10:
                            continue
                        n = max(1, int(round((L + gap) / (t["seg"] + gap))))
                        seg = (L - (n - 1) * gap) / n
                        for k in range(n):
                            a = px0 + k * (seg + gap)
                            b = sbox(a, y - t["depth"] / 2, a + seg, y + t["depth"] / 2).intersection(part)
                            if b.area > 60:
                                blocks.append(b)
                    y += pitch
                area = sum(b.area for b in blocks)
                score = (0, area - target) if area >= target else (1, target - area)  # mejor pasarse y recortar que quedarse corto
                if best is None or score < best[0]:
                    best = (score, blocks, area)
    _, blocks, area = best
    if area > target:
        f = target / area
        blocks = [affinity.scale(b, xfact=f, yfact=1.0, origin=b.centroid) for b in blocks]
        area = sum(b.area for b in blocks)
    return [(mp3d.eje_largo(affinity.rotate(b, ang, origin=cen).minimum_rotated_rectangle), affinity.rotate(b, ang, origin=cen)) for b in blocks], area, 1.0


def box_volume(poly, techo, floors, setback, max_floors=3):
    inner = poly.buffer(-setback)
    if inner.area * max_floors < techo:
        inner = poly.buffer(-2.0)
    floors = max(floors, min(max_floors, int(np.ceil(techo / max(inner.area, 1)))))
    foot, d = techo / floors, 0.0
    while inner.buffer(-d).area > foot and d < 60:
        d += 0.25
    return max(mp3d.poly_parts(inner.buffer(-d)), key=lambda q: q.area), floors


def houses(dem, poly, n, techo, t):
    inner = poly.buffer(-t["setback"])
    foot = techo / n / t["floors"]
    w = np.sqrt(foot / 1.3)
    l = foot / w
    x0, y0, x1, y1 = inner.bounds
    gx, gy = np.meshgrid(np.arange(x0, x1, 1.5), np.arange(y0, y1, 1.5))
    pts = np.c_[gx.ravel(), gy.ravel()]
    pi = prep(inner)
    pts = pts[[pi.contains(Point(p)) for p in pts]]
    cent, _ = kmeans2(pts, n, seed=np.random.default_rng(7), minit="++", iter=60)
    out = []
    for cx, cy in cent:
        gxv, gyv = dem.gradient(cx, cy)
        ang = np.degrees(np.arctan2(gyv, gxv)) + 90  # lado largo a lo largo de la curva de nivel
        b = Polygon([(-l / 2, -w / 2), (l / 2, -w / 2), (l / 2, w / 2), (-l / 2, w / 2)])
        out.append(affinity.translate(affinity.rotate(b, ang), cx, cy))
    return out, foot


def base_z(dem, poly):
    xs, ys = np.array(poly.exterior.coords).T
    z = dem.at(np.r_[xs, poly.centroid.x], np.r_[ys, poly.centroid.y])
    return float(np.percentile(z, 35))


def facade_points(dem, axis, poly, n_pts=3):
    pts = []
    for f in np.linspace(0.15, 0.85, n_pts):
        p = axis.interpolate(f, normalized=True)
        gx, gy = dem.gradient(p.x, p.y)
        down = np.array([-gx, -gy])
        nrm = np.linalg.norm(down)
        down = down / nrm if nrm > 1e-6 else np.array([0.0, -1.0])
        q = poly.exterior.interpolate(poly.exterior.project(Point(p.x + down[0] * 7, p.y + down[1] * 7)))
        pts.append((q.x + down[0] * 0.5, q.y + down[1] * 0.5, (np.degrees(np.arctan2(down[0], down[1])) + 360) % 360))
    return pts


# ---------------------------------------------------------------- encaje


class Encaje:
    def __init__(self, P, dem, origin, sea, far=None):
        self.P, self.dem, self.O, self.sea = P, dem, origin, sea
        self.far = far or dem  # MDT menos suavizado para los rayos
        self.rmax = float(P.get("vistas.alcance_m", 16000))

    def ring(self, g):
        return mp3d.ring_local(g, self.O)

    def fan(self, x, y, z, facing=None):
        return round(mp3d.sea_fan(self.far, x, y, z, facing, rmax=self.rmax), 1) if self.sea else None

    def mass(self, pid, uso, orden, techo, viv, polys, t, floors_override=None):
        dem, vols = self.dem, []
        total = sum(p.area for p in polys)
        shares = [p.area / total for p in polys]
        exact = [viv * w for w in shares]  # viviendas enteras por trozo sin perder el total (resto mayor)
        whole = [int(np.floor(e)) for e in exact]
        for i in np.argsort([-(e - w) for e, w in zip(exact, whole)])[:int(round(viv)) - sum(whole)]:
            whole[i] += 1
        for poly, share_p, nviv in zip(polys, shares, whole):
            ptecho, pviv = techo * share_p, viv * share_p
            base = {"parcela": pid, "uso": uso, "tipo": orden}
            if t["kind"] in ("rows", "parallel"):
                blocks, foot, scale = (parallel_rows(poly, ptecho, t) if t["kind"] == "parallel" else row_blocks(dem, poly, ptecho, t))
                if not blocks or foot * t["floors"] < 0.92 * ptecho:
                    b, _ = box_volume(poly, ptecho, t["floors"], t["setback"], t["floors"])
                    blocks, scale = [(mp3d.eje_largo(b.minimum_rotated_rectangle), b)], 1.0
                tot = sum(b.area for _, b in blocks)
                for axis, b in blocks:
                    z0 = base_z(dem, b)
                    fl = []
                    if self.sea:
                        fps = facade_points(dem, axis, b)
                        fl = [round(float(np.mean([self.fan(x, y, z0 + f * mp3d.FLOOR + mp3d.EYE, fc) for x, y, fc in fps])), 1) for f in range(t["floors"])]
                    vols.append({**base, "anillo": self.ring(b), "z": round(z0, 2), "plantas": int(t["floors"]), "casa": False,
                                 "techo_m2t": round(b.area * t["floors"] * scale, 1), "viviendas": round(pviv * b.area / tot, 2),
                                 "mar_grados_por_planta": fl})
            elif t["kind"] == "houses":
                if nviv < 1:
                    continue
                n = nviv
                boxes, foot = houses(dem, poly, n, ptecho, t)
                for b in boxes:
                    z0, c = base_z(dem, b), b.centroid
                    vols.append({**base, "anillo": self.ring(b), "z": round(z0, 2), "plantas": int(t["floors"]), "casa": True,
                                 "techo_m2t": round(foot * t["floors"], 1), "viviendas": 1,
                                 "mar_grados_por_planta": [self.fan(c.x, c.y, z0 + f * mp3d.FLOOR + mp3d.EYE) for f in range(t["floors"])] if self.sea else []})
            elif t["kind"] == "box":
                fl0 = int(floors_override or t["floors"])
                b, floors = box_volume(poly, ptecho, fl0, t["setback"], max_floors=max(fl0, int(t.get("plantas_max", fl0))))
                vols.append({**base, "anillo": self.ring(b), "z": round(base_z(dem, b), 2), "plantas": int(floors), "casa": False,
                             "techo_m2t": round(b.area * floors, 1), "viviendas": round(pviv, 2), "mar_grados_por_planta": []})
            else:
                raise SystemExit(f"Tipología desconocida: {t['kind']}")
        return vols

    def view_map(self, sector, spacing=15.0):
        x0, y0, x1, y1 = sector.bounds
        xs, ys = np.arange(x0 + spacing / 2, x1, spacing), np.arange(y0 + spacing / 2, y1, spacing)
        grid = np.full((len(ys), len(xs)), np.nan, dtype=np.float32)
        zone = prep(sector.buffer(spacing))
        for j, y in enumerate(ys):
            for i, x in enumerate(xs):
                if zone.contains(Point(x, y)):
                    grid[j, i] = mp3d.sea_fan(self.far, x, y, float(self.dem.at(x, y)[0]) + mp3d.EYE + 2 * mp3d.FLOOR, None, step_deg=3.0, rmax=self.rmax)
        return xs, ys, grid


def main():
    P = mp3d.proyecto()
    dem = mp3d.MDT(P, sigma=1.1)
    fc = P.leer_json(P.datos / "zonificacion.geojson")
    feats = fc["features"]
    sector = mp3d.sector_poligono(P)
    c = sector.centroid
    O = (round(c.x / 50) * 50.0, round(c.y / 50) * 50.0)
    sea = dem.has_sea() and P.get("vistas.mar", "auto") not in (False, "no")
    E = Encaje(P, dem, O, sea, mp3d.MDT(P, sigma=0.6))
    U = mp3d.usos(P)
    scen_cfg = P.get("escenarios") or [{"id": "plan", "nombre": "Plan aprobado", "tipologias": {}}]
    parcels, scen = [], {s["id"]: [] for s in scen_cfg}
    for f in feats:
        p, g = f["properties"], shape(f["geometry"])
        if p["uso"] == "limite_sector":
            continue
        polys = mp3d.poly_parts(g)
        entry = {"ids": p["ids"], "uso": p["uso"], "ordenanza": p.get("ordenanza"), "superficie_m2": p.get("superficie_m2"),
                 "techo_m2t": p.get("techo_m2t"), "viviendas": p.get("viviendas"),
                 "anillos": [E.ring(pp) for pp in polys],
                 "huecos": [[[round(x - O[0], 2), round(y - O[1], 2)] for x, y in list(i.coords)[:-1]] for pp in polys for i in pp.interiors]}
        if p["uso"] != "viario_y_cauce":
            x0, y0, x1, y1 = g.bounds
            gx, gy = np.meshgrid(np.arange(x0, x1, 4.0), np.arange(y0, y1, 4.0))
            pts = np.c_[gx.ravel(), gy.ravel()]
            pg = prep(g)
            pts = pts[[pg.contains(Point(q)) for q in pts]]
            if len(pts):
                zz = dem.at(pts[:, 0], pts[:, 1])
                sx = (dem.at(pts[:, 0] + 2.5, pts[:, 1]) - dem.at(pts[:, 0] - 2.5, pts[:, 1])) / 5
                sy = (dem.at(pts[:, 0], pts[:, 1] + 2.5) - dem.at(pts[:, 0], pts[:, 1] - 2.5)) / 5
                entry.update(cota_min=round(float(zz.min()), 1), cota_max=round(float(zz.max()), 1),
                             pendiente_media_pct=round(float(np.hypot(sx, sy).mean() * 100), 1))
        parcels.append(entry)
        if not p.get("techo_m2t") or not U.get(p["uso"], {}).get("lucrativo"):
            continue
        orden = (p.get("ordenanza") or "").split(" / ")[0]
        pid = ",".join(p["ids"]) if len(p["ids"]) > 1 else p["ids"][0]
        for s in scen_cfg:
            tip = s.get("tipologias") or {}
            t = tip.get(orden) or tip.get(p["uso"])
            if not t:
                continue
            ov = (s.get("plantas_por_parcela") or {}).get(p["ids"][0])
            vols = E.mass(pid, p["uso"], orden, p["techo_m2t"], p.get("viviendas") or 0, polys, typology(t), ov)
            scen[s["id"]] += vols
            got = sum(v['techo_m2t'] for v in vols)
            mp3d.log(f"{s['id']:10s} {pid:12s} {orden[:24]:24s} {len(vols):3d} volúmenes · techo {got:9.0f} / {p['techo_m2t']}"
                     + ("   ← no cabe todo el techo con estos parámetros (más plantas, menos retranqueo o menos fondo)" if got < 0.97 * p["techo_m2t"] else ""))
    vm = None
    if sea:
        xs, ys, grid = E.view_map(sector)
        mp3d.log("mapa de vistas", grid.shape, float(np.nanmin(grid)), float(np.nanmax(grid)))
        vm = {"x0": round(xs[0] - O[0], 2), "y0": round(ys[0] - O[1], 2), "paso": float(xs[1] - xs[0]), "cols": len(xs), "filas": len(ys),
              "altura_ojo_m": mp3d.EYE + 2 * mp3d.FLOOR, "grados": [None if np.isnan(v) else round(float(v)) for v in grid.ravel()]}
    else:
        mp3d.log("sin mar en el entorno: no se calculan vistas al mar")
    P.escribir_json(P.web / "encaje.json", {
        "origen_utm": O, "planta_m": mp3d.FLOOR, "hay_mar": sea,
        "limites": [E.ring(pp) for pp in mp3d.poly_parts(sector)],
        "parcelas": parcels,
        "escenarios": [{"id": s["id"], "nombre": s.get("nombre", s["id"]), "nota": s.get("nota", ""), "volumenes": scen[s["id"]],
                        "supuestos": s.get("tipologias")} for s in scen_cfg],
        "mapa_vistas": vm,
    })
    # control
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, axs = plt.subplots(1, len(scen_cfg), figsize=(9 * len(scen_cfg), 8), squeeze=False)
    for ax, s in zip(axs[0], scen_cfg):
        for pp in mp3d.poly_parts(sector):
            ax.plot(*pp.exterior.xy, "k--", lw=0.8)
        for f in feats:
            if f["properties"]["uso"] in ("limite_sector", "viario_y_cauce"):
                continue
            for pp in mp3d.poly_parts(shape(f["geometry"])):
                ax.fill(*pp.exterior.xy, color=U.get(f["properties"]["uso"], {}).get("color", "#ccc"), alpha=0.35, lw=0.3, ec="#999")
        for v in scen[s["id"]]:
            a = np.array(v["anillo"]) + O
            fan = max([x for x in v["mar_grados_por_planta"] if x is not None] or [0])
            ax.fill(a[:, 0], a[:, 1], color=plt.cm.viridis(min(fan, 160) / 160) if sea else "#c9a35a", lw=0.2, ec="k")
        ax.set_aspect("equal")
        ax.set_title(s.get("nombre", s["id"]))
    mp3d.guardar_figura(fig, P.control / "encaje.png")


if __name__ == "__main__":
    main()
