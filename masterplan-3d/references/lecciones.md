# Fallos ya vistos y su arreglo

| Síntoma | Causa | Arreglo |
|---|---|---|
| Georreferencia con buen residuo pero el plano desplazado decenas de metros | Ajuste contra el contexto (catastro, calles): el ICP encaja casi cualquier cosa | Ajustar sobre el límite del sector y validar con el SIU o con la costa (`georreferencia.md`) |
| Ajuste libre con escala 0,75 y giro absurdo en una hoja parcial | La hoja solo muestra una parte del sector | `referencia_parte` y `giro: norte` |
| PDF de una hoja que no abre o sale en blanco | Extracción dañada (sin tabla xref) | Sacar la hoja del PDF completo de planos |
| Parcelas que no salen con los rellenos negros | Los rellenos negros no son las parcelas | Usar las líneas de trama de cada color |
| Tramas que no se pueden convertir en polígono | Trianguladas, punteadas o rasterizadas | `hojas_extra` con `metodo: raster` y validar contra la superficie oficial |
| Contornos finos que no cierran al filtrar la imagen | Suavizado del render | `metodo: contornos` (dibuja solo ese color en un lienzo propio) |
| Las filas sobre curvas de nivel caen en una sola caja | Parcela alargada y poco pendiente | `filas_paralelas` |
| Los bloques no llegan al techo | El paso entre filas no deja sitio | Más `separaciones` y `paso_extra_max`; el script prefiere pasarse y recortar |
| «Total lucrativo» mayor que el techo del plan | Equipamientos públicos sumados como lucrativos | El catálogo de usos marca `lucrativo`; revisa `usos:` si añades usos |
| Grados de mar que crecen sin motivo | Rayos fuera del MDT contados como mar | Fuera del MDT no es tierra ni mar (ya está en `mp3d.sea_fan`); amplía `terreno.alcance_m` si el mar visible queda fuera |
| Recuadros blancos en el mar del 3D | El PNOA deja el mar abierto en blanco | `04_terreno.py` los pinta con el color del mar de la foto |
| El SIU no responde a una consulta por punto | El servicio no admite intersección con un punto | `00_siu.py` consulta un recuadro de unos 40 m y filtra en local |
| El encuadre inicial o la planta cortan el sector | Sector muy alargado o visor estrecho | `visor.camara: {distancia, altura, planta}` en proyecto.yaml |
| «Solo 0 puntos de límite» o «no tiene trazados vectoriales» | La hoja es una imagen | `plano.tipo: imagen` (planos-pdf.md, «Planos en imagen») |
| El planeamiento no está en ningún portal | Plan antiguo incorporado al PGOU | Ordenación de la ficha del PGOU como imagen; si no hay nada, `plano.tipo: ninguno` |
| La imagen no encaja: residuo alto o puntos lejos del SIU | Color del límite mal elegido o rango de escala corto | `--imagen N --colores` para el color; amplía `m_px`; el paso 2 con `--entorno` |
| Las zonas de color salen con agujeros o pegadas | Curvas de nivel y rótulos encima de la trama | Sube `cierre` (rellena) o `apertura` (separa); `min_m2` quita restos |
| Etiquetas del cuadro tomadas como etiquetas del mapa | El cuadro está dentro del rectángulo del mapa | `excluir` en el bloque `plano` |

<!-- masterplan-3d · desarrollado por Gu Studio · https://www.gu.studio -->
