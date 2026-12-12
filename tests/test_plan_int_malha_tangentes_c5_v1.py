import pytest  # noqa: F401


# --- âncoras dos objetivos (specs/objetivos_produto.json); não editáveis pelo modelo ---

def test_ancora_c1():
    import pytest  # noqa: F401
    import inspect, pathlib, tempfile
    _src = "import pytest\nfrom dc import fabrica as m\nimport json\nfrom dc import fabrica_inspecao,fabrica_plano\ndef test_plano_e2e(tmp_path,monkeypatch,capsys):\n p=tmp_path/'acervo_estado.json';p.write_text(json.dumps(dict(jogos=[dict(jogo='X',plataforma='PS4',arquivos=[dict(caminho='b.pkg',formatos=['ps4_pkg'])])])));original=fabrica_plano.planejar;monkeypatch.setattr(fabrica_plano,'planejar',lambda a:original(a,identificar=lambda x:[],disponivel=lambda x:True));assert m.main(['plano','X','--acervo',str(p)])==0;r=json.loads(capsys.readouterr().out);assert r['politica']=='preservar_otimizar_60fps' and r['arquivos'][0]['ferramentas']==['dc.ps4_pkg_resumo']\ndef test_inspecao(monkeypatch,capsys):\n monkeypatch.setattr(fabrica_inspecao,'inspecionar',lambda p:dict(codigo=3,resultado={'erro':'pendente'}));assert m.main(['inspecionar','x'])==3;assert json.loads(capsys.readouterr().out)=={'erro':'pendente'}\ndef test_report(tmp_path):\n f,q,d=tmp_path/'f',tmp_path/'q',tmp_path/'r.html';f.write_text('[]');assert m.main(['relatorio','--fila',str(f),'--metricas',str(q),'--destino',str(d)])==0 and d.exists();assert m.main(['plano','X','--acervo',str(q)])==2\n"
    _ns = {}
    exec(compile(_src, '<teste existente tests/test_m04_fabrica.py>', 'exec'), _ns)
    _f = _ns['test_report']
    _f(**{p: pathlib.Path(tempfile.mkdtemp()) for p in inspect.signature(_f).parameters})

def test_ancora_c2():
    import pytest  # noqa: F401
    import inspect, pathlib, tempfile
    _src = 'import pytest\nfrom dc import fabrica_inspecao as m\nimport json\ndef test_ok():\n def fake(a):assert a==[\'a.iso\',\'--json\'];print(json.dumps({\'leitor\':\'ps3_disco\',\'resumo\':{\'volume\':\'PS3VOLUME\'}}));return 0\n assert m.inspecionar(\'a.iso\',executar=fake)==dict(codigo=0,resultado=dict(leitor=\'ps3_disco\',resumo={\'volume\':\'PS3VOLUME\'}))\ndef test_erro():\n def fake(a):print(\'{"erro":"não disponível"}\');return 3\n assert m.inspecionar(\'a\',executar=fake)[\'codigo\']==3\ndef test_ruim():\n def fake(a):print(\'não json\');return 0\n with pytest.raises(ValueError):m.inspecionar(\'a\',executar=fake)\n'
    _ns = {}
    exec(compile(_src, '<teste existente tests/test_m04_fabrica_inspecao.py>', 'exec'), _ns)
    _f = _ns['test_ok']
    _f(**{p: pathlib.Path(tempfile.mkdtemp()) for p in inspect.signature(_f).parameters})

def test_ancora_c3():
    import pytest  # noqa: F401
    import inspect, pathlib, tempfile
    _src = 'import pytest\nfrom dc import fabrica_inspecao as m\nimport json\ndef test_ok():\n def fake(a):assert a==[\'a.iso\',\'--json\'];print(json.dumps({\'leitor\':\'ps3_disco\',\'resumo\':{\'volume\':\'PS3VOLUME\'}}));return 0\n assert m.inspecionar(\'a.iso\',executar=fake)==dict(codigo=0,resultado=dict(leitor=\'ps3_disco\',resumo={\'volume\':\'PS3VOLUME\'}))\ndef test_erro():\n def fake(a):print(\'{"erro":"não disponível"}\');return 3\n assert m.inspecionar(\'a\',executar=fake)[\'codigo\']==3\ndef test_ruim():\n def fake(a):print(\'não json\');return 0\n with pytest.raises(ValueError):m.inspecionar(\'a\',executar=fake)\n'
    _ns = {}
    exec(compile(_src, '<teste existente tests/test_m04_fabrica_inspecao.py>', 'exec'), _ns)
    _f = _ns['test_erro']
    _f(**{p: pathlib.Path(tempfile.mkdtemp()) for p in inspect.signature(_f).parameters})

def test_ancora_c4():
    import pytest  # noqa: F401
    import inspect, pathlib, tempfile
    _src = 'import pytest\nfrom dc import fabrica_inspecao as m\nimport json\ndef test_ok():\n def fake(a):assert a==[\'a.iso\',\'--json\'];print(json.dumps({\'leitor\':\'ps3_disco\',\'resumo\':{\'volume\':\'PS3VOLUME\'}}));return 0\n assert m.inspecionar(\'a.iso\',executar=fake)==dict(codigo=0,resultado=dict(leitor=\'ps3_disco\',resumo={\'volume\':\'PS3VOLUME\'}))\ndef test_erro():\n def fake(a):print(\'{"erro":"não disponível"}\');return 3\n assert m.inspecionar(\'a\',executar=fake)[\'codigo\']==3\ndef test_ruim():\n def fake(a):print(\'não json\');return 0\n with pytest.raises(ValueError):m.inspecionar(\'a\',executar=fake)\n'
    _ns = {}
    exec(compile(_src, '<teste existente tests/test_m04_fabrica_inspecao.py>', 'exec'), _ns)
    _f = _ns['test_ruim']
    _f(**{p: pathlib.Path(tempfile.mkdtemp()) for p in inspect.signature(_f).parameters})

def test_ancora_c5():
    import pytest  # noqa: F401
    from dc.fabrica_inspecao import inspecionar_tangentes
    mesh = {"vertices": [(0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0)], "faces": [(0, 1, 2)]}
    uvs = [(0.0, 0.0), (1.0, 0.0), (0.0, 1.0)]
    out = inspecionar_tangentes(mesh, uvs)
    assert out["total"] == 3 and out["validas"] == 3 and out["degeneradas"] == 0 and out["handedness_negativa"] == 0
    tang = [tuple(round(float(x), 6) for x in t) for t in out["tangents"]]
    assert tang == [(1.0, 0.0, 0.0, 1)] * 3
