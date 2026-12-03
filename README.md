# P.MidiExtractor

Programa de escritorio para Windows. Lee proyectos de FL Studio (`.flp`) **sin abrir FL** y exporta los MIDI de la parte melódica (melodías, acordes y arpegios; sin baterías) como **referencias reales para P.Midi**.

Es una herramienta utilizada para el proyecto [P.Midi](https://github.com/JoseFrMunoz/P.Midi), mi plugin generador de MIDI para FL Studio.

> **Estado:** fase 1 (planteamiento) y fase 2 (aspecto visual) cerradas. Prompt listo en [PROMPT.md](PROMPT.md). Aún no hay código.

## Qué hace

1. Eliges la carpeta de proyectos y la de destino.
2. Filtras: últimos N proyectos (50, 100…) o un rango de fechas; opción de procesar solo los proyectos nuevos.
3. Escanea y crea **una carpeta por proyecto**: `NombreProyecto - 140 BPM - Do menor`.
   - Escala: la del nombre del proyecto o, si no la tiene, detectada por las notas.
   - Dentro, un MIDI por canal y patrón, con el nombre del canal: `Pluck 1.mid`, `Pluck 2.mid`…
   - Notas tal cual, sin cuantizar y con sus velocidades.
   - Se saltan baterías (por tipo de canal y por nombre), patrones vacíos y duplicados.
4. Muestra un informe: proyectos leídos, MIDI exportados, errores y canales descartados.

## Interfaz

Una ventana oscura (unos 760 × 720 px) con tres pasos desplegables: **Carpetas → Filtro → Exportar e informe**. Al abrir solo está desplegado el 1; al completar cada paso se cierra con un resumen y se abre el siguiente.

Detalle completo en [PROMPT.md](PROMPT.md#5-aspecto-visual) y fuente de la maqueta en [docs/diseno/fuente](docs/diseno/fuente/Main.dc.html).

## Referencia

- **MidiMine**, de Rio Leyva: escanea `.flp` y saca sonidos y patrones MIDI ordenados por tipo.

## Hoja de ruta

1. ✅ Planteamiento
2. ✅ Aspecto visual (maqueta)
3. ✅ Prompt para Claude Code
4. ⬜ Desarrollo por partes; cada parte se prueba y P.P. da el visto bueno antes de seguir
