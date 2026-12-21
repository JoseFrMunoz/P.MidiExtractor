"""Arranque de P.MidiExtractor (interfaz gráfica)."""

from __future__ import annotations

import sys

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QApplication

from interfaz import recursos as R
from interfaz.ventana import VentanaPrincipal, centrar


def main() -> int:
    if sys.platform == "win32":
        # Para que Windows use nuestro icono en la barra de tareas.
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("P.P.MidiExtractor")
        except Exception:
            pass
    QApplication.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    app = QApplication(sys.argv)
    app.setApplicationName("P.MidiExtractor")
    app.setWindowIcon(R.icono_app())
    texto, mono = R.cargar_fuentes()
    fuente = QFont(texto)
    fuente.setPixelSize(13)
    app.setFont(fuente)
    app.setStyleSheet(R.hoja_estilos(texto, mono))

    ventana = VentanaPrincipal()
    centrar(ventana)
    ventana.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
