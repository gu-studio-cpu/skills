# Leer un plano PDF vectorial

Un plano de zonificación en PDF vectorial guarda cada línea y cada relleno con su color y su
grosor. Cada uso suele ir dibujado con una trama: muchas líneas finas paralelas de un color. El
polígono de la parcela se obtiene uniendo esas líneas engordadas. Para eso hay que saber qué
color (y a veces qué grosor) tiene cada uso. Ese es el trabajo de este paso.

## Procedimiento

1. **Encuentra la hoja.** `01_inspeccionar_pdf.py planos.pdf --paginas` lista las páginas con su
   tamaño, sus trazados y el arranque del texto. Si los títulos son texto, `--buscar zonificación`
   dice en qué página está. Si son trazados (pasa a menudo), mira el resumen y abre las candidatas
   con `--png`.
2. **Delimita el mapa.** Abre la imagen de la hoja. Anota en pt (la imagen dice cuántos px hay por
   pt) dónde acaba el mapa y empiezan la leyenda, el cuadro y el cajetín. Eso es `zona_mapa`. Si el
   cuadro o la leyenda quedan dentro del rectángulo, añádelos a `excluir`: si no, sus muestras de
   trama y sus etiquetas confunden el cálculo.
3. **Mira los trazos.** `--pagina N --zona x0,y0,x1,y1` lista los pares (color, grosor) con su número de
   segmentos y su extensión. Las tramas son pares con miles de segmentos repartidos por el mapa. El
   gris del catastro o de la topografía también tiene miles: descártalo comparando con la leyenda.
4. **Comprueba cada color.** `--resaltar "#b8a15c" --grosor 0.27 --png uso.png` pinta en rojo ese color
   sobre la hoja en gris. Si lo rojo coincide con las parcelas de ese uso en la leyenda, va a `tramas`.
   El grosor solo hace falta cuando el mismo color se usa para otra cosa.
5. **Límite del sector.** Suele ser una línea gruesa de puntos o guiones rellenos (aparece en
   «Rellenos» con cientos de piezas pequeñas). Si es una línea continua, `tipo: trazo` con su grosor. Si
   hay otros puntos del mismo color (flecha del norte, símbolos), `encadenar: 25` se queda con la cadena
   más larga.
6. **Etiquetas.** El inspector lista palabras cortas con números. Escribe una expresión regular que
   capte las de parcela (`(RA|RU|CO)-\d`, `M-\d+`, `ZV-\d(\.[ab])?`) y compruébala con `--etiquetas`.
   Si el plano escribe «V.1» y el cuadro «V-1», usa `etiquetas_reemplazos`.
7. **Cuadro.** Si es texto, cópialo del PDF. Si es una imagen (pasa mucho), recórtala a buena
   resolución y transcríbela a `tabla`, fila a fila. Comprueba que los totales cuadran con los del
   cuadro y la memoria. Una cifra mal copiada se propaga a todo.
8. **Afecciones.** Las líneas de la leyenda (ribera, deslinde, servidumbres, policía de cauces, no
   edificación de carreteras) suelen ser guiones rellenos de un color: van en `afecciones.limites`.
   Las zonas (inundable, dominio público) son tramas: van en `afecciones.zonas`.

## Cómo saber que está bien

`02_zonificacion.py` imprime, por parcela, el área dibujada frente a la del cuadro:

- **Del 0,98 al 1,02:** bien.
- **Una parcela muy por debajo:** ha salido en trozos. A veces es la trama de otro color encima o una
  calle que la parte. Si los trozos llevan la misma etiqueta, el script los junta.
- **Una parcela muy por encima:** se ha unido con la vecina del mismo uso. Prueba con `radio: 1.5`.
- **«sin polígono»:** la etiqueta no cae dentro de su trama. Pasa con parcelas pequeñas o etiquetas
  partidas en dos palabras. `etiqueta_cercana_m` asigna la más cercana si la superficie cuadra.
- **Restos sin etiqueta:** el script los descarta y pasan al viario.

## Tropiezos conocidos

- Los rellenos negros grandes del plano no son las parcelas: suelen ser máscaras o sombras.
- El crecimiento de regiones sobre la imagen falla con las tramas. Unir las líneas de trama sí funciona.
- Tramas trianguladas, punteadas o rasterizadas no se reconstruyen como vector. Usa
  `hojas_extra` con `metodo: raster` y rangos de color RGB, y valida contra una superficie oficial.
- Contornos finos con suavizado no cierran al filtrar por color en la imagen. `metodo: contornos`
  dibuja solo los trazos de ese color en un lienzo propio y sí cierra.

## Planos en imagen

Si la hoja no tiene trazados vectoriales (el inspector lo avisa), el plano es una imagen: un plano
escaneado, una hoja de calificación rasterizada o la «Ordenación pormenorizada» que traen muchas
fichas del PGOU. Se puede leer si cumple dos condiciones:

- el límite del sector, o los de todos los ámbitos, está dibujado con un color propio, como el
  magenta de las fichas de Málaga sobre la ortofoto;
- los usos tienen colores planos distinguibles.

Muchas fichas traen dos imágenes con el mismo encuadre: los límites sobre la ortofoto y la
ordenación en colores. Se usan juntas.

1. `01_inspeccionar_pdf.py ficha.pdf --pagina 0` lista las imágenes con su índice y
   `--extraer carpeta` las guarda como PNG. Míralas.
2. `--imagen N --colores` da los colores dominantes de cada una con un rango sugerido. Si hace falta
   precisar, mide la mediana de unos píxeles dentro de cada zona.
3. Para saber qué uso es cada color, mira la leyenda del plano de calificación del PGOU. Lo que no se
   pueda confirmar se marca PENDIENTE en la nota del escenario o en `cuadro_intro`.
4. Rellena el bloque `plano:`:

```yaml
plano:
  tipo: imagen
  pdf: datos/brutos/ficha.pdf
  pagina: 0
  imagen_limite: 1                      # índice de la imagen con la línea de límite
  imagen_zonas: 0                       # índice de la imagen con los usos (mismo encuadre); si no, la misma
  limite_rgb: {min: [180, 0, 170], max: [255, 110, 255]}
  m_px: [0.5, 6]                        # metros por píxel posibles (se busca dentro del rango)
  zonas_rgb:
    - {uso: unifamiliar_aislada, id: UAS, min: [180, 120, 0], max: [240, 190, 110], cierre: 2, apertura: 1}
    - {uso: zona_verde, id: V, min: [185, 200, 140], max: [240, 245, 210]}
  reparto:                              # sin cuadro: techo y viviendas de la ficha, repartidos por superficie
    unifamiliar_aislada: {techo_m2t: 62200.81, viviendas: 314, ordenanza: UAS-4}
```

   En lugar de una imagen incrustada se puede usar `render: {dpi: 200, zona: [x0, y0, x1, y1]}`
   (una zona de la página) o `archivo_limite` y `archivo_zonas` (PNG o JPG).

El ajuste usa el límite del sector y, si existe `siu_entorno.geojson` (paso 2 con `--entorno`), los
de los ámbitos vecinos, que también salen en la imagen. Por eso el porcentaje de puntos ajustados
es bajo, entre el 15 y el 30 %: los rótulos del mismo color también cuentan como puntos. Lo que vale
es el residuo mediano (de 1 a 3 m) y la figura de control: los puntos negros tienen que caer sobre
el rojo del SIU. Las zonas se recortan al límite del sector y cada una se numera por superficie
(UAS-1, UAS-2…).

## Sin plano

Si no hay plano público de ninguna clase (ni vectorial ni imagen), `plano: {tipo: ninguno}` deja
el ámbito entero como una sola pieza. Salen el terreno, las vistas y el sol sobre todo el ámbito,
pero ningún volumen. Díselo al usuario: el plano se puede pedir en el ayuntamiento (sede
electrónica o registro de la gerencia de urbanismo) y, con él, repetir desde el paso 3.

<!-- masterplan-3d · desarrollado por Gu Studio · https://www.gu.studio -->
