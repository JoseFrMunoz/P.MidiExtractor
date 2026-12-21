"""Ventana principal de P.MidiExtractor (sección 5 del prompt).

Tres pasos desplegables: Carpetas → Filtro → Exportar e informe.
El escaneo va en un hilo aparte (QThread) para que la ventana no se congele.
"""

from __future__ import annotations

import threading
from datetime import date, datetime
from pathlib import Path

from PySide6.QtCore import QPoint, QSettings, QSize, Qt, QThread, QUrl, Signal
from PySide6.QtGui import QDesktopServices, QIcon, QIntValidator, QPainter
from PySide6.QtWidgets import (
    QApplication, QButtonGroup, QCheckBox, QFileDialog, QFrame, QGridLayout,
    QHBoxLayout, QLabel, QLineEdit, QProgressBar, QPushButton, QScrollArea,
    QSizePolicy, QVBoxLayout, QWidget,
)

import configuracion
import lote
from interfaz import recursos as R
from version import VERSION

ACENTO = "#7fa7c9"
GRIS = "#98a2b0"
ICONO_TITULO = "#9cc0de"


# --- Piezas pequeñas ---------------------------------------------------------------

class EtiquetaRecortada(QLabel):
    """QLabel de una línea que acaba en "…" si no cabe (el texto entero va en el tooltip)."""

    def __init__(self, texto: str = "", parent=None):
        super().__init__(texto, parent)
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.setMinimumWidth(0)

    def setText(self, texto: str) -> None:  # noqa: N802
        super().setText(texto)
        self.setToolTip(texto if texto else "")

    def minimumSizeHint(self) -> QSize:  # noqa: N802
        return QSize(0, super().minimumSizeHint().height())

    def paintEvent(self, _evento) -> None:  # noqa: N802
        pintor = QPainter(self)
        pintor.setFont(self.font())
        pintor.setPen(self.palette().color(self.foregroundRole()))
        texto = self.fontMetrics().elidedText(self.text(), Qt.ElideRight, self.width())
        pintor.drawText(self.rect(), int(self.alignment() | Qt.AlignVCenter), texto)


def _etiqueta(texto: str, nombre: str = "etiqueta") -> QLabel:
    e = QLabel(texto)
    e.setObjectName(nombre)
    return e


def _repulir(widget: QWidget) -> None:
    """Vuelve a aplicar el QSS tras cambiar una propiedad dinámica."""
    widget.style().unpolish(widget)
    widget.style().polish(widget)
    widget.update()


def _boton_examinar() -> QPushButton:
    b = QPushButton("Examinar")
    b.setObjectName("botonSecundario")
    b.setIcon(R.icono("carpeta", "#e6e9ee", 15))
    b.setIconSize(QSize(15, 15))
    b.setCursor(Qt.PointingHandCursor)
    return b


def _leer_fecha(texto: str) -> date | None:
    texto = texto.strip()
    for formato in ("%d/%m/%Y", "%d-%m-%Y", "%d/%m/%y", "%Y-%m-%d"):
        try:
            return datetime.strptime(texto, formato).date()
        except ValueError:
            pass
    return None


# --- Barra de título propia (ventana sin marco, como la maqueta) -------------------

class BarraTitulo(QFrame):
    def __init__(self, ventana: QWidget):
        super().__init__()
        self.ventana = ventana
        self.setObjectName("barraTitulo")
        self.setFixedHeight(40)

        capa = QHBoxLayout(self)
        capa.setContentsMargins(16, 0, 0, 0)
        capa.setSpacing(10)

        logo = QLabel()
        logo.setPixmap(R.pixmap("nota", ICONO_TITULO, 18))
        capa.addWidget(logo)
        capa.addWidget(_etiqueta("P.MidiExtractor", "tituloApp"))
        capa.addWidget(_etiqueta(f"v{VERSION}", "version"))
        capa.addStretch(1)

        self.minimizar = self._boton("—", "Minimizar", "botonVentana", ventana.showMinimized)
        self.maximizar = self._boton("☐", "Maximizar", "botonVentana", self.alternar_maximizado)
        self.cerrar = self._boton("✕", "Cerrar", "botonCerrar", ventana.close)
        for b in (self.minimizar, self.maximizar, self.cerrar):
            capa.addWidget(b)

    def _boton(self, texto, ayuda, nombre, accion) -> QPushButton:
        b = QPushButton(texto)
        b.setObjectName(nombre)
        b.setToolTip(ayuda)
        b.setFocusPolicy(Qt.NoFocus)
        b.clicked.connect(accion)
        return b

    def alternar_maximizado(self) -> None:
        if self.ventana.isMaximized():
            self.ventana.showNormal()
        else:
            self.ventana.showMaximized()

    def mousePressEvent(self, evento) -> None:  # noqa: N802
        if evento.button() == Qt.LeftButton and self.window().windowHandle():
            self.window().windowHandle().startSystemMove()
        super().mousePressEvent(evento)

    def mouseDoubleClickEvent(self, evento) -> None:  # noqa: N802
        if evento.button() == Qt.LeftButton:
            self.alternar_maximizado()


class Borde(QWidget):
    """Franja invisible en un borde de la ventana para redimensionarla."""

    CURSORES = {
        Qt.LeftEdge: Qt.SizeHorCursor, Qt.RightEdge: Qt.SizeHorCursor,
        Qt.TopEdge: Qt.SizeVerCursor, Qt.BottomEdge: Qt.SizeVerCursor,
        Qt.TopEdge | Qt.LeftEdge: Qt.SizeFDiagCursor, Qt.BottomEdge | Qt.RightEdge: Qt.SizeFDiagCursor,
        Qt.TopEdge | Qt.RightEdge: Qt.SizeBDiagCursor, Qt.BottomEdge | Qt.LeftEdge: Qt.SizeBDiagCursor,
    }

    def __init__(self, ventana: QWidget, bordes):
        super().__init__(ventana)
        self.bordes = bordes
        self.setCursor(self.CURSORES[bordes])

    def mousePressEvent(self, evento) -> None:  # noqa: N802
        if evento.button() == Qt.LeftButton and self.window().windowHandle() and not self.window().isMaximized():
            self.window().windowHandle().startSystemResize(self.bordes)


# --- Paso desplegable ---------------------------------------------------------------

class Cabecera(QFrame):
    pulsada = Signal()

    def mousePressEvent(self, evento) -> None:  # noqa: N802
        if evento.button() == Qt.LeftButton:
            self.pulsada.emit()


class Paso(QFrame):
    """Tarjeta con cabecera clicable (número, título, resumen, flecha) y cuerpo."""

    def __init__(self, numero: int, titulo: str):
        super().__init__()
        self.numero = numero
        self.setObjectName("tarjeta")
        capa = QVBoxLayout(self)
        capa.setContentsMargins(0, 0, 0, 0)
        capa.setSpacing(0)

        self.cabecera = Cabecera()
        self.cabecera.setObjectName("cabecera")
        self.cabecera.setFixedHeight(52)
        self.cabecera.setCursor(Qt.PointingHandCursor)
        fila = QHBoxLayout(self.cabecera)
        fila.setContentsMargins(16, 0, 16, 0)
        fila.setSpacing(12)
        self.insignia = QLabel(str(numero))
        self.insignia.setObjectName("insignia")
        self.insignia.setAlignment(Qt.AlignCenter)
        self.titulo = _etiqueta(titulo, "tituloPaso")
        self.resumen = EtiquetaRecortada()
        self.resumen.setObjectName("resumen")
        self.flecha = QLabel()
        self._flecha_abajo = R.pixmap("flecha", GRIS, 16)
        self._flecha_arriba = R.pixmap("flecha_arriba", GRIS, 16)
        fila.addWidget(self.insignia)
        fila.addWidget(self.titulo)
        fila.addWidget(self.resumen, 1)
        fila.addWidget(self.flecha)
        capa.addWidget(self.cabecera)

        self.cuerpo = QWidget()
        self.cuerpo.setObjectName("contenido")
        self.capa_cuerpo = QVBoxLayout(self.cuerpo)
        self.capa_cuerpo.setContentsMargins(16, 0, 16, 16)
        self.capa_cuerpo.setSpacing(12)
        capa.addWidget(self.cuerpo)

        self._texto_resumen = ""
        self.cabecera.pulsada.connect(lambda: self.abrir(not self.abierto))
        self.abrir(False)

    @property
    def abierto(self) -> bool:
        return not self.cuerpo.isHidden()

    def abrir(self, abrir: bool) -> None:
        self.cuerpo.setVisible(abrir)
        self.flecha.setPixmap(self._flecha_arriba if abrir else self._flecha_abajo)
        self.resumen.setText("" if abrir else self._texto_resumen)

    def marcar(self, hecho: bool, resumen: str = "") -> None:
        self.insignia.setText("✓" if hecho else str(self.numero))
        self.insignia.setProperty("hecho", hecho)
        _repulir(self.insignia)
        self._texto_resumen = resumen if hecho else ""
        self.resumen.setText("" if self.abierto else self._texto_resumen)


# --- Hilo de escaneo ------------------------------------------------------------------

class Escaneo(QThread):
    progreso = Signal(int, int, str)
    terminado = Signal(object)
    fallo = Signal(str)

    def __init__(self, origen: str, destino: str, filtro: lote.Filtro):
        super().__init__()
        self.origen, self.destino, self.filtro = origen, destino, filtro
        self._cancelar = threading.Event()

    def cancelar(self) -> None:
        self._cancelar.set()

    def run(self) -> None:
        try:
            config = configuracion.cargar()
            informe = lote.procesar_lote(
                self.origen, self.destino, self.filtro, config,
                progreso=lambda h, t, n: self.progreso.emit(h, t, n),
                cancelado=self._cancelar.is_set,
            )
            self.terminado.emit(informe)
        except Exception as e:  # noqa: BLE001 — se muestra en la ventana
            self.fallo.emit(f"{type(e).__name__}: {e}")


# --- Ventana ---------------------------------------------------------------------------

class VentanaPrincipal(QWidget):
    def __init__(self, ajustes: QSettings | None = None):
        super().__init__()
        self.setObjectName("ventana")
        self.setWindowTitle("P.MidiExtractor")
        self.setWindowIcon(R.icono_app())
        self.setWindowFlags(Qt.Window | Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.resize(760, 720)
        self.setMinimumSize(560, 420)

        self.ajustes = ajustes or QSettings("P.P", "P.MidiExtractor")
        self.escaneo: Escaneo | None = None
        self.informe: lote.Informe | None = None
        self.paso2_alcanzado = False
        self.paso3_alcanzado = False

        capa = QVBoxLayout(self)
        capa.setContentsMargins(1, 1, 1, 1)
        capa.setSpacing(0)
        self.barra = BarraTitulo(self)
        capa.addWidget(self.barra)

        desplazable = QScrollArea()
        desplazable.setWidgetResizable(True)
        desplazable.setFrameShape(QFrame.NoFrame)
        desplazable.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        contenido = QWidget()
        contenido.setObjectName("contenido")
        self.capa_pasos = QVBoxLayout(contenido)
        self.capa_pasos.setContentsMargins(24, 20, 24, 24)
        self.capa_pasos.setSpacing(12)
        desplazable.setWidget(contenido)
        capa.addWidget(desplazable, 1)

        self.paso1 = Paso(1, "Carpetas")
        self.paso2 = Paso(2, "Filtro de proyectos")
        self.paso3 = Paso(3, "Exportar e informe")
        for p in (self.paso1, self.paso2, self.paso3):
            self.capa_pasos.addWidget(p)
        self.capa_pasos.addStretch(1)

        self._crear_paso1()
        self._crear_paso2()
        self._crear_paso3()

        self.bordes = [Borde(self, b) for b in Borde.CURSORES]
        self._cargar_ajustes()
        self.paso1.abrir(True)
        self._actualizar()

    # Paso 1 -------------------------------------------------------------------------
    def _crear_paso1(self) -> None:
        self.origen, self.aviso_origen = self._fila_carpeta(
            self.paso1, "Carpeta de proyectos FL", "Elige la carpeta donde guardas tus .flp",
            "Elige la carpeta de proyectos de FL Studio")
        self.destino, _ = self._fila_carpeta(
            self.paso1, "Carpeta de destino (referencias para P.Midi)", "Elige dónde se guardan los MIDI",
            "Elige la carpeta de destino")

    def _fila_carpeta(self, paso: Paso, texto: str, ayuda: str, titulo_dialogo: str):
        bloque = QVBoxLayout()
        bloque.setSpacing(6)
        bloque.addWidget(_etiqueta(texto))
        fila = QHBoxLayout()
        fila.setSpacing(8)
        campo = QLineEdit()
        campo.setObjectName("ruta")
        campo.setPlaceholderText(ayuda)
        boton = _boton_examinar()
        fila.addWidget(campo, 1)
        fila.addWidget(boton)
        bloque.addLayout(fila)
        aviso = _etiqueta("", "aviso")
        aviso.hide()
        bloque.addWidget(aviso)
        paso.capa_cuerpo.addLayout(bloque)

        def examinar():
            inicio = campo.text().strip() or str(Path.home())
            elegida = QFileDialog.getExistingDirectory(self, titulo_dialogo, inicio)
            if elegida:
                campo.setText(str(Path(elegida)))
                self._comprobar_paso1()

        boton.clicked.connect(examinar)
        campo.textChanged.connect(self._actualizar)
        campo.editingFinished.connect(self._comprobar_paso1)
        return campo, aviso

    def paso1_completo(self) -> bool:
        return bool(self.origen.text().strip() and self.destino.text().strip()
                    and Path(self.origen.text().strip()).is_dir())

    def _comprobar_paso1(self) -> None:
        self._actualizar()
        if self.paso1_completo() and not self.paso2_alcanzado:
            self.paso2_alcanzado = True
            self.paso1.abrir(False)
            self.paso2.abrir(True)
            self._actualizar()

    # Paso 2 -------------------------------------------------------------------------
    def _crear_paso2(self) -> None:
        cuerpo = self.paso2.capa_cuerpo

        segmento = QFrame()
        segmento.setObjectName("segmento")
        fila_seg = QHBoxLayout(segmento)
        fila_seg.setContentsMargins(3, 3, 3, 3)
        fila_seg.setSpacing(3)
        self.modo_ultimos = QPushButton("Últimos proyectos")
        self.modo_fechas = QPushButton("Rango de fechas")
        self.grupo_modo = QButtonGroup(self)
        for b in (self.modo_ultimos, self.modo_fechas):
            b.setObjectName("opcionSegmento")
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            self.grupo_modo.addButton(b)
            fila_seg.addWidget(b)
        self.modo_ultimos.setChecked(True)
        fila_modo = QHBoxLayout()
        fila_modo.addWidget(segmento)
        fila_modo.addStretch(1)
        cuerpo.addLayout(fila_modo)

        # Últimos N
        self.bloque_ultimos = QWidget()
        fila = QHBoxLayout(self.bloque_ultimos)
        fila.setContentsMargins(0, 0, 0, 0)
        fila.setSpacing(10)
        fila.addWidget(_etiqueta("Escanear los últimos"))
        self.cantidad = QLineEdit()
        self.cantidad.setPlaceholderText("–")
        self.cantidad.setFixedWidth(64)
        self.cantidad.setAlignment(Qt.AlignCenter)
        self.cantidad.setValidator(QIntValidator(1, 999999, self))
        fila.addWidget(self.cantidad)
        fila.addWidget(_etiqueta("proyectos"))
        self.chips = []
        for valor in ("50", "100"):
            chip = QPushButton(valor)
            chip.setObjectName("chip")
            chip.setCheckable(True)
            chip.setCursor(Qt.PointingHandCursor)
            chip.clicked.connect(lambda _=False, v=valor: self._elegir_cantidad(v))
            self.chips.append(chip)
            fila.addWidget(chip)
        fila.addStretch(1)
        cuerpo.addWidget(self.bloque_ultimos)

        # Rango de fechas
        self.bloque_fechas = QWidget()
        fila = QHBoxLayout(self.bloque_fechas)
        fila.setContentsMargins(0, 0, 0, 0)
        fila.setSpacing(10)
        self.desde = QLineEdit()
        self.hasta = QLineEdit()
        for texto, campo in (("Desde", self.desde), ("Hasta", self.hasta)):
            fila.addWidget(_etiqueta(texto))
            campo.setPlaceholderText("dd/mm/aaaa")
            campo.setFixedWidth(120)
            fila.addWidget(campo)
            campo.textChanged.connect(self._actualizar)
            campo.editingFinished.connect(self._comprobar_paso2)
        fila.addStretch(1)
        cuerpo.addWidget(self.bloque_fechas)
        self.aviso_fechas = _etiqueta("", "aviso")
        self.aviso_fechas.hide()
        cuerpo.addWidget(self.aviso_fechas)

        self.solo_nuevos = QCheckBox("Solo proyectos nuevos (omitir los ya escaneados)")
        self.solo_nuevos.setChecked(True)
        self.solo_nuevos.setCursor(Qt.PointingHandCursor)
        cuerpo.addWidget(self.solo_nuevos)

        self.grupo_modo.buttonClicked.connect(lambda _: self._cambiar_modo())
        self.cantidad.textChanged.connect(self._actualizar)
        self.cantidad.editingFinished.connect(self._comprobar_paso2)
        self.solo_nuevos.toggled.connect(self._actualizar)

    def _cambiar_modo(self) -> None:
        ultimos = self.modo_ultimos.isChecked()
        self.bloque_ultimos.setVisible(ultimos)
        self.bloque_fechas.setVisible(not ultimos)
        self._actualizar()

    def _elegir_cantidad(self, valor: str) -> None:
        self.cantidad.setText(valor)
        self._comprobar_paso2()

    def filtro(self) -> lote.Filtro | None:
        """El filtro elegido, o None si está incompleto."""
        solo_nuevos = self.solo_nuevos.isChecked()
        if self.modo_ultimos.isChecked():
            texto = self.cantidad.text().strip()
            if texto.isdigit() and int(texto) > 0:
                return lote.Filtro(ultimos=int(texto), solo_nuevos=solo_nuevos)
            return None
        d1, d2 = _leer_fecha(self.desde.text()), _leer_fecha(self.hasta.text())
        if d1 and d2 and d1 <= d2:
            return lote.Filtro(desde=d1, hasta=d2, solo_nuevos=solo_nuevos)
        return None

    def _comprobar_paso2(self) -> None:
        self._actualizar()
        if self.paso1_completo() and self.filtro() and not self.paso3_alcanzado:
            self.paso3_alcanzado = True
            self.paso2.abrir(False)
            self.paso3.abrir(True)
            self._actualizar()

    # Paso 3 -------------------------------------------------------------------------
    def _crear_paso3(self) -> None:
        cuerpo = self.paso3.capa_cuerpo
        cuerpo.setSpacing(14)

        self.boton = QPushButton("Escanear y exportar")
        self.boton.setObjectName("botonPrincipal")
        self.boton.setIconSize(QSize(18, 18))
        self.boton.setIcon(R.icono("descargar", "#0e1620", 18, 2.2))
        self.boton.setCursor(Qt.PointingHandCursor)
        self.boton.clicked.connect(self._pulsar_boton)
        cuerpo.addWidget(self.boton)

        self.aviso_general = _etiqueta("", "aviso")
        self.aviso_general.setWordWrap(True)
        self.aviso_general.hide()
        cuerpo.addWidget(self.aviso_general)

        # Progreso
        self.bloque_progreso = QWidget()
        capa = QVBoxLayout(self.bloque_progreso)
        capa.setContentsMargins(0, 0, 0, 0)
        capa.setSpacing(8)
        fila = QHBoxLayout()
        self.texto_progreso = EtiquetaRecortada()
        self.texto_progreso.setObjectName("textoProgreso")
        self.porcentaje = _etiqueta("", "porcentaje")
        fila.addWidget(self.texto_progreso, 1)
        fila.addWidget(self.porcentaje)
        capa.addLayout(fila)
        self.barra_progreso = QProgressBar()
        self.barra_progreso.setTextVisible(False)
        capa.addWidget(self.barra_progreso)
        self.bloque_progreso.hide()
        cuerpo.addWidget(self.bloque_progreso)

        # Informe: cifras 3 × 2
        self.bloque_cifras = QWidget()
        rejilla = QGridLayout(self.bloque_cifras)
        rejilla.setContentsMargins(0, 0, 0, 0)
        rejilla.setSpacing(8)
        self.cifras = {}
        textos = [("leidos", "Proyectos leídos"), ("midis", "MIDI exportados"), ("errores", "Proyectos con error"),
                  ("descartados", "Canales de batería descartados"), ("vacios", "Patrones vacíos omitidos"),
                  ("duplicados", "Duplicados quitados")]
        for i, (clave, texto) in enumerate(textos):
            caja = QFrame()
            caja.setObjectName("cifra")
            c = QVBoxLayout(caja)
            c.setContentsMargins(12, 10, 12, 10)
            c.setSpacing(2)
            numero = _etiqueta("0", "numero")
            pie = EtiquetaRecortada(texto)
            pie.setObjectName("pieCifra")
            c.addWidget(numero)
            c.addWidget(pie)
            rejilla.addWidget(caja, i // 3, i % 3)
            self.cifras[clave] = numero
        for col in range(3):
            rejilla.setColumnStretch(col, 1)
        self.bloque_cifras.hide()
        cuerpo.addWidget(self.bloque_cifras)

        # Informe: lista de proyectos
        self.lista = QFrame()
        self.lista.setObjectName("lista")
        self.capa_lista = QVBoxLayout(self.lista)
        self.capa_lista.setContentsMargins(0, 4, 0, 0)
        self.capa_lista.setSpacing(0)
        self.lista.hide()
        cuerpo.addWidget(self.lista)

    def _pulsar_boton(self) -> None:
        if self.escaneo and self.escaneo.isRunning():
            self.escaneo.cancelar()
            self.boton.setEnabled(False)
            self.boton.setText("Cancelando…")
            return
        self._empezar()

    def _empezar(self) -> None:
        filtro = self.filtro()
        origen, destino = self.origen.text().strip(), self.destino.text().strip()
        if not (self.paso1_completo() and filtro):
            return
        try:
            Path(destino).mkdir(parents=True, exist_ok=True)
        except OSError as e:
            self._mostrar_aviso(f"No se puede usar la carpeta de destino: {e}")
            return
        self._guardar_ajustes()
        self._mostrar_aviso("")
        self.informe = None
        self.paso3.marcar(False)
        self.bloque_cifras.hide()
        self.lista.hide()
        self.bloque_progreso.show()
        self.barra_progreso.setRange(0, 0)  # indeterminada mientras busca los .flp
        self.texto_progreso.setText("Buscando proyectos…")
        self.porcentaje.setText("")
        self._modo_cancelar(True)

        self.escaneo = Escaneo(origen, destino, filtro)
        self.escaneo.progreso.connect(self._al_progresar)
        self.escaneo.terminado.connect(self._al_terminar)
        self.escaneo.fallo.connect(self._al_fallar)
        self.escaneo.start()

    def _modo_cancelar(self, activo: bool) -> None:
        # [REVISAR] Mientras escanea, el botón principal sirve para cancelar
        # (la maqueta no lo muestra).
        self.boton.setText("Cancelar" if activo else "Escanear y exportar")
        self.boton.setIcon(QIcon() if activo else R.icono("descargar", "#0e1620", 18, 2.2))
        self.boton.setProperty("cancelar", activo)
        _repulir(self.boton)
        for w in (self.origen, self.destino, self.cantidad, self.desde, self.hasta, self.solo_nuevos,
                  self.modo_ultimos, self.modo_fechas, *self.chips):
            w.setEnabled(not activo)
        self._actualizar()

    def _al_progresar(self, hechos: int, total: int, nombre: str) -> None:
        self.barra_progreso.setRange(0, max(total, 1))
        self.barra_progreso.setValue(hechos)
        if nombre:
            self.texto_progreso.setText(f"Escaneando {hechos + 1} de {total} · {nombre}")
        porcentaje = round(100 * hechos / total) if total else 100
        self.porcentaje.setText(f"{porcentaje} %")

    def _al_terminar(self, informe: lote.Informe) -> None:
        self.informe = informe
        self._modo_cancelar(False)
        total = len(informe.proyectos)
        self.barra_progreso.setRange(0, 1)
        self.barra_progreso.setValue(1)
        if informe.cancelado:
            self.texto_progreso.setText(f"Cancelado · {total} proyectos procesados")
        elif total == 0:
            self.texto_progreso.setText("No hay proyectos nuevos que escanear" if informe.ya_escaneados
                                        else "No se ha encontrado ningún proyecto")
        else:
            self.texto_progreso.setText(f"Completado · {total} de {total} proyectos")
        self.porcentaje.setText("100 %")
        self._pintar_informe(informe)
        self.paso3.marcar(True, informe.resumen_corto())

    def _al_fallar(self, mensaje: str) -> None:
        self._modo_cancelar(False)
        self.bloque_progreso.hide()
        self._mostrar_aviso(f"El escaneo se ha detenido: {mensaje}")

    def _mostrar_aviso(self, texto: str) -> None:
        self.aviso_general.setText(texto)
        self.aviso_general.setVisible(bool(texto))

    # Informe --------------------------------------------------------------------------
    def _pintar_informe(self, informe: lote.Informe) -> None:
        valores = {"leidos": informe.leidos, "midis": informe.total_midis, "errores": informe.errores,
                   "descartados": informe.total_descartados, "vacios": informe.vacios,
                   "duplicados": informe.duplicados}
        for clave, numero in self.cifras.items():
            numero.setText(str(valores[clave]))
            numero.setProperty("aviso", clave == "errores" and valores[clave] > 0)
            _repulir(numero)
        self.bloque_cifras.show()

        while self.capa_lista.count():
            elemento = self.capa_lista.takeAt(0)
            if elemento.widget():
                elemento.widget().deleteLater()

        for p in informe.proyectos:
            if p.correcto:
                derecha = ", ".join(m.removesuffix(".mid") for m in p.midis)
                if p.escala_detectada:
                    derecha += " · escala detectada"
                self._fila_lista("✓", "ok", p.carpeta, derecha, "gris")
            else:
                self._fila_lista("✕", "mal", p.ruta.name, p.motivo, "mal")
        if not informe.proyectos:
            texto = (f"Los {informe.ya_escaneados} proyectos ya estaban escaneados."
                     if informe.ya_escaneados else "Ningún proyecto coincide con el filtro.")
            self._fila_lista("·", "gris", texto, "", "gris")

        self._pie_lista(informe)
        self.lista.show()

    def _fila_lista(self, marca: str, estilo_marca: str, izquierda: str, derecha: str, estilo_derecha: str) -> None:
        fila = QWidget()
        capa = QHBoxLayout(fila)
        capa.setContentsMargins(12, 7, 12, 7)
        capa.setSpacing(8)
        m = QLabel(marca)
        m.setObjectName(estilo_marca)
        izq = EtiquetaRecortada(izquierda)
        der = EtiquetaRecortada(derecha)
        der.setObjectName(estilo_derecha)
        der.setAlignment(Qt.AlignRight)
        capa.addWidget(m)
        capa.addWidget(izq, 3)
        capa.addWidget(der, 2)
        self.capa_lista.addWidget(fila)

    def _pie_lista(self, informe: lote.Informe) -> None:
        pie = QFrame()
        pie.setObjectName("pieLista")
        capa = QVBoxLayout(pie)
        capa.setContentsMargins(12, 7, 12, 7)
        capa.setSpacing(6)

        fila = QHBoxLayout()
        fila.setSpacing(12)
        nombres = []
        for p in informe.proyectos:
            for d in p.descartados:
                if d.nombre not in nombres:
                    nombres.append(d.nombre)
        resumen = EtiquetaRecortada("Descartados: " + (", ".join(nombres) if nombres else "ninguno"))
        fila.addWidget(resumen, 1)

        detalle = QLabel()
        detalle.setWordWrap(True)
        detalle.setTextInteractionFlags(Qt.TextSelectableByMouse)
        lineas = []
        for p in informe.proyectos:
            for d in p.descartados:
                lineas.append(f"{p.ruta.stem}: {d.nombre} [{d.tipo}] — {d.motivo}")
        detalle.setText("\n".join(lineas))
        detalle.hide()

        if lineas:
            ver = _etiqueta('<a href="#" style="color:#9cc0de; text-decoration:none">Ver lista</a>', "enlace")
            ver.setCursor(Qt.PointingHandCursor)

            def alternar(_=None):
                detalle.setVisible(detalle.isHidden())
                ver.setText(f'<a href="#" style="color:#9cc0de; text-decoration:none">'
                            f'{"Ocultar lista" if detalle.isVisible() else "Ver lista"}</a>')
            ver.linkActivated.connect(alternar)
            fila.addWidget(ver)

        abrir = _etiqueta('<a href="#" style="color:#9cc0de; text-decoration:none">Abrir carpeta de destino</a>',
                          "enlace")
        abrir.setCursor(Qt.PointingHandCursor)
        abrir.linkActivated.connect(lambda _: QDesktopServices.openUrl(QUrl.fromLocalFile(str(informe.destino))))
        fila.addWidget(abrir)
        capa.addLayout(fila)
        capa.addWidget(detalle)
        self.capa_lista.addWidget(pie)

    # Estado general --------------------------------------------------------------------
    def _actualizar(self) -> None:
        origen = self.origen.text().strip()
        hecho1 = self.paso1_completo()
        aviso = bool(origen) and not Path(origen).is_dir()
        self.aviso_origen.setText("Esa carpeta no existe." if aviso else "")
        self.aviso_origen.setVisible(aviso)
        self.origen.setProperty("error", aviso)
        _repulir(self.origen)
        self.paso1.marcar(hecho1, f"{origen}  →  {self.destino.text().strip()}")

        filtro = self.filtro()
        texto = self.cantidad.text().strip()
        for chip in self.chips:
            chip.setChecked(chip.text() == texto)
        malas = []
        if not self.modo_ultimos.isChecked():
            for campo in (self.desde, self.hasta):
                mal = bool(campo.text().strip()) and _leer_fecha(campo.text()) is None
                campo.setProperty("error", mal)
                _repulir(campo)
                if mal:
                    malas.append(campo)
        d1, d2 = _leer_fecha(self.desde.text()), _leer_fecha(self.hasta.text())
        if malas:
            self.aviso_fechas.setText("Escribe la fecha como dd/mm/aaaa.")
        elif not self.modo_ultimos.isChecked() and d1 and d2 and d1 > d2:
            self.aviso_fechas.setText("La fecha «Desde» es posterior a «Hasta».")
        else:
            self.aviso_fechas.setText("")
        self.aviso_fechas.setVisible(bool(self.aviso_fechas.text()) and not self.modo_ultimos.isChecked())
        self.paso2.marcar(filtro is not None, filtro.descripcion() if filtro else "")

        escaneando = bool(self.escaneo and self.escaneo.isRunning())
        self.boton.setEnabled(escaneando or (hecho1 and filtro is not None))

    # Ajustes ------------------------------------------------------------------------------
    def _cargar_ajustes(self) -> None:
        """[REVISAR] Recuerda las carpetas y el filtro de la última vez."""
        self.origen.setText(self.ajustes.value("origen", "", str))
        self.destino.setText(self.ajustes.value("destino", "", str))
        self.cantidad.setText(self.ajustes.value("cantidad", "", str))
        self.desde.setText(self.ajustes.value("desde", "", str))
        self.hasta.setText(self.ajustes.value("hasta", "", str))
        if self.ajustes.value("modo", "ultimos", str) == "fechas":
            self.modo_fechas.setChecked(True)
        self.solo_nuevos.setChecked(self.ajustes.value("solo_nuevos", True, bool))
        self._cambiar_modo()

    def _guardar_ajustes(self) -> None:
        a = self.ajustes
        a.setValue("origen", self.origen.text().strip())
        a.setValue("destino", self.destino.text().strip())
        a.setValue("cantidad", self.cantidad.text().strip())
        a.setValue("desde", self.desde.text().strip())
        a.setValue("hasta", self.hasta.text().strip())
        a.setValue("modo", "ultimos" if self.modo_ultimos.isChecked() else "fechas")
        a.setValue("solo_nuevos", self.solo_nuevos.isChecked())

    # Ventana ------------------------------------------------------------------------------
    def resizeEvent(self, evento) -> None:  # noqa: N802
        super().resizeEvent(evento)
        g, w, h = 5, self.width(), self.height()
        posiciones = {
            Qt.LeftEdge: (0, g, g, h - 2 * g), Qt.RightEdge: (w - g, g, g, h - 2 * g),
            Qt.TopEdge: (g, 0, w - 2 * g, 3), Qt.BottomEdge: (g, h - g, w - 2 * g, g),
            Qt.TopEdge | Qt.LeftEdge: (0, 0, g, g), Qt.TopEdge | Qt.RightEdge: (w - g, 0, g, g),
            Qt.BottomEdge | Qt.LeftEdge: (0, h - g, g, g), Qt.BottomEdge | Qt.RightEdge: (w - g, h - g, g, g),
        }
        for borde in self.bordes:
            borde.setGeometry(*posiciones[borde.bordes])
            borde.raise_()
            borde.setVisible(not self.isMaximized())
        self.barra.maximizar.setText("❐" if self.isMaximized() else "☐")

    def closeEvent(self, evento) -> None:  # noqa: N802
        self._guardar_ajustes()
        if self.escaneo and self.escaneo.isRunning():
            self.escaneo.cancelar()
            self.escaneo.wait(10000)
        super().closeEvent(evento)


def centrar(ventana: QWidget) -> None:
    pantalla = QApplication.primaryScreen()
    if pantalla:
        zona = pantalla.availableGeometry()
        ventana.move(zona.center() - QPoint(ventana.width() // 2, ventana.height() // 2))
