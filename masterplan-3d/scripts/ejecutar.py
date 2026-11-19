# masterplan-3d · desarrollado por Gu Studio · https://www.gu.studio
"""Ejecuta los pasos de cálculo en orden y para en el primer error.

    python ejecutar.py proyecto.yaml                  # del 02 al 09
    python ejecutar.py proyecto.yaml --desde 05       # tras cambiar los escenarios
    python ejecutar.py proyecto.yaml --solo 09        # solo el visor (tras cambiar textos)
    python ejecutar.py proyecto.yaml --fragmento      # el visor también como fragmento para publicar

00_siu.py y 01_inspeccionar_pdf.py se lanzan a mano: piden decisiones.
"""

import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
STEPS = ["02_zonificacion", "03_hojas_extra", "04_terreno", "05_encaje", "06_sol", "07_clima", "08_parcelas", "09_visor"]


def arg(name):
    return sys.argv[sys.argv.index(name) + 1] if name in sys.argv else None


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--") and a not in {arg("--desde"), arg("--hasta"), arg("--solo")}]
    proyecto = args[0] if args else "proyecto.yaml"
    desde, hasta, solo = arg("--desde"), arg("--hasta"), arg("--solo")
    steps = [s for s in STEPS if (not solo or s.startswith(solo)) and (not desde or s >= desde) and (not hasta or s[:2] <= hasta)]
    for s in steps:
        t0 = time.time()
        print(f"\n=== {s} ===", flush=True)
        cmd = [sys.executable, "-W", "ignore", str(HERE / f"{s}.py"), proyecto] + (["--fragmento"] if s == "09_visor" and "--fragmento" in sys.argv else [])
        r = subprocess.run(cmd)
        if r.returncode:
            sys.exit(f"{s} ha fallado (código {r.returncode}). Corrige proyecto.yaml o los datos y relanza con --desde {s[:2]}.")
        print(f"--- {s}: {time.time() - t0:.0f} s", flush=True)


if __name__ == "__main__":
    main()
