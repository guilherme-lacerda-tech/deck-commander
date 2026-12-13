import pytest  # noqa: F401


# --- âncoras dos objetivos (specs/objetivos_produto.json); não editáveis pelo modelo ---

def test_ancora_c1():
    import pytest  # noqa: F401
    import inspect, pathlib, tempfile
    _src = "import pytest\nfrom dc import deck_gate_cena as m\ndef test_gate():\n s=dict(n=240,media=60,low1=55,p99_ms=18.2);d=dict(deck_fisico=True,cena='navio',build_sha256='a'*64,duracao_s=60)\n assert m.avaliar(s,d)==dict(estado='aprovado_cena',faltam=[])\n assert m.avaliar(dict(s,low1=54),d)==dict(estado='reprovado',faltam=['low1'])\n assert m.avaliar(s,dict(d,deck_fisico=False))['estado']=='inconclusivo'\n"
    _ns = {}
    exec(compile(_src, '<teste existente tests/test_m05_deck_gate_cena.py>', 'exec'), _ns)
    _f = _ns['test_gate']
    _f(**{p: pathlib.Path(tempfile.mkdtemp()) for p in inspect.signature(_f).parameters})

def test_ancora_c2():
    import pytest  # noqa: F401
    from dc.deck_gate_cena import avaliar_gate_cena
    base = {'cena': 'abertura', 'hardware': 'steam-deck', 'config_base': 'padrao', 'stats': {'media': 60.0, 'low1': 50.0, 'p99_ms': 20.0}}
    atual = {'cena': 'abertura', 'hardware': 'steam-deck', 'config_base': 'padrao', 'stats': {'media': 50.0, 'low1': 50.0, 'p99_ms': 20.0}}
    r = avaliar_gate_cena(base, atual)
    assert r['regressao'] is True
    assert r['aprovado'] is False
    assert r['veredito'] == 'reprovado'
    assert r['delta_media'] == -10.0
    assert r['delta_low1'] == 0.0

def test_ancora_c3():
    import pytest  # noqa: F401
    from dc.deck_gate_cena import avaliar_gate_cena
    base = {'cena': 'abertura', 'hardware': 'steam-deck', 'config_base': 'padrao', 'stats': {'media': 60.0, 'low1': 50.0, 'p99_ms': 20.0}}
    atual = {'cena': 'abertura', 'hardware': 'steam-deck', 'config_base': 'padrao', 'stats': {'media': 59.5, 'low1': 49.5, 'p99_ms': 20.2}}
    r = avaliar_gate_cena(base, atual)
    assert r['regressao'] is False
    assert r['aprovado'] is True
    assert r['veredito'] == 'aprovado'
    assert r['delta_media'] == -0.5
    assert r['delta_low1'] == -0.5
    assert abs(r['delta_p99_ms'] - 0.2) < 1e-9
