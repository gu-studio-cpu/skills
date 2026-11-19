# Georreferencia

El plano no tiene coordenadas. Se coloca con una semejanza (escala, giro y traslación) que lleva
los puntos del límite del sector dibujado en el plano sobre el polígono de referencia, casi siempre
la delimitación del SIU.

## Método

1. Los puntos del límite (centros de los guiones o puntos) pasan a metros con la escala del plano.
2. Para cada giro inicial (de 0 a 360° cada 3°, o de −8 a 8° si la hoja está orientada al norte) se
   hace un ICP recortado: cada punto se empareja con el más cercano de la referencia y se recalcula la
   semejanza (Umeyama) con los emparejamientos de menos de 80, 20 y 3 m en rondas sucesivas.
3. Gana la solución que deja más puntos a menos de 3 m. Se descartan las que tienen una escala fuera
   de 1 ± 6 %, porque el plano se dibujó a una escala conocida.

## Cuándo fiarse

- **Escala:** entre 0,97 y 1,03.
- **Residuo mediano:** por debajo de unos 3 m (1 a 2 m es lo normal con el SIU).
- **Figura de control:** el límite del plano en negro tiene que seguir el rojo del SIU en todo el perímetro, no solo en un lado.
- **Puntos ajustados:** entre un 30 y un 60 % es normal. El SIU suele ser de una versión anterior
  del planeamiento y se separa en tramos.

## El ajuste falso

Un ajuste puede tener buena pinta y estar mal. En un caso real, el plano se ajustó contra calles
y edificios del catastro: 1,08 m de residuo sobre el 36 % de los puntos y escala 1,002. Estaba
desplazado 85 m y le faltaban 19° de giro. Con tejido urbano denso, el ICP encaja casi cualquier
cosa. Por eso:

- ajusta siempre sobre el límite del sector, no sobre el contexto;
- valida con algo independiente del ajuste:
  - la superficie del polígono del SIU frente a la del plano;
  - la costa del MDT frente a la ribera del plano (`04_terreno.py` lo hace solo si hay una afección `ribera_mar`);
  - una base topográfica o un vértice conocido.

## Si no encaja

- **Hoja parcial** (solo una zona del sector): `referencia_parte: oeste` (o este, norte, sur o mayor) y
  `giro: norte` si está orientada.
- **SIU muy distinto del plano:** usa como referencia un límite propio en GeoJSON. Puede ser el
  derivado de las bases topográficas del proyecto, o el de otra hoja ya georreferenciada.
- **Pocos puntos de límite:** revisa el color y el `max_lado` del límite con el inspector.

<!-- masterplan-3d · desarrollado por Gu Studio · https://www.gu.studio -->
