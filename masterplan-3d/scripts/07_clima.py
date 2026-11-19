# masterplan-3d · desarrollado por Gu Studio · https://www.gu.studio
"""Clima del sector con ERA5 (Copernicus/ECMWF) a través de la API de archivo de Open-Meteo.

Diez años horarios: viento a 10 m (rosa por mes y velocidad), temperaturas, lluvia y días de
calor. La celda del reanálisis mide entre 9 y 25 km: describe el régimen general y suaviza las
brisas locales. Opcionalmente cuenta los días de calor con viento de tierra de un sector dado
(el terral de Málaga, por ejemplo) con «clima.viento_caliente» en proyecto.yaml.

    python 07_clima.py proyecto.yaml

Escribe datos/brutos/clima_era5.json (bruto) y salida/web/clima.json.
"""

import json
import urllib.parse
import urllib.request

import numpy as np

import mp3d

SECTORS = ["N", "NNE", "NE", "ENE", "E", "ESE", "SE", "SSE", "S", "SSO", "SO", "OSO", "O", "ONO", "NO", "NNO"]
SPEED_BINS = [2, 10, 20, 30, np.inf]  # km/h; por debajo de 2, calma
SPEED_LABELS = ["2–10", "10–20", "20–30", "> 30"]


def main():
    P = mp3d.proyecto()
    sector = mp3d.sector_poligono(P)
    lat, lon = P.a_wgs84(sector.centroid.x, sector.centroid.y)
    y0, y1 = P.get("clima.anios", [2015, 2024])
    raw = P.brutos / "clima_era5.json"
    if raw.exists():
        d = json.loads(raw.read_text())
    else:
        q = {"latitude": round(lat, 4), "longitude": round(lon, 4), "start_date": f"{y0}-01-01", "end_date": f"{y1}-12-31",
             "hourly": "wind_speed_10m,wind_direction_10m,temperature_2m",
             "daily": "temperature_2m_max,temperature_2m_min,precipitation_sum,wind_speed_10m_max",
             "timezone": "Europe/Madrid", "wind_speed_unit": "kmh"}
        url = "https://archive-api.open-meteo.com/v1/archive?" + urllib.parse.urlencode(q)
        req = urllib.request.Request(url, headers={"User-Agent": "masterplan-3d"})
        d = json.loads(urllib.request.urlopen(req, timeout=300).read())
        raw.write_text(json.dumps(d))
    h, dl = d["hourly"], d["daily"]
    month_h = np.array([int(t[5:7]) for t in h["time"]])
    hour_h = np.array([int(t[11:13]) for t in h["time"]])
    ws = np.array(h["wind_speed_10m"], dtype=float)
    wd = np.array(h["wind_direction_10m"], dtype=float)
    ok = np.isfinite(ws) & np.isfinite(wd)
    sector_i = (((wd + 11.25) % 360) // 22.5).astype(int)
    sbin = np.digitize(ws, SPEED_BINS) - 1
    rose = np.zeros((12, 16, 4), dtype=int)
    calm = np.zeros(12, dtype=int)
    for m in range(1, 13):
        sel = ok & (month_h == m)
        calm[m - 1] = int((sel & (sbin < 0)).sum())
        for s in range(16):
            for b in range(4):
                rose[m - 1, s, b] = int((sel & (sector_i == s) & (sbin == b)).sum())
    total = int(ok.sum())
    month_d = np.array([int(t[5:7]) for t in dl["time"]])
    tmax = np.array(dl["temperature_2m_max"], float)
    tmin = np.array(dl["temperature_2m_min"], float)
    prec = np.array(dl["precipitation_sum"], float)
    ny = y1 - y0 + 1
    monthly = [{"mes": m, "tmax": round(float(np.nanmean(tmax[month_d == m])), 1), "tmin": round(float(np.nanmean(tmin[month_d == m])), 1),
                "lluvia_mm": round(float(np.nansum(prec[month_d == m]) / ny), 1), "dias_mas_30": round(float((tmax[month_d == m] > 30).sum() / ny), 1)}
               for m in range(1, 13)]
    annual = {"tmedia": round(float(np.nanmean((tmax + tmin) / 2)), 1), "lluvia_mm": round(float(np.nansum(prec) / ny)),
              "dias_mas_30": round(float((tmax > 30).sum() / ny), 1), "viento_medio_kmh": round(float(np.nanmean(ws)), 1),
              "calmas_pct": round(float(100 * calm.sum() / total), 1)}
    vc = P.get("clima.viento_caliente")
    if vc:  # días de calor con viento de tierra por la tarde (p. ej. terral: de 280° a 10°, más de 30 °C)
        a0, a1 = vc.get("de_grados", 280), vc.get("a_grados", 10)
        dates = np.array([t[:10] for t in h["time"]])
        n = 0
        for day, tx in zip(dl["time"], tmax):
            if not tx or tx <= vc.get("umbral_c", 30):
                continue
            sel = ok & (dates == day) & (hour_h >= 12) & (hour_h <= 18)
            if sel.any():
                ang = np.degrees(np.arctan2(np.sin(np.radians(wd[sel])).mean(), np.cos(np.radians(wd[sel])).mean())) % 360
                if (a0 <= ang <= a1) if a0 <= a1 else (ang >= a0 or ang <= a1):
                    n += 1
        annual["dias_viento_caliente"] = round(n / ny, 1)
        annual["nombre_viento_caliente"] = vc.get("nombre", "viento de tierra")
    dom = rose.sum(axis=(0, 2))
    mp3d.log("dominantes", [SECTORS[i] for i in np.argsort(dom)[::-1][:4]], "anual", annual)
    P.escribir_json(P.web / "clima.json", {
        "fuente": f"ERA5 (Copernicus/ECMWF) vía Open-Meteo, horario {y0}-{y1}", "anios": [y0, y1],
        "celda": {"lat": d.get("latitude"), "lon": d.get("longitude"), "cota_modelo_m": d.get("elevation")},
        "sectores": SECTORS, "clases_viento": SPEED_LABELS, "horas_total": total,
        "rosa_mes": rose.tolist(), "calmas_mes": calm.tolist(), "mensual": monthly, "anual": annual,
    })


if __name__ == "__main__":
    main()
