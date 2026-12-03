"""Carga de config.json (listas de palabras clave y mínimo de notas)."""

from __future__ import annotations

import json
import sys
from dataclasses import dataclass, field
from pathlib import Path


def carpeta_programa() -> Path:
    """Carpeta del programa (junto al .exe cuando esté empaquetado)."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).parent
    return Path(__file__).parent


@dataclass
class Configuracion:
    palabras_bateria: list[str] = field(default_factory=list)
    palabras_melodia: list[str] = field(default_factory=list)
    minimo_notas: int = 3


def cargar(ruta: str | Path | None = None) -> Configuracion:
    ruta = Path(ruta) if ruta else carpeta_programa() / "config.json"
    datos = json.loads(ruta.read_text(encoding="utf-8"))
    return Configuracion(
        palabras_bateria=[str(p) for p in datos.get("palabras_bateria", [])],
        palabras_melodia=[str(p) for p in datos.get("palabras_melodia", [])],
        minimo_notas=int(datos.get("minimo_notas", 3)),
    )
