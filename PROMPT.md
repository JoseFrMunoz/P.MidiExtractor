# Prompt para Claude Code — P.MidiExtractor

> Háblame siempre en español.

## 1. Qué vamos a construir

**P.MidiExtractor** es un programa de escritorio para Windows. Lee mis proyectos de FL Studio (`.flp`) **sin abrir FL Studio** y exporta los MIDI de las partes melódicas: melodías, acordes, arpegios… Para mí todo eso es melodía y no hay que separarlo. Las baterías se quedan fuera.

Sirve para sacar **referencias reales de MIDI hechos por mí** para mi plugin **P.Midi**, un generador de MIDI para FL Studio que tiene su propio repo. No es un producto para vender: es una herramienta interna.

Como referencia de funcionamiento está **MidiMine**, de Rio Leyva. Escanea proyectos `.flp` y saca los sonidos y los patrones MIDI ordenados por tipo. Mi objetivo es distinto: exportar por lotes, una carpeta por proyecto y solo la parte melódica.

## 2. Forma de trabajar (obligatoria)

- Divide el desarrollo en las partes de la sección 7 (puedes ajustarlas si lo ves necesario, pero explícame por qué).
- **Al terminar cada parte, para.** Explícame cómo probarla con mis proyectos reales y **espera mi visto bueno** antes de pasar a la siguiente.
- Antes de empezar, dime qué librerías vas a usar y si ves algún riesgo, sobre todo de compatibilidad con mi versión de FL Studio.
- Trabaja en este repositorio (P.MidiExtractor). El plugin P.Midi tiene su propio repo aparte.
- Lo que sea suposición o invención tuya, márcalo como **[REVISAR]**.

## 3. Tecnología propuesta

- **Python 3.11+** (es el lenguaje que domino).
- **PyFLP** para leer los `.flp`: canales, tipo de canal, nombre, patrones, notas, tempo y PPQ.
  - ⚠️ Riesgo: PyFLP puede no ser compatible del todo con las versiones más recientes de FL Studio. **La parte 1 sirve para comprobarlo con mis archivos reales.** Si falla, propónme alternativas (versión parcheada, fork o lector propio del formato) antes de seguir.
- **mido** para escribir los `.mid`.
- **PySide6** para la interfaz, con estilo propio en QSS.
- **PyInstaller** para generar un `.exe` al final.
- El escaneo va en un **hilo aparte** para que la ventana no se congele.

## 4. Funcionamiento

### 4.1 Selección de proyectos
- El usuario elige una **carpeta de proyectos** (se busca también en subcarpetas) y una **carpeta de destino**.
- Hay dos modos de filtro:
  - **Últimos N proyectos**, por fecha de modificación del archivo, con botones rápidos de 50 y 100 o un número escrito a mano.
  - **Rango de fechas** (desde/hasta), también por fecha de modificación.
- Casilla **"Solo proyectos nuevos"**, marcada por defecto. La herramienta guarda un registro de los proyectos ya escaneados (por ejemplo, un `escaneados.json` en la carpeta de destino, con ruta y fecha de modificación) y, si está marcada, se salta esos proyectos. Si un proyecto ya escaneado se ha modificado después, cuenta como nuevo.
- Se ignoran las copias automáticas de FL: carpetas `Backup` y archivos tipo `(autosave)` u `overwritten`.

### 4.2 Qué se exporta: solo melodía
Para decidir si un canal es melódico o de batería se combinan **el tipo de canal y su nombre**:
1. **Nombre de batería → fuera.** La lista de palabras clave es configurable e insensible a mayúsculas: `kick, 808, snare, clap, hat, hihat, hi-hat, hh, open hat, perc, rim, crash, ride, tom, shaker, snap, cymbal`…
2. **Nombre melódico → dentro, aunque sea un sample.** A veces uso samples para melodías, pero los nombro yo. Lista configurable: `sinte, synth, pluck, piano, keys, pad, lead, bell, rhodes, guitarra, guitar, arp, chord, acorde, strings, flute, vox, choir`…
3. Si el nombre no aclara nada: **plugin o instrumento → melódico**, **sample (Sampler o Audio Clip) → batería**.
4. Los canales de automatización y los Layer no se exportan.
5. Las dos listas van en un archivo de configuración (`config.json`) para poder editarlas sin tocar el código.

### 4.3 Cómo se exporta cada MIDI
- **Un MIDI por canal y por patrón.** Un patrón de FL puede tener notas de varios canales: hay que separarlas.
- **Nombre del archivo = nombre del canal.** Si el canal tiene notas en varios patrones, se numeran: `Pluck 1.mid`, `Pluck 2.mid`… Si el canal tiene un solo patrón, igualmente lleva el `1`. Si el canal no tiene nombre, se usa el nombre del plugin.
- **Sin cuantizar:** las notas salen tal cual las toqué, con su posición, duración y **velocidad** originales (convierte bien la escala de velocidad de FL a MIDI 0–127). Así P.Midi aprende también mi forma de humanizar.
- El MIDI usa el **tempo** y el **PPQ** del proyecto, y el patrón empieza en el tiempo 0.
- **Patrones vacíos o casi vacíos:** se saltan. El mínimo de notas va en la configuración; propongo 3 por defecto.
- **Duplicados:** si dos patrones de un mismo canal tienen exactamente las mismas notas (tono, posición, duración), solo se exporta uno. Comparación dentro del mismo proyecto.

### 4.4 Carpeta de cada proyecto
- Una carpeta por proyecto en el destino, con este formato: **`NombreProyecto - 140 BPM - Do menor`**
- **BPM:** el tempo del proyecto, redondeado si no es entero.
- **Escala:**
  1. Si el **nombre del proyecto** la incluye, se usa esa. Hay que reconocer formatos como `Cm`, `C#m`, `F# minor`, `Am`, `Do menor`, `La m` y `Fa# mayor`. También hay que quitarla del nombre para que no salga repetida.
  2. Si no la incluye, se **detecta a partir de las notas** de los MIDI exportados de ese proyecto. Propongo el algoritmo de Krumhansl-Schmuckler, ponderando por duración de las notas.
  3. Siempre se escribe en español: `Do menor`, `Fa# mayor`…
- Si un proyecto no tiene ningún canal melódico válido, no se crea su carpeta y aparece en el informe.
- Hay que limpiar los caracteres no válidos en Windows (`\ / : * ? " < > |`).

### 4.5 Informe final
Se muestra en la misma ventana al terminar:
- Totales: proyectos leídos, MIDI exportados, proyectos con error, canales de batería descartados, patrones vacíos omitidos y duplicados quitados.
- Lista de proyectos: ✓ con el nombre de la carpeta creada y los MIDI que tiene (y si la escala se detectó automáticamente), o ✕ con el motivo del error.
- Lista de canales descartados, para que pueda revisar que no se ha colado ninguna melodía.
- Enlace **"Abrir carpeta de destino"**.
- También se guarda como `informe_AAAA-MM-DD_HH-MM.txt` en el destino.
- Si un `.flp` falla, se apunta el error y **se sigue con el resto**: el programa nunca se para por un archivo.

## 5. Aspecto visual

Tengo una maqueta aprobada; aquí la describo con detalle. Estilo sencillo, oscuro, con colores fríos y monocromos, **nada de neón**.

La fuente de la maqueta está en [`docs/diseno/fuente/Main.dc.html`](docs/diseno/fuente/Main.dc.html). Es HTML con estilos en línea: tamaños, colores y textos exactos, y la lógica de los desplegables en el script del final. Úsala como referencia exacta, no como código para reutilizar.

### 5.1 Ventana
- Tamaño por defecto unos **760 × 720 px**, redimensionable. Si el contenido no cabe, hace scroll.
- Título **"P.MidiExtractor"** con un pequeño icono de nota musical y la versión en gris.

### 5.2 Tres pasos desplegables (lo más importante)
Cada paso es una tarjeta con una cabecera clicable: círculo con el número, título, resumen en gris y una flecha que gira al abrir o cerrar.

1. **Carpetas:** carpeta de proyectos FL y carpeta de destino. Cada una con su campo de texto (ruta en letra monoespaciada) y su botón **Examinar** con icono de carpeta.
2. **Filtro de proyectos:** selector de dos opciones, "Últimos proyectos" y "Rango de fechas".
   - En "Últimos": "Escanear los últimos [__] proyectos" más los botones redondeados **50** y **100**.
   - En "Rango de fechas": campos Desde y Hasta.
   - Debajo, la casilla "Solo proyectos nuevos (omitir los ya escaneados)".
3. **Exportar e informe:** botón grande **"Escanear y exportar"** con el color de acento. Al pulsarlo aparecen la barra de progreso ("Escaneando 12 de 50 · NombreProyecto.flp") y, al terminar, el informe de la sección 4.5: totales en una cuadrícula de 3 × 2 y la lista de proyectos en letra monoespaciada.

**Comportamiento:**
- Al abrir el programa solo está **desplegado el paso 1**. El 2 y el 3 aparecen cerrados.
- Cuando las dos carpetas están rellenas, el paso 1 **se cierra solo** (su cabecera muestra el resumen `origen → destino`) y **se abre el 2**.
- Cuando el filtro está completo (un número elegido o escrito, o las dos fechas), el paso 2 se cierra solo con su resumen (p. ej. `Últimos 50 · solo nuevos`) y **se abre el 3**.
- Al completar un paso, su número cambia a **✓** sobre fondo de color de acento.
- Cualquier paso se puede abrir o cerrar a mano pulsando su cabecera.
- El botón "Escanear y exportar" está desactivado hasta que los pasos 1 y 2 estén completos.
- Al terminar, la cabecera del paso 3 resume el resultado (p. ej. `48 leídos · 213 MIDI · 2 errores`).

### 5.3 Paleta (tema oscuro por defecto)
| Uso | Color |
|---|---|
| Fondo de ventana | `#14171c` |
| Barra de título | `#0f1216` |
| Tarjetas | `#1a1e25` |
| Bordes | `#262b34` |
| Campos de texto | `#11141a` |
| Botones secundarios | `#232933` (borde `#333a46`) |
| Texto principal | `#e6e9ee` |
| Texto secundario / etiquetas | `#c4cad3` |
| Texto apagado / resúmenes | `#98a2b0` |
| Acento (botón principal, progreso, ✓) | `#7fa7c9` (texto encima `#0e1620`) |
| Opción seleccionada | `#2a3a4a` (texto `#dbe8f3`) |
| Correcto | `#8fc4a0` |
| Error / aviso | `#e3a87a` |

- Fuentes: **Inter** para el texto y **JetBrains Mono** para rutas y listas. Inclúyelas con el programa o usa Segoe UI y Consolas si no están instaladas.
- Bordes redondeados: 8 px en tarjetas y 6 px en campos y botones.

## 6. Estructura sugerida

```
P.MidiExtractor/
├── PROMPT.md            # este documento
├── CLAUDE.md            # guía corta para Claude Code
├── docs/diseno/fuente/  # maqueta aprobada
├── main.py              # arranque de la interfaz
├── lector_flp.py        # lectura de .flp (PyFLP)
├── clasificador.py      # melodía vs batería
├── exportador_midi.py   # MIDI por canal/patrón, vacíos, duplicados
├── escala.py            # escala desde el nombre o detectada
├── lote.py              # selección de proyectos, registro de escaneados, informe
├── interfaz/            # ventana PySide6 + estilos QSS
├── config.json          # listas de palabras clave, mínimo de notas
├── tests/
└── README.md
```

## 7. Partes del desarrollo (parar al final de cada una)

1. **Lector de `.flp` por consola.** Le paso un `.flp` y lista BPM, PPQ, canales (nombre y tipo) y patrones con su número de notas por canal. *Prueba: lo paso por varios proyectos míos de distintas épocas.*
2. **Clasificación y exportación de un proyecto.** Filtro melodía/batería, MIDI por canal y patrón, numeración, vacíos, duplicados y notas sin cuantizar. *Prueba: abro los MIDI en FL y los comparo con el proyecto.*
3. **Escala y carpeta del proyecto.** Escala desde el nombre o detectada, y nombre de carpeta con BPM y escala. *Prueba: proyectos con la escala en el nombre y sin ella.*
4. **Proceso por lotes.** Últimos N, rango de fechas, búsqueda en subcarpetas, exclusión de backups, registro de escaneados e informe en `.txt`. *Prueba: lote de 50 proyectos reales.*
5. **Interfaz gráfica** según la sección 5, con el escaneo en un hilo aparte y el progreso en tiempo real.
6. **Empaquetado** en `.exe` con PyInstaller y un README con instrucciones de uso.

Incluye tests automáticos de las partes con lógica (clasificador, duplicados, detección de escala, lectura del nombre del proyecto).
