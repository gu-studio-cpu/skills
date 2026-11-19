# Textos del visor y entrega

`09_visor.py` mete en `assets/visor.html` los datos y los textos del bloque `visor:` de
`proyecto.yaml`. Todo lo numérico sale de los cálculos: en los textos, las cifras van con marcadores
y no a mano, para que cambien con el escenario elegido.

## Marcadores

En `visor.afecciones[].texto`, `visor.metodo` y `visor.limites`:

- `{viviendas}`, `{volumenes}`, `{huella_m2}` y `{techo_m2t}` son las del escenario que esté elegido.
- Cada comprobación de `comprobaciones:` genera los suyos, según su tipo:
  - `distancia_linea` (`id: ribera`): `{ribera_min_m}`, `{ribera_cruces}` y, con `umbral_m`, `{ribera_viviendas_dentro}`;
  - `cruce_linea`: `{id_cruces}` y `{id_min_m}`;
  - `solape_zona`: `{id_volumenes_dentro}`;
  - `distancia_punto`: `{id_min_m}` y `{id_max_m}`.
- La georreferencia tiene sus propios marcadores: `{g.escala:3}`, `{g.giro_grados:1}`,
  `{g.residuo_mediano_m:2}` y `{g.costa_vs_mdt_mediana_m}`.
- `:n` fija los decimales. Los números salen en formato es-ES (1.234,5).

## Qué escribir

- **titulo / antetitulo / entradilla:** qué es el sector y qué se ve. La entradilla en dos frases.
- **afecciones:** una entrada por condicionante (costas, cauces, carreteras, ruido o
  industria, terreno, patrimonio, tramitación), cada una con:
  - `estado` con `tipo: ok` (cumple, aprobado) o `pend` (condiciona, vigilar, en cambio);
  - un `texto` corto que diga qué es, de dónde sale y qué da la comprobación.
- **metodo:** los pasos tal como se han hecho en este sector, con sus cifras.
- **limites:** lo que el modelo no hace. Si un escenario es una hipótesis, va aquí.
- **texto_vistas / clima_texto / coste_texto:** una o dos frases propias del sitio.

Tono: frases cortas y directas, sin lenguaje de folleto («solución integral», «apostamos por»), sin
construcciones «no es X, es Y». Unidades en es-ES: 1.567 m², 2.457 €, 15,16 M€. Nada que no
salga de una fuente o de un cálculo.

## Qué se adapta solo

- **Sin mar en el MDT:** desaparecen la sección de vistas, los mapas de mar y el color por vistas.
  Las cámaras pasan a «Vista general / Planta / Contraplano».
- **Un solo escenario:** no hay tarjetas de comparación.
- **Sin `urbanizacion.coste_total_eur`:** no sale la sección de coste.
- **Sin `visor.afecciones`:** no sale la sección de afecciones.
- **Sin viviendas** (modo `ninguno` o un escenario sin volúmenes): desaparecen las cifras de viviendas con
  vista y las tarjetas de escenario, pero se mantienen los mapas del suelo y el perfil. Sin techo por
  parcela no sale el cuadro.
- **Cámaras:** salen del tamaño del sector y de la dirección media del mar visible. Se ajustan sin tocar
  el código con `visor.camara: {distancia: 1.2, altura: 1.0, planta: 1.1}` (factores sobre el cálculo
  automático).
- **Rótulo del cuadro:** `cuadro_antetitulo` cambia «Ordenación aprobada», por ejemplo a «Ordenación
  de la ficha» cuando las zonas salen de una imagen.
- **KPI:** salen de `sector:`; lo que falte se suma de las parcelas.

## Revisar y entregar

1. Abre `salida/<slug>_3d.html` en el navegador (o con Playwright si ya lo tienes instalado; no hace falta) y comprueba:
   - consola sin errores;
   - encuadre inicial;
   - las tres cámaras;
   - el cambio de escenario;
   - las capas;
   - una ficha de parcela;
   - todas las secciones.
2. El archivo pesa de 5 a 9 MB porque lleva las ortofotos dentro. Se abre sin servidor y se puede
   mandar tal cual.
3. Para publicarlo como página (por ejemplo, un artefacto de Claude), usa `--fragmento`: genera la
   misma página sin `<html>` ni `<head>`.

<!-- masterplan-3d · desarrollado por Gu Studio · https://www.gu.studio -->
