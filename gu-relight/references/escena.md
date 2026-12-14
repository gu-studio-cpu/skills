# Configuración de escena

Guarda el JSON en UTF-8. Sitúa las imágenes en su carpeta o debajo. Archivos locales sin URL ni rutas externas. Ejemplo orientativo para un interior.

```json
{
  "title": "Salón al patio",
  "type": "interior",
  "base": "vista.jpg",
  "planes": [
    {"kind":"wall","z":0.32,"points":[[0,0],[1,0],[1,1],[0,1]]},
    {"kind":"floor","points":[[0,0.65],[1,0.65],[1,1],[0,1]]},
    {"kind":"left","z":0.46,"points":[[0,0],[0.2,0.15],[0.2,0.65],[0,0.9]]},
    {"kind":"object","z":0.78,"points":[[0.2,0.6],[0.6,0.6],[0.6,0.85],[0.2,0.85]]}
  ],
  "lights":[{"name":"Lectura","x":0.62,"y":0.54,"radius":0.15,"on":true}]
}
```

- `marca` es opcional y vale `true` por defecto: el visor lleva la firma de Gu Studio en la cabecera y el pie, y el sello con www.gu.studio sobre la vista y en cada PNG exportado. Pon `"marca": false` solo si el usuario pide expresamente quitarla; el crédito invisible se queda.
- type admite interior y exterior. Coordenadas de 0 a 1 desde arriba a la izquierda. Divide x por el ancho e y por el alto. La distancia z crece hacia el observador. Omitir z en floor crea un gradiente. Los polígonos posteriores cubren los anteriores. Orientaciones disponibles wall, floor, ceiling, left, right, sky y object. left es una pared situada a la izquierda mirando hacia la derecha.
- Añade según corresponda las claves depth, normal, seg, sky, clean y foreground en la raíz, cada una con la ruta relativa al archivo. Las texturas importadas prevalecen para su canal. Usa depth monocromo, normal RGB, seg de colores planos y sky y foreground monocromas. El constructor necesita clean para aceptar foreground. Si usas clean sin máscara puedes comparar la vista vacía. Para desplazar objetos aporta también foreground o define siluetas object. El paralaje mueve el grupo de primer plano como una unidad.
- Incluye hasta 12 luces radiales. El radio es relativo a la altura de imagen. El campo on se aplica en hora dorada. Los dos ambientes diurnos apagan los circuitos y los dos nocturnos los encienden. Para una ventana añade "confine": true a la luz y sitúa su centro sobre el vidrio. Este ajuste limita el resplandor a píxeles de color similar en la segmentación. Comprueba los marcos. Para sombras especiales adapta la plantilla. Al ocultar el primer plano, la orientación y la profundidad del fondo revelado son aproximaciones.
- La plantilla también funciona directamente desde el navegador. «Otro render» carga una imagen local con iluminación genérica sin inferencia semántica. En «Mapas y cámara» importa pases. «Guardar visor» descarga un HTML autocontenido con los datos activos de iluminación. La descarga incluye las imágenes completas. Revisa los permisos de distribución antes de compartirla.

<!-- gu-relight · desarrollado por Gu Studio · https://www.gu.studio -->
