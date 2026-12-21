"""Crea unos .flp sintéticos en una carpeta (para probar el .exe en GitHub Actions).

Uso: python herramientas/proyectos_prueba.py CARPETA
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tests.flp_sintetico import TIPO_NATIVO, TIPO_SAMPLER, crear_flp  # noqa: E402


def melodia(canal, base=60):
    return [(canal, base + i, i * 96, 90, 100) for i in range(5)]


if __name__ == "__main__":
    o = Path(sys.argv[1])
    o.mkdir(parents=True, exist_ok=True)
    crear_flp(o / "Noche fria Cm.flp", bpm=140,
              canales=[(TIPO_NATIVO, "Pluck", "Sytrus"), (TIPO_SAMPLER, "Kick", None)],
              patrones=[("A", melodia(0) + melodia(1))])
    crear_flp(o / "Solo drums.flp", canales=[(TIPO_SAMPLER, "Clap", None)], patrones=[("A", melodia(0))])
    (o / "Roto.flp").write_bytes(b"no es un flp")
    print(f"Proyectos de prueba en {o}")
