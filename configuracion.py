"""Carga de config.json (listas de palabras clave y mínimo de notas).

Si falta el archivo, se crea con los valores por defecto (junto al .exe
cuando el programa está empaquetado), para que se pueda editar.
"""

from __future__ import annotations

import json
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path

POR_DEFECTO = {
    "palabras_bateria": [
        "kick", "808", "snare", "clap", "hat", "hihat", "hi-hat", "hh", "open hat",
        "perc", "rim", "crash", "ride", "tom", "shaker", "snap", "cymbal",
    ],
    "palabras_melodia": [
        "sinte", "synth", "pluck", "piano", "keys", "pad", "lead", "bell", "rhodes",
        "guitarra", "guitar", "arp", "chord", "acorde", "strings", "flute", "vox", "choir",
    ],
    "minimo_notas": 3,
}


def carpeta_programa() -> Path:
    """Carpeta del programa (junto al .exe cuando esté empaquetado)."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).parent
    return Path(__file__).parent


class ErrorConfiguracion(Exception):
    """config.json existe pero no se puede leer."""


@dataclass
class Configuracion:
    palabras_bateria: list[str] = field(default_factory=lambda: list(POR_DEFECTO["palabras_bateria"]))
    palabras_melodia: list[str] = field(default_factory=lambda: list(POR_DEFECTO["palabras_melodia"]))
    minimo_notas: int = POR_DEFECTO["minimo_notas"]


def cargar(ruta: str | Path | None = None) -> Configuracion:
    ruta = Path(ruta) if ruta else carpeta_programa() / "config.json"
    if not ruta.exists():
        config = Configuracion()
        try:
            ruta.write_text(json.dumps(asdict(config), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        except OSError:
            pass  # sin permisos: se usan los valores por defecto igualmente
        return config
    try:
        datos = json.loads(ruta.read_text(encoding="utf-8"))
        return Configuracion(
            palabras_bateria=[str(p) for p in datos.get("palabras_bateria", POR_DEFECTO["palabras_bateria"])],
            palabras_melodia=[str(p) for p in datos.get("palabras_melodia", POR_DEFECTO["palabras_melodia"])],
            minimo_notas=int(datos.get("minimo_notas", POR_DEFECTO["minimo_notas"])),
        )
    except (ValueError, TypeError, AttributeError, OSError) as e:
        raise ErrorConfiguracion(f"No se pudo leer {ruta.name}: {e}") from e
