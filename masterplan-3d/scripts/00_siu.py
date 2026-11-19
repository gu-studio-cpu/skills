# masterplan-3d · desarrollado por Gu Studio · https://www.gu.studio
"""Delimitación oficial del sector en el SIU (Sistema de Información Urbana del Ministerio de Vivienda).

Busca el ámbito por punto, por identificador o por municipio y nombre, y guarda su
polígono en el CRS del proyecto. Con varios candidatos, los lista y no guarda nada:
vuelve a lanzarlo con --id.

    python 00_siu.py proyecto.yaml --punto 36.7172,-4.3368
    python 00_siu.py proyecto.yaml --municipio 29067 --nombre "LE.7"
    python 00_siu.py proyecto.yaml --id 29067PAMLE797 --entorno 2500

Escribe datos/brutos/siu_sector.geojson (y siu_entorno.geojson con --entorno).
"""

import argparse
import json
import urllib.parse
import urllib.request

import mp3d

URL = "https://mapas.fomento.gob.es/arcgis/rest/services/SIU/%C3%81mbitos_o_Sectores/MapServer/0/query"
F_ID = "GIS_SIU.SIU.SECTORES_WM.IdSector"
F_INE = "GIS_SIU.SIU.tabla_sectores_red.PROV_INE"  # el SIU llama PROV_INE al código INE del municipio (5 cifras)
F_DEN = "GIS_SIU.SIU.tabla_sectores_red.DENSECTOR"
F_BAJA = "GIS_SIU.SIU.SECTORES_WM.FechaBaja"


def query(params, crs):
    q = {"outFields": "*", "returnGeometry": "true", "outSR": crs, "f": "geojson", **params}
    url = URL + "?" + urllib.parse.urlencode(q)
    req = urllib.request.Request(url, headers={"User-Agent": "masterplan-3d"})
    data = json.loads(urllib.request.urlopen(req, timeout=120).read())
    feats = [f for f in data.get("features", []) if str((f.get("properties") or {}).get(F_BAJA, "99999999")) == "99999999"]
    return {"type": "FeatureCollection", "features": feats}


def short(p):
    g = lambda k: p.get(f"GIS_SIU.SIU.tabla_sectores_red.{k}")
    return {"id": p.get(F_ID), "nombre": g("DENSECTOR"), "municipio": g("MUNICIPIO"), "clase": g("CLASESUELO"),
            "uso": g("USOPREDOM"), "superficie_m2": g("SUPTOTADGR"), "edificabilidad_m2t": g("EDIFSUMA")}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("proyecto", nargs="?", default="proyecto.yaml")
    ap.add_argument("--punto", help="lat,lon dentro del sector (WGS84)")
    ap.add_argument("--id", help="IdSector del SIU, p. ej. 29067PAMLE797")
    ap.add_argument("--municipio", help="código INE del municipio (5 cifras)")
    ap.add_argument("--nombre", help="parte del nombre del ámbito (DENSECTOR)")
    ap.add_argument("--entorno", type=float, default=0, help="guardar también los ámbitos a menos de N metros")
    a = ap.parse_args()
    P = mp3d.proyecto([a.proyecto])
    crs = P.crs
    if a.id:
        fc = query({"where": f"{F_ID}='{a.id}'"}, crs)
    elif a.punto:
        lat, lon = [float(v) for v in a.punto.split(",")]
        d = 0.0004  # el servicio no responde a consultas por punto: recuadro de unos 40 m y filtro local
        fc = query({"where": "1=1", "geometry": f"{lon - d},{lat - d},{lon + d},{lat + d}", "geometryType": "esriGeometryEnvelope",
                    "inSR": 4326, "spatialRel": "esriSpatialRelIntersects"}, crs)
        from shapely.geometry import Point, shape
        pt = Point(*P.de_wgs84(lat, lon))
        inside = [f for f in fc["features"] if shape(f["geometry"]).contains(pt)]
        if inside:
            fc["features"] = inside
    elif a.municipio:
        w = f"{F_INE}='{a.municipio}'"
        if a.nombre:
            w += f" AND UPPER({F_DEN}) LIKE '%{a.nombre.upper()}%'"
        fc = query({"where": w}, crs)
    else:
        ap.error("Indica --punto, --id o --municipio")
    feats = fc["features"]
    if not feats:
        mp3d.log("Sin resultados. Prueba con otro punto, con --municipio y parte del nombre, o mira el visor del SIU.")
        return
    for f in feats:
        mp3d.log(json.dumps(short(f["properties"]), ensure_ascii=False))
    if len(feats) > 1:
        mp3d.log(f"{len(feats)} candidatos: vuelve a lanzarlo con --id del que corresponda.")
        return
    out = P.brutos / "siu_sector.geojson"
    out.write_text(json.dumps(fc, ensure_ascii=False))
    mp3d.log("guardado", out)
    if a.entorno:
        from shapely.geometry import shape
        x0, y0, x1, y1 = shape(feats[0]["geometry"]).buffer(a.entorno).bounds
        env = query({"where": "1=1", "geometry": f"{x0},{y0},{x1},{y1}", "geometryType": "esriGeometryEnvelope",
                     "inSR": crs, "spatialRel": "esriSpatialRelIntersects"}, crs)
        (P.brutos / "siu_entorno.geojson").write_text(json.dumps(env, ensure_ascii=False))
        mp3d.log("entorno:", len(env["features"]), "ámbitos")


if __name__ == "__main__":
    main()
