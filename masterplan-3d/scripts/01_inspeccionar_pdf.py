# masterplan-3d · desarrollado por Gu Studio · https://www.gu.studio
"""Inspección de planos PDF vectoriales: qué colores, grosores, rellenos y etiquetas tiene cada hoja.

Sirve para rellenar el bloque «plano:» de proyecto.yaml: qué color y grosor tiene la
trama de cada uso, cómo está dibujado el límite del sector, dónde acaba el mapa y
empieza la leyenda, y qué forma tienen las etiquetas de las parcelas.

    python 01_inspeccionar_pdf.py planos.pdf --buscar zonificación      # en qué páginas aparece
    python 01_inspeccionar_pdf.py planos.pdf --paginas                  # resumen de todas las páginas
    python 01_inspeccionar_pdf.py planos.pdf --pagina 8                 # colores, grosores, rellenos, palabras
    python 01_inspeccionar_pdf.py planos.pdf --pagina 8 --resaltar "#a5dd6e" --grosor 0.27 --png salida.png
    python 01_inspeccionar_pdf.py planos.pdf --pagina 8 --etiquetas "(RA|RU)-\\d" --zona 0,0,2150,2500

Las coordenadas son puntos de PDF (1/72 de pulgada), con el origen arriba a la izquierda.
"""

import argparse
import collections
import re
import unicodedata

import numpy as np
import pymupdf

import mp3d

pymupdf.TOOLS.mupdf_display_errors(False)


def plain(s):
    return "".join(c for c in unicodedata.normalize("NFD", s.lower()) if unicodedata.category(c) != "Mn")


def inside(r, zona):
    return zona is None or (r.x0 >= zona[0] and r.y0 >= zona[1] and r.x1 <= zona[2] and r.y1 <= zona[3])


def page_summary(doc):
    for i, pg in enumerate(doc):
        txt = " ".join(pg.get_text().split())[:140]
        nd = len(pg.get_drawings()) if pg.rect.width * pg.rect.height < 2e7 else -1
        print(f"p{i:3d}  {pg.rect.width:7.0f} x {pg.rect.height:<7.0f} trazados {nd:7d}  imágenes {len(pg.get_images()):3d}  {txt}")


def search(doc, words):
    key = plain(words)
    for i, pg in enumerate(doc):
        t = plain(pg.get_text())
        if key in t:
            k = t.index(key)
            print(f"p{i:3d}  …{' '.join(t[max(0, k - 60):k + 80].split())}…")


def inspect(pg, zona, patron):
    print(f"Página {pg.number}: {pg.rect.width:.0f} x {pg.rect.height:.0f} pt")
    for i, im in enumerate(pg.get_images(full=True)):
        try:
            print(f"  imagen {i}: {im[2]}x{im[3]} px en {tuple(round(v) for v in pg.get_image_bbox(im))}")
        except Exception:
            print(f"  imagen {i}: {im[2]}x{im[3]} px")
    if not pg.get_drawings():
        print("\n  ATENCIÓN: esta página no tiene trazados vectoriales. Es un plano en imagen: usa plano.tipo: imagen")
        print("  (references/planos-pdf.md, «Planos en imagen»). Para verlas: --extraer carpeta; para sus colores: --imagen N --colores.")
        return
    strokes = collections.Counter()
    ext = {}
    fills = collections.Counter()
    small = collections.Counter()
    sizes = collections.defaultdict(list)
    for d in pg.get_drawings():
        r = d["rect"]
        if not inside(r, zona):
            continue
        c, f = mp3d.hx(d.get("color")), mp3d.hx(d.get("fill"))
        if c:
            k = (c, round(d.get("width") or 0, 2))
            n = sum(1 for it in d["items"] if it[0] in "lc")
            strokes[k] += n
            e = ext.setdefault(k, [1e9, 1e9, -1e9, -1e9])
            e[0], e[1], e[2], e[3] = min(e[0], r.x0), min(e[1], r.y0), max(e[2], r.x1), max(e[3], r.y1)
        if f:
            fills[f] += 1
            s = max(r.width, r.height)
            sizes[f].append(s)
            if s < 30:
                small[f] += 1
    print("\nTrazos (color, grosor) → segmentos · extensión x0,y0,x1,y1")
    for (c, w), n in strokes.most_common(30):
        e = ext[(c, w)]
        print(f"  {c}  {w:5.2f}  {n:7d}   [{e[0]:.0f}, {e[1]:.0f}, {e[2]:.0f}, {e[3]:.0f}]")
    print("\nRellenos color → número · de ellos pequeños (< 30 pt, puntos o guiones) · tamaño mediano")
    for f, n in fills.most_common(25):
        print(f"  {f}  {n:6d}   pequeños {small[f]:6d}   mediana {np.median(sizes[f]):6.1f} pt")
    words = pg.get_text("words")
    words = [w for w in words if inside(type("R", (), {"x0": w[0], "y0": w[1], "x1": w[2], "y1": w[3]}), zona)]
    if patron:
        hits = [w for w in words if re.fullmatch(patron, w[4])]
        print(f"\nEtiquetas que cumplen {patron!r}: {len(hits)}")
        for w in sorted(hits, key=lambda w: mp3d.natural_key(w[4])):
            print(f"  {w[4]:10s} ({(w[0] + w[2]) / 2:.0f}, {(w[1] + w[3]) / 2:.0f})")
    else:
        cand = collections.Counter(w[4] for w in words if re.fullmatch(r"[A-ZÑ]{1,5}[-.]?[A-Za-z]{0,3}[-.]?\d{0,2}(\.[a-z])?", w[4]) and any(ch.isdigit() for ch in w[4]))
        print("\nPalabras cortas con números (posibles etiquetas de parcela):")
        print("  " + ", ".join(f"{k}×{v}" if v > 1 else k for k, v in sorted(cand.items(), key=lambda kv: mp3d.natural_key(kv[0]))[:120]))


def extract(doc, pg, folder):
    """Guarda las imágenes incrustadas de la página como PNG (imagen_0.png, imagen_1.png...)."""
    from pathlib import Path
    Path(folder).mkdir(parents=True, exist_ok=True)
    for i, im in enumerate(pg.get_images(full=True)):
        pix = pymupdf.Pixmap(doc, im[0])
        if pix.n - pix.alpha >= 4 or pix.alpha:
            pix = pymupdf.Pixmap(pymupdf.csRGB, pix)
        out = Path(folder) / f"imagen_{i}.png"
        pix.save(out)
        print(f"imagen {i}: {pix.width}x{pix.height} px → {out}")


def colors(img, n=18):
    """Colores dominantes de una imagen (cuantizados de 16 en 16), para elegir rangos RGB."""
    a = np.asarray(img).reshape(-1, 3) // 16 * 16
    vals, cnt = np.unique(a, axis=0, return_counts=True)
    tot = cnt.sum()
    print("color (aprox.)       cuota   rango sugerido min / max")
    for k in np.argsort(-cnt)[:n]:
        v = vals[k]
        print(f"  #{v[0]:02x}{v[1]:02x}{v[2]:02x}  {tuple(int(x) for x in v)}  {100 * cnt[k] / tot:5.1f} %   min {[max(0, int(x) - 24) for x in v]}  max {[min(255, int(x) + 40) for x in v]}")


def render(pg, out, color=None, grosor=None, zona=None, dpi=60):
    """PNG de la hoja; con --resaltar, la hoja en gris y los trazados de ese color en rojo."""
    from PIL import Image, ImageDraw
    pix = pg.get_pixmap(dpi=dpi)
    im = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
    k = dpi / 72
    if color:
        im = Image.blend(im.convert("L").convert("RGB"), Image.new("RGB", im.size, "white"), 0.55)
        dr = ImageDraw.Draw(im)
        n = 0
        for d in pg.get_drawings():
            c, f = mp3d.hx(d.get("color")), mp3d.hx(d.get("fill"))
            if color not in (c, f) or not inside(d["rect"], zona):
                continue
            if grosor is not None and c == color and abs((d.get("width") or 0) - grosor) > 0.02:
                continue
            r = d["rect"]
            if f == color:
                dr.rectangle([r.x0 * k, r.y0 * k, r.x1 * k, r.y1 * k], fill=(220, 30, 30))
            for it in d["items"]:
                if it[0] == "l":
                    dr.line([(it[1].x * k, it[1].y * k), (it[2].x * k, it[2].y * k)], fill=(220, 30, 30), width=2)
            n += 1
        print(f"resaltados {n} trazados de {color}")
    if zona:
        ImageDraw.Draw(im).rectangle([zona[0] * k, zona[1] * k, zona[2] * k, zona[3] * k], outline=(0, 120, 255), width=3)
    mp3d.guardar_png(im, out)
    print("imagen:", out, im.size, f"({k:.3f} px por pt)")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pdf")
    ap.add_argument("--paginas", action="store_true")
    ap.add_argument("--buscar")
    ap.add_argument("--pagina", type=int)
    ap.add_argument("--zona", help="x0,y0,x1,y1 en pt: solo el mapa")
    ap.add_argument("--etiquetas", help="expresión regular de las etiquetas de parcela")
    ap.add_argument("--resaltar", help="color #rrggbb a pintar en rojo")
    ap.add_argument("--grosor", type=float)
    ap.add_argument("--png", help="ruta del PNG de la hoja")
    ap.add_argument("--dpi", type=int, default=60)
    ap.add_argument("--extraer", help="carpeta donde guardar las imágenes incrustadas de la página")
    ap.add_argument("--imagen", type=int, help="índice de una imagen incrustada (con --colores)")
    ap.add_argument("--colores", action="store_true", help="colores dominantes de la imagen o de la página")
    a = ap.parse_args()
    doc = pymupdf.open(a.pdf)
    zona = [float(v) for v in a.zona.split(",")] if a.zona else None
    if a.buscar:
        search(doc, a.buscar)
    if a.paginas:
        page_summary(doc)
    if a.pagina is not None:
        pg = doc[a.pagina]
        if a.extraer:
            extract(doc, pg, a.extraer)
        if a.colores:
            colors(mp3d.imagen_plano(a.pdf, a.pagina, a.imagen, {"dpi": 100, "zona": zona} if a.imagen is None else None))
        elif not a.resaltar and not a.extraer:
            inspect(pg, zona, a.etiquetas)
        if a.png or a.resaltar:
            render(pg, a.png or f"pagina_{a.pagina}.png", a.resaltar, a.grosor, zona, a.dpi)


if __name__ == "__main__":
    main()
