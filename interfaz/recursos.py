"""Fuentes, iconos y estilos de la interfaz."""

from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtCore import QByteArray, QRectF, Qt
from PySide6.QtGui import QFontDatabase, QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer


def carpeta_interfaz() -> Path:
    """Carpeta ``interfaz`` (dentro del .exe, PyInstaller la pone en _MEIPASS)."""
    base = getattr(sys, "_MEIPASS", None)
    return Path(base) / "interfaz" if base else Path(__file__).parent


# --- Fuentes -------------------------------------------------------------------

FUENTE_TEXTO = "Inter"
FUENTE_MONO = "JetBrains Mono"


def cargar_fuentes() -> tuple[str, str]:
    """Registra Inter y JetBrains Mono. Si fallan, Segoe UI y Consolas."""
    familias: set[str] = set()
    for ttf in sorted((carpeta_interfaz() / "fuentes").glob("*.ttf")):
        ident = QFontDatabase.addApplicationFont(str(ttf))
        if ident >= 0:
            familias.update(QFontDatabase.applicationFontFamilies(ident))
    texto = FUENTE_TEXTO if FUENTE_TEXTO in familias else "Segoe UI"
    mono = FUENTE_MONO if FUENTE_MONO in familias else "Consolas"
    return texto, mono


# --- Iconos (los mismos trazos que la maqueta) -------------------------------------

_SVG = {
    "nota": '<path d="M9 18V5l12-2v13"/><circle cx="6" cy="18" r="3"/><circle cx="18" cy="16" r="3"/>',
    "carpeta": '<path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/>',
    "flecha": '<path d="m6 9 6 6 6-6"/>',
    "flecha_arriba": '<path d="m6 15 6-6 6 6"/>',
    "descargar": '<path d="M12 3v12"/><path d="m7 10 5 5 5-5"/><path d="M5 21h14"/>',
    "check": '<path d="M5 12.5l4.5 4.5L19 7.5"/>',
}


def svg(nombre: str, color: str, grosor: float = 2) -> bytes:
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="{color}" '
        f'stroke-width="{grosor}" stroke-linecap="round" stroke-linejoin="round">{_SVG[nombre]}</svg>'
    ).encode()


def pixmap(nombre: str, color: str, tam: int, grosor: float = 2, escala: float = 2.0) -> QPixmap:
    lado = int(tam * escala)
    imagen = QPixmap(lado, lado)
    imagen.fill(Qt.transparent)
    pintor = QPainter(imagen)
    QSvgRenderer(QByteArray(svg(nombre, color, grosor))).render(pintor, QRectF(0, 0, lado, lado))
    pintor.end()
    imagen.setDevicePixelRatio(escala)
    return imagen


def icono(nombre: str, color: str, tam: int = 16, grosor: float = 2) -> QIcon:
    return QIcon(pixmap(nombre, color, tam, grosor, escala=3.0))


def icono_app() -> QIcon:
    ico = carpeta_interfaz() / "icono.ico"
    return QIcon(str(ico)) if ico.exists() else icono("nota", "#9cc0de", 32)


def hoja_estilos(fuente_texto: str, fuente_mono: str) -> str:
    qss = (carpeta_interfaz() / "estilos.qss").read_text(encoding="utf-8")
    check = carpeta_interfaz() / "check.svg"
    if not check.exists():
        try:
            check.write_bytes(svg("check", "#0e1620", 3))
        except OSError:
            pass
    return (qss.replace("{TEXTO}", fuente_texto)
               .replace("{MONO}", fuente_mono)
               .replace("{CHECK}", check.as_posix()))
