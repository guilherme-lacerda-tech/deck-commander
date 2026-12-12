import pytest  # noqa: F401


# --- âncoras dos objetivos (specs/objetivos_produto.json); não editáveis pelo modelo ---

def test_ancora_c1():
    import pytest  # noqa: F401
    from dc.medicao.mangohud_csv import resumir
    def csv(fts, passo_s, cols='fps,frametime,cpu_load,cpu_temp,gpu_temp,elapsed'):
        linhas = ['os,cpu,gpu', 'Linux,zen2,rdna2', cols]
        for i, ft in enumerate(fts):
            v = {'fps': round(1000 / ft, 1), 'frametime': ft, 'cpu_load': 50, 'cpu_temp': 80 if i == 5 else 70, 'gpu_temp': 60, 'elapsed': int(i * passo_s * 1e9)}
            linhas.append(','.join(str(v[c]) for c in cols.split(',')))
        return '\n'.join(linhas) + '\n'
    r = resumir(csv([16.0] * 197 + [40.0] * 3, 0.5))
    assert r['amostras'] == 200 and r['valido'] is True and r['motivo'] == ''
    r2 = resumir(csv([16.0] * 197 + [40.0] * 3, 0.5, 'elapsed,gpu_temp,cpu_temp,cpu_load,frametime,fps'))
    assert r2['amostras'] == 200

def test_ancora_c2():
    import pytest  # noqa: F401
    from dc.medicao.mangohud_csv import resumir
    def csv(fts):
        return 'os\nLinux\nfps,frametime,cpu_temp,gpu_temp,elapsed\n' + ''.join(f'{1000/ft},{ft},70,60,{int(i*5e8)}\n' for i, ft in enumerate(fts))
    r = resumir(csv([16.0] * 197 + [40.0] * 3))
    assert r['fps_medio'] == 61.94 and r['frametime_p99_ms'] == 40.0 and r['low_1pct'] == 25.0

def test_ancora_c3():
    import pytest  # noqa: F401
    from dc.medicao.mangohud_csv import resumir
    def csv(n, passo):
        return 'os\nLinux\nfps,frametime,cpu_temp,gpu_temp,elapsed\n' + ''.join(f'60,16.0,70,60,{int(i*passo*1e9)}\n' for i in range(n))
    r = resumir(csv(200, 0.5))
    assert r['duracao_s'] == 99.5 and r['valido'] is True
    r = resumir(csv(150, 0.1))
    assert r['valido'] is False and r['motivo']
    r = resumir(csv(50, 2.0))
    assert r['valido'] is False and r['motivo']

def test_ancora_c4():
    import pytest  # noqa: F401
    from dc.medicao.mangohud_csv import resumir
    t = 'os\nLinux\nfps,frametime,cpu_temp,elapsed\n' + ''.join(f'60,16.0,{70+i%3},{int(i*5e8)}\n' for i in range(200))
    r = resumir(t)
    assert r['cpu_temp_max'] == 72 and r['gpu_temp_max'] is None
    with pytest.raises(ValueError):
        resumir('os,cpu\nLinux,x\n')
