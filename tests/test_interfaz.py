"""Prueba de humo de la ventana, sin pantalla (QT_QPA_PLATFORM=offscreen)."""

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtCore = pytest.importorskip("PySide6.QtCore")
try:
    from PySide6.QtWidgets import QApplication
except ImportError as e:  # faltan librerías del sistema (Linux sin gráficos)
    pytest.skip(f"Qt no disponible: {e}", allow_module_level=True)

from tests.flp_sintetico import TIPO_NATIVO, crear_flp


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def ventana(app, tmp_path):
    from interfaz.ventana import VentanaPrincipal
    ajustes = QtCore.QSettings(str(tmp_path / "ajustes.ini"), QtCore.QSettings.IniFormat)
    v = VentanaPrincipal(ajustes)
    v.show()
    yield v
    v.close()


def test_flujo_de_pasos(ventana, tmp_path):
    origen = tmp_path / "origen"
    origen.mkdir()
    crear_flp(origen / "Idea Am.flp", canales=[(TIPO_NATIVO, "Pluck", "Sytrus")],
              patrones=[("P", [(0, 60 + i, i * 96, 90, 100) for i in range(4)])])

    # Al abrir solo está desplegado el paso 1 y el botón está desactivado.
    assert ventana.paso1.abierto and not ventana.paso2.abierto and not ventana.paso3.abierto
    assert not ventana.boton.isEnabled()

    # Carpetas rellenas → se cierra el 1 (con resumen) y se abre el 2.
    ventana.origen.setText(str(origen))
    ventana.destino.setText(str(tmp_path / "destino"))
    ventana._comprobar_paso1()
    assert not ventana.paso1.abierto and ventana.paso2.abierto
    assert ventana.paso1.insignia.text() == "✓"
    assert "→" in ventana.paso1.resumen.text()

    # Filtro completo → se cierra el 2 y se abre el 3.
    ventana._elegir_cantidad("50")
    assert not ventana.paso2.abierto and ventana.paso3.abierto
    assert ventana.paso2.resumen.text() == "Últimos 50 · solo nuevos"
    assert ventana.boton.isEnabled()

    # Escaneo en hilo aparte.
    ventana._empezar()
    ventana.escaneo.wait(10000)
    QApplication.processEvents()
    assert ventana.informe is not None
    assert ventana.cifras["midis"].text() == "1"
    assert ventana.paso3.insignia.text() == "✓"
    assert (tmp_path / "destino" / "Idea - 140 BPM - La menor" / "Pluck 1.mid").exists()


def test_fechas(ventana):
    ventana.modo_fechas.click()
    ventana.desde.setText("01/01/2026")
    ventana.hasta.setText("31/03/2026")
    filtro = ventana.filtro()
    assert filtro.desde.month == 1 and filtro.hasta.month == 3
    ventana.hasta.setText("31/12/2025")
    assert ventana.filtro() is None
    ventana.hasta.setText("no es fecha")
    assert ventana.filtro() is None


def test_carpeta_inexistente(ventana, tmp_path):
    ventana.origen.setText(str(tmp_path / "no-existe"))
    ventana.destino.setText(str(tmp_path))
    assert not ventana.paso1_completo()
    assert ventana.aviso_origen.isVisibleTo(ventana)
