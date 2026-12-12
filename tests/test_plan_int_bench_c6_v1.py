import pytest  # noqa: F401


# --- âncoras dos objetivos (specs/objetivos_produto.json); não editáveis pelo modelo ---

def test_ancora_c1():
    import pytest  # noqa: F401
    import inspect, pathlib, tempfile
    _src = '"""Auto-ajuste: sobe até travar, volta um passo e fixa."""\nfrom types import SimpleNamespace\n\nfrom dc import autotune, quality\n\n\ndef _p(tmp_path):\n    return SimpleNamespace(config=tmp_path / "c", state=tmp_path / "s")\n\n\ndef test_climbs_until_stutter_then_steps_back(tmp_path):\n    p = _p(tmp_path)\n    st = autotune.ensure(p, "ps2-sotc", "ps2")\n    assert st["level"] == 1 and quality.get_override(p, "ps2-sotc") == 1  # começa num OK (abaixo do equilibrado)\n    assert "testando 2x" in autotune.record(p, "ps2-sotc", "ps2", "liso")\n    assert quality.get_override(p, "ps2-sotc") == 2\n    autotune.record(p, "ps2-sotc", "ps2", "liso")\n    assert quality.get_override(p, "ps2-sotc") == 3\n    msg = autotune.record(p, "ps2-sotc", "ps2", "oscilando")  # travada leve em 3x\n    assert "fixado em 2x" in msg and quality.get_override(p, "ps2-sotc") == 2\n    assert autotune.load(p)["ps2-sotc"]["fase"] == "fixo"\n    assert autotune.record(p, "ps2-sotc", "ps2", "liso") is None  # fixo: liso não sobe de novo\n    assert quality.get_override(p, "ps2-sotc") == 2\n    autotune.record(p, "ps2-sotc", "ps2", "travando")  # rede de segurança numa partida real\n    assert quality.get_override(p, "ps2-sotc") == 1\n\n\ndef test_stops_at_max(tmp_path):\n    p = _p(tmp_path)\n    for _ in range(10):\n        autotune.record(p, "psx-x", "psx", "liso")\n    st = autotune.load(p)["psx-x"]\n    assert st["fase"] == "fixo" and st["level"] == autotune.max_level("psx")\n\n\ndef test_manual_freezes(tmp_path):\n    p = _p(tmp_path)\n    autotune.ensure(p, "gc-x", "gc")\n    autotune.set_manual(p, "gc-x", True, "gc")\n    assert autotune.record(p, "gc-x", "gc", "liso") is None\n    autotune.set_manual(p, "gc-x", False, "gc")\n    assert autotune.record(p, "gc-x", "gc", "liso") is not None\n\n\ndef test_unsupported_console_ignored(tmp_path):\n    assert autotune.ensure(_p(tmp_path), "nes-x", "nes") is None\n    assert autotune.record(_p(tmp_path), "nes-x", "nes", "liso") is None\n'
    _ns = {}
    exec(compile(_src, '<teste existente tests/test_autotune.py>', 'exec'), _ns)
    _f = _ns['test_climbs_until_stutter_then_steps_back']
    _f(**{p: pathlib.Path(tempfile.mkdtemp()) for p in inspect.signature(_f).parameters})

def test_ancora_c2():
    import pytest  # noqa: F401
    import inspect, pathlib, tempfile
    _src = '"""Auto-ajuste: sobe até travar, volta um passo e fixa."""\nfrom types import SimpleNamespace\n\nfrom dc import autotune, quality\n\n\ndef _p(tmp_path):\n    return SimpleNamespace(config=tmp_path / "c", state=tmp_path / "s")\n\n\ndef test_climbs_until_stutter_then_steps_back(tmp_path):\n    p = _p(tmp_path)\n    st = autotune.ensure(p, "ps2-sotc", "ps2")\n    assert st["level"] == 1 and quality.get_override(p, "ps2-sotc") == 1  # começa num OK (abaixo do equilibrado)\n    assert "testando 2x" in autotune.record(p, "ps2-sotc", "ps2", "liso")\n    assert quality.get_override(p, "ps2-sotc") == 2\n    autotune.record(p, "ps2-sotc", "ps2", "liso")\n    assert quality.get_override(p, "ps2-sotc") == 3\n    msg = autotune.record(p, "ps2-sotc", "ps2", "oscilando")  # travada leve em 3x\n    assert "fixado em 2x" in msg and quality.get_override(p, "ps2-sotc") == 2\n    assert autotune.load(p)["ps2-sotc"]["fase"] == "fixo"\n    assert autotune.record(p, "ps2-sotc", "ps2", "liso") is None  # fixo: liso não sobe de novo\n    assert quality.get_override(p, "ps2-sotc") == 2\n    autotune.record(p, "ps2-sotc", "ps2", "travando")  # rede de segurança numa partida real\n    assert quality.get_override(p, "ps2-sotc") == 1\n\n\ndef test_stops_at_max(tmp_path):\n    p = _p(tmp_path)\n    for _ in range(10):\n        autotune.record(p, "psx-x", "psx", "liso")\n    st = autotune.load(p)["psx-x"]\n    assert st["fase"] == "fixo" and st["level"] == autotune.max_level("psx")\n\n\ndef test_manual_freezes(tmp_path):\n    p = _p(tmp_path)\n    autotune.ensure(p, "gc-x", "gc")\n    autotune.set_manual(p, "gc-x", True, "gc")\n    assert autotune.record(p, "gc-x", "gc", "liso") is None\n    autotune.set_manual(p, "gc-x", False, "gc")\n    assert autotune.record(p, "gc-x", "gc", "liso") is not None\n\n\ndef test_unsupported_console_ignored(tmp_path):\n    assert autotune.ensure(_p(tmp_path), "nes-x", "nes") is None\n    assert autotune.record(_p(tmp_path), "nes-x", "nes", "liso") is None\n'
    _ns = {}
    exec(compile(_src, '<teste existente tests/test_autotune.py>', 'exec'), _ns)
    _f = _ns['test_stops_at_max']
    _f(**{p: pathlib.Path(tempfile.mkdtemp()) for p in inspect.signature(_f).parameters})

def test_ancora_c3():
    import pytest  # noqa: F401
    import inspect, pathlib, tempfile
    _src = '"""Auto-ajuste: sobe até travar, volta um passo e fixa."""\nfrom types import SimpleNamespace\n\nfrom dc import autotune, quality\n\n\ndef _p(tmp_path):\n    return SimpleNamespace(config=tmp_path / "c", state=tmp_path / "s")\n\n\ndef test_climbs_until_stutter_then_steps_back(tmp_path):\n    p = _p(tmp_path)\n    st = autotune.ensure(p, "ps2-sotc", "ps2")\n    assert st["level"] == 1 and quality.get_override(p, "ps2-sotc") == 1  # começa num OK (abaixo do equilibrado)\n    assert "testando 2x" in autotune.record(p, "ps2-sotc", "ps2", "liso")\n    assert quality.get_override(p, "ps2-sotc") == 2\n    autotune.record(p, "ps2-sotc", "ps2", "liso")\n    assert quality.get_override(p, "ps2-sotc") == 3\n    msg = autotune.record(p, "ps2-sotc", "ps2", "oscilando")  # travada leve em 3x\n    assert "fixado em 2x" in msg and quality.get_override(p, "ps2-sotc") == 2\n    assert autotune.load(p)["ps2-sotc"]["fase"] == "fixo"\n    assert autotune.record(p, "ps2-sotc", "ps2", "liso") is None  # fixo: liso não sobe de novo\n    assert quality.get_override(p, "ps2-sotc") == 2\n    autotune.record(p, "ps2-sotc", "ps2", "travando")  # rede de segurança numa partida real\n    assert quality.get_override(p, "ps2-sotc") == 1\n\n\ndef test_stops_at_max(tmp_path):\n    p = _p(tmp_path)\n    for _ in range(10):\n        autotune.record(p, "psx-x", "psx", "liso")\n    st = autotune.load(p)["psx-x"]\n    assert st["fase"] == "fixo" and st["level"] == autotune.max_level("psx")\n\n\ndef test_manual_freezes(tmp_path):\n    p = _p(tmp_path)\n    autotune.ensure(p, "gc-x", "gc")\n    autotune.set_manual(p, "gc-x", True, "gc")\n    assert autotune.record(p, "gc-x", "gc", "liso") is None\n    autotune.set_manual(p, "gc-x", False, "gc")\n    assert autotune.record(p, "gc-x", "gc", "liso") is not None\n\n\ndef test_unsupported_console_ignored(tmp_path):\n    assert autotune.ensure(_p(tmp_path), "nes-x", "nes") is None\n    assert autotune.record(_p(tmp_path), "nes-x", "nes", "liso") is None\n'
    _ns = {}
    exec(compile(_src, '<teste existente tests/test_autotune.py>', 'exec'), _ns)
    _f = _ns['test_manual_freezes']
    _f(**{p: pathlib.Path(tempfile.mkdtemp()) for p in inspect.signature(_f).parameters})

def test_ancora_c4():
    import pytest  # noqa: F401
    import inspect, pathlib, tempfile
    _src = '"""Auto-ajuste: sobe até travar, volta um passo e fixa."""\nfrom types import SimpleNamespace\n\nfrom dc import autotune, quality\n\n\ndef _p(tmp_path):\n    return SimpleNamespace(config=tmp_path / "c", state=tmp_path / "s")\n\n\ndef test_climbs_until_stutter_then_steps_back(tmp_path):\n    p = _p(tmp_path)\n    st = autotune.ensure(p, "ps2-sotc", "ps2")\n    assert st["level"] == 1 and quality.get_override(p, "ps2-sotc") == 1  # começa num OK (abaixo do equilibrado)\n    assert "testando 2x" in autotune.record(p, "ps2-sotc", "ps2", "liso")\n    assert quality.get_override(p, "ps2-sotc") == 2\n    autotune.record(p, "ps2-sotc", "ps2", "liso")\n    assert quality.get_override(p, "ps2-sotc") == 3\n    msg = autotune.record(p, "ps2-sotc", "ps2", "oscilando")  # travada leve em 3x\n    assert "fixado em 2x" in msg and quality.get_override(p, "ps2-sotc") == 2\n    assert autotune.load(p)["ps2-sotc"]["fase"] == "fixo"\n    assert autotune.record(p, "ps2-sotc", "ps2", "liso") is None  # fixo: liso não sobe de novo\n    assert quality.get_override(p, "ps2-sotc") == 2\n    autotune.record(p, "ps2-sotc", "ps2", "travando")  # rede de segurança numa partida real\n    assert quality.get_override(p, "ps2-sotc") == 1\n\n\ndef test_stops_at_max(tmp_path):\n    p = _p(tmp_path)\n    for _ in range(10):\n        autotune.record(p, "psx-x", "psx", "liso")\n    st = autotune.load(p)["psx-x"]\n    assert st["fase"] == "fixo" and st["level"] == autotune.max_level("psx")\n\n\ndef test_manual_freezes(tmp_path):\n    p = _p(tmp_path)\n    autotune.ensure(p, "gc-x", "gc")\n    autotune.set_manual(p, "gc-x", True, "gc")\n    assert autotune.record(p, "gc-x", "gc", "liso") is None\n    autotune.set_manual(p, "gc-x", False, "gc")\n    assert autotune.record(p, "gc-x", "gc", "liso") is not None\n\n\ndef test_unsupported_console_ignored(tmp_path):\n    assert autotune.ensure(_p(tmp_path), "nes-x", "nes") is None\n    assert autotune.record(_p(tmp_path), "nes-x", "nes", "liso") is None\n'
    _ns = {}
    exec(compile(_src, '<teste existente tests/test_autotune.py>', 'exec'), _ns)
    _f = _ns['test_unsupported_console_ignored']
    _f(**{p: pathlib.Path(tempfile.mkdtemp()) for p in inspect.signature(_f).parameters})

def test_ancora_c5():
    import pytest  # noqa: F401
    from dc.autotune import calibrar_jogo
    tmp = __import__('pathlib').Path(__import__('tempfile').mkdtemp())
    paths = __import__('dc.paths').paths.Paths(tmp)
    with __import__('unittest.mock').mock.patch('dc.bench.launcher_pids', return_value=[]), \
         __import__('unittest.mock').mock.patch('dc.bench.deck_ai_busy', return_value=False), \
         __import__('unittest.mock').mock.patch('dc.bench.calibrate', return_value={'status': 'calibrado', 'nivel': 3}):
        res = calibrar_jogo(paths, 'game1')
        assert res == {'status': 'calibrado', 'nivel': 3}

def test_ancora_c6():
    import pytest  # noqa: F401
    from dc.autotune import calibrar_jogo
    tmp = __import__('pathlib').Path(__import__('tempfile').mkdtemp())
    paths = __import__('dc.paths').paths.Paths(tmp)
    with __import__('unittest.mock').mock.patch('dc.bench.deck_ai_busy', return_value=True):
        res = calibrar_jogo(paths, 'game1')
        assert res is None
