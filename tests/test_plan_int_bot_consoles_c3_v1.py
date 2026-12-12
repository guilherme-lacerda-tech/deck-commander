import pytest  # noqa: F401


# --- âncoras dos objetivos (specs/objetivos_produto.json); não editáveis pelo modelo ---

def test_ancora_c1():
    import pytest  # noqa: F401
    import inspect, pathlib, tempfile
    _src = 'from dc import bot_consoles, consoles_estado as ce\n\n\ndef _dump(raiz, nome):\n    d = raiz / "ps4" / nome\n    (d / "sce_sys").mkdir(parents=True)\n    (d / "eboot.bin").write_bytes(b"x")\n    (d / "sce_sys" / "param.sfo").write_bytes(b"x")\n\n\ndef test_estado_e_qualidade(tmp_path):\n    exp, roms = tmp_path / "exp", tmp_path / "roms"\n    (exp / "estado").mkdir(parents=True)\n    (exp / "estado" / "ps4_bb_build").touch()\n    _dump(roms, "Bloodborne [CUSA03173]")\n    (roms / "ps4" / "lixo").mkdir()\n    e = ce.estado(roms, exp)\n    assert e["ps4_build"] == "pronto" and e["jogos_ps4"] == [{"titulo": "Bloodborne", "id": "CUSA03173"}]\n    r = bot_consoles.responder("ps4", ["qualidade", "minimo"], e)\n    ce.aplicar(r["acao"], exp)\n    assert ce.estado(roms, exp)["ps4_nivel"] == "minimo"\n\n\ndef test_build_falhou_mostra_erro(tmp_path):\n    exp = tmp_path / "exp"\n    exp.mkdir()\n    (exp / "preparar.log").write_text("=== x início\\nfoo.cpp:1: fatal error: xbyak.h: No such file\\n"\n                                      "FALHA ps4_bb_build (ver log)\\n", encoding="utf-8")\n    e = ce.estado(tmp_path / "roms", exp)\n    assert e["ps4_build"] == "falhou" and "xbyak" in e["ps4_erro"]\n    assert "falhou" in bot_consoles.responder("ps4", [], e)["texto"]\n'
    _ns = {}
    exec(compile(_src, '<teste existente tests/test_consoles_estado.py>', 'exec'), _ns)
    _f = _ns['test_estado_e_qualidade']
    _f(**{p: pathlib.Path(tempfile.mkdtemp()) for p in inspect.signature(_f).parameters})

def test_ancora_c2():
    import pytest  # noqa: F401
    import inspect, pathlib, tempfile
    _src = 'from dc import bot_consoles, consoles_estado as ce\n\n\ndef _dump(raiz, nome):\n    d = raiz / "ps4" / nome\n    (d / "sce_sys").mkdir(parents=True)\n    (d / "eboot.bin").write_bytes(b"x")\n    (d / "sce_sys" / "param.sfo").write_bytes(b"x")\n\n\ndef test_estado_e_qualidade(tmp_path):\n    exp, roms = tmp_path / "exp", tmp_path / "roms"\n    (exp / "estado").mkdir(parents=True)\n    (exp / "estado" / "ps4_bb_build").touch()\n    _dump(roms, "Bloodborne [CUSA03173]")\n    (roms / "ps4" / "lixo").mkdir()\n    e = ce.estado(roms, exp)\n    assert e["ps4_build"] == "pronto" and e["jogos_ps4"] == [{"titulo": "Bloodborne", "id": "CUSA03173"}]\n    r = bot_consoles.responder("ps4", ["qualidade", "minimo"], e)\n    ce.aplicar(r["acao"], exp)\n    assert ce.estado(roms, exp)["ps4_nivel"] == "minimo"\n\n\ndef test_build_falhou_mostra_erro(tmp_path):\n    exp = tmp_path / "exp"\n    exp.mkdir()\n    (exp / "preparar.log").write_text("=== x início\\nfoo.cpp:1: fatal error: xbyak.h: No such file\\n"\n                                      "FALHA ps4_bb_build (ver log)\\n", encoding="utf-8")\n    e = ce.estado(tmp_path / "roms", exp)\n    assert e["ps4_build"] == "falhou" and "xbyak" in e["ps4_erro"]\n    assert "falhou" in bot_consoles.responder("ps4", [], e)["texto"]\n'
    _ns = {}
    exec(compile(_src, '<teste existente tests/test_consoles_estado.py>', 'exec'), _ns)
    _f = _ns['test_build_falhou_mostra_erro']
    _f(**{p: pathlib.Path(tempfile.mkdtemp()) for p in inspect.signature(_f).parameters})

def test_ancora_c3():
    import pytest  # noqa: F401
    from dc.consoles_estado import responder_comando_console
    r = responder_comando_console('ps4', ['status'], {'ps4_build': 'pronto', 'ps4_erro': 'sem shader', 'ps4_nivel': 'medio'})
    assert r == {'texto': 'PS4: port compilado | Erro: sem shader | Nível: medio', 'acao': None}
    r2 = responder_comando_console('ps4', [], {'ps4_build': 'compilando'})
    assert r2 == {'texto': 'PS4: compilando', 'acao': None}
