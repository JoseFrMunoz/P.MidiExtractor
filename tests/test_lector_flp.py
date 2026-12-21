from pathlib import Path

import pytest

import lector_flp as L
from tests.flp_sintetico import (
    TIPO_AUTOMATIZACION, TIPO_INSTRUMENTO, TIPO_LAYER, TIPO_NATIVO, TIPO_SAMPLER,
    crear_flp,
)


@pytest.fixture
def proyecto(tmp_path: Path) -> L.Proyecto:
    ruta = crear_flp(
        tmp_path / "Prueba Cm.flp",
        bpm=142.5,
        canales=[
            (TIPO_NATIVO, "Pluck", "3x Osc"),
            (TIPO_SAMPLER, "Kick", None),
            (TIPO_INSTRUMENTO, "Vocal chop", ""),
            (TIPO_LAYER, "Capa", None),
            (TIPO_AUTOMATIZACION, "Filtro", None),
        ],
        patrones=[
            ("Intro", [(0, 60, 0, 96, 100), (0, 63, 96, 48, 80), (1, 60, 0, 0, 100)]),
            ("Vacío", []),
        ],
    )
    return L.leer_proyecto(ruta)


def test_cabecera(proyecto):
    assert proyecto.nombre == "Prueba Cm"
    assert proyecto.ppq == 96
    assert proyecto.bpm == pytest.approx(142.5)
    assert proyecto.version_fl.startswith("20.8.4")
    assert proyecto.avisos == []


def test_tipos_de_canal(proyecto):
    tipos = {c.nombre: (c.tipo, c.plugin) for c in proyecto.canales}
    assert tipos == {
        "Pluck": (L.TIPO_PLUGIN, "3x Osc"),
        "Kick": (L.TIPO_SAMPLER, None),
        "Vocal chop": (L.TIPO_AUDIO_CLIP, None),
        "Capa": (L.TIPO_LAYER, None),
        "Filtro": (L.TIPO_AUTOMATIZACION, None),
    }


def test_notas_separadas_por_canal(proyecto):
    intro = proyecto.patrones[0]
    assert intro.nombre == "Intro"
    assert intro.total_notas == 3
    pluck = intro.notas_por_canal[0]
    assert [(n.tono, n.posicion, n.duracion, n.velocidad) for n in pluck] == [
        (60, 0, 96, 100), (63, 96, 48, 80),
    ]
    assert len(intro.notas_por_canal[1]) == 1


def test_patron_vacio(proyecto):
    assert proyecto.patrones[1].total_notas == 0


def test_archivo_corrupto(tmp_path):
    ruta = tmp_path / "roto.flp"
    ruta.write_bytes(b"esto no es un flp")
    with pytest.raises(L.ErrorLectura):
        L.leer_proyecto(ruta)


def test_consola_sigue_tras_error(tmp_path, capsys):
    (tmp_path / "roto.flp").write_bytes(b"nada")
    crear_flp(tmp_path / "bueno.flp", canales=[(TIPO_NATIVO, "Pad", "Sytrus")])
    assert L.main([str(tmp_path)]) == 1
    salida = capsys.readouterr().out
    assert "bueno.flp" in salida and "No se pudo leer" in salida
    assert "Leídos: 1 de 2" in salida
