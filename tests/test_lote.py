import os
import time
from datetime import date, datetime
from pathlib import Path

import pytest

import lote
from tests.flp_sintetico import TIPO_NATIVO, TIPO_SAMPLER, crear_flp


def melodia(canal=0):
    return [(canal, 60 + i, i * 96, 90, 100) for i in range(4)]


def proyecto(ruta: Path, dias_atras: float = 0, canales=None) -> Path:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    crear_flp(ruta, canales=canales or [(TIPO_NATIVO, "Pluck", "Sytrus")], patrones=[("P", melodia())])
    t = time.time() - dias_atras * 86400
    os.utime(ruta, (t, t))
    return ruta


@pytest.fixture
def origen(tmp_path):
    raiz = tmp_path / "Proyectos"
    proyecto(raiz / "Tema A Cm.flp", 1)
    proyecto(raiz / "2025" / "Tema B.flp", 10)
    proyecto(raiz / "2025" / "viejo" / "Tema C.flp", 400)
    proyecto(raiz / "Backup" / "Tema A Cm.flp", 0)
    proyecto(raiz / "Tema A Cm (autosave).flp", 0)
    proyecto(raiz / "Tema B overwritten at 3h12.flp", 0)
    proyecto(raiz / "Beat.flp", 2, canales=[(TIPO_SAMPLER, "Kick", None)])
    (raiz / "notas.txt").write_text("x")
    return raiz


def test_buscar_ignora_copias(origen):
    nombres = sorted(p.name for p in lote.buscar_proyectos(origen))
    assert nombres == ["Beat.flp", "Tema A Cm.flp", "Tema B.flp", "Tema C.flp"]


def test_ultimos_n(origen):
    sel = lote.seleccionar(lote.buscar_proyectos(origen), lote.Filtro(ultimos=2))
    assert [p.name for p in sel] == ["Tema A Cm.flp", "Beat.flp"]


def test_rango_de_fechas(origen):
    hoy = date.today()
    hace = lambda d: date.fromordinal(hoy.toordinal() - d)
    sel = lote.seleccionar(lote.buscar_proyectos(origen), lote.Filtro(desde=hace(15), hasta=hace(2)))
    assert sorted(p.name for p in sel) == ["Beat.flp", "Tema B.flp"]


def test_lote_completo_e_informe(origen, tmp_path):
    destino = tmp_path / "Destino"
    avance = []
    informe = lote.procesar_lote(origen, destino, lote.Filtro(ultimos=10),
                                 progreso=lambda h, t, n: avance.append((h, t, n)))
    assert informe.leidos == 4 and informe.errores == 0
    assert informe.total_midis == 3
    assert informe.total_descartados == 1
    assert avance[0] == (0, 4, "Tema A Cm.flp") and avance[-1] == (4, 4, "")

    carpetas = sorted(p.name for p in destino.iterdir() if p.is_dir())
    assert "Tema A - 140 BPM - Do menor" in carpetas
    assert len(carpetas) == 3                      # Beat no tiene melodía
    assert (destino / "escaneados.json").exists()

    texto = informe.archivo.read_text(encoding="utf-8")
    assert informe.archivo.name.startswith("informe_") and informe.archivo.suffix == ".txt"
    assert "✓ Tema A - 140 BPM - Do menor" in texto
    assert "✕ Beat.flp — Sin canales melódicos válidos" in texto
    assert "Kick [Sampler]" in texto
    assert "(escala detectada)" in texto


def test_solo_nuevos(origen, tmp_path):
    destino = tmp_path / "Destino"
    lote.procesar_lote(origen, destino, lote.Filtro(ultimos=10))
    segundo = lote.procesar_lote(origen, destino, lote.Filtro(ultimos=10))
    assert segundo.proyectos == [] and segundo.ya_escaneados == 4

    # Un proyecto modificado vuelve a contar como nuevo y reemplaza su carpeta.
    ruta = origen / "Tema A Cm.flp"
    crear_flp(ruta, bpm=90, canales=[(TIPO_NATIVO, "Pad", "Serum")], patrones=[("P", melodia())])
    tercero = lote.procesar_lote(origen, destino, lote.Filtro(ultimos=10))
    assert [p.ruta.name for p in tercero.proyectos] == ["Tema A Cm.flp"]
    assert not (destino / "Tema A - 140 BPM - Do menor").exists()
    assert sorted(x.name for x in (destino / "Tema A - 90 BPM - Do menor").iterdir()) == ["Pad 1.mid"]

    # Sin "solo nuevos" se procesa todo otra vez, sin duplicar carpetas.
    cuarto = lote.procesar_lote(origen, destino, lote.Filtro(ultimos=10, solo_nuevos=False))
    assert len(cuarto.proyectos) == 4
    assert len([p for p in destino.iterdir() if p.is_dir()]) == 3


def test_error_no_para_el_lote(origen, tmp_path):
    (origen / "Roto.flp").write_bytes(b"basura")
    informe = lote.procesar_lote(origen, tmp_path / "D", lote.Filtro(ultimos=10))
    assert informe.errores == 1 and informe.leidos == 4
    roto = next(p for p in informe.proyectos if p.ruta.name == "Roto.flp")
    assert roto.motivo.startswith("No se pudo leer el archivo")
    # El roto no se apunta como escaneado: se reintenta la próxima vez.
    otra = lote.procesar_lote(origen, tmp_path / "D", lote.Filtro(ultimos=10))
    assert [p.ruta.name for p in otra.proyectos] == ["Roto.flp"]


def test_mismo_nombre_en_dos_carpetas(tmp_path):
    raiz = tmp_path / "P"
    proyecto(raiz / "a" / "Idea Am.flp", 1)
    proyecto(raiz / "b" / "Idea Am.flp", 2)
    lote.procesar_lote(raiz, tmp_path / "D", lote.Filtro(ultimos=10))
    assert sorted(p.name for p in (tmp_path / "D").iterdir() if p.is_dir()) == [
        "Idea - 140 BPM - La menor", "Idea - 140 BPM - La menor (2)"]


def test_cancelar(origen, tmp_path):
    informe = lote.procesar_lote(origen, tmp_path / "D", lote.Filtro(ultimos=10), cancelado=lambda: True)
    assert informe.cancelado and informe.proyectos == []


def test_consola(origen, tmp_path, capsys):
    assert lote.main([str(origen), str(tmp_path / "D"), "--ultimos", "50"]) == 0
    salida = capsys.readouterr().out
    assert "Escaneando 1 de 4" in salida and "Informe guardado en" in salida
