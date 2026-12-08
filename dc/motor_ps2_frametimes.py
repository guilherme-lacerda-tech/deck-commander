"""Per-vsync timing, not GPU hardware utilisation."""
import csv,math
from pathlib import Path
from dc import hud_estatisticas,deck_gate_cena
CAMPOS='quadro ms elapsed_ns epoch_ms setores vu_novos tex_hd pipelines'.split()

def ler(path,*,aquecimento=0):
    if type(aquecimento)is not int or aquecimento<0 or Path(path).stat().st_size>64*1024*1024:raise ValueError('limite inválido')
    result=[];previous=None
    with open(path,encoding='utf-8-sig',newline='') as f:
        r=csv.DictReader(f)
        if r.fieldnames!=CAMPOS:raise ValueError('cabeçalho inválido')
        for row in r:
            if len(result)>=216000 or None in row:raise ValueError('limite/colunas inválidas')
            try:
                v={k:float(row[k]) if k=='ms' else int(row[k]) for k in CAMPOS}
            except (ValueError,TypeError,KeyError):raise ValueError('linha inválida') from None
            if not math.isfinite(v['ms']) or v['ms']<=0 or any(v[k]<0 for k in CAMPOS if k!='ms'):raise ValueError('amostra inválida')
            if previous is None and (v['quadro']!=2 or abs(v['elapsed_ns']/1e6-v['ms'])>0.02):raise ValueError('primeiro intervalo ausente')
            if previous is not None and (v['quadro']!=previous['quadro']+1 or v['elapsed_ns']<=previous['elapsed_ns'] or abs((v['elapsed_ns']-previous['elapsed_ns'])/1e6-v['ms'])>0.02):raise ValueError('descontinuidade de quadros')
            if previous is not None and any(v[k]<previous[k] for k in ('setores','vu_novos','tex_hd','pipelines')):raise ValueError('contador reiniciado')
            v.update(fps=1000/v['ms'],frametime=v['ms'],gpu_load=None,cpu_load=None);result.append(v);previous=v
    return [x for x in result if x['quadro']>aquecimento]

def resumir(amostras,metadados):
    s=hud_estatisticas.calcular(amostras);dur=sum(a['ms'] for a in amostras)/1000
    # Mean FPS = total frames / total wall time, not mean of reciprocal intervals.
    s['media_amostras']=s['media'];s['media']=len(amostras)/dur
    m=dict(metadados,duracao_s=dur);gate=deck_gate_cena.avaliar(s,m)
    return dict(estatisticas=s,gate=gate,duracao_s=dur,fonte='intervalo entre vsyncs (não GPU/present físico)',certificado=False)
