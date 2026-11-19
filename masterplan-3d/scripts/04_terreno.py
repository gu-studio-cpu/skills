# masterplan-3d · desarrollado por Gu Studio · https://www.gu.studio
"""Terreno y ortofoto del IGN, sin registro: MDT de 5 m (WCS) y PNOA de máxima actualidad (WMS).

- MDT amplio alrededor del sector (por defecto 16 km a cada lado, el alcance de las vistas),
  descargado en teselas y guardado en datos/brutos/mdt05.npy.
- Contexto: 8 × 8 km con malla de 20 m y ortofoto de 2048 px.
- Detalle: el sector con un margen, malla de 3 m y ortofoto a 0,5 m/px.

El PNOA deja el mar abierto en blanco; esas zonas se pintan con el color mediano del mar de la
propia foto, y el visor usa ese color para el plano del mar.

Con mar en el MDT, compara además la ribera dibujada en el plano (si hay una afección con
clave «ribera_mar») con la costa del MDT: es un control independiente de la georreferencia.

    python 04_terreno.py proyecto.yaml

Escribe datos/brutos/mdt05.npy, salida/web/terreno.json y las ortofotos.
"""

import base64
import io
import json
import time
import urllib.request

import numpy as np
from PIL import Image
from scipy import ndimage
from scipy.spatial import cKDTree

import mp3d

WCS = "https://servicios.idee.es/wcs-inspire/mdt?SERVICE=WCS&VERSION=2.0.1&REQUEST=GetCoverage&CoverageId={cov}&SUBSET=x({x0},{x1})&SUBSET=y({y0},{y1})&FORMAT=image/tiff"
WMS = ("https://www.ign.es/wms-inspire/pnoa-ma?SERVICE=WMS&REQUEST=GetMap&VERSION=1.3.0"
       "&LAYERS=OI.OrthoimageCoverage&STYLES=&CRS=EPSG:{crs}&FORMAT=image/jpeg")
RES = 5.0


def fetch(url, tries=4):
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "masterplan-3d"})
            return urllib.request.urlopen(req, timeout=180).read()
        except OSError as e:
            err = e
            time.sleep(3 * (i + 1))
    raise RuntimeError(f"Fallo de descarga tras {tries} intentos: {url[:120]}… ({err})")


def mdt(P, centre, reach):
    """Mosaico del MDT de 5 m en teselas de 8 km (el servicio rechaza peticiones grandes)."""
    npy, meta = P.brutos / "mdt05.npy", P.brutos / "mdt05.json"
    x0 = np.floor((centre[0] - reach) / 1000) * 1000
    y0 = np.floor((centre[1] - reach) / 1000) * 1000
    x1 = np.ceil((centre[0] + reach) / 1000) * 1000
    y1 = np.ceil((centre[1] + reach) / 1000) * 1000
    if npy.exists() and meta.exists():
        m = json.loads(meta.read_text())
        if m["bbox"][0] <= x0 and m["bbox"][1] <= y0 and m["bbox"][2] >= x1 and m["bbox"][3] >= y1:
            return
    cov = P.get("terreno.cobertura_mdt", f"Elevacion{P.crs}_5")
    W, H = int((x1 - x0) / RES), int((y1 - y0) / RES)
    out = np.zeros((H, W), np.float32)
    tile = 8000
    tiles = [(tx, ty) for tx in np.arange(x0, x1, tile) for ty in np.arange(y0, y1, tile)]
    for k, (tx, ty) in enumerate(tiles):
        bx1, by1 = min(tx + tile, x1), min(ty + tile, y1)
        cache = P.brutos / f"mdt05_{int(tx)}_{int(ty)}.tif"
        if not cache.exists():
            data = fetch(WCS.format(cov=cov, x0=int(tx), x1=int(bx1), y0=int(ty), y1=int(by1)))
            if data[:2] not in (b"II", b"MM"):
                raise RuntimeError(f"El WCS del IGN no ha devuelto un TIFF: {data[:300]!r}")
            cache.write_bytes(data)
        a = np.array(Image.open(cache), dtype=np.float32)
        a[~np.isfinite(a) | (a < -100) | (a > 9000)] = 0  # sin dato (mar abierto) → nivel del mar
        r0, c0 = int((y1 - by1) / RES), int((tx - x0) / RES)
        h, w = min(a.shape[0], H - r0), min(a.shape[1], W - c0)
        out[r0:r0 + h, c0:c0 + w] = a[:h, :w]
        mp3d.log(f"  MDT tesela {k + 1}/{len(tiles)}")
    np.save(npy, np.clip(np.round(out * 10), 0, 65535).astype(np.uint16))  # decímetros: la mitad de espacio que float32
    meta.write_text(json.dumps({"origen": [x0, y1], "res": RES, "bbox": [x0, y0, x1, y1], "forma": list(out.shape), "escala_z": 0.1,
                                "fuente": f"IGN, MDT05 (WCS, cobertura {cov})"}))


def ortho(P, bbox, px, name, tiles=1):
    out = P.brutos / f"{name}.jpg"
    if out.exists():
        return Image.open(out)
    w, h = px
    canvas = Image.new("RGB", (w, h), (200, 200, 200))
    dx, dy = (bbox[2] - bbox[0]) / tiles, (bbox[3] - bbox[1]) / tiles
    for i in range(tiles):
        for j in range(tiles):
            bb = (bbox[0] + i * dx, bbox[1] + j * dy, bbox[0] + (i + 1) * dx, bbox[1] + (j + 1) * dy)
            tile = P.brutos / f"{name}_t{i}{j}.jpg"
            if not tile.exists():
                url = WMS.format(crs=P.crs) + f"&BBOX={','.join(f'{v:.1f}' for v in bb)}&WIDTH={w // tiles}&HEIGHT={h // tiles}"
                data = fetch(url)
                if data[:3] != b"\xff\xd8\xff":
                    raise RuntimeError(f"El WMS del PNOA no ha devuelto una imagen: {data[:300]!r}")
                tile.write_bytes(data)
            canvas.paste(Image.open(tile), (i * w // tiles, (tiles - 1 - j) * h // tiles))
    canvas.save(out, quality=90)
    return canvas


def fill_sea(img, min_px=20000):
    """Zonas blancas grandes (mar sin foto) → color mediano del mar de la imagen."""
    a = np.asarray(img.convert("RGB")).astype(np.int16)
    white = (a >= 248).all(2)
    lab, k = ndimage.label(white)
    if not k:
        return img, None
    sizes = ndimage.sum(white, lab, range(1, k + 1))
    blank = np.isin(lab, 1 + np.where(sizes > min_px)[0])
    sea = (a[..., 2] > a[..., 0] + 30) & (a.sum(2) < 330) & ~blank
    if not blank.any() or sea.sum() < 1000:
        return img, None
    rgb = np.median(a[sea], 0).astype(np.uint8)
    out = np.asarray(img.convert("RGB")).copy()
    out[ndimage.binary_dilation(blank, iterations=2)] = rgb
    return Image.fromarray(out), "#%02x%02x%02x" % tuple(int(v) for v in rgb)


def level(dem, bbox, step, img, name, quality, web):
    z = dem.grid(bbox, step)
    path = web / f"{name}.jpg"
    img.save(path, quality=quality, optimize=True, progressive=True)
    return {"bbox": [float(v) for v in bbox], "step": step, "rows": int(z.shape[0]), "cols": int(z.shape[1]),
            "heights_cm_u16": base64.b64encode(np.round(z * 100).astype("<u2").tobytes()).decode(),
            "ortho": path.name, "zmin": float(z.min()), "zmax": float(z.max())}


def coast_check(P, dem):
    af = P.datos / "afecciones.geojson"
    if not af.exists() or not dem.has_sea():
        return None
    clave = P.get("terreno.control_costa", "ribera_mar")
    f = next((f for f in json.loads(af.read_text())["features"] if f["properties"]["clave"] == clave), None)
    if not f:
        return None
    pts = np.vstack([np.array(s) for s in f["geometry"]["coordinates"]])
    d, _ = cKDTree(mp3d.costa_mdt(dem)).query(pts)
    return {"clave": clave, "mediana_m": round(float(np.median(d)), 1), "p90_m": round(float(np.percentile(d, 90)), 1)}


def main():
    P = mp3d.proyecto()
    sector = mp3d.sector_poligono(P)
    c = sector.centroid
    reach = float(P.get("terreno.alcance_m", 16000))
    mp3d.log("MDT de 5 m del IGN…")
    mdt(P, (c.x, c.y), reach)
    dem = mp3d.MDT(P, sigma=1.1)
    far = mp3d.MDT(P, sigma=1.5)
    ctx_half = float(P.get("terreno.contexto_m", 4000))
    ctx_bbox = (round(c.x - ctx_half), round(c.y - ctx_half), round(c.x + ctx_half), round(c.y + ctx_half))
    x0, y0, x1, y1 = sector.bounds
    mg = float(P.get("terreno.margen_detalle_m", 220))
    det_bbox = [np.floor((x0 - mg) / 50) * 50, np.floor((y0 - mg) / 50) * 50, np.ceil((x1 + mg) / 50) * 50, np.ceil((y1 + mg) / 50) * 50]
    res = max(0.5, (det_bbox[2] - det_bbox[0]) / 3800, (det_bbox[3] - det_bbox[1]) / 3800)  # textura de 4096 px como máximo
    mp3d.log("ortofotos del PNOA…")
    ctx_img, sea_hex = fill_sea(ortho(P, ctx_bbox, (2048, 2048), "orto_contexto", tiles=2))
    w, h = int(round((det_bbox[2] - det_bbox[0]) / res)), int(round((det_bbox[3] - det_bbox[1]) / res))
    det_img = ortho(P, det_bbox, (w - w % 4, h - h % 4), "orto_detalle", tiles=4)
    det_img, _ = fill_sea(det_img)
    terrain = {
        "crs": f"EPSG:{P.crs}",
        "fuente": "IGN: MDT de 5 m (WCS) y PNOA de máxima actualidad (WMS)",
        "context": level(far, ctx_bbox, 20.0, ctx_img, "orto_contexto", 80, P.web),
        "detail": level(dem, det_bbox, 3.0, det_img, "orto_detalle", 82, P.web),
        "mar_hex": sea_hex,
        "hay_mar": dem.has_sea(),
        "detalle_m_px": round(res, 2),
    }
    P.escribir_json(P.web / "terreno.json", terrain)
    mp3d.log({k: (v["rows"], v["cols"], round(v["zmin"], 1), round(v["zmax"], 1)) for k, v in terrain.items() if isinstance(v, dict)},
             "mar:", terrain["hay_mar"])
    cc = coast_check(P, dem)
    if cc:
        z = P.leer_json(P.datos / "zonificacion.geojson")
        z["meta"]["georreferencia"]["costa_vs_mdt_mediana_m"] = cc["mediana_m"]
        z["meta"]["georreferencia"]["costa_vs_mdt_p90_m"] = cc["p90_m"]
        P.escribir_json(P.datos / "zonificacion.geojson", z)
        mp3d.log("control de costa: la ribera del plano queda a", cc["mediana_m"], "m de mediana de la costa del MDT (p90", cc["p90_m"], "m)")


if __name__ == "__main__":
    main()
