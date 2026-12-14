# Pases y proveedores

## El orden

1. **Los mapas del usuario.** Pídeselos antes que nada: profundidad y normales del mismo fotograma; máscara de cielo en exteriores; fondo limpio y máscara de primer plano si va a revelar o mover elementos. Los exportan como pases V-Ray, Corona, Enscape, D5, Lumion o Unreal. Si quiere generarlos por su cuenta con Gemini, ChatGPT u otra herramienta de imagen, dale las «Instrucciones de imagen adaptables» de abajo. Espera su respuesta.
2. **Un MCP de imagen**, si no los aporta: ver «Con un MCP de imagen».
3. **La alternativa local**, si tampoco hay MCP. Antes de empezar, avisa al usuario de que el resultado puede no ser óptimo y sigue adelante.

## Los mapas del usuario

Usa preferentemente profundidad y normales nativas del mismo fotograma. Convierte Z a escala de grises con blanco cerca y negro lejos, y normales a espacio de cámara con X hacia la derecha, Y arriba y Z hacia el observador. Comprueba visualmente el convenio del motor antes de invertir un canal. Trabaja sin reencuadre.

## Con un MCP de imagen

Descubre los conectores realmente activos: Magnific, Higgsfield u otra herramienta de imagen que edite a partir de una referencia. Si el usuario ha elegido Magnific, busca sus herramientas de edición con referencia, carga y consulta de trabajos. [Documentación de Magnific MCP](https://www.magnific.com/ai/docs/magnific-mcp). El punto de conexión oficial es `https://mcp.magnific.com`. Una skill no proporciona cuenta, permisos ni créditos. El cliente gestiona la autenticación. No grabes claves en el HTML.

Antes de remitir un render privado a un tercero comprueba que ese uso y ese destino están autorizados. Para operaciones de pago usa la estimación de créditos disponible y respeta el presupuesto autorizado. Si falta autorización para enviar o gastar, trabaja localmente mientras se resuelve. No expongas el render mediante enlaces públicos improvisados.

Usa el esquema de las herramientas instaladas. Para cada pase adjunta el **mismo original**, selecciona edición con referencia y solicita una sola imagen, sin texto ni collage. Si el proveedor requiere un identificador de archivo, usa su carga autorizada. En tareas asíncronas conserva el identificador de trabajo y consulta el estado de ese trabajo hasta que termine. Ante un fallo no dupliques cargos. Guarda resultados locales y comprueba dimensiones y contenido. Identifica el modelo solo si está confirmado. Si el proveedor no está conectado, usa otra herramienta de imagen disponible que admita el trabajo y esté autorizada. Si no hay ninguna, pasa a la alternativa local con el aviso.

## Instrucciones de imagen adaptables

Añade a cada solicitud la lista de elementos de la escena. Repite «Mantén exactamente perspectiva, proporción, recorte, siluetas y posición de todos los elementos. Sin rótulos ni marcos».

- Profundidad. «Produce un mapa monocromo de distancia inversa. Blanco próximo, negro lejano. Suelo continuo, paredes planas, cortes definidos en oclusiones. El vidrio se trata como su plano físico. Omite sombras, texturas y reflejos».
- Normales. «Representa orientación en coordenadas de cámara. Frontal RGB 128,128,255. Suelo 128,255,128. Techo 128,0,128. Laterales según su orientación. Sin sombras ni textura de color».
- Segmentación. «Asigna un color plano distinto a cada superficie, hueco y objeto relevante. Conserva los contornos. Sin iluminación, leyenda ni degradados».
- Cielo. «Blanco en cielo visible, negro en todo lo demás, incluidas ramas, vidrio y reflejos».
- Primer plano. «Blanco en las siluetas de [objetos], negro en el resto, incluidos los vacíos entre patas».
- Fondo. «Retira exclusivamente [objetos] y sus sombras de contacto. Reconstruye lo oculto manteniendo el resto de la fotografía».

## Alternativa local

Antes de empezar, avisa al usuario en una frase: sin mapas ni MCP de imagen el resultado puede no ser óptimo (de día la luz sale más plana, los objetos se tratan como volúmenes simples, el borde del cielo con los árboles o las ramas es menos fino y no hay paralaje), pero el visor sale igual y se puede mejorar después importando los mapas en «Mapas y cámara». Después sigue sin esperar.

Traza los polígonos sobre la imagen inspeccionada. Separa suelo, techo, paredes en distintas orientaciones, cielo, objetos y huecos. El visor dibuja los mapas ausentes en memoria y permite guardarlos mediante el selector de vistas y Guardar PNG. Describe el carácter aproximado de esos planos. Sin fondo reconstruido no actives el desplazamiento del primer plano.

Verifica al menos tres referencias separadas, por ejemplo una esquina alta, un canto de mesa y un pie. Si los contornos se desplazan, regenera solo el pase defectuoso dentro del presupuesto o cambia a polígonos. La validación automática de proporción no garantiza alineación.

<!-- gu-relight · desarrollado por Gu Studio · https://www.gu.studio -->
