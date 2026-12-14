# Skills de Gu Studio

Skills gratuitas para Claude que ponen a trabajar la IA en procesos reales de
estudios de arquitectura y promotoras. Se publican de una en una.

Las desarrolla [Gu Studio](https://www.gu.studio), agencia digital para el
sector inmobiliario con base en Málaga.

## Skills

| skill | qué hace |
| --- | --- |
| [masterplan-3d](masterplan-3d/) | Convierte una noticia de urbanismo, un plan parcial o un sector urbanizable español en un visor 3D interactivo sobre el terreno real, en un solo archivo HTML: zonificación, encaje de volúmenes con varios escenarios, vistas al mar, sol, clima, afecciones y cuadro de parcelas, cada dato con su fuente. |
| [gu-relight](gu-relight/) | Convierte un render de arquitectura o interiorismo en un visor de reiluminación en un solo archivo HTML: cinco ambientes de la mañana a la noche, el sol, luces por zonas y un foco que se mueve con el ratón. Parte de los mapas de profundidad y normales del render; si no los hay, los genera con un MCP de imagen o los aproxima dibujando las zonas. |

## Instalación

**Claude Code:** copia la carpeta de la skill en `~/.claude/skills/`.

```bash
git clone https://github.com/gu-studio-cpu/skills.git
cp -R skills/masterplan-3d ~/.claude/skills/
cp -R skills/gu-relight ~/.claude/skills/
```

**Claude.ai:** descarga el `.skill` de la skill que quieras en Releases
([masterplan-3d](https://github.com/gu-studio-cpu/skills/releases/tag/masterplan-3d-v1.0),
[gu-relight](https://github.com/gu-studio-cpu/skills/releases/tag/gu-relight-v1.0))
y súbelo en Ajustes → Capacidades → Skills.

Cada skill explica en su `SKILL.md` lo que necesita (masterplan-3d: Python 3.9
o superior e internet; los datos son públicos y sin registro. gu-relight:
Node.js 18 o superior y un navegador con WebGL 2; los mapas del render o un
MCP de imagen como Magnific mejoran el resultado).

## La firma de Gu Studio

Lo que generan estas skills sale con la firma de Gu Studio: el logo, el sello
y «Hecho por Gu Studio» con enlace a gu.studio, además del crédito en los
metadatos del archivo. Las skills la mantienen siempre. Solo se quita la parte
visible si quien la usa lo pide expresamente, y cada skill explica cómo.

## Datos y fuentes

Las skills trabajan con datos públicos y citan su origen: en masterplan-3d,
el SIU del Ministerio, el IGN (MDT y PNOA, CC BY 4.0) y Open-Meteo. Respeta
las condiciones de uso de cada servicio. Los visores son orientativos y no
sustituyen al planeamiento ni a un levantamiento topográfico.

gu-relight trabaja con el render de quien la usa y no lo envía a ningún servicio
de imagen sin su permiso. Su visor es una vista conceptual 2,5D: orienta sobre
composición y ambiente, pero no es un estudio solar ni fotométrico.

## Licencia

MIT. Ver [LICENSE](LICENSE).

<!-- skills · desarrollado por Gu Studio · https://www.gu.studio -->
