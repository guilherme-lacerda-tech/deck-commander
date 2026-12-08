"""Compare three independent observations, with immutable provenance."""
import re,statistics,math

def comparar(runs):
    if not isinstance(runs,list) or len(runs)!=3:raise ValueError('três execuções necessárias')
    keys=('jogo','cena','elf_sha256','build_sha256','revisao','state_sha256','replay_sha256','memcard_sha256','snapshot_sha256','disc_sha256','frames','rtc','aquecimento','config_sha256','motor','ambiente_sha256')
    base={k:runs[0][k] for k in keys}
    if any({k:r[k] for k in keys}!=base for r in runs) or len({r['run_id'] for r in runs})!=3:raise ValueError('execuções não comparáveis')
    for k in (x for x in keys if x.endswith('_sha256')):
        if not isinstance(base[k],str) or not re.fullmatch('[0-9a-f]{64}',base[k]):raise ValueError('hash inválido')
    if any(r.get('certificado') is not False or r.get('gate',{}).get('estado') not in ('aprovado_cena','reprovado','inconclusivo') for r in runs):raise ValueError('gate inválido')
    def val(r,k):
        v=r['estatisticas'][k]
        if type(v) not in (int,float) or not math.isfinite(v) or v<=0:raise ValueError('estatística inválida')
        return v
    stats={k:dict(mediana=statistics.median(val(r,k) for r in runs),pior=(max if k=='p99_ms' else min)(val(r,k) for r in runs)) for k in ('media','low1','p99_ms')}
    estados=[r['gate']['estado'] for r in runs]
    # Independent repeatability, never product certification.
    estado='reprovado' if 'reprovado' in estados else 'inconclusivo' if 'inconclusivo' in estados else 'tres_cenas_aprovadas'
    if estado=='tres_cenas_aprovadas' and (stats['media']['pior']<60 or stats['low1']['pior']<55 or stats['p99_ms']['pior']>18.2):estado='reprovado'
    return dict(identidade=base,estatisticas=stats,estado=estado,run_ids=[r['run_id'] for r in runs],certificado=False)

def reuso(origem,destino):
    """Only code/protocol reused across titles; no automatic cache or save reuse."""
    mesmo=all(isinstance(origem.get(k),str) and origem[k] and origem[k]==destino.get(k) for k in ('jogo','elf_sha256','build_sha256','config_sha256','snapshot_sha256'))
    return dict(reutilizavel=['runner','protocolo','parser','relatorio'],cache_candidato_revisao=mesmo,mesclar_automaticamente=False,saves_reutilizar=False,certificado=False)


def comparar_referencia(nativo,pcsx2,*,equivalencia_confirmada=False):
    """Compare separate recordings, not interchangeable savestates. Manual scene equivalence required."""
    if equivalencia_confirmada is not True:raise ValueError('equivalência da cena e das condições deve ser revisada')
    if nativo.get('motor')!='ps2run' or pcsx2.get('motor')!='pcsx2':raise ValueError('motores divergentes')
    for k in ('jogo','cena','elf_sha256','disc_sha256','condicoes_sha256'):
        if not nativo.get(k) or nativo[k]!=pcsx2.get(k):raise ValueError('referências não comparáveis: '+k)
    r={}
    for k in ('media','low1','p99_ms'):
        a,b=(x['estatisticas'][k] for x in (nativo,pcsx2))
        if not all(type(v) in (int,float) and math.isfinite(v) and v>0 for v in (a,b)):raise ValueError('estatística inválida')
        r[k]=dict(nativo=a,pcsx2=b,diferenca=a-b)
    return dict(metricas=r,equivalencia='confirmada por revisão, estados não intercambiáveis',certificado=False)
