"""Arranque de P.MidiExtractor (interfaz gráfica)."""

from __future__ import annotations

import sys

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QApplication

from interfaz import recursos as R
from interfaz.ventana import VentanaPrincipal, centrar


def prueba_sin_ventana(origen: str, destino: str) -> int:
    """Diagnóstico: procesa todo ORIGEN sin abrir la ventana y deja el informe en DESTINO.

    Uso: P.MidiExtractor.exe --prueba ORIGEN DESTINO
    """
    import lote
    informe = lote.procesar_lote(origen, destino, lote.Filtro(ultimos=1_000_000, solo_nuevos=False))
    return 0 if informe.archivo and informe.archivo.exists() else 1


def main() -> int:
    if len(sys.argv) == 4 and sys.argv[1] == "--prueba":
        return prueba_sin_ventana(sys.argv[2], sys.argv[3])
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
