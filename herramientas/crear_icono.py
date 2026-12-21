"""Genera interfaz/icono.ico (nota musical sobre fondo oscuro). Solo hace falta una vez.

Uso: python herramientas/crear_icono.py   (necesita PySide6 y Pillow)
"""

import io
import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PIL import Image  # noqa: E402
from PySide6.QtCore import QBuffer, QByteArray, QRectF, Qt  # noqa: E402
from PySide6.QtGui import QColor, QGuiApplication, QImage, QPainter  # noqa: E402
from PySide6.QtSvg import QSvgRenderer  # noqa: E402

from interfaz.recursos import carpeta_interfaz, svg  # noqa: E402


def dibujar(lado: int) -> Image.Image:
    imagen = QImage(lado, lado, QImage.Format_ARGB32)
    imagen.fill(Qt.transparent)
    p = QPainter(imagen)
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(QColor("#262b34"))
    p.setBrush(QColor("#14171c"))
    radio = lado * 0.22
    p.drawRoundedRect(QRectF(0.5, 0.5, lado - 1, lado - 1), radio, radio)
    margen = lado * 0.18
    grosor = 2.4 if lado <= 32 else 2
    QSvgRenderer(QByteArray(svg("nota", "#9cc0de", grosor))).render(
        p, QRectF(margen, margen, lado - 2 * margen, lado - 2 * margen))
    p.end()
    datos = QByteArray()
    buffer = QBuffer(datos)
    buffer.open(QBuffer.WriteOnly)
    imagen.save(buffer, "PNG")
    return Image.open(io.BytesIO(bytes(datos)))


if __name__ == "__main__":
    app = QGuiApplication([])
    grande = dibujar(256)
    destino = carpeta_interfaz() / "icono.ico"
    grande.save(destino, sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    print(f"Creado {destino}")
