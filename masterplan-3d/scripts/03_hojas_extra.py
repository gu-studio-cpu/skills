# masterplan-3d · desarrollado por Gu Studio · https://www.gu.studio
"""Capas de otras hojas del expediente: huellas de edificación, hábitats, sombreados por color.

Cada hoja de «hojas_extra:» en proyecto.yaml se georreferencia como el plano de zonificación
(su propio límite del sector sobre la referencia) y se extrae con uno de tres métodos:

- rellenos:  rellenos vectoriales de un color (cubiertas grises de un plano de volúmenes);
- contornos: contornos cerrados de un color sin nada dentro (huellas dibujadas solo con línea);
- raster:    la hoja se rasteriza y se separan zonas por rango de color RGB (tramas punteadas,
             trianguladas o sombreados que no se pueden reconstruir como vector).

    python 03_hojas_extra.py proyecto.yaml

Escribe datos/capas_extra.geojson. Sin «hojas_extra:» no hace nada.
"""

import numpy as np
from scipy import ndimage
from shapely.geometry import Point, Polygon, mapping, shape
from shapely.ops import unary_union

import mp3d


def referencia(P, cfg):
    ref = unary_union([shape(f["geometry"]) for f in P.leer_json(P.ruta(P.get("limite.referencia", "datos/brutos/siu_sector.geojson")))["features"]])
    parte = cfg.get("referencia_parte")
    parts = mp3d.poly_parts(ref)
    if parte and len(parts) > 1:
        key = {"oeste": lambda g: g.centroid.x, "este": lambda g: -g.centroid.x, "sur": lambda g: g.centroid.y,
               "norte": lambda g: -g.centroid.y, "mayor": lambda g: -g.area}[parte]
        return min(parts, key=key)
    return ref


def contour_polys(mask, px_per_pt, off=(0, 0)):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig = plt.figure()
    cs = plt.contour(mask.astype(np.float32), levels=[0.5])
    plt.close(fig)
    rings = [Polygon(np.asarray(s) / px_per_pt + np.array(off)).buffer(0) for segs in cs.allsegs for s in segs if len(s) >= 4]
    rings = sorted([r for r in rings if not r.is_empty], key=lambda r: -r.area)
    g = Polygon()
    for r in rings:  # par-impar: los anillos interiores son huecos
        g = g.symmetric_difference(r)
    return g


def metodo_rellenos(H, cfg, T):
    polys = [mp3d.aplicar(T, p, H.m_per_pt) for p in H.rellenos(cfg["color"])]
    u = float(cfg.get("unir_m", 0.15))
    merged = unary_union([p.buffer(u) for p in polys]).buffer(-u)
    return [g for g in mp3d.poly_parts(merged) if g.area >= float(cfg.get("min_m2", 20))]


def metodo_contornos(H, cfg, T, scale):
    from PIL import Image, ImageDraw
    k = float(cfg.get("px_por_pt", 4.0))
    W, Hh = int(H.page.rect.width * k), int(H.page.rect.height * k)
    im = Image.new("1", (W, Hh), 0)
    dr = ImageDraw.Draw(im)
    for d in H.drawings:
        c = d.get("color") or d.get("fill")
        if mp3d.hx(c) != cfg["color"] or not H.en_mapa(d["rect"]):
            continue
        for it in d["items"]:
            if it[0] == "l":
                dr.line([(it[1].x * k, it[1].y * k), (it[2].x * k, it[2].y * k)], fill=1, width=2)
            elif it[0] == "c":
                dr.line([(x * k, y * k) for x, y in mp3d.bezier(it[1], it[2], it[3], it[4])], fill=1, width=2)
            elif it[0] == "re":
                r = it[1]
                dr.rectangle([r.x0 * k, r.y0 * k, r.x1 * k, r.y1 * k], outline=1, width=2)
    lines = np.array(im, dtype=bool)
    lab, n = ndimage.label(~lines)
    m2_px = (H.m_per_pt * scale / k) ** 2
    sizes = ndimage.sum(np.ones_like(lab), lab, index=np.arange(1, n + 1)) * m2_px
    objs = ndimage.find_objects(lab)
    lo, hi = float(cfg.get("min_m2", 40)), float(cfg.get("max_m2", 3500))
    out = []
    for i in np.where((sizes > lo) & (sizes < hi))[0]:
        sl = objs[i]
        sub = lab[sl] == i + 1
        if ndimage.binary_fill_holes(sub).sum() - sub.sum() > 30:  # con una isla dentro: es un lote, no una huella
            continue
        pad = ndimage.binary_dilation(np.pad(sub, 3), iterations=2)
        g = contour_polys(pad, k, off=((sl[1].start - 3) / k, (sl[0].start - 3) / k))
        parts = mp3d.poly_parts(g)
        if parts:
            out.append(mp3d.aplicar(T, max(parts, key=lambda q: q.area), H.m_per_pt).simplify(0.2))
    return out


def metodo_raster(H, cfg, T, capa):
    dpi = int(cfg.get("dpi", 144))
    k = dpi / 72
    pix = H.page.get_pixmap(dpi=dpi)
    a = np.frombuffer(pix.samples, np.uint8).reshape(pix.h, pix.w, pix.n)[:, :, :3].astype(np.int16)
    x0, y0, x1, y1 = H.zona
    keep = np.zeros(a.shape[:2], bool)
    keep[int(y0 * k):int(y1 * k), int(x0 * k):int(x1 * k)] = True
    lo, hi = np.array(capa["rgb_min"]), np.array(capa["rgb_max"])
    m = ((a >= lo) & (a <= hi)).all(2) & keep
    if capa.get("cierre"):
        m = ndimage.binary_closing(m, iterations=int(capa["cierre"]))
    if capa.get("rellenar_huecos"):
        m = ndimage.binary_fill_holes(m)
    if capa.get("apertura"):
        m = ndimage.binary_opening(m, iterations=int(capa["apertura"]))
    g = mp3d.aplicar(T, contour_polys(m, k), H.m_per_pt)
    return [p for p in mp3d.poly_parts(g.buffer(0)) if p.area >= float(capa.get("min_m2", 60))]


def main():
    P = mp3d.proyecto()
    hojas = P.get("hojas_extra") or []
    if not hojas:
        mp3d.log("Sin hojas_extra en proyecto.yaml: nada que hacer.")
        return
    zones = P.leer_json(P.datos / "zonificacion.geojson")["features"]
    plots = [(f["properties"]["ids"][0], f["properties"]["uso"], shape(f["geometry"])) for f in zones
             if f["properties"]["uso"] not in ("limite_sector", "viario_y_cauce")]
    sector = mp3d.sector_poligono(P)
    feats = []
    for cfg in hojas:
        H = mp3d.Hoja(P.ruta(cfg["pdf"]), cfg.get("pagina", 0), cfg["escala"], cfg.get("zona_mapa"), cfg.get("excluir"))
        L = cfg.get("limite") or {}
        pts = H.centros_relleno(L.get("color", "#000000"), L.get("max_lado", 30))
        ref = referencia(P, cfg)
        giro = str(cfg.get("giro", "libre"))
        T, st = mp3d.ajustar(mp3d.a_local(pts, H.m_per_pt), mp3d.densificar(ref, 1.0),
                             giros=np.arange(-8, 8.5, 1.0) if giro == "norte" else range(0, 360, 3),
                             escala_max=float(cfg.get("tolerancia_escala", 0.06)),
                             desplazamientos=((0, 0), (40, 0), (-40, 0), (0, 40), (0, -40)) if giro == "norte" else ((0, 0),))
        mp3d.log(cfg["clave"], "georreferencia", {k: round(v, 3) for k, v in st.items()})
        metodo = cfg.get("metodo", "rellenos")
        capas = cfg.get("capas") if metodo == "raster" else [{"clave": cfg["clave"], "nombre": cfg.get("nombre", cfg["clave"])}]
        for capa in capas:
            if metodo == "rellenos":
                geoms = metodo_rellenos(H, cfg, T)
            elif metodo == "contornos":
                geoms = metodo_contornos(H, cfg, T, st["escala"])
            else:
                geoms = metodo_raster(H, cfg, T, capa)
            n = 0
            for g in geoms:
                props = {"hoja": cfg["clave"], "clave": capa["clave"], "nombre": capa.get("nombre", capa["clave"]),
                         "estilo": capa.get("estilo", cfg.get("estilo", "relleno")), "color": capa.get("color_visor", cfg.get("color_visor", "#1f2937")),
                         "area_m2": round(g.area, 1)}
                if cfg.get("asignar_parcela", metodo != "raster"):
                    c = g.representative_point()
                    host = next(((pid, use, z) for pid, use, z in plots if z.buffer(2).contains(c)), None)
                    if not host or g.area > 0.85 * host[2].area:
                        continue
                    props["parcela"] = host[0]
                if metodo == "raster":
                    props["area_en_sector_m2"] = round(g.intersection(sector).area, 1)
                feats.append({"type": "Feature", "properties": props, "geometry": mapping(g.simplify(0.15))})
                n += 1
            tot = sum(f["properties"]["area_m2"] for f in feats if f["properties"]["clave"] == capa["clave"])
            mp3d.log(f"  {capa['clave']}: {n} polígonos, {tot:,.0f} m²".replace(",", "."))
    P.escribir_json(P.datos / "capas_extra.geojson", {"type": "FeatureCollection", "features": feats,
                                                      "meta": {"capas": [{"clave": c.get("clave"), "nombre": c.get("nombre"), "estilo": c.get("estilo", "relleno")}
                                                                         for c in hojas]}})


if __name__ == "__main__":
    main()
