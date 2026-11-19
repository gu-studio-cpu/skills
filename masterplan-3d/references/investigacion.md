# De la noticia al expediente

El objetivo es reunir los documentos públicos que permiten dibujar el sector sin inventar nada:
el plano de zonificación con su cuadro, las normas urbanísticas, la memoria, el estudio
económico-financiero y la delimitación oficial.

## 1. Qué sacar de la noticia

- Nombre del ámbito tal como lo llama el planeamiento. Suele aparecer entre comillas o con un código
  como «PAM-LE.7», «SUP-T.5», «PA-PD.9 (T)» o «UE-12». Si la noticia solo da un nombre popular («la
  Platera», «Morales»), búscalo junto al municipio y la palabra «sector» o «plan parcial».
- Municipio y situación: entre qué barrios, carreteras o ríos.
- Lo que cuenta: viviendas, alturas, techo, cambios (adosados a bloques, más altura), trámites (aprobación inicial,
  definitiva, ambiental) y fechas.
- Si es de pago, quédate con el titular y el primer párrafo visible. Aunque el texto completo llegue por
  otra vía (por ejemplo, en los datos estructurados de la página), no lo copies en el visor: resume
  con tus palabras los datos que necesites y enlaza.

Apunta la noticia en `fuentes.noticia` con su medio, título, autor, fecha y URL.

## 2. Dónde está el expediente

Busca en este orden y quédate con la versión vigente (aprobación definitiva o la última modificación):

1. **Portal de urbanismo del ayuntamiento** (gerencia de urbanismo, «planeamiento aprobado»,
   «información pública», «anuncios de planeamiento»). Muchos publican el plan parcial completo en
   PDF por documentos: memoria, normas, planos, estudio económico, resumen ejecutivo.
2. **Boletín oficial de la provincia o de la comunidad** (BOP, BOJA, BOCM, DOGC…): publican la
   aprobación definitiva con la normativa y a veces enlazan los planos.
3. **Registro autonómico de instrumentos de planeamiento** (en Andalucía, el registro de la Junta;
   otras comunidades tienen el suyo) y el visor de planeamiento autonómico.
4. **Ficha del ámbito en el PGOU**: da la superficie, el techo máximo, el número de viviendas, el
   sistema de gestión y las condiciones especiales. Sirve para contrastar el plan parcial.
5. **Expediente de urbanización** (proyecto de urbanización, autorización ambiental): suele traer
   planos de zonificación más recientes y el presupuesto.

Consultas útiles: `"<nombre del ámbito>" "plan parcial" <municipio> aprobación definitiva`,
`"<código>" filetype:pdf zonificación`, `site:<dominio del ayuntamiento> "<nombre>"`.

### Si el planeamiento no está en línea

Pasa con planes antiguos incorporados al PGOU (en Málaga, los ámbitos «PAM»), que el ayuntamiento no
publica.

- **Ficha del ámbito en el PGOU.** Muchas traen dos imágenes del sector: el límite sobre la ortofoto y
  la «ordenación pormenorizada» en colores. Se leen con `plano.tipo: imagen` (ver `planos-pdf.md`).
- **Plano de calificación del PGOU.** Suele ser una imagen y da los usos a escala 1/5.000; su leyenda
  dice qué uso es cada color.
- **Si no hay nada legible,** `plano.tipo: ninguno` y se le dice al usuario que el plan se puede pedir en
  el ayuntamiento.
- **Si hay dos versiones de una ficha,** vale la del documento aprobado más reciente, normalmente la de
  la adaptación o del texto refundido. Compárala con el SIU (superficie y edificabilidad) y apunta la otra
  como fuente secundaria.

## 3. Qué documentos importan

| Documento | Para qué | Dónde mirar |
|---|---|---|
| Plano de zonificación u ordenación pormenorizada | Parcelas, usos, límite, afecciones | Planos de ordenación, serie «P» u «O» |
| Cuadro de características | Superficie, techo y viviendas por parcela | En el propio plano o en la memoria |
| Normas urbanísticas u ordenanzas | Alturas, ocupación, retranqueos, tipologías | Documento de normativa |
| Plano de volúmenes o de ordenación de la edificación | Huellas orientativas | Planos de ordenación, si existen |
| Estudio económico-financiero | Coste de urbanización y partidas | Memoria o anexo |
| Informes sectoriales | Costas, aguas, carreteras, medio ambiente, patrimonio | Expediente o acuerdo de aprobación |

Descarga los PDF a `datos/brutos/`. Si un PDF de una sola hoja viene dañado, saca la hoja del
documento completo de planos (con PyMuPDF `insert_pdf`).

## 4. Comprobaciones antes de seguir

- La superficie y el techo del cuadro suman lo que dice la memoria o la ficha. Si no cuadran, apunta
  la diferencia como nota y pregunta cuál vale.
- El número de viviendas coincide en noticia, plan y ficha, o explicas por qué no.
- La delimitación del SIU (paso 2) se parece al límite del plano. El SIU puede ser antiguo; si difiere
  mucho, puede servir un límite derivado de las bases topográficas del proyecto como referencia.

Todo lo que no encuentres va como PENDIENTE en `proyecto.yaml` y se lo dices al usuario.

<!-- masterplan-3d · desarrollado por Gu Studio · https://www.gu.studio -->
