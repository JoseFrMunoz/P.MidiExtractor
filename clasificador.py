"""Decide si un canal es melódico (se exporta) o no.

Orden (sección 4.2 del prompt):
1. Nombre de batería → fuera.
2. Nombre melódico → dentro, aunque sea un sample.
3. Si el nombre no aclara nada: plugin → melódico; sample → batería.
4. Layer y automatización no se exportan nunca.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

import lector_flp as L
from configuracion import Configuracion


@dataclass
class Decision:
    melodico: bool
    motivo: str


def _busca(nombre: str, palabras: list[str]) -> str | None:
    """Devuelve la primera palabra clave que aparece al inicio de una palabra.

    [REVISAR] Criterio: la palabra clave debe empezar donde empieza una palabra
    del nombre (no puede ir pegada a una letra por delante), pero puede seguir
    otra cosa detrás. Así "perc" encuentra "Percussion", "rim" encuentra
    "Rimshot" y "Kick2" encuentra "kick", pero "tom" no encuentra "Custom".
    Contrapartida: "tom" sí encontraría "Tomate".
    """
    texto = nombre.lower()
    for palabra in palabras:
        p = palabra.lower().strip()
        if p and re.search(r"(?<![a-zà-ÿ])" + re.escape(p), texto):
            return palabra
    return None


def clasificar(canal: L.Canal, config: Configuracion) -> Decision:
    if canal.tipo == L.TIPO_AUTOMATIZACION:
        return Decision(False, "automatización")
    if canal.tipo == L.TIPO_LAYER:
        return Decision(False, "layer")

    nombre = canal.nombre or canal.plugin or ""
    palabra = _busca(nombre, config.palabras_bateria)
    if palabra:
        return Decision(False, f'nombre de batería ("{palabra}")')
    palabra = _busca(nombre, config.palabras_melodia)
    if palabra:
        return Decision(True, f'nombre melódico ("{palabra}")')

    if canal.tipo == L.TIPO_PLUGIN:
        return Decision(True, f"plugin ({canal.plugin})")
    if canal.tipo in (L.TIPO_SAMPLER, L.TIPO_AUDIO_CLIP):
        return Decision(False, f"sample ({canal.tipo}) sin nombre melódico")
    # [REVISAR] Tipo que no reconocemos: lo descartamos para que salga en la
    # lista de descartados y lo revises.
    return Decision(False, "tipo de canal desconocido")
