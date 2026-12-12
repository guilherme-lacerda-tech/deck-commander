import pytest  # noqa: F401


# --- âncoras dos objetivos (specs/objetivos_produto.json); não editáveis pelo modelo ---

def test_ancora_c1():
    import pytest  # noqa: F401
    import inspect, pathlib, tempfile
    _src = "import pytest\nfrom dc import deck_comparar_cena as m\ndef test_diff():\n a=dict(cena='navio',hardware='deck',config_base='15W',stats=dict(media=60,low1=55,p99_ms=18));b=dict(a,stats=dict(media=65,low1=50,p99_ms=17))\n assert m.comparar(a,b)==dict(delta_media=5,delta_low1=-5,delta_p99_ms=-1,regressao=True)\n with pytest.raises(ValueError):m.comparar(a,dict(b,cena='menu'))\n"
    _ns = {}
    exec(compile(_src, '<teste existente tests/test_m05_deck_comparar_cena.py>', 'exec'), _ns)
    _f = _ns['test_diff']
    _f(**{p: pathlib.Path(tempfile.mkdtemp()) for p in inspect.signature(_f).parameters})

def test_ancora_c2():
    import pytest  # noqa: F401
    from dc.deck_comparar_cena import comparar_cena
    port = {'escala': 2, 'fps_medio': 59.6, 'low_1pct': 53.5, 'duracao_s': 120.0, 'cena': 'abertura'}; emulador = {'escala': 2, 'fps_medio': 60.0, 'low_1pct': 55.0, 'duracao_s': 120.0, 'cena': 'abertura'}; resultado = comparar_cena(port, emulador); assert resultado['veredito'] == 'aprovado', resultado; assert resultado['motivos'] == [], resultado

def test_ancora_c3():
    import pytest  # noqa: F401
    from dc.deck_comparar_cena import comparar_cena
    port = {'escala': 2, 'fps_medio': 59.4, 'low_1pct': 55.0, 'duracao_s': 120.0, 'cena': 'abertura'}; emulador = {'escala': 2, 'fps_medio': 60.0, 'low_1pct': 55.0, 'duracao_s': 120.0, 'cena': 'abertura'}; resultado = comparar_cena(port, emulador); assert resultado['veredito'] == 'reprovado', resultado; assert any('FPS' in m for m in resultado['motivos']), resultado
