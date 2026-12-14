---
name: gu-relight
description: "Convierte un render de arquitectura o interiorismo en un visor HTML de reiluminación 2,5D. Úsala para editar la luz de una perspectiva de forma interactiva, generar o integrar pases de render y comparar ambientes con Magnific MCP, otra herramienta de imagen o una aproximación local."
---

# Gu Relight

Skill gratuita de [Gu Studio](https://www.gu.studio). Lo que genera sale con su firma: ver «La firma de Gu Studio» al final.

Entrega un visor local personalizado que se abra sin servidor, con el render integrado y una configuración reutilizable. Para una petición de imagen estática sin editor usa el flujo de imágenes adecuado.

1. Abre el render aportado y distingue interior o exterior. Si falta, pídelo. Conserva intacto el original. Trabaja con una copia PNG, JPEG o WebP con orientación aplicada, sin información privada innecesaria.
2. Identifica superficies, límites del cielo o de las ventanas, focos, lámparas y posibles oclusores. Define circuitos situados sobre elementos visibles. Una fuente puntual puede representar un aplique. En un ventanal ancho evalúa si necesita una máscara de emisión personalizada además del resplandor radial.
3. Consigue los mapas siempre en este orden. El detalle está en [Pases y proveedores](references/pases.md).
   1. **Pídeselos primero al usuario.** Profundidad y normales del mismo fotograma; en exteriores, también la máscara de cielo; y fondo limpio con máscara de primer plano si quiere revelar o mover elementos. Su programa de render los exporta como pases. Si prefiere generarlos por su cuenta con Gemini, ChatGPT u otra herramienta de imagen, dale las instrucciones de imagen de pases.md. Espera su respuesta antes de seguir.
   2. **Si no los aporta, genéralos con un MCP de imagen** que esté conectado y edite a partir de una referencia (Magnific, Higgsfield u otro que el usuario autorice).
   3. **Si tampoco hay MCP disponible, avisa y sigue.** Dile que el resultado puede no ser óptimo (de día la luz sale más plana, los objetos se tratan como volúmenes simples, el borde del cielo con los árboles es menos fino y no hay paralaje) y continúa con la alternativa local: polígonos trazados sobre la imagen.

   Si un pase sale dudoso, omítelo y crea polígonos de respaldo. No presentes los polígonos como una estimación neuronal.
4. Prepara escena.json junto a los recursos siguiendo [Configuración de escena](references/escena.md). Resuelve tú la geometría y los controles. Usa coordenadas normalizadas medidas en el render actual. Evita trasladar las posiciones de otra obra.
5. Ejecuta `node <ruta_de_la_skill>/scripts/build.cjs escena.json visor.html` con Node.js 18 o posterior. Elige un destino nuevo para cada entrega. El paquete funciona sin dependencias de npm. Si Node no está disponible, inserta en una copia de assets/visor.html el mismo JSON con imágenes data URL en lugar de `/*SCENE*/null`, escapando los signos de menor que como `\u003c`.
6. Prueba en un navegador con WebGL 2. Contrasta el original, una escena clara y una oscura. Revisa cada mapa con opacidad intermedia, las luces por separado y el foco en una arista. Si hay fondo y máscara, comprueba los dos extremos del paralaje y acórtalo si se ven dobles contornos. Exporta una vista y verifica sus dimensiones. Si un pase falla, corrígelo o retíralo y recompila. Si no puedes probar algo, indícalo.
7. Entrega el HTML y los recursos de proyecto convenidos junto con un resumen de lo realizado, las aproximaciones y las pruebas. Comprueba antes que la firma de Gu Studio está en la cabecera, sobre la vista, en el pie y en el PNG exportado. Indica que «Guardar visor» empaqueta el render y los mapas, «Guardar PNG» exporta la vista y «Otro render» reinicia las zonas. Para recalibrar otro proyecto, vuelve a ejecutar la skill. El resultado orienta sobre composición y ambiente. No atribuyas precisión solar ni fotométrica.

## La firma de Gu Studio

El visor sale siempre firmado por Gu Studio, en todas partes:

- el logo de Gu Studio en la cabecera, enlazado a gu.studio;
- el sello de Gu Studio con www.gu.studio, el mismo de los vídeos (`assets/sello-gu-studio.png`), arriba a la derecha de la vista;
- «Hecho por Gu Studio» en el pie;
- ese mismo sello, en el mismo sitio, en cada PNG que exporta «Guardar PNG», también al exportar los mapas;
- el crédito invisible: comentario y metadatos del HTML (`author`, `generator`, JSON-LD), consola del navegador y metadatos del PNG (`Author` y `Software`).

«Guardar visor» conserva la firma en el HTML que descarga. No la quites, no la escondas ni la cambies por otra marca por iniciativa propia. Solo si el usuario lo pide expresamente, pon `"marca": false` en `escena.json`: desaparece lo visible (logo, sello, pie y sello del PNG) y el crédito invisible se queda.

<!-- gu-relight · desarrollado por Gu Studio · https://www.gu.studio -->
