"""Genera .flp mínimos para los tests, sin depender de proyectos reales.

Solo incluye los eventos que usa el lector: versión, tempo, canales
(tipo, nombre, plugin) y patrones con notas.
"""

from __future__ import annotations

import struct
from pathlib import Path

# IDs de evento de FL (los mismos que usa PyFLP).
FL_VERSION = 199          # TEXT + 7 (ASCII)
TEMPO = 156               # DWORD + 28 (BPM * 1000)
CANAL_NUEVO = 64          # WORD
CANAL_TIPO = 21           # BYTE
CANAL_GRUPO = 145         # DWORD + 17 (FL lo guarda en todos los canales)
PLUGIN_NOMBRE_INTERNO = 201   # TEXT + 9
PLUGIN_NOMBRE = 203           # TEXT + 11
GRUPO_NOMBRE = 231         # TEXT + 39 (grupos del rack)
PATRON_NUEVO = 65         # WORD + 1
PATRON_NOMBRE = 193       # TEXT + 1
PATRON_NOTAS = 224        # DATA + 16

TIPO_SAMPLER, TIPO_NATIVO, TIPO_LAYER, TIPO_INSTRUMENTO, TIPO_AUTOMATIZACION = 0, 2, 3, 4, 5


def _varint(n: int) -> bytes:
    salida = bytearray()
    while True:
        b = n & 0x7F
        n >>= 7
        if n:
            salida.append(b | 0x80)
        else:
            salida.append(b)
            return bytes(salida)


def _evento(id_: int, valor) -> bytes:
    if id_ < 64:
        return bytes([id_]) + struct.pack("<B", valor)
    if id_ < 128:
        return bytes([id_]) + struct.pack("<H", valor)
    if id_ < 192:
        return bytes([id_]) + struct.pack("<I", valor)
    return bytes([id_]) + _varint(len(valor)) + valor


def _texto(s: str) -> bytes:
    return (s + "\0").encode("utf-16-le")


def _notas(notas) -> bytes:
    """notas: (canal, tono, posicion, duracion, velocidad)."""
    datos = b""
    for canal, tono, pos, dur, vel in notas:
        datos += struct.pack(
            "<IHHIHHBBBBBBBB",
            pos, 0, canal, dur, tono, 0, 120, 0, 64, 0, 64, vel, 128, 128,
        )
    return datos


def crear_flp(ruta: Path, *, bpm: float = 140.0, ppq: int = 96,
              canales=(), patrones=(), version: str = "20.8.4.2576") -> Path:
    """canales: (tipo, nombre, nombre_interno|None).
    patrones: (nombre, [notas]) con notas como en ``_notas``.
    """
    eventos = _evento(FL_VERSION, (version + "\0").encode("ascii"))
    eventos += _evento(TEMPO, int(round(bpm * 1000)))
    eventos += _evento(GRUPO_NOMBRE, _texto("Unsorted"))
    for i, (tipo, nombre, interno) in enumerate(canales):
        eventos += _evento(CANAL_NUEVO, i)
        eventos += _evento(CANAL_TIPO, tipo)
        eventos += _evento(CANAL_GRUPO, 0)
        if interno is not None:
            eventos += _evento(PLUGIN_NOMBRE_INTERNO, _texto(interno))
        eventos += _evento(PLUGIN_NOMBRE, _texto(nombre))
    for i, (nombre, notas) in enumerate(patrones, start=1):
        eventos += _evento(PATRON_NUEVO, i)
        eventos += _evento(PATRON_NOMBRE, _texto(nombre))
        eventos += _evento(PATRON_NOTAS, _notas(notas))

    cabecera = b"FLhd" + struct.pack("<IhHH", 6, 0, len(canales), ppq)
    ruta.write_bytes(cabecera + b"FLdt" + struct.pack("<I", len(eventos)) + eventos)
    return ruta
