"""Exporta los MIDI melódicos de un proyecto: uno por canal y patrón.

Parte 2 de P.MidiExtractor.

Uso por consola:
    python exportador_midi.py proyecto.flp carpeta_destino

Crea ``carpeta_destino/NombreProyecto - 140 BPM - Do menor/`` con los MIDI.
"""

from __future__ import annotations

import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

import mido

import clasificador
import configuracion
import escala as S
import lector_flp as L

CARACTERES_PROHIBIDOS = re.compile(r'[\\/:*?"<>|\x00-\x1f]')


@dataclass
class MidiExportado:
    archivo: str
    canal: str
    patron: str
    notas: list[L.Nota]


@dataclass
class CanalDescartado:
    nombre: str
    tipo: str
    motivo: str


@dataclass
class ResultadoExportacion:
    proyecto: L.Proyecto
    midis: list[MidiExportado] = field(default_factory=list)
    descartados: list[CanalDescartado] = field(default_factory=list)
    vacios: int = 0          # patrones de un canal con menos notas del mínimo
    duplicados: int = 0      # patrones repetidos dentro del mismo canal
    escala: S.Escala | None = None
    escala_detectada: bool = False   # True si no venía en el nombre
    nombre_carpeta: str = ""


# --- Utilidades --------------------------------------------------------------

def limpiar_nombre(nombre: str) -> str:
    """Quita los caracteres no válidos en Windows y los espacios/puntos finales."""
    limpio = CARACTERES_PROHIBIDOS.sub("", nombre)
    limpio = re.sub(r"\s+", " ", limpio).strip().rstrip(". ")
    return limpio


def velocidad_midi(velocidad_fl: int) -> int:
    """FL guarda la velocidad de 0 a 128 (100 por defecto); MIDI va de 0 a 127.

    Copia directa (decisión de P.P.): el valor pasa tal cual y solo el 128
    se recorta a 127. Mínimo 1, porque en MIDI una nota con velocidad 0
    equivale a soltar la nota.
    """
    return max(1, min(127, velocidad_fl))


def duracion_nota(nota: L.Nota, ppq: int) -> int:
    """[REVISAR] Las notas del step sequencer tienen duración 0 en el .flp.
    Les damos un paso (1/16 = PPQ/4), que es lo que dura un paso en FL."""
    return nota.duracion if nota.duracion > 0 else max(1, ppq // 4)


def huella(notas: list[L.Nota]) -> tuple:
    """Identifica un patrón por tono, posición y duración (sin velocidad)."""
    return tuple(sorted((n.tono, n.posicion, n.duracion) for n in notas))


# --- MIDI --------------------------------------------------------------------

def crear_midi(notas: list[L.Nota], bpm: float | None, ppq: int, nombre_pista: str) -> mido.MidiFile:
    midi = mido.MidiFile(type=0, ticks_per_beat=ppq)
    pista = mido.MidiTrack()
    midi.tracks.append(pista)

    pista.append(mido.MetaMessage("track_name", name=nombre_pista, time=0))
    pista.append(mido.MetaMessage("set_tempo", tempo=mido.bpm2tempo(bpm or 120), time=0))
    pista.append(mido.MetaMessage("time_signature", numerator=4, denominator=4, time=0))

    # (tick, orden, mensaje). Las notas que se sueltan van antes de las que
    # empiezan en el mismo tick, para no cortar notas repetidas.
    eventos = []
    for n in notas:
        tono = max(0, min(127, n.tono))
        inicio = n.posicion
        fin = inicio + duracion_nota(n, ppq)
        eventos.append((inicio, 1, mido.Message("note_on", note=tono, velocity=velocidad_midi(n.velocidad))))
        eventos.append((fin, 0, mido.Message("note_off", note=tono, velocity=0)))
    eventos.sort(key=lambda e: (e[0], e[1], e[2].note))

    tick_anterior = 0
    for tick, _, mensaje in eventos:
        pista.append(mensaje.copy(time=tick - tick_anterior))
        tick_anterior = tick
    pista.append(mido.MetaMessage("end_of_track", time=0))
    return midi


# --- Proceso de un proyecto --------------------------------------------------

def nombre_canal(canal: L.Canal) -> str:
    return limpiar_nombre(canal.nombre) or limpiar_nombre(canal.plugin or "") or f"Canal {canal.iid}"


def preparar(proyecto: L.Proyecto, config: configuracion.Configuracion) -> ResultadoExportacion:
    """Decide qué se exporta, sin escribir nada en disco."""
    resultado = ResultadoExportacion(proyecto)

    # Canales que tienen alguna nota en algún patrón.
    con_notas = {iid for p in proyecto.patrones for iid, notas in p.notas_por_canal.items() if notas}

    melodicos: list[L.Canal] = []
    for canal in proyecto.canales:
        if canal.iid not in con_notas:
            continue
        decision = clasificador.clasificar(canal, config)
        if decision.melodico:
            melodicos.append(canal)
        else:
            resultado.descartados.append(CanalDescartado(nombre_canal(canal), canal.tipo, decision.motivo))

    # [REVISAR] Si dos canales se llaman igual, la numeración sigue de uno a
    # otro (Pluck 1, Pluck 2 del primero; Pluck 3 del segundo) para no pisar archivos.
    contador: dict[str, int] = {}
    for canal in melodicos:
        base = nombre_canal(canal)
        vistos: set[tuple] = set()
        for patron in proyecto.patrones:
            notas = patron.notas_por_canal.get(canal.iid, [])
            if not notas:
                continue
            if len(notas) < config.minimo_notas:
                resultado.vacios += 1
                continue
            h = huella(notas)
            if h in vistos:
                resultado.duplicados += 1
                continue
            vistos.add(h)
            clave = base.lower()
            contador[clave] = contador.get(clave, 0) + 1
            resultado.midis.append(MidiExportado(
                archivo=f"{base} {contador[clave]}.mid",
                canal=base,
                patron=patron.nombre,
                notas=sorted(notas, key=lambda n: (n.posicion, n.tono)),
            ))

    poner_escala_y_carpeta(resultado)
    return resultado


def poner_escala_y_carpeta(resultado: ResultadoExportacion) -> None:
    """Escala del nombre o, si no viene, detectada con las notas exportadas."""
    proyecto = resultado.proyecto
    nombre = limpiar_nombre(proyecto.nombre)
    encontrada = S.escala_en_nombre(nombre)
    if encontrada:
        resultado.escala, nombre = encontrada
        resultado.escala_detectada = False
    else:
        notas = [(n.tono, duracion_nota(n, proyecto.ppq)) for m in resultado.midis for n in m.notas]
        resultado.escala = S.detectar(notas)
        resultado.escala_detectada = resultado.escala is not None
    resultado.nombre_carpeta = limpiar_nombre(
        S.nombre_carpeta(nombre or "Proyecto", proyecto.bpm, resultado.escala))


def escribir(resultado: ResultadoExportacion, carpeta: Path) -> None:
    carpeta.mkdir(parents=True, exist_ok=True)
    p = resultado.proyecto
    for m in resultado.midis:
        crear_midi(m.notas, p.bpm, p.ppq, m.canal).save(carpeta / m.archivo)


def exportar_proyecto(ruta_flp: str | Path, destino: str | Path,
                      config: configuracion.Configuracion | None = None) -> tuple[ResultadoExportacion, Path | None]:
    """Lee, clasifica y escribe. Si no hay nada melódico no crea carpeta."""
    config = config or configuracion.cargar()
    proyecto = L.leer_proyecto(ruta_flp)
    resultado = preparar(proyecto, config)
    if not resultado.midis:
        return resultado, None
    carpeta = Path(destino) / resultado.nombre_carpeta
    escribir(resultado, carpeta)
    return resultado, carpeta


# --- Consola -----------------------------------------------------------------

def resumen(resultado: ResultadoExportacion, carpeta: Path | None) -> str:
    p = resultado.proyecto
    lineas = [f"Proyecto: {p.ruta.name}  ({p.bpm:g} BPM · PPQ {p.ppq})" if p.bpm else f"Proyecto: {p.ruta.name}"]
    if carpeta:
        lineas.append(f"  Carpeta: {carpeta}")
        if resultado.escala:
            origen = "detectada por las notas" if resultado.escala_detectada else "del nombre"
            lineas.append(f"  Escala: {resultado.escala} ({origen})")
    else:
        lineas.append("  ✕ Sin canales melódicos válidos: no se crea carpeta.")
    lineas.append(f"  MIDI exportados ({len(resultado.midis)}):")
    for m in resultado.midis:
        lineas.append(f"    ✓ {m.archivo:<28} ← {m.patron} · {len(m.notas)} notas")
    lineas.append(f"  Canales descartados ({len(resultado.descartados)}):")
    for d in resultado.descartados:
        lineas.append(f"    · {d.nombre} [{d.tipo}]: {d.motivo}")
    lineas.append(f"  Patrones vacíos omitidos: {resultado.vacios} · duplicados quitados: {resultado.duplicados}")
    for aviso in p.avisos:
        lineas.append(f"  ⚠ {aviso}")
    return "\n".join(lineas)


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print(__doc__.strip())
        return 2
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    try:
        resultado, carpeta = exportar_proyecto(argv[0], argv[1])
    except L.ErrorLectura as e:
        print(f"✕ No se pudo leer {argv[0]}: {e}")
        return 1
    print(resumen(resultado, carpeta))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
