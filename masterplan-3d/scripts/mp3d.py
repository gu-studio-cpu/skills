# masterplan-3d · desarrollado por Gu Studio · https://www.gu.studio
"""Utilidades comunes: proyecto, rutas, MDT, vistas, sol, PDF y georreferencia.

Todos los scripts de la skill importan este módulo. Trabajan sobre una carpeta
de proyecto con un proyecto.yaml (la fuente de verdad) y esta estructura:

    proyecto.yaml
    datos/brutos/      descargas (PDF, SIU, MDT, ortofotos, clima)
    datos/             capas derivadas (zonificacion.geojson, afecciones.geojson...)
    salida/web/        JSON intermedios del visor
    salida/control/    figuras de control
    salida/<slug>_3d.html
"""

import collections
import json
import math
import re
import sys
from pathlib import Path

import numpy as np
import yaml
from scipy import ndimage
from scipy.spatial import cKDTree
from shapely import affinity
from shapely.geometry import LineString, MultiPoint, Polygon
from shapely.ops import unary_union

SKILL = Path(__file__).resolve().parents[1]
FIRMA = "masterplan-3d · desarrollado por Gu Studio · https://www.gu.studio"
EARTH_R = 6371000.0
REFRACTION = 0.13
FLOOR = 3.1  # m de planta a planta
EYE = 1.6  # m de altura de los ojos


# ---------------------------------------------------------------- proyecto


class Proyecto:
    def __init__(self, path):
        self.path = Path(path).resolve()
        if not self.path.exists():
            sys.exit(f"No encuentro {self.path}. Crea el proyecto con la plantilla de la skill (assets/proyecto_plantilla.yaml).")
        self.dir = self.path.parent
        self.cfg = yaml.safe_load(self.path.read_text()) or {}
        self.brutos = self.dir / "datos/brutos"
        self.datos = self.dir / "datos"
        self.web = self.dir / "salida/web"
        self.control = self.dir / "salida/control"
        for d in (self.brutos, self.web, self.control):
            d.mkdir(parents=True, exist_ok=True)

    def get(self, dotted, default=None):
        cur = self.cfg
        for k in dotted.split("."):
            if not isinstance(cur, dict) or k not in cur:
                return default
            cur = cur[k]
        return cur

    def ruta(self, rel):
        p = Path(rel)
        return p if p.is_absolute() else self.dir / p

    @property
    def crs(self):
        return int(self.get("proyecto.crs", 25830))

    @property
    def slug(self):
        return self.get("proyecto.slug") or re.sub(r"[^a-z0-9]+", "_", str(self.get("proyecto.nombre", "sector")).lower()).strip("_")

    def leer_json(self, path):
        return json.loads(Path(path).read_text())

    def escribir_json(self, path, obj):
        if isinstance(obj, dict) and "_generador" not in obj:
            obj = {"_generador": FIRMA, **obj}
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        Path(path).write_text(json.dumps(obj, ensure_ascii=False, default=_json_default))

    def a_wgs84(self, x, y):
        from pyproj import Transformer
        lon, lat = Transformer.from_crs(self.crs, 4326, always_xy=True).transform(x, y)
        return lat, lon

    def de_wgs84(self, lat, lon):
        from pyproj import Transformer
        return Transformer.from_crs(4326, self.crs, always_xy=True).transform(lon, lat)


def _json_default(o):
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return float(o)
    if isinstance(o, np.ndarray):
        return o.tolist()
    return str(o)


def proyecto(argv=None):
    """Proyecto del primer argumento (ruta a proyecto.yaml o a su carpeta) o del directorio actual."""
    argv = sys.argv[1:] if argv is None else argv
    args = [a for a in argv if not a.startswith("--")]
    p = Path(args[0]) if args else Path("proyecto.yaml")
    if p.is_dir():
        p = p / "proyecto.yaml"
    return Proyecto(p)


def val(x):
    """Valor de un campo de la ficha, admita {valor, fuente} o el valor a secas."""
    return x.get("valor") if isinstance(x, dict) and "valor" in x else x


def sector_poligono(P):
    """Límite del sector ya georreferenciado (datos/zonificacion.geojson)."""
    from shapely.geometry import shape
    fc = json.loads((P.datos / "zonificacion.geojson").read_text())
    return next(shape(f["geometry"]) for f in fc["features"] if f["properties"]["uso"] == "limite_sector")


def poly_parts(g):
    return [p for p in getattr(g, "geoms", [g]) if isinstance(p, Polygon) and not p.is_empty]


# ---------------------------------------------------------------- usos

# Catálogo de usos: nombre, color de la zonificación, color de volumen y papel en las cuentas.
# proyecto.yaml puede cambiar nombres y colores o añadir usos en «usos:».
USOS_BASE = {
    "plurifamiliar": {"nombre": "Residencial plurifamiliar", "color": "#efcd63", "vol": "#f2e2b4", "lucrativo": True, "residencial": True},
    "ciudad_jardin": {"nombre": "Ciudad jardín", "color": "#e0a13e", "vol": "#efcf98", "lucrativo": True, "residencial": True},
    "unifamiliar_adosada": {"nombre": "Unifamiliar adosada", "color": "#c9a35a", "vol": "#ecd9ad", "lucrativo": True, "residencial": True},
    "unifamiliar_aislada": {"nombre": "Unifamiliar aislada", "color": "#ec8b48", "vol": "#f1c09c", "lucrativo": True, "residencial": True},
    "comercial": {"nombre": "Comercial", "color": "#e27a99", "vol": "#efc3cf", "lucrativo": True},
    "terciario": {"nombre": "Terciario", "color": "#b07ad4", "vol": "#dcc3ee", "lucrativo": True},
    "hotelero": {"nombre": "Hotelero", "color": "#5fa8a0", "vol": "#c3e2de", "lucrativo": True},
    "industrial": {"nombre": "Industrial", "color": "#9a8f86", "vol": "#d9d3cd", "lucrativo": True},
    "zona_libre_privada": {"nombre": "Zona libre privada", "color": "#4f7a28", "lucrativo": True},
    "equipamiento": {"nombre": "Equipamiento público", "color": "#7aa5d4", "vol": "#cfdff0"},
    "zona_verde": {"nombre": "Zona verde", "color": "#7fb069"},
    "viario_y_cauce": {"nombre": "Viario y otros", "color": "#d5dbe1"},
    "ambito": {"nombre": "Ámbito sin zonificación pública", "color": "#b9c0c8"},
}


def usos(P):
    out = {k: dict(v) for k, v in USOS_BASE.items()}
    for k, v in (P.get("usos") or {}).items():
        out.setdefault(k, {"nombre": k, "color": "#bbbbbb"}).update(v or {})
    return out


# ---------------------------------------------------------------- MDT


class MDT:
    """MDT de 5 m del IGN descargado por 04_terreno.py (datos/brutos/mdt05.npy + .json)."""

    def __init__(self, P, sigma=1.1):
        meta = json.loads((P.brutos / "mdt05.json").read_text())
        a = np.load(P.brutos / "mdt05.npy").astype(np.float32) * float(meta.get("escala_z", 1.0))
        self.raw = a
        self.z = ndimage.gaussian_filter(a, sigma) if sigma else a
        self.x0, self.y1 = meta["origen"]
        self.res = float(meta["res"])
        self.bbox = meta["bbox"]
        self.h, self.w = a.shape

    def rc(self, x, y):
        col = (np.asarray(x, dtype=float) - self.x0) / self.res - 0.5
        row = (self.y1 - np.asarray(y, dtype=float)) / self.res - 0.5
        return row, col

    def at(self, x, y, order=1):
        row, col = self.rc(x, y)
        return ndimage.map_coordinates(self.z, [np.atleast_1d(row), np.atleast_1d(col)], order=order, mode="nearest")

    def inside(self, x, y):
        row, col = self.rc(x, y)
        return (col >= 0) & (col < self.w - 1) & (row >= 0) & (row < self.h - 1)

    def gradient(self, x, y, h=5.0):
        gx = (self.at(x + h, y) - self.at(x - h, y)) / (2 * h)
        gy = (self.at(x, y + h) - self.at(x, y - h)) / (2 * h)
        return float(gx[0]), float(gy[0])

    def grid(self, bbox, step, order=3):
        """Muestreo regular (filas de norte a sur), como lo necesita el visor."""
        x0, y0, x1, y1 = bbox
        xs = np.arange(x0, x1 + 1e-6, step)
        ys = np.arange(y1, y0 - 1e-6, -step)
        gx, gy = np.meshgrid(xs, ys)
        row, col = self.rc(gx, gy)
        return np.clip(ndimage.map_coordinates(self.z, [row, col], order=order, mode="nearest"), 0, None)

    def has_sea(self):
        return bool((self.raw <= 0.5).mean() > 0.002)


def ray_set(rmax=16000.0):
    return np.r_[np.arange(6, 300, 3.0), np.arange(300, 1500, 8.0), np.arange(1500, rmax, 25.0)]


def sea_fan(dem, x, y, z_eye, facing=None, half=80, step_deg=1.0, rmax=16000):
    """Grados de horizonte con mar visible desde (x, y, z_eye). facing: acimut hacia fuera de la fachada."""
    az = np.arange(0, 360, step_deg) if facing is None else facing + np.arange(-half, half + 1e-6, step_deg)
    r = np.r_[np.arange(8, 400, 4.0), np.arange(400, 2000, 8.0), np.arange(2000, rmax, 20.0)]
    A = np.radians(az)[:, None]
    X, Y = x + np.sin(A) * r, y + np.cos(A) * r
    inside = dem.inside(X, Y)
    row, col = dem.rc(X, Y)
    Z = ndimage.map_coordinates(dem.z, [row.ravel(), col.ravel()], order=1, mode="nearest").reshape(X.shape)
    drop = r ** 2 / (2 * EARTH_R) * (1 - REFRACTION)
    tan = (Z - drop - z_eye) / r
    land, sea = inside & (Z > 0.5), inside & (Z <= 0.5)  # fuera del MDT no es tierra ni mar
    horizon = np.maximum.accumulate(np.where(land, tan, -np.inf), axis=1)
    prev = np.c_[np.full((len(az), 1), -np.inf), horizon[:, :-1]]
    return float((sea & (tan > prev)).any(axis=1).sum() * step_deg)


def horizon(dem, x, y, z_eye, az_step=2.0, rmax=8000):
    """Ángulo de horizonte del relieve (grados) cada az_step grados."""
    az = np.arange(0, 360, az_step)
    r = ray_set(rmax)
    A = np.radians(az)[:, None]
    X, Y = x + np.sin(A) * r, y + np.cos(A) * r
    row, col = dem.rc(X, Y)
    Z = ndimage.map_coordinates(dem.z, [row.ravel(), col.ravel()], order=1, mode="nearest").reshape(X.shape)
    drop = r ** 2 / (2 * EARTH_R) * (1 - REFRACTION)
    return np.maximum(np.degrees(np.arctan((Z - drop - z_eye) / r)).max(axis=1), 0.0)


# ---------------------------------------------------------------- sol


def sun_position(doy, hour_utc, lat, lon):
    """Aproximación de la NOAA. Devuelve (acimut desde el norte en sentido horario, altura), en grados."""
    g = 2 * np.pi / 365 * (doy - 1 + (hour_utc - 12) / 24)
    decl = (0.006918 - 0.399912 * np.cos(g) + 0.070257 * np.sin(g) - 0.006758 * np.cos(2 * g)
            + 0.000907 * np.sin(2 * g) - 0.002697 * np.cos(3 * g) + 0.00148 * np.sin(3 * g))
    eqt = 229.18 * (0.000075 + 0.001868 * np.cos(g) - 0.032077 * np.sin(g) - 0.014615 * np.cos(2 * g) - 0.040849 * np.sin(2 * g))
    ha = np.radians((hour_utc * 60 + eqt + 4 * lon) / 4 - 180)
    la = np.radians(lat)
    cz = np.sin(la) * np.sin(decl) + np.cos(la) * np.cos(decl) * np.cos(ha)
    el = np.degrees(np.arcsin(np.clip(cz, -1, 1)))
    az = (np.degrees(np.arctan2(np.sin(ha), np.cos(ha) * np.sin(la) - np.tan(decl) * np.cos(la))) + 180) % 360
    return az, el


def dst_range(year):
    """Días del año (inicio, fin) del horario de verano en España: último domingo de marzo y de octubre."""
    import datetime as dt

    def last_sunday(month):
        d = dt.date(year, month + 1, 1) - dt.timedelta(days=1)
        return d - dt.timedelta(days=(d.weekday() + 1) % 7)
    return last_sunday(3).timetuple().tm_yday, last_sunday(10).timetuple().tm_yday


def utc_offset(doy, year, base=1):
    a, b = dst_range(year)
    return base + 1 if a <= doy < b else base


def day_track(doy, offset, lat, lon, step_min=5):
    hours = np.arange(4, 22, step_min / 60)
    az, el = sun_position(doy, hours - offset, lat, lon)
    up = el > 0
    return hours[up], az[up], el[up]


def sun_hours(hz, track, az_step=2.0, facing=None, step_min=5):
    hours, az, el = track
    h = np.interp(az, np.arange(0, 360 + az_step, az_step), np.r_[hz, hz[0]])
    lit = el > h
    if facing is not None:
        lit &= np.abs((az - facing + 180) % 360 - 180) < 90
    return float(lit.sum() * step_min / 60)


# ---------------------------------------------------------------- PDF


def hx(c):
    return "#%02x%02x%02x" % tuple(int(round(v * 255)) for v in c[:3]) if c else None


class Hoja:
    """Una página de PDF vectorial y su zona de mapa (excluye leyenda, cuadro y cajetín)."""

    def __init__(self, pdf, pagina, escala, zona_mapa=None, excluir=None):
        import pymupdf
        pymupdf.TOOLS.mupdf_display_errors(False)
        self.doc = pymupdf.open(pdf)
        self.page = self.doc[int(pagina)]
        self.m_per_pt = float(escala) * 0.0254 / 72
        r = self.page.rect
        self.zona = zona_mapa or [0, 0, r.width, r.height]
        self.excluir = excluir or []  # rectángulos [x0, y0, x1, y1] dentro del mapa: cuadro, leyenda, cajetín
        self._drawings = None

    @property
    def drawings(self):
        if self._drawings is None:
            self._drawings = self.page.get_drawings()
        return self._drawings

    def en_mapa(self, rect):
        x0, y0, x1, y1 = self.zona
        if not (rect.x0 >= x0 and rect.y0 >= y0 and rect.x1 <= x1 and rect.y1 <= y1):
            return False
        return not any(rect.x1 > a and rect.x0 < c and rect.y1 > b and rect.y0 < d for a, b, c, d in self.excluir)

    def trazos(self, color, grosor=None, tol=0.02):
        """Segmentos de las líneas de un color (y grosor) dentro del mapa."""
        segs = []
        for d in self.drawings:
            if hx(d.get("color")) != color or not self.en_mapa(d["rect"]):
                continue
            if grosor is not None and abs((d.get("width") or 0) - grosor) > tol:
                continue
            for it in d["items"]:
                if it[0] == "l":
                    segs.append(((it[1].x, it[1].y), (it[2].x, it[2].y)))
                elif it[0] == "c":
                    segs.append(((it[1].x, it[1].y), (it[4].x, it[4].y)))
        return segs

    def centros_relleno(self, color, max_lado=30):
        """Centros de los pequeños rellenos de un color: puntos y guiones de una línea discontinua."""
        pts = []
        for d in self.drawings:
            f, r = d.get("fill"), d["rect"]
            if f is not None and hx(f) == color and self.en_mapa(r) and max(r.width, r.height) < max_lado:
                pts.append(((r.x0 + r.x1) / 2, (r.y0 + r.y1) / 2))
        return np.array(pts)

    def guiones(self, color, max_lado=30):
        """Cada guion relleno de una línea discontinua → su eje como segmento corto."""
        out = []
        for d in self.drawings:
            f, r = d.get("fill"), d["rect"]
            if f is None or hx(f) != color or not self.en_mapa(r) or max(r.width, r.height) >= max_lado:
                continue
            pts = []
            for it in d["items"]:
                if it[0] == "l":
                    pts += [(it[1].x, it[1].y), (it[2].x, it[2].y)]
                elif it[0] == "re":
                    q = it[1]
                    pts += [(q.x0, q.y0), (q.x1, q.y1), (q.x0, q.y1), (q.x1, q.y0)]
                elif it[0] == "qu":
                    q = it[1]
                    pts += [(q.ul.x, q.ul.y), (q.ur.x, q.ur.y), (q.ll.x, q.ll.y), (q.lr.x, q.lr.y)]
                elif it[0] == "c":
                    pts += [(it[1].x, it[1].y), (it[4].x, it[4].y)]
            if len(pts) >= 2:
                mp = MultiPoint(pts)
                out.append(eje_largo(mp.minimum_rotated_rectangle) if len(pts) >= 3 else LineString(pts[:2]))
        return [s for s in out if s.length > 0]

    def rellenos(self, color):
        """Polígonos de los rellenos de un color (cubiertas, manchas)."""
        polys = []
        for d in self.drawings:
            f = d.get("fill")
            if f is None or hx(f) != color or not self.en_mapa(d["rect"]):
                continue
            polys += path_polygons(d)
        return polys

    def palabras(self, patron):
        """Etiquetas del mapa que cumplen la expresión regular → {texto: (x, y)}."""
        out = {}
        for w in self.page.get_text("words"):
            r = type("R", (), {"x0": w[0], "y0": w[1], "x1": w[2], "y1": w[3]})
            if self.en_mapa(r) and re.fullmatch(patron, w[4]):
                out[w[4].rstrip(".")] = ((w[0] + w[2]) / 2, (w[1] + w[3]) / 2)
        return out


def eje_largo(rect):
    c = np.array(rect.exterior.coords)[:4] if rect.geom_type == "Polygon" else np.array(rect.coords)
    if len(c) < 4:
        return LineString(c[:2])
    e = [(np.linalg.norm(c[(i + 1) % 4] - c[i]), i) for i in range(4)]
    _, i = max(e)
    return LineString([(c[(i + 3) % 4] + c[i]) / 2, (c[(i + 2) % 4] + c[(i + 1) % 4]) / 2])


def bezier(p0, p1, p2, p3, n=10):
    t = np.linspace(0, 1, n)[:, None]
    P = [np.array([p.x, p.y]) for p in (p0, p1, p2, p3)]
    return list((1 - t) ** 3 * P[0] + 3 * (1 - t) ** 2 * t * P[1] + 3 * (1 - t) * t ** 2 * P[2] + t ** 3 * P[3])


def path_polygons(d):
    """Trayecto relleno del PDF → polígonos (uno por anillo cerrado)."""
    polys, ring, last = [], [], None

    def close():
        if len(ring) >= 3:
            p = Polygon(ring).buffer(0)
            if not p.is_empty:
                polys.extend(poly_parts(p))

    for it in d["items"]:
        if it[0] == "re":
            r = it[1]
            polys.append(Polygon([(r.x0, r.y0), (r.x1, r.y0), (r.x1, r.y1), (r.x0, r.y1)]))
            continue
        if it[0] == "qu":
            q = it[1]
            polys.append(Polygon([(q.ul.x, q.ul.y), (q.ur.x, q.ur.y), (q.lr.x, q.lr.y), (q.ll.x, q.ll.y)]))
            continue
        start = it[1]
        if last is not None and (abs(start.x - last.x) > 0.01 or abs(start.y - last.y) > 0.01):
            close()
            ring = []
        if not ring:
            ring.append((start.x, start.y))
        if it[0] == "l":
            ring.append((it[2].x, it[2].y))
            last = it[2]
        elif it[0] == "c":
            ring += [tuple(p) for p in bezier(it[1], it[2], it[3], it[4])[1:]]
            last = it[4]
    close()
    return polys


def tramas_a_poligonos(segs, r=2.0, min_area_pt2=150 / 0.28 ** 2, m_per_pt=None):
    """Las líneas de una trama, engordadas y unidas → los polígonos que rellenan."""
    if not segs:
        return []
    g = unary_union([LineString(s).buffer(r, cap_style=2) for s in segs]).buffer(-r).buffer(1.2)
    min_pt2 = 150 / m_per_pt ** 2 if m_per_pt else min_area_pt2
    return [p for p in poly_parts(g) if p.area > min_pt2]


def componente_mayor(pts, enlace=25):
    """De muchos puntos sueltos, la cadena más larga (puntos a menos de «enlace» pt entre sí): la línea de límite."""
    from scipy import sparse
    from scipy.sparse.csgraph import connected_components
    P = np.asarray(pts)
    pairs = cKDTree(P).query_pairs(enlace, output_type="ndarray")
    g = sparse.coo_matrix((np.ones(len(pairs)), (pairs[:, 0], pairs[:, 1])), shape=(len(P), len(P)))
    _, lab = connected_components(g, directed=False)
    return P[lab == np.bincount(lab).argmax()]


def limite_por_puntos(pts, enlace=25):
    """Línea de límite dibujada como puntos o guiones: se encadenan y se cierra con una envolvente cóncava."""
    import shapely
    from scipy import sparse
    from scipy.sparse.csgraph import connected_components
    P = np.asarray(pts)
    pairs = cKDTree(P).query_pairs(enlace, output_type="ndarray")
    g = sparse.coo_matrix((np.ones(len(pairs)), (pairs[:, 0], pairs[:, 1])), shape=(len(P), len(P)))
    _, lab = connected_components(g, directed=False)
    ring = P[lab == np.bincount(lab).argmax()]
    return shapely.concave_hull(MultiPoint(ring), ratio=0.01)


# ---------------------------------------------------------------- planos en imagen


def imagen_plano(pdf, pagina=0, imagen=None, render=None, archivo=None):
    """Imagen RGB de un plano: un archivo, una imagen incrustada en el PDF (índice de 01_inspeccionar_pdf.py)
    o una zona de la página renderizada ({dpi, zona: [x0, y0, x1, y1] en pt})."""
    from PIL import Image
    if archivo:
        return np.asarray(Image.open(archivo).convert("RGB"))
    import pymupdf
    pymupdf.TOOLS.mupdf_display_errors(False)
    doc = pymupdf.open(pdf)
    pg = doc[int(pagina)]
    if imagen is not None:
        xref = pg.get_images(full=True)[int(imagen)][0]
        pix = pymupdf.Pixmap(doc, xref)
        if pix.n - pix.alpha >= 4 or pix.alpha:
            pix = pymupdf.Pixmap(pymupdf.csRGB, pix)
        return np.frombuffer(pix.samples, np.uint8).reshape(pix.height, pix.width, pix.n)[:, :, :3].copy()
    r = render or {}
    clip = pymupdf.Rect(*r["zona"]) if r.get("zona") else None
    pix = pg.get_pixmap(dpi=int(r.get("dpi", 200)), clip=clip)
    return np.frombuffer(pix.samples, np.uint8).reshape(pix.height, pix.width, pix.n)[:, :, :3].copy()


def mascara(img, rgb_min, rgb_max, cierre=0, apertura=0, rellenar=False):
    a = img.astype(np.int16)
    m = ((a >= np.array(rgb_min)) & (a <= np.array(rgb_max))).all(2)
    if cierre:
        m = ndimage.binary_closing(m, iterations=int(cierre))
    if rellenar:
        m = ndimage.binary_fill_holes(m)
    if apertura:
        m = ndimage.binary_opening(m, iterations=int(apertura))
    return m


def mascara_a_poligonos(m):
    """Máscara binaria (píxeles, y hacia abajo) → polígonos en píxeles; los anillos interiores son huecos."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig = plt.figure()
    cs = plt.contour(np.pad(m, 1).astype(np.float32), levels=[0.5])
    plt.close(fig)
    rings = [Polygon(np.asarray(s_) - 1).buffer(0) for segs in cs.allsegs for s_ in segs if len(s_) >= 4]
    rings = sorted([r for r in rings if not r.is_empty], key=lambda r: -r.area)
    g = Polygon()
    for r in rings:
        g = g.symmetric_difference(r)
    return g


def ajustar_sin_escala(A_px, Q, centro, m_px=(0.3, 8.0), giros=np.arange(-6, 6.5, 2.0), umbral=5.0, ancla_px=None):
    """Georreferencia de una imagen sin escala conocida: prueba escalas (m/px) en el rango dado,
    centra la imagen en «centro» (las fichas centran el ámbito) y refina con ICP recortado.
    Devuelve (s, R, t) aplicables a puntos ya multiplicados por la escala elegida, la escala y las estadísticas."""
    tree = cKDTree(Q)
    A0 = np.asarray(A_px, float)
    best = None
    for m in np.geomspace(m_px[0], m_px[1], 40):
        A = A0 * m
        for rot in giros:
            th = np.radians(rot)
            R = np.array([[np.cos(th), -np.sin(th)], [np.sin(th), np.cos(th)]])
            anc = (np.asarray(ancla_px) * m) @ R.T if ancla_px is not None else (A @ R.T).mean(0)
            s, t = 1.0, np.asarray(centro) - anc
            for it in range(30):
                dist, idx = tree.query(s * A @ R.T + t)
                keep = dist < (120 if it < 5 else 30 if it < 12 else umbral)
                if keep.sum() < 30:
                    break
                s, R, t = umeyama(A[keep], Q[idx[keep]])
            if abs(s - 1) > 0.25:
                continue
            dist, _ = tree.query(s * A @ R.T + t)
            inl = dist < umbral
            score = inl.mean()
            if best is None or score > best[0]:
                best = (score, m, s, R, t, dist)
    if best is None:
        raise RuntimeError("No se ha podido georreferenciar la imagen: revisa el color del límite y el rango de escalas.")
    _, m, s, R, t, dist = best
    inl = dist < umbral
    return (s, R, t), m, {"m_por_px": float(m * s), "escala": float(s), "giro_grados": float(np.degrees(np.arctan2(R[1, 0], R[0, 0]))),
                          "puntos_ajustados_pct": float(inl.mean() * 100), "residuo_mediano_m": float(np.median(dist[inl])),
                          "residuo_p90_m": float(np.percentile(dist[inl], 90))}


# ---------------------------------------------------------------- georreferencia


def umeyama(A, B):
    """Semejanza 2D: B ≈ s R A + t."""
    ma, mb = A.mean(0), B.mean(0)
    A0, B0 = A - ma, B - mb
    U, S, Vt = np.linalg.svd(B0.T @ A0 / len(A))
    D = np.diag([1, np.sign(np.linalg.det(U @ Vt))])
    R = U @ D @ Vt
    s = np.trace(np.diag(S) @ D) / A0.var(0).sum()
    return s, R, mb - s * R @ ma


def densificar(g, paso=1.0):
    pts = []
    for p in poly_parts(g) if not isinstance(g, (list, np.ndarray)) else []:
        for ring in [p.exterior] + list(p.interiors):
            c = np.array(ring.coords)
            for a, b in zip(c[:-1], c[1:]):
                n = max(1, int(np.hypot(*(b - a)) / paso))
                t = np.linspace(0, 1, n + 1)[:-1, None]
                pts.append(a + t * (b - a))
    return np.vstack(pts)


def ajustar(A, Q, giros=range(0, 360, 3), escala_max=None, umbral=3.0, desplazamientos=((0, 0),)):
    """Busca la semejanza que pone los puntos A (metros locales) sobre los puntos Q (UTM).

    Recorre giros iniciales, refina con ICP recortado (60 → 15 → umbral m) y se queda con
    la solución que deja más puntos a menos de «umbral» metros. Devuelve (s, R, t), estadísticas.
    """
    tree = cKDTree(Q)
    best = None
    for rot in giros:
        th = np.radians(rot)
        R0 = np.array([[np.cos(th), -np.sin(th)], [np.sin(th), np.cos(th)]])
        for sh in desplazamientos:
            s, R, t = 1.0, R0, Q.mean(0) - (A @ R0.T).mean(0) + np.array(sh)
            for it in range(40):
                dist, idx = tree.query(s * A @ R.T + t)
                keep = dist < (80 if it < 5 else 20 if it < 15 else umbral)
                if keep.sum() < 20:
                    break
                s, R, t = umeyama(A[keep], Q[idx[keep]])
            if escala_max is not None and abs(s - 1) > escala_max:
                continue
            dist, _ = tree.query(s * A @ R.T + t)
            inl = dist < umbral
            score = inl.mean() - 0.01 * float(np.median(dist[inl])) if inl.any() else -1
            if best is None or score > best[0]:
                best = (score, s, R, t, dist)
    if best is None:
        raise RuntimeError("La georreferencia no ha encontrado ninguna solución. Revisa el límite del plano y el polígono de referencia.")
    _, s, R, t, dist = best
    inl = dist < umbral
    return (s, R, t), {"escala": float(s), "giro_grados": float(np.degrees(np.arctan2(R[1, 0], R[0, 0]))),
                       "puntos_ajustados_pct": float(inl.mean() * 100), "residuo_mediano_m": float(np.median(dist[inl])),
                       "residuo_p90_m": float(np.percentile(dist[inl], 90))}


def a_local(pts_pt, m_per_pt):
    """Puntos del PDF (y hacia abajo) → metros locales (y hacia arriba)."""
    return np.asarray(pts_pt, dtype=float) * [m_per_pt, -m_per_pt]


def aplicar(T, g, m_per_pt):
    s, R, t = T
    g = affinity.affine_transform(g, [m_per_pt, 0, 0, -m_per_pt, 0, 0])
    return affinity.affine_transform(g, [s * R[0, 0], s * R[0, 1], s * R[1, 0], s * R[1, 1], t[0], t[1]])


def aplicar_pts(T, pts_pt, m_per_pt):
    s, R, t = T
    return s * a_local(pts_pt, m_per_pt) @ R.T + t


def iou(a, b):
    u = a.union(b).area
    return float(a.intersection(b).area / u) if u else 0.0


def costa_mdt(dem):
    """Puntos de la línea de costa del MDT: celdas de mar (z ≤ 0,5) junto a tierra."""
    sea = dem.raw <= 0.5
    edge = sea & ndimage.binary_dilation(~sea)
    r, c = np.nonzero(edge)
    return np.c_[dem.x0 + (c + 0.5) * dem.res, dem.y1 - (r + 0.5) * dem.res]


# ---------------------------------------------------------------- varios


def natural_key(s):
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", str(s))]


def ring_local(p, origin, nd=2):
    return [[round(x - origin[0], nd), round(y - origin[1], nd)] for x, y in np.array(p.exterior.coords)[:-1]]


def rings_local(g, origin, nd=1):
    """(Multi)Polygon → [[exterior, hueco, ...], ...] en metros locales."""
    out = []
    for p in poly_parts(g):
        rr = [p.exterior] + list(p.interiors)
        out.append([[[round(x - origin[0], nd), round(y - origin[1], nd)] for x, y in list(r.coords)[:-1]] for r in rr])
    return out


def guardar_figura(fig, path, dpi=100):
    """Figura de control con la autoría en los metadatos del PNG."""
    fig.savefig(path, dpi=dpi, bbox_inches="tight", metadata={"Software": FIRMA, "Author": "Gu Studio", "Source": "https://www.gu.studio"})


def guardar_png(img, path):
    from PIL.PngImagePlugin import PngInfo
    info = PngInfo()
    info.add_text("Software", FIRMA)
    info.add_text("Author", "Gu Studio")
    img.save(path, pnginfo=info)


def log(*a):
    print(*a, flush=True)
