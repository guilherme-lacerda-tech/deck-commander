"""Read-only, verified LAB inventory; neither historical nor new micro-LAB certifies a profession."""
import argparse
import csv
import hashlib
import json
import os
import subprocess
import sys
import time
from pathlib import Path


def digest(path): return hashlib.sha256(path.read_bytes()).hexdigest()

def live(pid):
    if os.name == 'nt':
        try:
            result=subprocess.run(['tasklist','/FI',f'PID eq {pid}','/FO','CSV','/NH'],capture_output=True,text=True,errors='replace',timeout=10)
            return result.returncode==0 and any(len(r)>1 and r[1]==str(pid) for r in csv.reader(result.stdout.splitlines()))
        except (OSError,subprocess.TimeoutExpired): return False
    try: os.kill(pid,0); return True
    except ProcessLookupError: return False
    except PermissionError: return True

def inspect_task(t,lab):
    result={'id':t['id'],'perfil':t['responsavel'],'estado':t['estado'],'evidencia_verificada':False,'lab_aprovado':False}
    e=t.get('ultima_evidencia',{})
    try:
        manifest=Path(e['file']); evidence=Path(e['lab_evidence']); data=json.loads(evidence.read_text('utf-8')); m=json.loads(manifest.read_text('utf-8'))
        valid=(digest(manifest)==e['sha256'] and digest(evidence)==e['lab_sha256']==m['lab_sha256'] and digest(Path(m['stdout_file']))==m['stdout_sha256'] and data['task']==m['task']==t['id'])
        if t['acao']=='prova_vertical_lab':
            case,pid=lab.LAB_TASKS[t['id']]; valid=valid and data['case']==case and data['profile']==pid==t['responsavel'] and data['version'] in {'lab-v2',lab.VERSION}
            if data['passed'] and case!='audit':
                artifact=evidence.parent/'solution.expr'; src=artifact.read_text('utf-8')
                valid=valid and digest(artifact)==data['artifact_sha256'] and src==data['artifact'] and not lab.score(lab.CASES[case],src,'public')['failed'] and not lab.score(lab.CASES[case],src,'private')['failed']
            if data['passed'] and case=='audit': valid=valid and data['version']==lab.VERSION and data.get('assisted') is True
            attempts=data['attempts']; last=attempts[-1].get('model') if attempts else None
        else:
            valid=valid and data['version']==lab.VERSION and data['scope']=='COLABORACAO_LAB_DELIMITADA'
            if data['passed']:
                dev=data['development']; review=data['review']; src=dev['artifact']; case=lab.CASES[lab.TEAM_CASE]
                valid=valid and any(a['passed'] for a in data['analysis']) and dev['passed'] and review['passed'] and not lab.score(case,src,'public')['failed'] and not lab.score(case,src,'private')['failed']
            attempts=data.get('analysis',[]); last=None
        result.update(evidencia_verificada=bool(valid),lab_aprovado=bool(valid and data['passed'] and m['outcome']=='PASS' and t['estado']=='CONCLUIDA'),tentativas=len(attempts),arquivo=str(evidence),versao=data['version'],modelo_ultimo=last)
    except (OSError,KeyError,TypeError,ValueError,ArithmeticError,SyntaxError) as exc: result['erro_evidencia']=str(exc)
    return result

def main():
    p=argparse.ArgumentParser(); p.add_argument('--runtime',required=True); p.add_argument('--repo',default=str(Path(__file__).resolve().parents[2])); p.add_argument('--resumo',action='store_true'); args=p.parse_args()
    repo=Path(args.repo).resolve(); sys.path.insert(0,str(repo)); from dc import empresa_lab as lab, empresa_virtual as virtual
    root=Path(args.runtime)/'.local/state/deck-commander/empresa-virtual/worker'
    fila=json.loads((root/'fila.json').read_text('utf-8')); hb=json.loads((root/'heartbeat.json').read_text('utf-8')); tasks=fila['tarefas']; results=[inspect_task(t,lab) for t in tasks if t.get('acao') in {'prova_vertical_lab','prova_colaboracao_lab'}]
    approved={r['id'] for r in results if r['lab_aprovado']}; profiles=[]
    for profile in virtual.catalogo()['perfis']:
        ident=profile['id']; ids={tid for tid,(_,pid) in lab.LAB_TASKS.items() if pid==ident}
        profiles.append({'id':ident,'papel':profile['papel'],'provas_definidas':len(ids),'provas_aprovadas':len(ids&approved),'status_lab':'SEM_PROVA_ESPECIFICA' if not ids else 'LAB_DELIMITADO_APROVADO' if ids<=approved else 'LAB_INCOMPLETO','certificacao_profissional':'NAO_AVALIADA_NESTE_PACOTE'})
    current=next((t for t in tasks if t['estado']=='EM_EXECUCAO'),None); age=round(time.time()-hb['em'],1); alive=live(int(hb['pid']))
    counts={s:sum(t['estado']==s for t in tasks) for s in ['CONCLUIDA','PENDENTE','EM_EXECUCAO','BLOQUEADA','FALHOU']}
    blocked=[{'id':t['id'],'tipo':t.get('tipo_bloqueio','NAO_CLASSIFICADO'),'motivo':t.get('motivo')} for t in tasks if t['estado']=='BLOQUEADA']
    vertical=[r for r in results if r['id']!=lab.TEAM_TASK_ID]; team=next((r for r in results if r['id']==lab.TEAM_TASK_ID),None)
    summary={'versao_lab':lab.VERSION,'produto':fila.get('produto'),'worker_ativo':alive,'pid':hb['pid'],'idade_heartbeat_s':age,'heartbeat_atrasado':age>90,'tarefa_atual':current and current['id'],'tempo_tarefa_s':round(time.time()-current['iniciado_em'],1) if current else None,'estados':counts,'provas_individuais_total':len(lab.LAB_TASKS),'provas_individuais_aprovadas_verificadas':sum(r['lab_aprovado'] for r in vertical),'provas_individuais_reprovadas':sum(r['estado']=='FALHOU' for r in vertical),'perfis_total':len(profiles),'perfis_com_provas_definidas':sum(bool(p['provas_definidas']) for p in profiles),'perfis_com_provas_lab_completas':[p['id'] for p in profiles if p['status_lab']=='LAB_DELIMITADO_APROVADO'],'certificacao_profissional':'NAO_AVALIADA_NESTE_PACOTE','agentes_certificados_profissionalmente_por_este_pacote':0,'piloto_colaboracao':team,'bloqueios':blocked,'fila_vazia_com_pendencias':not(counts['PENDENTE'] or counts['EM_EXECUCAO']) and (counts['FALHOU']>0 or counts['BLOQUEADA']>0)}
    if not args.resumo: summary.update(provas_lab=results,perfis=profiles)
    print(json.dumps(summary,ensure_ascii=False,indent=2))
if __name__=='__main__': main()
