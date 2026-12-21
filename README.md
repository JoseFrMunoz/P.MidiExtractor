# P.MidiExtractor

Programa de escritorio para Windows. Lee proyectos de FL Studio (`.flp`) **sin abrir FL** y exporta los MIDI de la parte melódica (melodías, acordes y arpegios; sin baterías) como **referencias reales para P.Midi**.

Es una herramienta utilizada para el proyecto [P.Midi](https://github.com/JoseFrMunoz/P.Midi), mi plugin generador de MIDI para FL Studio.

> **Estado:** partes 1 a 6 hechas. Falta probarlo con proyectos reales usando el `.exe`.

## Qué hace

1. Eliges la carpeta de proyectos y la de destino.
2. Filtras: últimos N proyectos (50, 100…) o un rango de fechas; opción de procesar solo los proyectos nuevos.
3. Escanea y crea **una carpeta por proyecto**: `NombreProyecto - 140 BPM - Do menor`.
   - Escala: la del nombre del proyecto o, si no la tiene, detectada por las notas.
   - Dentro, un MIDI por canal y patrón, con el nombre del canal: `Pluck 1.mid`, `Pluck 2.mid`…
   - Notas tal cual, sin cuantizar y con sus velocidades.
   - Se saltan baterías (por tipo de canal y por nombre), patrones vacíos y duplicados.
4. Muestra un informe: proyectos leídos, MIDI exportados, errores y canales descartados. También lo guarda en `informe_AAAA-MM-DD_HH-MM.txt`.

## Descargar el .exe

Cada vez que se sube código, GitHub compila el `.exe` en Windows (workflow *Compilar .exe para Windows*):

1. Entra en la pestaña **Actions** del repositorio.
2. Abre la última ejecución en verde de *Compilar .exe para Windows*.
3. Abajo, en **Artifacts**, descarga **P.MidiExtractor-windows** (un `.zip`).
4. Descomprime: dentro están `P.MidiExtractor.exe`, `config.json` y `LEEME.txt`.

Instrucciones de uso en [LEEME.txt](LEEME.txt).

## Crear el .exe en tu PC

Con Python 3.11 o superior en Windows:

```
pip install -r requirements-dev.txt
pyinstaller --noconfirm P.MidiExtractor.spec
```

El resultado queda en `dist\P.MidiExtractor.exe`.

## Uso sin interfaz (consola)

```
pip install -r requirements.txt
python main.py                                                 # interfaz
python lector_flp.py "C:\ruta\proyecto.flp"                    # ver qué hay dentro de un .flp
python exportador_midi.py "C:\ruta\proyecto.flp" "C:\destino"  # exportar un proyecto
python lote.py "C:\Proyectos" "C:\destino" --ultimos 50        # lote (añade --todos para no saltar escaneados)
python lote.py "C:\Proyectos" "C:\destino" --desde 01/01/2026 --hasta 31/03/2026
```

Diagnóstico del `.exe` sin ventana: `P.MidiExtractor.exe --prueba ORIGEN DESTINO` procesa todo ORIGEN y deja el informe en DESTINO.

## Configuración

`config.json` (junto al `.exe`, o en la raíz del repo al usar Python):

- `palabras_bateria`: nombre de canal con una de estas palabras → se descarta.
- `palabras_melodia`: nombre con una de estas → se exporta aunque sea un sample.
- `minimo_notas`: patrones con menos notas se saltan (3 por defecto).

## Estructura

| Archivo | Qué hace |
|---|---|
| `main.py` | Arranque de la interfaz |
| `lector_flp.py` | Lectura de `.flp` con PyFLP (incluye un parche para Python 3.11+) |
| `clasificador.py` | Melodía o batería |
| `exportador_midi.py` | MIDI por canal y patrón, vacíos y duplicados |
| `escala.py` | Escala desde el nombre o detectada (Krumhansl-Schmuckler) |
| `lote.py` | Selección de proyectos, `escaneados.json` e informe |
| `interfaz/` | Ventana PySide6, estilos QSS, fuentes e icono |
| `tests/` | Tests (`pytest`); los `.flp` de prueba se generan en el propio test |

## Referencia

- **MidiMine**, de Rio Leyva: escanea `.flp` y saca sonidos y patrones MIDI ordenados por tipo.

## Hoja de ruta

1. ✅ Planteamiento
2. ✅ Aspecto visual (maqueta)
3. ✅ Prompt para Claude Code
4. ✅ Desarrollo: lector, exportación, escala, lotes, interfaz y `.exe`
5. ⬜ Prueba con proyectos reales y ajustes de lo marcado como **[REVISAR]**
