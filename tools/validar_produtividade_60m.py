"""Observação local de uma hora, sem Codex; não considera heartbeat produtividade."""
import json
import subprocess
import time
from pathlib import Path
from dc.arquivo_json import gravar

BASE=Path(r'C:\dev\dc-consolida\work\retomada-local')
REPO=Path(__file__).resolve().parents[1]

def head():
    p=subprocess.run(['git','rev-parse','HEAD'],cwd=REPO,capture_output=True,text=True,timeout=15)
    return p.stdout.strip() if p.returncode==0 else None

def main():
    start=time.time(); end=start+3600
    report=BASE/('validacao-60m-'+str(int(start))+'.json')
    samples=[]; initial=head()
    while True:
        now=time.time(); status=BASE/'autonomia-produtividade.json'
        try: state=json.loads(status.read_text(encoding='utf8'))
        except (OSError,ValueError): state=None
        samples.append({'at':now,'head':head(),'status':state})
        result={'schema':'dc.validacao-60m.v1','inicio':start,'previsto_fim':end,'at':now,
          'estado':'EM_ANDAMENTO' if now<end else 'CONCLUIDO','amostras':samples,
          'avisos':['sem inferência observada não há produtividade comprovada',
                    'independência do fechamento do Codex não é verificada por este monitor']}
        if now>=end:
            metrics=[]; path=BASE/'metricas.jsonl'
            if path.is_file():
                with path.open(encoding='utf8') as f:
                    for line in f:
                        try: item=json.loads(line)
                        except ValueError: continue
                        if start <= item.get('ts',0) <= now and item.get('tipo')=='ia_local':
                            metrics.append({k:item.get(k) for k in ('ts','equipamento','modelo','etapa','passou','inferencia_s','teste')})
            result['inferencias']=metrics
            result['commits_observados']=len({x['head'] for x in samples if x['head'] and x['head']!=initial})
            result['aprovacao_autonomia']='NAO_COMPROVADA'
            result['motivo']='Monitor não demonstra todos os cenários A–P, fechamento do Codex e geração aberta de trabalho.'
        gravar(report,result)
        if now>=end:
            print(report,flush=True); return
        time.sleep(min(60,max(1,end-now)))
if __name__=='__main__': main()
