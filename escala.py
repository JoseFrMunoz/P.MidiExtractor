"""Escala del proyecto: leída del nombre o detectada por las notas.

Parte 3 de P.MidiExtractor. La escala siempre se escribe en español
("Do menor", "Fa# mayor").
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass

# Nombres en español por clase de nota (0 = Do).
# [REVISAR] Se usan siempre sostenidos (Re# y no Mib) para que todas las
# carpetas sigan el mismo criterio, aunque el nombre del proyecto use bemoles.
NOTAS_ES = ["Do", "Do#", "Re", "Re#", "Mi", "Fa", "Fa#", "Sol", "Sol#", "La", "La#", "Si"]

_INGLES = {"c": 0, "d": 2, "e": 4, "f": 5, "g": 7, "a": 9, "b": 11}
_ESPANOL = {"do": 0, "re": 2, "mi": 4, "fa": 5, "sol": 7, "la": 9, "si": 11}


@dataclass(frozen=True)
class Escala:
    tonica: int      # 0-11, 0 = Do
    menor: bool

    def __str__(self) -> str:
        return f"{NOTAS_ES[self.tonica]} {'menor' if self.menor else 'mayor'}"


# --- Escala desde el nombre ---------------------------------------------------

_ALTERACION = r"(?P<alt>#|♯|b|♭)?"
_MODO_LARGO = r"(?P<modo>minor|min|menor|major|maj|mayor)"

# Nota en inglés con modo largo: "F# minor", "c min", "Eb major".
_RE_INGLES_LARGO = re.compile(
    r"(?<![a-z0-9#])(?P<nota>[a-g])" + _ALTERACION + r"[ _-]?" + _MODO_LARGO + r"(?![a-z])",
    re.IGNORECASE,
)
# Nota en inglés con "m" corta: "Cm", "C#m", "Bbm". La nota tiene que ir en
# mayúscula y la "m" en minúscula, para no confundir palabras normales.
_RE_INGLES_CORTO = re.compile(
    r"(?<![A-Za-z0-9#])(?P<nota>[A-G])(?P<alt>#|♯|b|♭)?(?P<modo>m)(?![A-Za-z])"
)
# Nota en español: "Do menor", "La m", "Fa# mayor", "Sib menor", "Lam".
_RE_ESPANOL = re.compile(
    r"(?<![a-z0-9#])(?P<nota>do|re|mi|fa|sol|la|si)[ ]?(?P<alt>#|♯|b|♭)?[ _-]?"
    r"(?P<modo>menor|mayor|m)(?![a-z])",
    re.IGNORECASE,
)


def _alteracion(texto: str | None) -> int:
    if not texto:
        return 0
    return 1 if texto in ("#", "♯") else -1  # b o ♭


def _crear(base: int, alt: str | None, modo: str) -> Escala:
    menor = modo.lower() in ("m", "min", "minor", "menor")
    return Escala((base + _alteracion(alt)) % 12, menor)


def escala_en_nombre(nombre: str) -> tuple[Escala, str] | None:
    """Busca la escala en el nombre del proyecto.

    Devuelve la escala y el nombre sin ella, o None si no la encuentra.
    [REVISAR] Una nota sola sin "m", "menor", "mayor", etc. no cuenta
    (un "C" suelto o "La" podrían ser cualquier cosa). Si hay varias, se
    usa la última. Riesgo conocido: "I Am Legend" se leería como La menor.
    """
    candidatos = []
    for regex, tabla in ((_RE_INGLES_LARGO, _INGLES), (_RE_INGLES_CORTO, _INGLES), (_RE_ESPANOL, _ESPANOL)):
        for m in regex.finditer(nombre):
            base = tabla[m.group("nota").lower()]
            candidatos.append((m.start(), m.end(), _crear(base, m.group("alt"), m.group("modo"))))
    if not candidatos:
        return None
    inicio, fin, escala = max(candidatos, key=lambda c: (c[0], c[1] - c[0]))
    # Si un candidato más largo empieza antes y abarca a este, gana el largo.
    for c in candidatos:
        if c[0] <= inicio and c[1] >= fin and (c[1] - c[0]) > (fin - inicio):
            inicio, fin, escala = c
    return escala, limpiar_restos(nombre[:inicio] + " " + nombre[fin:])


def limpiar_restos(nombre: str) -> str:
    """Quita separadores y paréntesis vacíos que quedan al sacar la escala."""
    n = re.sub(r"[\(\[\{]\s*[\)\]\}]", " ", nombre)          # () [] vacíos
    n = re.sub(r"\s*([-_])\s*(?=[-_]|$)", " ", n)              # separadores colgando
    n = re.sub(r"^\s*[-_]+", " ", n)
    n = re.sub(r"\s+", " ", n).strip(" -_.,")
    return n


# --- Escala detectada por las notas -------------------------------------------

# Perfiles de Krumhansl-Kessler.
_PERFIL_MAYOR = [6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88]
_PERFIL_MENOR = [6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17]


def _correlacion(x: list[float], y: list[float]) -> float:
    mx, my = sum(x) / len(x), sum(y) / len(y)
    num = sum((a - mx) * (b - my) for a, b in zip(x, y))
    den = math.sqrt(sum((a - mx) ** 2 for a in x) * sum((b - my) ** 2 for b in y))
    return num / den if den else 0.0


def detectar(notas: list[tuple[int, int]]) -> Escala | None:
    """Krumhansl-Schmuckler ponderado por duración.

    ``notas`` es una lista de (tono MIDI, duración en ticks).
    """
    histograma = [0.0] * 12
    for tono, duracion in notas:
        histograma[tono % 12] += max(duracion, 1)
    if not any(histograma):
        return None

    mejor, mejor_r = None, -2.0
    for tonica in range(12):
        rotado = histograma[tonica:] + histograma[:tonica]
        for menor, perfil in ((False, _PERFIL_MAYOR), (True, _PERFIL_MENOR)):
            r = _correlacion(rotado, perfil)
            if r > mejor_r:
                mejor, mejor_r = Escala(tonica, menor), r
    return mejor


# --- Nombre de la carpeta ------------------------------------------------------

def redondear_bpm(bpm: float) -> int:
    return int(math.floor(bpm + 0.5))


def nombre_carpeta(nombre_proyecto: str, bpm: float | None, escala: Escala | None) -> str:
    partes = [nombre_proyecto or "Proyecto"]
    if bpm:
        partes.append(f"{redondear_bpm(bpm)} BPM")
    if escala:
        partes.append(str(escala))
    return " - ".join(partes)
