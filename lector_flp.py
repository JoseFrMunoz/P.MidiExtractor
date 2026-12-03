"""Lectura de proyectos de FL Studio (.flp) sin abrir FL.

Parte 1 de P.MidiExtractor. Usa PyFLP y devuelve una estructura sencilla:
tempo, PPQ, canales (nombre y tipo) y patrones con sus notas por canal.

Uso por consola:
    python lector_flp.py proyecto.flp [otro.flp] [carpeta/]
"""

from __future__ import annotations

import sys
from dataclasses import dataclass, field
from pathlib import Path

# --- Parche de compatibilidad para PyFLP 2.2.1 en Python 3.11+ -------------
# PyFLP llama a ``EventEnum(id)`` y EventEnum es un Enum sin miembros.
# Desde Python 3.11 eso lanza TypeError antes de llegar a ``_missing_``.
# Aquí desviamos esa llamada a ``_missing_``, que es lo que PyFLP espera.
# Si PyFLP ya funciona (por ejemplo, una versión futura), el parche no molesta.
from pyflp._events import _EventEnumMeta  # noqa: E402

_llamada_original = _EventEnumMeta.__call__


def _llamada_parcheada(cls, value, *args, **kwargs):
    if not args and not kwargs and not cls._member_map_:
        return cls._missing_(value)
    return _llamada_original(cls, value, *args, **kwargs)


_EventEnumMeta.__call__ = _llamada_parcheada

import pyflp  # noqa: E402
from pyflp.channel import Automation, ChannelID, Layer  # noqa: E402

# Tipos de canal, en español, tal como se muestran y se usan después.
TIPO_PLUGIN = "Plugin"
TIPO_SAMPLER = "Sampler"
TIPO_AUDIO_CLIP = "Audio Clip"
TIPO_LAYER = "Layer"
TIPO_AUTOMATIZACION = "Automatización"
TIPO_DESCONOCIDO = "Desconocido"


@dataclass
class Nota:
    tono: int          # número de nota MIDI (60 = Do central en FL: C5)
    posicion: int      # en ticks del proyecto (PPQ)
    duracion: int      # en ticks; 0 en notas de step sequencer
    velocidad: int     # escala de FL (0-128), sin convertir todavía


@dataclass
class Canal:
    iid: int
    nombre: str
    tipo: str
    plugin: str | None = None   # nombre del plugin si lo hay


@dataclass
class Patron:
    iid: int
    nombre: str
    notas_por_canal: dict[int, list[Nota]] = field(default_factory=dict)

    @property
    def total_notas(self) -> int:
        return sum(len(n) for n in self.notas_por_canal.values())


@dataclass
class Proyecto:
    ruta: Path
    version_fl: str
    bpm: float | None
    ppq: int
    canales: list[Canal] = field(default_factory=list)
    patrones: list[Patron] = field(default_factory=list)
    avisos: list[str] = field(default_factory=list)

    @property
    def nombre(self) -> str:
        return self.ruta.stem

    def canal(self, iid: int) -> Canal | None:
        for c in self.canales:
            if c.iid == iid:
                return c
        return None


class ErrorLectura(Exception):
    """El .flp no se ha podido leer."""


def _tipo_y_plugin(ch) -> tuple[str, str | None]:
    """Traduce el canal de PyFLP a nuestro tipo y nombre de plugin."""
    if isinstance(ch, Automation):
        return TIPO_AUTOMATIZACION, None
    if isinstance(ch, Layer):
        return TIPO_LAYER, None

    try:
        tipo_bruto = ch.events.first(ChannelID.Type).value
    except Exception:
        tipo_bruto = None
    nombre_interno = getattr(ch, "internal_name", None) or None

    if tipo_bruto == 0:
        return TIPO_SAMPLER, None

    if nombre_interno:
        plugin = nombre_interno
        # Con VST/VST3 el nombre interno es "Fruity Wrapper": usamos el del VST.
        try:
            nombre_vst = getattr(ch.plugin, "name", None)
            if nombre_vst:
                plugin = nombre_vst
        except Exception:
            pass
        return TIPO_PLUGIN, plugin

    # [REVISAR] Tipo 4 sin plugin: con sample cargado lo tratamos como Sampler;
    # sin sample, como Audio Clip (así sale en el proyecto de prueba de PyFLP).
    # Hay que confirmarlo con proyectos reales de FL 21/24. Para separar
    # melodía y batería da igual: los dos cuentan como "sample".
    if tipo_bruto == 4:
        if getattr(ch, "sample_path", None):
            return TIPO_SAMPLER, None
        return TIPO_AUDIO_CLIP, None
    return TIPO_DESCONOCIDO, None


def leer_proyecto(ruta: str | Path) -> Proyecto:
    """Lee un .flp. Lanza ErrorLectura si no se puede abrir.

    Si falla solo una parte (un canal o un patrón), se apunta en ``avisos``
    y se sigue con el resto.
    """
    ruta = Path(ruta)
    try:
        p = pyflp.parse(ruta)
    except Exception as e:  # PyFLP lanza muchos tipos distintos
        raise ErrorLectura(f"{type(e).__name__}: {e}") from e

    try:
        version = str(p.version)
    except Exception:
        version = "?"
    try:
        bpm = p.tempo
    except Exception:
        bpm = None
    proyecto = Proyecto(ruta=ruta, version_fl=version, bpm=bpm, ppq=p.ppq)

    try:
        for ch in p.channels:
            try:
                tipo, plugin = _tipo_y_plugin(ch)
                nombre = (ch.name or ch.display_name or plugin or "").strip()
                proyecto.canales.append(Canal(ch.iid, nombre, tipo, plugin))
            except Exception as e:
                proyecto.avisos.append(f"Canal ilegible: {type(e).__name__}: {e}")
    except Exception as e:
        proyecto.avisos.append(f"No se pudo leer el rack de canales: {type(e).__name__}: {e}")

    try:
        for pat in p.patterns:
            try:
                nombre = pat.name or f"Pattern {pat.iid}"
                patron = Patron(iid=pat.iid, nombre=nombre)
                for n in pat.notes:
                    nota = Nota(_tono(n), n.position, n.length, n.velocity)
                    patron.notas_por_canal.setdefault(n.rack_channel, []).append(nota)
                proyecto.patrones.append(patron)
            except Exception as e:
                proyecto.avisos.append(f"Patrón ilegible: {type(e).__name__}: {e}")
    except Exception as e:
        proyecto.avisos.append(f"No se pudieron leer los patrones: {type(e).__name__}: {e}")

    proyecto.patrones.sort(key=lambda x: x.iid)
    return proyecto


def _tono(nota) -> int:
    """Número de nota en bruto. ``Note.key`` de PyFLP devuelve texto ("C5")."""
    return nota["key"]


# --- Consola -----------------------------------------------------------------

def _buscar_flp(entradas: list[str]) -> list[Path]:
    archivos: list[Path] = []
    for e in entradas:
        ruta = Path(e)
        if ruta.is_dir():
            archivos.extend(sorted(ruta.rglob("*.flp")))
        else:
            archivos.append(ruta)
    return archivos


def _bpm_texto(bpm: float | None) -> str:
    if bpm is None:
        return "? BPM"
    return f"{bpm:g} BPM"


def resumen(proyecto: Proyecto) -> str:
    lineas = [
        f"Proyecto: {proyecto.ruta.name}",
        f"  FL Studio {proyecto.version_fl} · {_bpm_texto(proyecto.bpm)} · PPQ {proyecto.ppq}",
        f"  Canales ({len(proyecto.canales)}):",
    ]
    ancho = max((len(c.nombre) for c in proyecto.canales), default=10)
    for c in proyecto.canales:
        tipo = f"{c.tipo} ({c.plugin})" if c.plugin else c.tipo
        lineas.append(f"    [{c.iid:>3}] {c.nombre or '(sin nombre)':<{ancho}}  {tipo}")

    con_notas = [p for p in proyecto.patrones if p.total_notas]
    vacios = len(proyecto.patrones) - len(con_notas)
    lineas.append(f"  Patrones con notas ({len(con_notas)}; vacíos: {vacios}):")
    for p in con_notas:
        lineas.append(f"    {p.nombre} [#{p.iid}]: {p.total_notas} notas")
        for iid, notas in sorted(p.notas_por_canal.items()):
            canal = proyecto.canal(iid)
            nombre = canal.nombre if canal else f"canal {iid} (no encontrado)"
            lineas.append(f"      · {nombre}: {len(notas)}")

    for aviso in proyecto.avisos:
        lineas.append(f"  ⚠ {aviso}")
    return "\n".join(lineas)


def main(argv: list[str]) -> int:
    if not argv:
        print(__doc__.strip())
        return 2
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")  # consola de Windows

    archivos = _buscar_flp(argv)
    if not archivos:
        print("No se ha encontrado ningún .flp.")
        return 1

    errores = 0
    for ruta in archivos:
        try:
            print(resumen(leer_proyecto(ruta)))
        except ErrorLectura as e:
            errores += 1
            print(f"Proyecto: {ruta.name}\n  ✕ No se pudo leer: {e}")
        except OSError as e:
            errores += 1
            print(f"Proyecto: {ruta}\n  ✕ No se pudo abrir: {e}")
        print()

    print(f"Leídos: {len(archivos) - errores} de {len(archivos)} · errores: {errores}")
    return 0 if errores == 0 else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
