import pytest  # noqa: F401


# --- âncoras dos objetivos (specs/objetivos_produto.json); não editáveis pelo modelo ---

def test_ancora_c1():
    import pytest  # noqa: F401
    import inspect, pathlib, tempfile
    _src = "import pytest\nfrom dc import handler_gs as m\nimport os\ndef test_gs():\n    p=dict(plataforma='ps2',serial='SCUS_973.99',gs='pcsx2',escala=2,texturas='/tmp/t'); before=dict(os.environ);assert m.variaveis(p)==dict(PS2_GS='pcsx2',PS2_SCALE='2',PS2_PCSX2GS_SERIAL='SCUS-97399',PS2_PCSX2GS_TEX='/tmp/t');assert dict(os.environ)==before\n    p['escala']=None\n    with pytest.raises(ValueError):m.variaveis(p)\n"
    _ns = {}
    exec(compile(_src, '<teste existente tests/test_m06_handler_gs.py>', 'exec'), _ns)
    _f = _ns['test_gs']
    _f(**{p: pathlib.Path(tempfile.mkdtemp()) for p in inspect.signature(_f).parameters})

def test_ancora_c2():
    import pytest  # noqa: F401
    from dc.handler_gs import extrair_pixels_lineares
    from dc.handler_gs import extrair_pixels_lineares

    dados_entrada = bytes([(i * 7) % 256 for i in range(128)])
    pixels_lineares = extrair_pixels_lineares(dados_entrada, 16, 16, "PSMT4")
    assert len(pixels_lineares) == 256
    assert isinstance(pixels_lineares, bytes)
