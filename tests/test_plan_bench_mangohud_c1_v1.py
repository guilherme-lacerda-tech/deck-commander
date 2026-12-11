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
