from pathlib import Path

import mido
import pytest

import configuracion
import exportador_midi as E
import lector_flp as L
from tests.flp_sintetico import TIPO_NATIVO, TIPO_SAMPLER, crear_flp


@pytest.fixture(scope="module")
def config():
    return configuracion.cargar()


def notas(canal, base=60, n=4, desplazamiento=0, vel=100):
    return [(canal, base + i, desplazamiento + i * 96, 90, vel) for i in range(n)]


def leer_notas(ruta: Path):
    """(tono, inicio, fin, velocidad) en ticks absolutos."""
    midi = mido.MidiFile(ruta)
    t, abiertas, salida = 0, {}, []
    for msg in midi.tracks[0]:
        t += msg.time
        if msg.type == "note_on" and msg.velocity > 0:
            abiertas[msg.note] = (t, msg.velocity)
        elif msg.type in ("note_off", "note_on"):
            ini, vel = abiertas.pop(msg.note)
            salida.append((msg.note, ini, t, vel))
    return midi, sorted(salida, key=lambda x: (x[1], x[0]))


def test_exportacion_completa(tmp_path, config):
    ruta = crear_flp(
        tmp_path / "Tema.flp", bpm=128, ppq=96,
        canales=[
            (TIPO_NATIVO, "Pluck", "Sytrus"),       # 0 melódico
            (TIPO_SAMPLER, "Kick", None),           # 1 batería
            (TIPO_NATIVO, "Pad", "Serum"),          # 2 melódico
        ],
        patrones=[
            ("A", notas(0) + notas(1) + notas(2, base=48)),
            ("B", notas(0, base=72) + notas(2, n=2)),     # Pad con 2 notas → vacío
            ("C", notas(0, vel=50)),                       # mismo que A (solo cambia la velocidad) → duplicado
        ],
    )
    resultado, carpeta = E.exportar_proyecto(ruta, tmp_path / "salida", config)

    assert carpeta == tmp_path / "salida" / f"Tema - 128 BPM - {resultado.escala}"
    assert resultado.escala_detectada
    assert [m.archivo for m in resultado.midis] == ["Pluck 1.mid", "Pluck 2.mid", "Pad 1.mid"]
    assert sorted(p.name for p in carpeta.iterdir()) == ["Pad 1.mid", "Pluck 1.mid", "Pluck 2.mid"]
    assert [d.nombre for d in resultado.descartados] == ["Kick"]
    assert resultado.vacios == 1
    assert resultado.duplicados == 1

    midi, leidas = leer_notas(carpeta / "Pluck 1.mid")
    assert midi.ticks_per_beat == 96
    tempo = next(m.tempo for m in midi.tracks[0] if m.type == "set_tempo")
    assert round(mido.tempo2bpm(tempo)) == 128
    assert leidas == [(60 + i, i * 96, i * 96 + 90, E.velocidad_midi(100)) for i in range(4)]


def test_sin_cuantizar_y_desde_cero(tmp_path, config):
    """Posiciones y duraciones tal cual, relativas al inicio del patrón."""
    raras = [(0, 60, 7, 41, 33), (0, 62, 101, 13, 128), (0, 65, 250, 3, 1)]
    ruta = crear_flp(tmp_path / "x.flp", canales=[(TIPO_NATIVO, "Lead", "Serum")], patrones=[("P", raras)])
    _, carpeta = E.exportar_proyecto(ruta, tmp_path, config)
    _, leidas = leer_notas(carpeta / "Lead 1.mid")
    assert leidas == [(60, 7, 48, E.velocidad_midi(33)), (62, 101, 114, 127), (65, 250, 253, 1)]


def test_sin_melodia_no_crea_carpeta(tmp_path, config):
    ruta = crear_flp(tmp_path / "Beat.flp", canales=[(TIPO_SAMPLER, "Snare", None)], patrones=[("P", notas(0))])
    resultado, carpeta = E.exportar_proyecto(ruta, tmp_path / "salida", config)
    assert carpeta is None
    assert not (tmp_path / "salida").exists()
    assert resultado.descartados[0].nombre == "Snare"


def test_canales_con_mismo_nombre_no_se_pisan(tmp_path, config):
    ruta = crear_flp(
        tmp_path / "x.flp",
        canales=[(TIPO_NATIVO, "Pluck", "Sytrus"), (TIPO_NATIVO, "pluck", "Serum")],
        patrones=[("P", notas(0) + notas(1, base=40))],
    )
    resultado, _ = E.exportar_proyecto(ruta, tmp_path, config)
    assert [m.archivo for m in resultado.midis] == ["Pluck 1.mid", "pluck 2.mid"]


def test_canal_sin_nombre_usa_plugin(tmp_path, config):
    ruta = crear_flp(tmp_path / "x.flp", canales=[(TIPO_NATIVO, "", "Sytrus")], patrones=[("P", notas(0))])
    resultado, _ = E.exportar_proyecto(ruta, tmp_path, config)
    assert resultado.midis[0].archivo == "Sytrus 1.mid"


def test_notas_de_step_sequencer():
    nota = L.Nota(60, 0, 0, 100)
    assert E.duracion_nota(nota, 96) == 24


@pytest.mark.parametrize("fl,midi", [(0, 1), (1, 1), (64, 64), (100, 100), (127, 127), (128, 127)])
def test_velocidad(fl, midi):
    assert E.velocidad_midi(fl) == midi


def test_limpiar_nombre():
    assert E.limpiar_nombre('Lead: "A/B" <v2>?*|') == "Lead AB v2"
    assert E.limpiar_nombre("Pad. ") == "Pad"


def test_huella_ignora_velocidad_y_orden():
    a = [L.Nota(60, 0, 10, 100), L.Nota(62, 10, 10, 100)]
    b = [L.Nota(62, 10, 10, 20), L.Nota(60, 0, 10, 50)]
    assert E.huella(a) == E.huella(b)
    assert E.huella(a) != E.huella([L.Nota(60, 0, 11, 100), L.Nota(62, 10, 10, 100)])


def test_escala_del_nombre_y_carpeta(tmp_path, config):
    ruta = crear_flp(tmp_path / "Noche fria Cm.flp", bpm=139.6,
                     canales=[(TIPO_NATIVO, "Pluck", "Sytrus")], patrones=[("P", notas(0, base=62))])
    resultado, carpeta = E.exportar_proyecto(ruta, tmp_path / "salida", config)
    assert carpeta.name == "Noche fria - 140 BPM - Do menor"
    assert not resultado.escala_detectada


def test_escala_detectada(tmp_path, config):
    la_menor = [(0, t, i * 96, 96 if t != 57 else 400, 100) for i, t in enumerate([57, 59, 60, 62, 64, 65, 67, 57, 64])]
    ruta = crear_flp(tmp_path / "Beat 23.flp", bpm=150,
                     canales=[(TIPO_NATIVO, "Sinte", "Serum")], patrones=[("P", la_menor)])
    resultado, carpeta = E.exportar_proyecto(ruta, tmp_path / "salida", config)
    assert carpeta.name == "Beat 23 - 150 BPM - La menor"
    assert resultado.escala_detectada
