import pytest

import escala as S


@pytest.mark.parametrize("nombre,esperado,limpio", [
    ("Noche fria Cm", "Do menor", "Noche fria"),
    ("Beat C#m 140", "Do# menor", "Beat 140"),
    ("Trap_F# minor", "Fa# menor", "Trap"),
    ("Melodia Am", "La menor", "Melodia"),
    ("Tema - Do menor", "Do menor", "Tema"),
    ("Tema (La m)", "La menor", "Tema"),
    ("Intro Fa# mayor", "Fa# mayor", "Intro"),
    ("Bbm loop", "La# menor", "loop"),
    ("Sib menor final", "La# menor", "final"),
    ("Eb major vibes", "Re# mayor", "vibes"),
    ("song [G maj]", "Sol mayor", "song"),
    ("cancion c minor", "Do menor", "cancion"),
    ("Sol#m - idea", "Sol# menor", "idea"),
    ("Lam", "La menor", "Proyecto"),
    ("Beat 23 Dmin", "Re menor", "Beat 23"),
])
def test_escala_en_nombre(nombre, esperado, limpio):
    escala, resto = S.escala_en_nombre(nombre)
    assert str(escala) == esperado
    assert (resto or "Proyecto") == limpio


@pytest.mark.parametrize("nombre", [
    "Remix 4", "Mi mezcla", "Random", "Simple beat", "Family", "Emily", "La noche",
    "Beat C", "Sin titulo 4", "Dominante", "Cmon", "Domingo", "Mira esto",
])
def test_sin_escala_en_nombre(nombre):
    assert S.escala_en_nombre(nombre) is None


def test_se_usa_la_ultima():
    escala, resto = S.escala_en_nombre("Am idea v2 Cm")
    assert str(escala) == "Do menor"


def _escala_notas(tonica, menor, octava=60):
    pasos = [0, 2, 3, 5, 7, 8, 10] if menor else [0, 2, 4, 5, 7, 9, 11]
    notas = [(octava + tonica + p, 96) for p in pasos]
    notas += [(octava + tonica, 384), (octava + tonica + (3 if menor else 4), 192), (octava + tonica + 7, 192)]
    return notas


@pytest.mark.parametrize("tonica", range(12))
@pytest.mark.parametrize("menor", [False, True])
def test_detectar(tonica, menor):
    assert S.detectar(_escala_notas(tonica, menor)) == S.Escala(tonica, menor)


def test_detectar_pondera_duracion():
    # Mismas notas (relativas de Do mayor / La menor); la duración decide.
    base = [(n, 48) for n in (60, 62, 64, 65, 67, 69, 71)]
    assert S.detectar(base + [(57, 2000), (64, 800), (60, 600)]) == S.Escala(9, True)
    assert S.detectar(base + [(60, 2000), (67, 800), (64, 600)]) == S.Escala(0, False)


def test_detectar_sin_notas():
    assert S.detectar([]) is None


def test_nombre_carpeta():
    assert S.nombre_carpeta("Noche fria", 140.0, S.Escala(0, True)) == "Noche fria - 140 BPM - Do menor"
    assert S.nombre_carpeta("X", 92.5, S.Escala(6, False)) == "X - 93 BPM - Fa# mayor"
    assert S.nombre_carpeta("X", 69.42, None) == "X - 69 BPM"
