from dc import motor_ps2_gpu_csv as m

def test_csv(tmp_path):
    p=tmp_path/'gpu.csv';p.write_text('2026/12/07 01:02:03.123, 90 %, 1024 MiB, 1500 MHz, 50 C\n2026/12/07 01:02:04.123, [Unknown Error], 2048 MiB, 1600 MHz, 55 C\nmal\n')
    r=m.ler(p);assert r['linhas_invalidas']==1 and r['amostras'][1]['gpu_load'] is None
    assert r['amostras'][0]['timestamp']=='2026-12-07T01:02:03.123'
    s=m.resumir(r['amostras']);assert s['gpu_load']['media']==90 and s['gpu_load']['ausentes']==1 and s['mem_mib']['maximo']==2048
    a=m.combinar([dict(fps=60,frametime=16.67)],r['amostras']);assert a['hud']['media']==60 and a['alinhamento_temporal'] is False
