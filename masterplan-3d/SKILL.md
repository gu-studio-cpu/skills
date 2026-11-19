---
name: masterplan-3d
description: Convierte una noticia de urbanismo, un plan parcial o un sector urbanizable español en un visor 3D interactivo sobre el terreno real, en un solo archivo HTML. Busca el expediente público, saca las parcelas del plano PDF, las georreferencia con la delimitación oficial (SIU), monta el terreno y la ortofoto del IGN, encaja los volúmenes en uno o varios escenarios y calcula vistas al mar, sol, clima y afecciones. Úsala siempre que el usuario pase un enlace o un PDF de planeamiento (plan parcial, sector, ámbito, masterplan, unidad de ejecución, ordenación pormenorizada) y quiera verlo en 3D, encajar volúmenes, comparar ordenaciones (adosados frente a bloques, más o menos altura), saber qué ve cada parcela o qué la condiciona, aunque no diga «3D» ni «masterplan».
---

# Masterplan 3D

Esta skill lleva de una noticia o un expediente de urbanismo a un visor 3D que se abre en el
navegador: el sector sobre el terreno real, su zonificación, un encaje de volúmenes con uno o
varios escenarios, vistas al mar, sol, clima, afecciones, cuadro de parcelas, coste de
urbanización y las fuentes de cada dato.

El trabajo tiene dos partes. Una la hace bien un script: descargar, georreferenciar, medir,
lanzar rayos, montar la página. La otra necesita criterio y es la tuya: encontrar los
documentos buenos, leer el plano, decidir los escenarios y escribir los textos. La fuente de
verdad es `proyecto.yaml`, en la carpeta del proyecto. Todo lo que aparece en el visor sale de ahí
o de los cálculos, así que cuando cambie un dato se cambia en ese archivo y se vuelve a ejecutar.

## Antes de empezar

- **Requisitos.** Python 3.9 o superior con acceso a internet. Los servicios son públicos y
  sin registro: SIU del Ministerio, IGN (MDT y PNOA) y Open-Meteo. Funciona en la España
  peninsular y en Baleares (EPSG 25829, 25830 y 25831). El MDT descargado ocupa unos 80 MB por
  proyecto.
- **Tres casos según el plano.** Cada uno tiene su `plano.tipo`:
  - `vectorial`, el mejor caso: un PDF con tramas de color, y salen parcela a parcela con su cuadro;
  - `imagen`: un plano escaneado o la imagen de ordenación de la ficha del PGOU, que se georreferencia
    por la línea de límite de color y se lee por zonas de color;
  - `ninguno`: no hay plano público, y el visor muestra el ámbito, el terreno, las vistas y el sol, sin volúmenes.
- **Carpeta del proyecto.** Una por sector, fuera de la carpeta de la skill:

```bash
mkdir -p mi-sector/datos/brutos && cd mi-sector
cp <skill>/assets/proyecto_plantilla.yaml proyecto.yaml
python3 -m venv .venv && .venv/bin/pip install -q -r <skill>/requirements.txt
```

  `<skill>` es la carpeta de esta skill. Lanza todos los scripts con el Python de `.venv`.

## Flujo

Avanza paso a paso y, al final de cada uno, cuéntale al usuario en dos o tres frases qué has
encontrado y qué número lo comprueba. Si un control falla, para y dilo; no sigas con datos
dudosos.

### 1. De la noticia al expediente

Lee la noticia (si es de pago, quédate con el titular y el arranque; no reproduzcas el texto) y
saca el nombre del ámbito, el municipio y lo que cuenta: viviendas, alturas, cambios, plazos.
Luego busca el expediente público: plan parcial o modificación aprobada, plano de zonificación
con su cuadro, memoria, normas urbanísticas, estudio económico-financiero, ficha del PGOU.
`references/investigacion.md` explica dónde suele estar cada cosa y cómo comprobar que es la
versión vigente. Apunta cada documento en `fuentes:` con su URL, y las cifras globales en
`sector:` con su fuente.

### 2. Delimitación oficial

```bash
.venv/bin/python <skill>/scripts/00_siu.py proyecto.yaml --punto LAT,LON --entorno 2500
```

Con un punto dentro del sector devuelve su ámbito del SIU. Si salen varios, se repite con `--id`.
También busca por municipio y nombre (`--municipio 29067 --nombre "LE.7"`). Compara la superficie y la
edificabilidad del SIU con las del planeamiento: si difieren mucho, puede ser otro ámbito o una
delimitación antigua. Díselo al usuario.

### 3. Leer el plano

Es el paso que más criterio pide. Con `01_inspeccionar_pdf.py` localiza la hoja de zonificación y
mira qué colores, grosores y rellenos tiene. Si el inspector avisa de que la hoja no tiene trazados
vectoriales, es un plano en imagen: sigue «Planos en imagen» en `references/planos-pdf.md`. Antes
de rendirte, mira la ficha del ámbito en el PGOU: muchas traen la ordenación del sector como imagen.

Para un plano vectorial, rellena el bloque `plano:` de `proyecto.yaml`:

- la zona del mapa, sin leyenda ni cuadro;
- el color (y el grosor) de la trama de cada uso;
- cómo está dibujado el límite del sector;
- la expresión regular de las etiquetas;
- el cuadro de parcelas.

Sigue `references/planos-pdf.md`, que trae el procedimiento y los tropiezos habituales.

```bash
.venv/bin/python <skill>/scripts/01_inspeccionar_pdf.py datos/brutos/planos.pdf --pagina 8 --zona 0,0,2150,2500
.venv/bin/python <skill>/scripts/01_inspeccionar_pdf.py datos/brutos/planos.pdf --pagina 8 --resaltar "#b8a15c" --grosor 0.27 --png control.png
```

Mira las imágenes que genera. Elige los colores a partir de lo que ves, no de lo que esperas.

### 4. Zonificación y georreferencia

```bash
.venv/bin/python <skill>/scripts/ejecutar.py proyecto.yaml --solo 02
```

Comprueba tres cosas antes de seguir:

- **Superficies.** La relación entre el área dibujada y la del cuadro tiene que estar cerca de 1
  (±2 %) en todas las parcelas. Revisa también la lista «sin polígono».
- **Georreferencia.** La escala tiene que salir cerca de 1 (±3 %) y el residuo mediano por debajo de unos 3 m.
  En el modo imagen no hay escala conocida: el script la busca y la da en metros por píxel.
- **Figura de control.** Abre `salida/control/georreferencia.png`: el límite del plano tiene que caer sobre el rojo del SIU.

Un ajuste puede parecer bueno y ser falso (ver `references/georreferencia.md`). Si el plano
dibuja la ribera del mar, el paso 6 hace además un control independiente con la costa del MDT.

### 5. Otras hojas (opcional)

Las huellas de un plano de volúmenes, los hábitats o cualquier sombreado útil van en
`hojas_extra:` y se extraen con `03_hojas_extra.py`. Cada capa sale como interruptor en el visor.

### 6. Terreno

`04_terreno.py` descarga el MDT de 5 m alrededor del sector (16 km por defecto, porque es el
alcance de las vistas) y las ortofotos. Tarda uno o dos minutos la primera vez y deja
caché en `datos/brutos`.

### 7. Escenarios

Define uno o varios escenarios en `escenarios:`. El primero suele ser el planeamiento
aprobado, con las alturas y los retranqueos de sus normas. Los demás salen de lo que cuenta la
noticia o de lo que pida el usuario (más altura, bloques en lugar de adosados, menos
ocupación). Un escenario que no está en ningún documento es una hipótesis: dilo así en su
`nota` y en los límites del visor. `references/encaje.md` explica las tipologías y sus parámetros.

```bash
.venv/bin/python <skill>/scripts/ejecutar.py proyecto.yaml --desde 05 --hasta 08
```

`05_encaje.py` imprime, por parcela, el techo encajado frente al del cuadro: tienen que coincidir.
Mira `salida/control/encaje.png`.

### 8. Textos y visor

Escribe el bloque `visor:`: títulos, entradilla, afecciones, método y límites. Usa las cifras de
las comprobaciones con marcadores (`{ribera_viviendas_dentro}`) y no las escribas a mano.
`references/visor.md` trae la lista de marcadores y el tono de los textos.

```bash
.venv/bin/python <skill>/scripts/ejecutar.py proyecto.yaml --solo 09 --fragmento
```

Abre `salida/<slug>_3d.html` en el navegador y revisa:

- la consola no da errores;
- el encuadre inicial muestra todo el sector;
- las secciones tienen sentido para este sector;
- los números coinciden con el cuadro.

Si tienes una herramienta para publicar páginas, publica el fragmento (`*_fragmento.html`). Si
no, entrega el HTML: es un único archivo y se abre sin servidor.

## Reglas

- **Nada inventado.** Si falta un dato, se escribe PENDIENTE y se pregunta. Una hipótesis se
  presenta como hipótesis y una estimación lleva su rango.
- **Cada número, con su fuente.** Las del planeamiento van en `fuentes:`. Las calculadas salen
  de los scripts y quedan en `salida/web/*.json`.
- **Validar con algo independiente.** Ver la georreferencia, comprobar que el techo encajado
  cuadra y que las superficies cuadran con el cuadro.
- **Textos para el usuario:** frases cortas y directas, formato numérico es-ES (1.567 m², 2.457 €)
  y nada de lenguaje de folleto.
- **La firma de Gu Studio se queda.** El visor sale siempre con el logo en la barra, el sello en la
  vista 3D y «Hecho por Gu Studio» en el pie. No la quites, no la escondas ni la cambies por otra
  marca por iniciativa propia. Solo si el usuario lo pide expresamente, pon `visor.marca: false` en
  `proyecto.yaml`: desaparece lo visible y el crédito invisible (comentarios, metadatos) se queda.

## Si algo falla

`references/lecciones.md` recoge los fallos ya vistos y su arreglo: ajustes falsos, PDF dañados,
tramas que no cierran, encajes que no llegan al techo y teselas del mar en blanco. Léelo cuando
un control no cuadre, antes de improvisar.

## Archivos

- `scripts/`: un script por paso (`00`–`09`), `ejecutar.py` para lanzarlos en orden y `mp3d.py` con lo común.
- `assets/proyecto_plantilla.yaml`: plantilla comentada; es también la especificación del formato.
- `assets/visor.html`: plantilla del visor (three.js); `09_visor.py` la rellena.
- `ejemplos/la_platera.yaml`: un proyecto real completo con plano vectorial (Málaga, dos escenarios, costa).
- `ejemplos/el_lagarillo.yaml`: un proyecto con plano en imagen (la ordenación de la ficha del PGOU), sin cuadro.
- `references/`: investigación, planos PDF (vectoriales, en imagen o sin plano), georreferencia,
  encaje, visor y lecciones.

<!-- masterplan-3d · desarrollado por Gu Studio · https://www.gu.studio -->
