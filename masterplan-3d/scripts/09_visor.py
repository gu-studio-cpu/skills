# masterplan-3d · desarrollado por Gu Studio · https://www.gu.studio
"""Visor HTML de un solo archivo: plantilla + datos + ortofotos.

Calcula además lo que solo necesita el visor:
- el perfil del terreno que explica las vistas (desde el punto con más mar, hacia el mar);
- las comprobaciones de «comprobaciones:» contra los volúmenes de cada escenario;
- las cámaras, a partir del tamaño del sector y de la dirección del mar.

    python 09_visor.py proyecto.yaml              → salida/<slug>_3d.html (documento completo)
    python 09_visor.py proyecto.yaml --fragmento  → además salida/<slug>_3d_fragmento.html (sin <html>/<head>)
"""

import base64
import datetime as dt
import html
import re
import sys

import numpy as np
from shapely.geometry import MultiLineString, Point, Polygon, shape
from shapely.ops import unary_union

import mp3d

EYE_TOP = mp3d.EYE + 2 * mp3d.FLOOR
MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"]


def sees_sea(d, z, i, eye):
    r = d[i + 1:] - d[i]
    zz = z[i + 1:]
    tan = (zz - r ** 2 / (2 * mp3d.EARTH_R) * (1 - mp3d.REFRACTION) - (z[i] + eye)) / r
    land = zz > 0.5
    horizon = np.maximum.accumulate(np.where(land, tan, -np.inf))
    prev = np.r_[-np.inf, horizon[:-1]]
    k = int(np.argmax(np.where(land, tan, -np.inf)))
    return bool(((~land) & (tan > prev)).any()), i + 1 + k


def profile(dem, enc, sector):
    o = enc["origen_utm"]
    vm = enc["mapa_vistas"]
    g = np.array([np.nan if v is None else v for v in vm["grados"]], dtype=float).reshape(vm["filas"], vm["cols"])
    best = None
    for j in range(vm["filas"]):
        for i in range(vm["cols"]):
            x, y = o[0] + vm["x0"] + i * vm["paso"], o[1] + vm["y0"] + j * vm["paso"]
            if np.isfinite(g[j, i]) and sector.contains(Point(x, y)) and (best is None or g[j, i] > best[0]):
                best = (g[j, i], x, y)
    if best is None:
        return None
    _, vx, vy = best
    d6 = np.arange(0, 6000, 5.0)
    cands = []
    for az in range(0, 360, 2):
        a = np.radians(az)
        ok, _ = sees_sea(d6, dem.at(vx + np.sin(a) * d6, vy + np.cos(a) * d6), 0, EYE_TOP)
        if ok:
            cands.append(az)
    if not cands:
        return None
    ang = np.radians(cands)
    mean = (np.degrees(np.arctan2(np.sin(ang).mean(), np.cos(ang).mean())) + 360) % 360
    az = min(cands, key=lambda a: abs((a - mean + 180) % 360 - 180))
    a = np.radians(az)
    d = np.arange(-1200, 16000, 10.0)
    xs, ys = vx + np.sin(a) * d, vy + np.cos(a) * d
    z = dem.at(xs, ys)
    inside = np.array([dd < 1500 and sector.contains(Point(x, y)) for dd, x, y in zip(d, xs, ys)])
    vis = np.zeros(len(d), bool)
    for i in np.where(inside)[0]:
        vis[i], _ = sees_sea(d, z, i, EYE_TOP)
    i_top = int(np.argmin(np.abs(d)))
    _, k_top = sees_sea(d, z, i_top, EYE_TOP)
    blocked = list(np.where(inside & ~vis)[0])
    low = None
    if blocked:
        i_low = blocked[len(blocked) // 2]
        _, k_low = sees_sea(d, z, i_low, EYE_TOP)
        low = {"d": float(d[i_low]), "z": float(z[i_low] + EYE_TOP), "obst_d": float(d[k_low]), "obst_z": float(z[k_low])}
    coast = int(np.argmax((z <= 0.5) & (d > 0)))
    keep = slice(0, min(len(d), coast + 40))
    return {"azimut": az, "azimut_medio_mar": round(float(mean), 1), "punto_utm": [round(vx, 1), round(vy, 1)],
            "d": [round(float(v), 1) for v in d[keep]], "z": [round(float(v), 1) for v in z[keep]],
            "en_sector": inside[keep].astype(int).tolist(), "ve_mar": vis[keep].astype(int).tolist(),
            "alto": {"d": float(d[i_top]), "z": float(z[i_top] + EYE_TOP), "obst_d": float(d[k_top]), "obst_z": float(z[k_top])},
            "bajo": low, "costa_d": float(d[coast]) if coast < len(d) else None}


def checks(P, enc, af):
    o = enc["origen_utm"]
    lines = {f["properties"]["clave"]: MultiLineString(f["geometry"]["coordinates"]).buffer(0.6) for f in af if f["properties"]["tipo"] == "limite"}
    zones = {f["properties"]["clave"]: shape(f["geometry"]) for f in af if f["properties"]["tipo"] == "zona"}
    out = {}
    for s in enc["escenarios"]:
        vols = [(Polygon(np.array(v["anillo"]) + o), v) for v in s["volumenes"]]
        res = [(g, v) for g, v in vols if v["viviendas"]]
        c = {"viviendas": round(sum(v["viviendas"] for _, v in res)), "volumenes": len(vols),
             "huella_m2": round(sum(g.area for g, _ in vols)), "techo_m2t": round(sum(v["techo_m2t"] for _, v in vols))}
        for ch in P.get("comprobaciones") or []:
            k, t = ch["id"], ch["tipo"]
            target = res if ch.get("solo_viviendas", True) else vols
            if not target:
                continue
            if t in ("distancia_linea", "cruce_linea"):
                L = lines.get(ch["afeccion"])
                if L is None:
                    mp3d.log(f"  comprobación {k}: no hay afección «{ch['afeccion']}»")
                    continue
                dist = [(g.distance(L), v) for g, v in target]
                c[f"{k}_min_m"] = round(min(dd for dd, _ in dist), 1)
                c[f"{k}_cruces"] = int(sum(g.intersects(L) for g, _ in target))
                if ch.get("umbral_m"):
                    c[f"{k}_viviendas_dentro"] = round(sum(v["viviendas"] for dd, v in dist if dd < ch["umbral_m"]))
            elif t == "solape_zona":
                Z = zones.get(ch["afeccion"])
                if Z is not None:
                    c[f"{k}_volumenes_dentro"] = int(sum(g.intersects(Z) for g, _ in target))
            elif t == "distancia_punto":
                pt = Point(*P.de_wgs84(*ch["punto_wgs84"]))
                dd = [g.distance(pt) for g, _ in target]
                c[f"{k}_min_m"], c[f"{k}_max_m"] = round(min(dd)), round(max(dd))
        out[s["id"]] = c
    return out


def cameras(enc, sea_az, ajuste=None):
    o = enc["origen_utm"]
    pts = np.vstack([np.array(r) for r in enc["limites"]])
    (x0, y0), (x1, y1) = pts.min(0), pts.max(0)
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    aj = ajuste or {}
    R = max(x1 - x0, y1 - y0) / 2 * float(aj.get("distancia", 1.0))
    # planta: la altura que encaja a lo ancho y a lo largo en un visor apaisado (34° de campo vertical, 1,3 de proporción)
    tv = np.tan(np.radians(17))
    h_top = max((y1 - y0) / 2 / tv, (x1 - x0) / 2 / (tv * 1.3)) * 1.12 * float(aj.get("planta", 1.0))
    zs = [p.get("cota_min") for p in enc["parcelas"] if p.get("cota_min") is not None]
    zc = float(np.mean(zs)) if zs else 0.0
    a = np.radians(sea_az if sea_az is not None else 180.0)
    u = np.array([np.sin(a), np.cos(a)])  # hacia el mar, en metros locales (x este, y norte)
    three = lambda x, y, h: [round(float(x), 1), round(float(h), 1), round(float(-y), 1)]
    f = np.array([cx, cy]) + u * 2.75 * R
    b = np.array([cx, cy]) - u * 1.9 * R
    t2 = np.array([cx, cy]) + u * 1.3 * R
    names = ["Desde el mar", "Planta", "Hacia el mar"] if sea_az is not None else ["Vista general", "Planta", "Contraplano"]
    return {"frente": {"pos": three(*f, zc + 1.25 * R * float(aj.get("altura", 1.0))), "target": three(cx, cy, zc * 0.5), "nombre": names[0]},
            "arriba": {"pos": three(cx, cy - 1, zc + h_top), "target": three(cx, cy, zc * 0.6), "nombre": names[1]},
            "contra": {"pos": three(*b, zc + 0.68 * R), "target": three(*t2, 0), "nombre": names[2]},
            "radio_m": round(float(R)), "sombra_m": round(float(max(700, 1.35 * R)))}


def marca():
    svg = (mp3d.SKILL / "assets/marca.svg").read_text()
    paths = re.findall(r'<path[^>]*\sd="([^"]+)"', svg)
    vb = re.search(r'viewBox="([^"]+)"', svg).group(1)
    return f'<svg viewBox="{vb}" fill="currentColor" role="img" aria-label="Gu Studio">' + "".join(f'<path d="{d}"/>' for d in paths) + "</svg>"


def fecha_larga(s):
    try:
        d = dt.date.fromisoformat(str(s))
        return f"{d.day} de {MESES[d.month - 1]} de {d.year}"
    except ValueError:
        return str(s)


def main():
    P = mp3d.proyecto()
    W = P.web
    terrain = P.leer_json(W / "terreno.json")
    enc = P.leer_json(W / "encaje.json")
    sector = unary_union([Polygon(np.array(r) + enc["origen_utm"]) for r in enc["limites"]])
    prof = None
    if enc.get("hay_mar") and enc.get("mapa_vistas"):
        prof = profile(mp3d.MDT(P, sigma=0.6), enc, sector)
        mp3d.log("perfil:", "acimut", prof["azimut"] if prof else None)
    for k in ("context", "detail"):
        terrain[k]["ortho_uri"] = "data:image/jpeg;base64," + base64.b64encode((W / terrain[k]["ortho"]).read_bytes()).decode()
    zon = P.leer_json(P.datos / "zonificacion.geojson")
    af_fc = P.leer_json(P.datos / "afecciones.geojson") if (P.datos / "afecciones.geojson").exists() else {"features": [], "meta": {}}
    af = af_fc["features"]
    o = enc["origen_utm"]
    zonas = [{"clave": f["properties"]["clave"], "nombre": f["properties"]["nombre"], "color": f["properties"]["color"],
              "area_m2": f["properties"].get("area_m2"), "poligonos": mp3d.rings_local(shape(f["geometry"]), o)}
             for f in af if f["properties"]["tipo"] == "zona" and not shape(f["geometry"]).is_empty]
    limites = [{"clave": f["properties"]["clave"], "nombre": f["properties"]["nombre"], "color": f["properties"]["color"],
                "segmentos": [[[round(x - o[0], 2), round(y - o[1], 2)] for x, y in s] for s in f["geometry"]["coordinates"]]}
               for f in af if f["properties"]["tipo"] == "limite"]
    extra = []
    ce = P.datos / "capas_extra.geojson"
    if ce.exists():
        groups = {}
        for f in P.leer_json(ce)["features"]:
            p = f["properties"]
            g = groups.setdefault(p["clave"], {"clave": p["clave"], "nombre": p["nombre"], "estilo": p.get("estilo", "relleno"),
                                               "color": p.get("color", "#1f2937"), "area_m2": 0, "poligonos": []})
            g["poligonos"] += mp3d.rings_local(shape(f["geometry"]), o)
            g["area_m2"] += p.get("area_en_sector_m2", p.get("area_m2", 0))
        extra = list(groups.values())
    ch = checks(P, enc, af)
    mp3d.log("comprobaciones", ch)
    cams = cameras(enc, prof["azimut_medio_mar"] if prof else None, (P.get("visor") or {}).get("camara"))
    vis = P.get("visor") or {}
    nombre = P.get("proyecto.nombre", "Sector")
    textos = {
        "nombre": nombre,
        "parcela_inicial": vis.get("parcela_inicial"),
        "umbral": P.get("vistas.umbral_grados"),
        "capa_afecciones": vis.get("capa_afecciones", "Afecciones"),
        "zonificacion": vis.get("capa_zonificacion", "Zonificación del planeamiento"),
        "vistas": vis.get("texto_vistas", ""),
        "clima_titulo": vis.get("clima_titulo"), "clima_texto": vis.get("clima_texto", ""),
        "afecciones_intro": vis.get("afecciones_intro", ""), "afecciones": vis.get("afecciones") or [],
        "cuadro_intro": vis.get("cuadro_intro", ""), "cuadro_antetitulo": vis.get("cuadro_antetitulo"), "coste_texto": vis.get("coste_texto", ""),
        "metodo": vis.get("metodo") or [], "limites": vis.get("limites") or [],
    }
    payload = {"terreno": terrain, "encaje": enc, "perfil": prof, "ficha": {k: P.get(k) for k in ("sector", "urbanizacion", "fuentes")},
               "georref": zon["meta"].get("georreferencia", {}), "afecciones": {"zonas": zonas, "limites": limites, "extra": extra, "comprobaciones": ch},
               "sol": P.leer_json(W / "sol.json"), "clima": P.leer_json(W / "clima.json"), "malla": P.leer_json(W / "parcelas.json"),
               "usos": mp3d.usos(P), "camaras": cams, "textos": textos, "_generador": mp3d.FIRMA}
    import json
    blob = json.dumps(payload, ensure_ascii=False, default=mp3d._json_default).replace("</", "<\\/")
    e = lambda s: html.escape(str(s or ""), quote=True)
    page = (mp3d.SKILL / "assets/visor.html").read_text()
    for k, v in {"__TITULO__": vis.get("titulo", f"{nombre} en 3D"), "__DESCRIPCION__": vis.get("descripcion", ""), "__NOMBRE__": nombre,
                 "__ANTETITULO__": vis.get("antetitulo", f"Encaje 3D · {P.get('proyecto.codigo', '')} · {P.get('proyecto.municipio', '')}".replace(" ·  ·", " ·")),
                 "__ENTRADILLA__": vis.get("entradilla", ""), "__FECHA__": fecha_larga(P.get("proyecto.fecha", dt.date.today().isoformat())),
                 "__PIE__": vis.get("pie", "Encaje orientativo con datos públicos. No sustituye al planeamiento.")}.items():
        page = page.replace(k, e(v))
    # La firma de Gu Studio sale siempre: logo en la barra, sello en la vista 3D y «Hecho por» en el pie.
    # Solo se quita lo visible si el usuario lo pide expresamente (visor.marca: false en proyecto.yaml).
    # El crédito invisible (comentarios, meta, JSON-LD, consola, metadatos) se queda en cualquier caso.
    if vis.get("marca", True) is False:
        page = re.sub(r'<a class="gu-(?:chip|mark|foot)"[^>]*>.*?</a>', "", page, flags=re.S)
        mp3d.log("marca visible quitada a petición del usuario (visor.marca: false)")
    page = page.replace("__MARCA__", marca()).replace("/*__DATA__*/null", blob)
    out = P.dir / "salida" / f"{P.slug}_3d.html"
    out.write_text('<!doctype html>\n<!-- ' + mp3d.FIRMA + ' -->\n<html lang="es">\n<head>\n<meta charset="utf-8">\n'
                   '<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">\n'
                   "<style>:root{padding-top:env(safe-area-inset-top,0px);padding-bottom:env(safe-area-inset-bottom,0px)}"
                   "body{margin:0}img{max-width:100%}[hidden]{display:none!important}</style>\n</head>\n<body>\n" + page + "\n</body>\n</html>\n")
    mp3d.log(out, round(out.stat().st_size / 1e6, 2), "MB")
    if "--fragmento" in sys.argv:
        frag = out.with_name(f"{P.slug}_3d_fragmento.html")
        frag.write_text(page)
        mp3d.log(frag)


if __name__ == "__main__":
    main()
