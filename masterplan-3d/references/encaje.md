# Encaje de volúmenes y escenarios

El encaje reparte el techo de cada parcela en volúmenes plausibles para comprobar capacidad, vistas
y sol. No es un proyecto: no resuelve accesos, garajes ni la ordenanza al detalle. Su regla es que
la suma del techo de los volúmenes de cada parcela coincida con la del cuadro.

## Tipologías

Se asignan por ordenanza (si la clave coincide con la ordenanza del cuadro) o por uso.

| tipo | Para | Parámetros |
|---|---|---|
| `filas_paralelas` | Adosados y bloques lineales en parcelas alargadas o llanas | `fondo`, `plantas`, `tramo` (largo del bloque), `separacion` entre bloques de una fila, `separaciones` (lista de separaciones a probar), `paso_extra_max`, `retranqueo` |
| `filas_curvas` | Bloques en ladera, siguiendo las curvas de nivel | `fondo`, `plantas`, `tramo`, `separacion`, `retranqueo` |
| `casas` | Unifamiliar aislada: una casa por vivienda | `plantas`, `retranqueo` |
| `caja` | Comercial, terciario, equipamientos con techo: un volumen que encoge la parcela | `plantas`, `retranqueo`, `plantas_max` |

`plantas` cuenta la baja: PB+1 son 2 plantas. Planta a planta, 3,1 m.

## De dónde salen los parámetros

- **Normas urbanísticas:** altura máxima en plantas y metros, ocupación, retranqueos a linderos y vial,
  separación entre edificios, frente mínimo.
- **Plano de volúmenes**, si existe: dirección de las filas, fondo edificable y tamaño de las piezas.
  Con `hojas_extra` sus huellas pueden ir como capa para comparar.
- **Lo que falte:** valores habituales para la tipología, apuntados en la `nota` del escenario. Ejemplos:
  - adosado, de 9 a 12 m de fondo y PB+1;
  - bloque lineal, de 12 a 15 m de fondo;
  - entre filas, al menos la altura del bloque.

## Escenarios

- El primero es el planeamiento vigente.
- Los demás responden a preguntas concretas, como lo que cuenta la noticia («pasar a bloques») o lo
  que pida el usuario («PB+4 en las parcelas del borde»). Conserva el techo y las viviendas de cada
  parcela salvo que la pregunta sea justo cambiarlos.
- Un escenario sin documento detrás es una hipótesis. Dilo en su `nota`, en `visor.limites` y al usuario.
- `plantas_por_parcela` fija plantas a una parcela concreta (por ejemplo, un comercial de PB+1).

## Comprobar

- `05_encaje.py` imprime por parcela «techo encajado / techo del cuadro». Si una parcela se queda
  corta, el script cae a una caja. Para darle más sitio:
  - en `filas_paralelas`, prueba más `separaciones` o más `paso_extra_max`;
  - en `filas_curvas`, baja el `fondo` o el `retranqueo`.
- `salida/control/encaje.png` muestra los volúmenes de cada escenario coloreados por grados de mar.
- En el visor, las tarjetas de escenario comparan:
  - número de volúmenes y huella;
  - viviendas con vista;
  - alturas.

<!-- masterplan-3d · desarrollado por Gu Studio · https://www.gu.studio -->
