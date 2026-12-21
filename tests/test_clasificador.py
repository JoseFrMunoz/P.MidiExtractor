import pytest

import clasificador as C
import configuracion
import lector_flp as L


@pytest.fixture(scope="module")
def config():
    return configuracion.cargar()


def canal(nombre, tipo, plugin=None):
    return L.Canal(0, nombre, tipo, plugin)


@pytest.mark.parametrize("nombre,tipo,plugin,esperado", [
    # 1. Nombre de batería → fuera, aunque sea un plugin.
    ("Kick", L.TIPO_PLUGIN, "Fruit Kick", False),
    ("808 Glide", L.TIPO_PLUGIN, "Serum", False),
    ("HiHat Roll", L.TIPO_SAMPLER, None, False),
    ("Open Hat", L.TIPO_SAMPLER, None, False),
    ("SNARE 2", L.TIPO_SAMPLER, None, False),
    ("Kick2", L.TIPO_SAMPLER, None, False),
    ("Percussion", L.TIPO_SAMPLER, None, False),
    ("Rimshot", L.TIPO_SAMPLER, None, False),
    # 2. Nombre melódico → dentro, aunque sea un sample.
    ("Guitarra Sample", L.TIPO_SAMPLER, None, True),
    ("Vox Chop", L.TIPO_AUDIO_CLIP, None, True),
    ("Piano", L.TIPO_SAMPLER, None, True),
    ("Sintetizador", L.TIPO_SAMPLER, None, True),
    # 3. El nombre no aclara: plugin → melódico; sample → batería.
    ("Serum", L.TIPO_PLUGIN, "Serum", True),
    ("Custom", L.TIPO_PLUGIN, "Sylenth1", True),       # "tom" no cuenta dentro de "Custom"
    ("Sample 3", L.TIPO_SAMPLER, None, False),
    ("Audio", L.TIPO_AUDIO_CLIP, None, False),
    # 4. Layer y automatización nunca.
    ("Pad Layer", L.TIPO_LAYER, None, False),
    ("Lead cutoff", L.TIPO_AUTOMATIZACION, None, False),
])
def test_clasificar(config, nombre, tipo, plugin, esperado):
    assert C.clasificar(canal(nombre, tipo, plugin), config).melodico is esperado


def test_sin_nombre_usa_plugin(config):
    assert C.clasificar(canal("", L.TIPO_PLUGIN, "FPC"), config).melodico is True
    assert C.clasificar(canal("", L.TIPO_PLUGIN, "Kick"), config).melodico is False


def test_listas_configurables(tmp_path):
    ruta = tmp_path / "config.json"
    ruta.write_text('{"palabras_bateria": ["blip"], "palabras_melodia": [], "minimo_notas": 5}', encoding="utf-8")
    cfg = configuracion.cargar(ruta)
    assert cfg.minimo_notas == 5
    assert C.clasificar(canal("Blip", L.TIPO_PLUGIN, "Serum"), cfg).melodico is False
    assert C.clasificar(canal("Kick", L.TIPO_PLUGIN, "Serum"), cfg).melodico is True


def test_config_por_defecto_si_falta(tmp_path):
    ruta = tmp_path / "config.json"
    cfg = configuracion.cargar(ruta)
    assert cfg.minimo_notas == 3 and "kick" in cfg.palabras_bateria
    assert ruta.exists()  # se crea para poder editarla


def test_config_rota(tmp_path):
    ruta = tmp_path / "config.json"
    ruta.write_text("{ esto no es json", encoding="utf-8")
    with pytest.raises(configuracion.ErrorConfiguracion):
        configuracion.cargar(ruta)


def test_config_json_coincide_con_defecto():
    import json
    from pathlib import Path
    datos = json.loads((Path(configuracion.__file__).parent / "config.json").read_text(encoding="utf-8"))
    assert datos == configuracion.POR_DEFECTO
