# masterplan-3d · desarrollado por Gu Studio · https://www.gu.studio
"""Parcelas, límite y afecciones del plano de zonificación, georreferenciados sobre la delimitación oficial.

El plano es un PDF vectorial sin coordenadas. Cada uso está dibujado con una trama de un
color (y a veces un grosor); el polígono de la parcela es la unión de sus líneas de trama.
Las etiquetas del plano dan el nombre de cada parcela y el cuadro de proyecto.yaml su
superficie, techo y viviendas.

La hoja se coloca sobre el polígono de referencia (normalmente el del SIU) con una
semejanza: búsqueda de giro y ajuste ICP recortado sobre los puntos del límite del sector
dibujado en el plano. La escala tiene que salir cerca de 1: si no, el ajuste es falso.

    python 02_zonificacion.py proyecto.yaml

Escribe datos/zonificacion.geojson, datos/afecciones.geojson y salida/control/georreferencia.png.
"""

import numpy as np
from shapely.geometry import LineString, MultiPolygon, Point, mapping, shape
from shapely.ops import unary_union

import mp3d


def tabla(P):
    out = {}
    for k, v in (P.get("plano.tabla") or {}).items():
        if isinstance(v, dict):
            out[str(k)] = (v.get("ordenanza"), v.get("superficie_m2"), v.get("techo_m2t"), v.get("viviendas") or 0)
        else:
            v = list(v) + [None] * (4 - len(v))
            out[str(k)] = (v[0], v[1], v[2], v[3] or 0)
    return out


def etiquetas(H, P):
    pat = P.get("plano.etiquetas")
    if not pat:
        return {}
    labs = H.palabras(pat)
    rep = P.get("plano.etiquetas_reemplazos") or {}
    out = {}
    for k, xy in labs.items():
        for a, b in rep.items():
            k = k.replace(a, b)
        out[k.strip("-.")] = xy
    return out


def puntos_limite(H, P):
    L = P.get("plano.limite") or {}
    color = L.get("color", "#000000")
    if L.get("tipo", "relleno") == "trazo":
        segs = H.trazos(color, L.get("grosor"))
        pts = []
        for a, b in segs:
            n = max(1, int(np.hypot(b[0] - a[0], b[1] - a[1]) / 2))
            pts += [(a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t) for t in np.linspace(0, 1, n + 1)]
        return np.array(pts)
    pts = H.centros_relleno(color, L.get("max_lado", 30))
    if L.get("encadenar") and len(pts) > 30:  # otros puntos del mismo color (símbolos, flechas): solo la cadena más larga
        pts = mp3d.componente_mayor(pts, float(L["encadenar"]))
    return pts


def figura_control(P, ref, feats, extra_pts=None, titulo=""):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    U = mp3d.usos(P)
    fig, ax = plt.subplots(figsize=(12, 10))
    env = P.brutos / "siu_entorno.geojson"
    if env.exists():
        for f in P.leer_json(env)["features"]:
            for p_ in mp3d.poly_parts(shape(f["geometry"])):
                ax.plot(*p_.exterior.xy, color="#f4a3a3", lw=0.8)
    for p_ in mp3d.poly_parts(ref):
        ax.plot(*p_.exterior.xy, color="red", lw=1.6)
    if extra_pts is not None and len(extra_pts):
        ax.plot(extra_pts[:, 0], extra_pts[:, 1], ".", ms=1.2, color="k")
    for f in feats:
        u = f["properties"]["uso"]
        if u in ("limite_sector", "viario_y_cauce"):
            continue
        g = shape(f["geometry"])
        for p_ in mp3d.poly_parts(g):
            ax.fill(*p_.exterior.xy, color=U.get(u, {}).get("color", "#999"), alpha=0.6, lw=0)
        c = g.representative_point()
        ax.text(c.x, c.y, ",".join(f["properties"]["ids"]), fontsize=6, ha="center")
    x0, y0, x1, y1 = ref.buffer(250).bounds
    ax.set_xlim(x0, x1)
    ax.set_ylim(y0, y1)
    ax.set_aspect("equal")
    ax.set_title(titulo, fontsize=9)
    mp3d.guardar_figura(fig, P.control / "georreferencia.png", dpi=110)
    mp3d.log("control:", P.control / "georreferencia.png")


def escribir(P, feats, af, meta):
    P.escribir_json(P.datos / "zonificacion.geojson", {"type": "FeatureCollection", "meta": meta, "features": feats})
    P.escribir_json(P.datos / "afecciones.geojson", {"type": "FeatureCollection", "meta": {"solapes_con_parcelas": []}, "features": af})


def limite_y_viario(P, limite, feats):
    zones = unary_union([shape(f["geometry"]) for f in feats]) if feats else None
    rest = limite.difference(zones.buffer(0.3)) if zones is not None else limite
    rest = unary_union([p_ for p_ in mp3d.poly_parts(rest) if p_.area > 40])
    sup = mp3d.val(P.get("sector.superficie_m2"))
    out = [{"type": "Feature", "properties": {"ids": ["LIMITE"], "uso": "limite_sector", "area_dibujo_m2": round(limite.area, 1), "superficie_m2": sup},
            "geometry": mapping(limite)}]
    if feats and not rest.is_empty:
        out.append({"type": "Feature", "properties": {"ids": ["VIARIO"], "uso": "viario_y_cauce", "area_dibujo_m2": round(rest.area, 1), "superficie_m2": None},
                    "geometry": mapping(rest)})
    return out


def modo_ninguno(P, ref):
    """Sin plano de zonificación: el ámbito entero como una sola pieza, sin techo ni viviendas.
    Permite calcular terreno, vistas y sol sobre todo el ámbito; el encaje queda vacío."""
    S = P.get("sector") or {}
    pid = P.get("proyecto.codigo") or "Ámbito"
    feats = [{"type": "Feature", "properties": {"ids": [str(pid)], "uso": "ambito", "area_dibujo_m2": round(ref.area, 1),
                                                "ordenanza": mp3d.val(S.get("ordenanza")) or "Sin zonificación pública",
                                                "superficie_m2": mp3d.val(S.get("superficie_m2")) or round(ref.area, 1),
                                                "techo_m2t": None, "viviendas": 0}, "geometry": mapping(ref)}]
    feats += limite_y_viario(P, ref, [])
    escribir(P, feats, [], {"crs": f"EPSG:{P.crs}", "modo": "ninguno", "georreferencia": {"metodo": "sin plano: límite oficial de la referencia"},
                            "sin_poligono": []})
    mp3d.log(f"sin plano: el ámbito ({ref.area:,.0f} m²) va como una sola pieza; no habrá volúmenes".replace(",", "."))
    figura_control(P, ref, feats, titulo="Sin plano de zonificación: límite oficial")


def repartir(zonas, total_techo, total_viv):
    """Reparte techo y viviendas entre zonas en proporción a su superficie (viviendas enteras, sin perder el total)."""
    A = np.array([z["area"] for z in zonas], float)
    w = A / A.sum()
    viv = np.floor(w * (total_viv or 0)).astype(int)
    rest = int(round(total_viv or 0)) - viv.sum()
    for i in np.argsort(-(w * (total_viv or 0) - viv))[:max(0, rest)]:
        viv[i] += 1
    for z, wi, vi in zip(zonas, w, viv):
        z["techo"] = round(float(total_techo * wi), 2) if total_techo else None
        z["viv"] = int(vi)


def modo_imagen(P, pl, ref):
    """Plano en imagen (ficha del PGOU, plano escaneado): georreferencia por la línea de límite de un color
    y zonas por rangos de color. Sin cuadro, el techo y las viviendas de la ficha se reparten por superficie."""
    pdf = P.ruta(pl["pdf"]) if pl.get("pdf") else None
    arch = lambda k: P.ruta(pl[k]) if pl.get(k) else None
    img_l = mp3d.imagen_plano(pdf, pl.get("pagina", 0), pl.get("imagen_limite"), pl.get("render_limite") or pl.get("render"), arch("archivo_limite"))
    img_z = img_l
    if pl.get("imagen_zonas") is not None or pl.get("render_zonas") or pl.get("archivo_zonas"):
        img_z = mp3d.imagen_plano(pdf, pl.get("pagina", 0), pl.get("imagen_zonas"), pl.get("render_zonas"), arch("archivo_zonas"))
    if img_z.shape[:2] != img_l.shape[:2]:
        dh, dw = abs(img_z.shape[0] - img_l.shape[0]) / img_l.shape[0], abs(img_z.shape[1] - img_l.shape[1]) / img_l.shape[1]
        if max(dh, dw) > 0.01:
            raise SystemExit("Las imágenes del límite y de las zonas tienen tamaños distintos: tienen que compartir encuadre.")
        from PIL import Image
        img_z = np.asarray(Image.fromarray(img_z).resize((img_l.shape[1], img_l.shape[0]), Image.NEAREST))  # un píxel de diferencia
    H, W = img_l.shape[:2]
    L = pl["limite_rgb"]
    ml = mp3d.mascara(img_l, L["min"], L["max"], L.get("cierre", 0))
    ys, xs = np.nonzero(ml)
    if len(xs) < 200:
        raise SystemExit(f"Solo {len(xs)} píxeles del color del límite. Revisa limite_rgb con 01_inspeccionar_pdf.py --colores.")
    step = max(1, len(xs) // 5000)
    A = np.c_[xs[::step], -ys[::step]].astype(float)
    Q = [mp3d.densificar(ref, 1.0)]
    env = P.brutos / "siu_entorno.geojson"
    if env.exists() and pl.get("usar_entorno", True):  # los límites de los ámbitos vecinos también salen en la imagen
        for f in P.leer_json(env)["features"]:
            g_env = shape(f["geometry"]).difference(ref.buffer(1))
            if not g_env.is_empty and g_env.distance(ref) < 2500:
                Q.append(mp3d.densificar(g_env, 1.0))
    Q = np.vstack(Q)
    T, m, st = mp3d.ajustar_sin_escala(A, Q, (ref.centroid.x, ref.centroid.y), tuple(pl.get("m_px", [0.3, 8.0])),
                                       ancla_px=(W / 2, -H / 2), umbral=float(pl.get("umbral_m", 5.0)))
    st["metodo"] = "imagen: línea de límite de color sobre el SIU del sector y de los ámbitos vecinos"
    mp3d.log("georreferencia", {k: (round(v, 3) if isinstance(v, float) else v) for k, v in st.items()})
    if st["puntos_ajustados_pct"] < 12 or st["residuo_mediano_m"] > 6:  # los rótulos del mismo color también cuentan como puntos
        mp3d.log("  ATENCIÓN: pocos puntos ajustados o residuo alto. Comprueba la figura de control antes de seguir.")
    limite = ref
    zonas = []
    for z in pl.get("zonas_rgb", []):
        mk = mp3d.mascara(img_z, z["min"], z["max"], z.get("cierre", 1), z.get("apertura", 1), z.get("rellenar", False))
        g = mp3d.aplicar(T, mp3d.mascara_a_poligonos(mk), m).buffer(0).intersection(limite)
        parts = sorted((q for q in mp3d.poly_parts(g) if q.area >= float(z.get("min_m2", pl.get("min_m2", 150)))), key=lambda q: -q.area)
        for k, q in enumerate(parts):
            zonas.append({"uso": z["uso"], "id": f"{z.get('id', z['uso'][:3].upper())}-{k + 1}", "geom": q.simplify(0.5), "area": q.area,
                          "ordenanza": z.get("ordenanza")})
    rep = pl.get("reparto") or {}
    for uso, r in rep.items():
        zs = [z for z in zonas if z["uso"] == uso]
        if zs:
            repartir(zs, r.get("techo_m2t"), r.get("viviendas"))
            for z in zs:
                z["ordenanza"] = r.get("ordenanza") or z["ordenanza"]
    feats = []
    for z in zonas:
        props = {"ids": [z["id"]], "uso": z["uso"], "area_dibujo_m2": round(z["area"], 1), "superficie_m2": round(z["area"], 1),
                 "ordenanza": z.get("ordenanza"), "aviso": "leída de una imagen"}
        if z.get("techo") is not None:
            props.update(techo_m2t=z["techo"], viviendas=z["viv"])
        feats.append({"type": "Feature", "properties": props, "geometry": mapping(z["geom"])})
    by = {}
    for z in zonas:
        by.setdefault(z["uso"], [0, 0.0])
        by[z["uso"]][0] += 1
        by[z["uso"]][1] += z["area"]
    mp3d.log("zonas leídas:", {u: (n, round(a)) for u, (n, a) in by.items()}, "· sector", round(limite.area))
    feats += limite_y_viario(P, limite, feats)
    s, R, t = T
    escribir(P, feats, [], {"crs": f"EPSG:{P.crs}", "modo": "imagen", "fuente": pl.get("fuente"), "georreferencia": st,
                            "transform": {"m_per_px": m, "s": s, "R": R.tolist(), "t": t.tolist()}, "sin_poligono": []})
    figura_control(P, ref, feats, mp3d.aplicar_pts(T, np.c_[xs[::step * 3], ys[::step * 3]], m),
                   f"Imagen sobre el SIU · {st['m_por_px']:.2f} m/px · giro {st['giro_grados']:.1f}° · residuo {st['residuo_mediano_m']:.2f} m · "
                   f"{st['puntos_ajustados_pct']:.0f} % de puntos (incluye límites de ámbitos vecinos)")


def main():
    P = mp3d.proyecto()
    pl = P.get("plano") or {}
    ref_path = P.ruta(P.get("limite.referencia", "datos/brutos/siu_sector.geojson"))
    ref = unary_union([shape(f["geometry"]) for f in P.leer_json(ref_path)["features"]])
    tipo = pl.get("tipo") or ("vectorial" if pl.get("pdf") else "ninguno")
    if tipo == "ninguno":
        return modo_ninguno(P, ref)
    if tipo == "imagen":
        return modo_imagen(P, pl, ref)
    H = mp3d.Hoja(P.ruta(pl["pdf"]), pl.get("pagina", 0), pl["escala"], pl.get("zona_mapa"), pl.get("excluir"))
    if not H.drawings:
        raise SystemExit(f"La página {pl.get('pagina', 0)} no tiene trazados vectoriales ({len(H.page.get_images())} imágenes): es un plano en imagen. "
                         "Usa plano.tipo: imagen (references/planos-pdf.md, «Planos en imagen») o plano.tipo: ninguno.")
    m = H.m_per_pt

    # 1. georreferencia del límite del plano sobre la referencia
    pts = puntos_limite(H, P)
    if len(pts) < 30:
        raise SystemExit(f"Solo {len(pts)} puntos de límite con {pl.get('limite')}. Revisa color y tipo con 01_inspeccionar_pdf.py.")
    giro = str(pl.get("giro", "libre"))
    giros = np.arange(-8, 8.5, 1.0) if giro == "norte" else range(0, 360, 3)
    shifts = ((0, 0), (60, 0), (-60, 0), (0, 60), (0, -60)) if giro == "norte" else ((0, 0),)
    T, st = mp3d.ajustar(mp3d.a_local(pts, m), mp3d.densificar(ref, 1.0), giros=giros,
                         escala_max=float(pl.get("tolerancia_escala", 0.06)), desplazamientos=shifts)
    hull = None
    if P.get("limite.usar", "referencia") == "plano":  # el límite dibujado, cerrado con una envolvente cóncava (sectores de una pieza)
        hull = mp3d.aplicar(T, mp3d.limite_por_puntos(pts), m)
        st["iou_limite_plano_referencia"] = mp3d.iou(hull, ref)
    mp3d.log("georreferencia", {k: round(v, 3) for k, v in st.items()})
    if abs(st["escala"] - 1) > 0.03 or st["residuo_mediano_m"] > 4:
        mp3d.log("  ATENCIÓN: escala o residuo fuera de lo normal. Comprueba la figura de control antes de seguir.")

    # 2. parcelas: tramas → polígonos, con su etiqueta y su fila del cuadro
    T_ = tabla(P)
    labs = etiquetas(H, P)
    cercana = float(pl.get("etiqueta_cercana_m", 0))
    feats, used, pending = [], set(), []

    def add(poly, tr, ids, flag=None):
        used.update(ids)
        g = mp3d.aplicar(T, poly, m).simplify(0.25)
        props = {"ids": ids, "uso": tr["uso"], "area_dibujo_m2": round(g.area, 1)}
        if flag:
            props["aviso"] = flag
        rows = [T_[i] for i in ids if i in T_]
        if rows:
            props.update(ordenanza=" / ".join(sorted({str(r[0]) for r in rows if r[0]})) or None,
                         superficie_m2=round(sum(r[1] or 0 for r in rows), 2),
                         techo_m2t=round(sum(r[2] or 0 for r in rows), 2) or None,
                         viviendas=int(sum(r[3] or 0 for r in rows)))
        feats.append({"type": "Feature", "properties": props, "geometry": mapping(g)})

    for tr in pl.get("tramas", []):
        segs = H.trazos(tr["color"], tr.get("grosor"))
        for poly in mp3d.tramas_a_poligonos(segs, r=float(tr.get("radio", 2.0)), m_per_pt=m):
            ids = sorted((k for k, xy in labs.items() if poly.buffer(3).contains(Point(xy))), key=mp3d.natural_key)
            if ids:
                add(poly, tr, ids)
            elif cercana:
                pending.append((poly, tr))
    # segunda pasada: parcelas pequeñas con la etiqueta fuera; la más cercana que quede libre y cuadre en superficie
    for poly, tr in sorted(pending, key=lambda q: -q[0].area):
        area = poly.area * m * m
        cands = sorted((poly.distance(Point(xy)) * m, k) for k, xy in labs.items() if k not in used)
        for dist, k in cands:
            if dist > cercana:
                break
            sup = T_.get(k, (None, None))[1]
            if sup is None or 0.6 < area / sup < 1.6:
                add(poly, tr, [k], "etiqueta más cercana")
                break

    # parcelas con la misma etiqueta en varios trozos: se juntan
    merged = {}
    for f in feats:
        merged.setdefault((tuple(f["properties"]["ids"]), f["properties"]["uso"]), []).append(f)
    feats = []
    for (ids, use), fs in merged.items():
        g = unary_union([shape(f["geometry"]) for f in fs])
        props = dict(fs[0]["properties"])
        props["area_dibujo_m2"] = round(g.area, 1)
        feats.append({"type": "Feature", "properties": props, "geometry": mapping(g)})

    limite = ref if P.get("limite.usar", "referencia") == "referencia" or hull is None else hull
    zones = unary_union([shape(f["geometry"]) for f in feats])
    rest = limite.difference(zones.buffer(0.3))
    rest = unary_union([p for p in mp3d.poly_parts(rest) if p.area > 40])
    total_tabla = sum((r[1] or 0) for r in T_.values())
    otros = sum((P.get("plano.otros_m2") or {}).values()) if isinstance(P.get("plano.otros_m2"), dict) else 0
    feats.append({"type": "Feature", "properties": {"ids": ["LIMITE"], "uso": "limite_sector", "area_dibujo_m2": round(limite.area, 1),
                                                    "superficie_m2": round(total_tabla + otros, 2) or None}, "geometry": mapping(limite)})
    feats.append({"type": "Feature", "properties": {"ids": ["VIARIO"], "uso": "viario_y_cauce", "area_dibujo_m2": round(rest.area, 1),
                                                    "superficie_m2": round(otros, 2) or None}, "geometry": mapping(rest)})

    mp3d.log("\nparcela        uso                     dibujo     cuadro   ratio")
    for f in feats:
        p = f["properties"]
        if p.get("superficie_m2") and p["uso"] not in ("limite_sector", "viario_y_cauce"):
            mp3d.log(f"{','.join(p['ids']):14s} {p['uso']:22s} {p['area_dibujo_m2']:9.1f} {p['superficie_m2']:10.1f}  {p['area_dibujo_m2'] / p['superficie_m2']:.3f}"
                     + (f"   ({p['aviso']})" if p.get("aviso") else ""))
    sin = sorted(set(T_) - used, key=mp3d.natural_key)
    mp3d.log("sin polígono:", sin)
    if labs and not T_:
        mp3d.log("etiquetas encontradas:", sorted(labs, key=mp3d.natural_key))

    # 3. afecciones de la leyenda: zonas (tramas) y límites (líneas discontinuas)
    af, solapes = [], []
    lucr = [(f["properties"]["ids"][0], shape(f["geometry"])) for f in feats if mp3d.usos(P).get(f["properties"]["uso"], {}).get("lucrativo")]
    for z in (pl.get("afecciones") or {}).get("zonas", []):
        polys = mp3d.tramas_a_poligonos(H.trazos(z["color"], z.get("grosor")), m_per_pt=m)
        if not polys:
            continue
        g = unary_union([mp3d.aplicar(T, p, m) for p in polys]).simplify(0.3)
        af.append({"type": "Feature", "properties": {"clave": z["clave"], "nombre": z["nombre"], "nota": z.get("nota"), "tipo": "zona",
                                                     "color": z.get("color_visor", z["color"]), "area_m2": round(g.area, 1)}, "geometry": mapping(g)})
        for pid, pg in lucr:
            a = pg.intersection(g).area
            if a > 1:
                solapes.append({"afeccion": z["nombre"], "parcela": pid, "solape_m2": round(a, 1)})
    for l in (pl.get("afecciones") or {}).get("limites", []):
        segs = [mp3d.aplicar(T, s, m) for s in H.guiones(l["color"], l.get("max_lado", 60))]
        if l.get("tipo") == "trazo":
            segs = [mp3d.aplicar(T, LineString(s), m) for s in H.trazos(l["color"], l.get("grosor"))]
        if not segs:
            mp3d.log("  sin trazos para", l["clave"])
            continue
        af.append({"type": "Feature", "properties": {"clave": l["clave"], "nombre": l["nombre"], "tipo": "limite", "color": l.get("color_visor", l["color"]),
                                                     "trazos": len(segs)},
                   "geometry": {"type": "MultiLineString", "coordinates": [[[round(x, 2), round(y, 2)] for x, y in s.coords] for s in segs]}})
    mp3d.log("afecciones", [(f["properties"]["clave"], f["properties"].get("area_m2") or f["properties"].get("trazos")) for f in af])
    if solapes:
        mp3d.log("solapes con parcelas lucrativas", solapes)

    s, R, t = T
    meta = {"fuente": pl.get("fuente"), "crs": f"EPSG:{P.crs}", "georreferencia": st,
            "transform": {"m_per_pt": m, "s": s, "R": R.tolist(), "t": t.tolist()}, "sin_poligono": sin}
    P.escribir_json(P.datos / "zonificacion.geojson", {"type": "FeatureCollection", "meta": meta, "features": feats})
    P.escribir_json(P.datos / "afecciones.geojson", {"type": "FeatureCollection", "meta": {"solapes_con_parcelas": solapes}, "features": af})

    # 4. figura de control: referencia en rojo, límite del plano en negro, parcelas por uso
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    U = mp3d.usos(P)
    fig, ax = plt.subplots(figsize=(12, 10))
    for p in mp3d.poly_parts(ref):
        ax.plot(*p.exterior.xy, color="red", lw=1.6)
    L = mp3d.aplicar_pts(T, pts, m)
    ax.plot(L[:, 0], L[:, 1], ".", ms=1.2, color="k")
    for f in feats:
        u = f["properties"]["uso"]
        if u in ("limite_sector", "viario_y_cauce"):
            continue
        g = shape(f["geometry"])
        for p in mp3d.poly_parts(g):
            ax.fill(*p.exterior.xy, color=U.get(u, {}).get("color", "#999"), alpha=0.6, lw=0)
        c = g.representative_point()
        ax.text(c.x, c.y, ",".join(f["properties"]["ids"]), fontsize=6, ha="center")
    for f in af:
        if f["properties"]["tipo"] == "limite":
            for s_ in f["geometry"]["coordinates"]:
                a_ = np.array(s_)
                ax.plot(a_[:, 0], a_[:, 1], color=f["properties"]["color"], lw=0.8)
    x0, y0, x1, y1 = ref.buffer(150).bounds
    ax.set_xlim(x0, x1)
    ax.set_ylim(y0, y1)
    ax.set_aspect("equal")
    ax.set_title(f"Referencia en rojo, límite del plano en negro · escala {st['escala']:.4f} · giro {st['giro_grados']:.2f}° · "
                 f"residuo {st['residuo_mediano_m']:.2f} m · {st['puntos_ajustados_pct']:.0f} % de puntos")
    mp3d.guardar_figura(fig, P.control / "georreferencia.png", dpi=110)
    mp3d.log("control:", P.control / "georreferencia.png")


if __name__ == "__main__":
    main()
