"""Preflight on existing dcbuild, read-only with respect to project/game files.
No scp, launch, installation, or retries. SSH streams are bounded. The byte
ledger is an application allowance, not a cellular traffic meter.
"""
import argparse
import inspect
import json
import os
from pathlib import Path, PurePosixPath
import re
import shlex
import sqlite3
import subprocess
import sys
import threading
import time

GAMES = ('gow1', 'gow2', 'dmc3', 'sotc')
MARK = 'DC_PREFLIGHT_V1='
CAP = 512_000  # each output stream, bytes
INPUT_CAP = 128_000
RESERVE = 2_000_000  # charged per invocation, even on failure
LIMIT = 150_000_000  # 50 MB margin from user's 200 MB allowance

def reserve_bytes(path, session, amount):
    if type(amount)is not int or not 0<amount<=LIMIT:raise ValueError("reserva inválida")
    if not re.fullmatch(r'[A-Za-z0-9_-]{1,64}', session):
        raise ValueError('session inválida')
    with sqlite3.connect(path, timeout=10) as db:
        db.execute('CREATE TABLE IF NOT EXISTS budget (session TEXT PRIMARY KEY, charged INTEGER NOT NULL)')
        db.execute('BEGIN IMMEDIATE')
        row = db.execute('SELECT charged FROM budget WHERE session=?', (session,)).fetchone()
        used = row[0] if row else 0
        if used + amount > LIMIT:
            raise ValueError('orçamento de aplicação esgotado')
        db.execute('INSERT INTO budget VALUES (?,?) ON CONFLICT(session) DO UPDATE SET charged=excluded.charged', (session,used+amount))
    return used+amount

def reserve(path,session):return reserve_bytes(path,session,RESERVE)

def absolute(s):
    p=PurePosixPath(s)
    if not s.startswith('/') or s.startswith('//') or '..' in p.parts or str(p)!=s or not re.fullmatch(r'/[A-Za-z0-9_./ -]+',s):
        raise ValueError('caminho remoto inválido')
    return s

def ssh_args():
    host=os.environ.get('DC_DECK_HOST',''); key=os.environ.get('DC_DECK_KEY','')
    if not re.fullmatch(r'(?:[A-Za-z0-9_][A-Za-z0-9_.-]*@)?[A-Za-z0-9][A-Za-z0-9.-]*',host):
        raise ValueError('DC_DECK_HOST ausente/inválido')
    if not key or not Path(key).expanduser().is_file():
        raise ValueError('DC_DECK_KEY ausente/inválida')
    return ['ssh','-T','-i',str(Path(key).expanduser()),'-o','BatchMode=yes','-o','StrictHostKeyChecking=yes','-o','IdentitiesOnly=yes','-o','ConnectTimeout=10','-o','ServerAliveInterval=15','-o','ServerAliveCountMax=2',host if '@' in host else 'deck@'+host,shlex.join(['distrobox','enter','dcbuild','--','python3','-I','-'])]

def bounded_transport(argv, data, timeout=180, cap=CAP):
    if len(data)>INPUT_CAP or not 0<cap<=32_000_000: raise ValueError('payload/limite inválido')
    p=subprocess.Popen(argv,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    buffers=[bytearray(),bytearray()]; stop=threading.Event(); errors=[]
    def read(stream,out):
        try:
            while True:
                b=stream.read1(8192)
                if not b: break
                if len(out)+len(b)>(cap if out is buffers[0] else CAP):
                    stop.set(); p.kill(); return
                out.extend(b)
        except OSError as e: errors.append(str(e));stop.set()
        finally: stream.close()
    def send():
        try:
            p.stdin.write(data);p.stdin.close()
        except (OSError,ValueError): pass
    ts=[threading.Thread(target=read,args=(p.stdout,buffers[0]),daemon=True),threading.Thread(target=read,args=(p.stderr,buffers[1]),daemon=True),threading.Thread(target=send,daemon=True)]
    for t in ts:t.start()
    try:p.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        p.kill();p.wait();raise TimeoutError('SSH excedeu prazo; sem nova tentativa automática')
    finally:
        for t in ts:t.join(timeout=5)
    if stop.is_set() or errors or any(t.is_alive() for t in ts):raise RuntimeError('limite de saída ou erro de transporte')
    if p.returncode:raise RuntimeError('SSH/preflight falhou: '+bytes(buffers[1])[-1000:].decode('utf-8','replace'))
    return bytes(buffers[0]),bytes(buffers[1])

def run(root, ledger, session, *, identity_source, resources=None, transport=bounded_transport, argv=None):
    root=absolute(root);resources=resources or {}
    if set(resources)-{'PS2_PCSX2GS_LIB','PS2_PCSX2GS_RES'}:raise ValueError('recurso inesperado')
    resources={k:absolute(v) for k,v in resources.items()}
    data=(identity_source+'\n'+REMOTE+'\nif __name__ == "__main__":\n    print('+repr(MARK)+'+json.dumps(probe('+repr(root)+','+repr(resources)+'),ensure_ascii=True,separators=(",",":")))\n').encode()
    if len(data)>INPUT_CAP:raise ValueError('payload grande')
    argv=ssh_args() if argv is None else argv
    charged=reserve(ledger,session)
    out,err=transport(argv,data)
    if len(out)>CAP or len(err)>CAP:raise ValueError('saída excedeu limite')
    lines=[x[len(MARK):] for x in out.decode('utf-8','strict').splitlines() if x.startswith(MARK)]
    if len(lines)!=1:raise ValueError('resposta inválida')
    result=json.loads(lines[0])
    if not isinstance(result,dict) or set(result.get('jogos',{}))!=set(GAMES):raise ValueError('resultado incompleto')
    return {'resultado':result,'trafego':{'payload_aplicacao_bytes':len(data)+len(out)+len(err),'reserva_acumulada_bytes':charged,'limite_reservas_bytes':LIMIT,'limite_usuario_bytes':200_000_000,'medicao_faturada':False}}

# Fixed source runs only on the Deck; identity_source comes from trusted, reviewed local dc module.
REMOTE=r'''
import json, shutil, subprocess, sys, stat
from pathlib import Path

def probe(root,resources):
    r=Path(root); games={}
    def regular(p):
        return not any(x.is_symlink() for x in (p,*p.parents)) and p.is_file()
    def directory(p):
        return not any(x.is_symlink() for x in (p,*p.parents)) and p.is_dir()
    if not directory(r): raise ValueError('raiz ausente ou link')
    tools={k:bool(shutil.which(k)) for k in ('bwrap','g++','cmake','ninja','git')}
    sandbox={'disponivel':tools['bwrap'],'ro_namespace_confirmado':False,'workspace_gravavel_testado':False,'gpu_testada':False}
    if tools['bwrap']:
        try:
            cmd=['bwrap','--die-with-parent','--unshare-pid','--unshare-net','--ro-bind','/','/','--dev','/dev','--proc','/proc','--',sys.executable,'-I','-c','import os,sys; assert os.statvfs(sys.argv[1]).f_flag & os.ST_RDONLY',str(r)]
            p=subprocess.run(cmd,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=15)
            sandbox['ro_namespace_confirmado']=p.returncode==0
        except (OSError,subprocess.TimeoutExpired):pass
    for j in ('gow1','gow2','dmc3','sotc'):
        g=r/'games'/j; b=r/'build'/('native-'+j)/'ps2run'; iso=g/'disc.iso'; prov=b.with_name('ps2run.provenance.json')
        disc=None
        try:disc=resolver_disco(iso,('/home/deck/Applications','/run/media/deck/LX512'))
        except (ValueError,OSError):pass
        item={'disco_presente':disc is not None,'build_presente':regular(b),'proveniencia_presente':regular(prov),'identidade':None,'build_confirmado':False,'cenas_candidatas':[],'erros':[]}
        if item['disco_presente']:
            try:item['identidade']=disco(disc);item['identidade']['realpath']=str(disc)
            except (ValueError,OSError,UnicodeError) as e:item['erros'].append(('disco: '+str(e))[:250])
        if item['build_presente']:
            try:
                if b.stat().st_size>512*1024*1024:raise ValueError('build excede limite de hash')
                item['build_sha256']=sha256(b)
                if item['proveniencia_presente']:
                    if prov.stat().st_size>65536:raise ValueError('proveniência grande')
                    d=json.loads(prov.read_text(encoding='utf-8')); item['revisao']=d.get('revisao') if isinstance(d.get('revisao'),str) and re.fullmatch('[0-9a-f]{40}',d['revisao']) else None
                    item['build_confirmado']=bool(item['identidade'] and item['revisao'] and d.get('sha256')==item['build_sha256'] and d.get('elf_sha256')==item['identidade']['elf_sha256'])
            except (ValueError,OSError,AttributeError,UnicodeError) as e:item['erros'].append(('build: '+str(e))[:250])
        if directory(g):
            # Search only likely scene directories, with explicit depth and entry limits.
            stack=[(g,0)];count=0;truncated=False
            while stack and count<3000:
                folder,depth=stack.pop()
                try:
                    with os.scandir(folder) as it:
                        for e in it:
                            count+=1
                            if count>3000:truncated=True;break
                            if e.is_symlink():continue
                            p=Path(e.path)
                            if e.is_dir(follow_symlinks=False) and depth<3 and e.name.lower() in ('play','states','saves','replays','quick','quick-saves','quick_saves','cenas','save','savestates','replay'):stack.append((p,depth+1))
                            elif e.is_file(follow_symlinks=False) and (p.suffix.lower() in ('.inputs','.state','.p2s','.pad','.replay','.ps2','.sav','.ss','.bin') or any(x in p.name.lower() for x in ('state','replay'))):
                                if len(item['cenas_candidatas'])<100:item['cenas_candidatas'].append({'rel':str(p.relative_to(g))[:300],'bytes':e.stat(follow_symlinks=False).st_size})
                                else:truncated=True
                except OSError as e:item['erros'].append(('cenas: '+str(e))[:250]);break
            item['cenas_busca_limitada']=True;item['cenas_truncadas']=bool(stack or truncated)
        item['cenas_candidatas'].sort(key=lambda x:x['rel']);item['memcard_presente']=regular(g/(j+'.ps2'))
        games[j]=item
    return {'python':sys.version.split()[0],'tools':tools,'sandbox':sandbox,'espaco_livre_bytes':shutil.disk_usage(r).free,'workspace_existe':directory(r/'work'/'dc-runs'),'recursos':{k:{'informado':True,'existe':regular(Path(v)) if k.endswith('_LIB') else directory(Path(v))} for k,v in resources.items()},'jogos':games,'jogos_executados':0,'certificacao':False}
'''

def main(argv=None):
    p=argparse.ArgumentParser();p.add_argument('--root',required=True);p.add_argument('--ledger',required=True);p.add_argument('--session',required=True);p.add_argument('--gs-lib');p.add_argument('--gs-res');p.add_argument('--output',required=True);a=p.parse_args(argv)
    # Run from repo via python -m tools.deck_preflight_leve, using published identity module.
    from dc import motor_ps2_identidade
    resources={k:v for k,v in [('PS2_PCSX2GS_LIB',a.gs_lib),('PS2_PCSX2GS_RES',a.gs_res)] if v}
    target=Path(a.output)
    if target.exists():raise ValueError('relatório já existe')
    result=run(a.root,a.ledger,a.session,identity_source=inspect.getsource(motor_ps2_identidade),resources=resources)
    with target.open('x',encoding='utf-8') as f:json.dump(result,f,ensure_ascii=False,indent=2)
    print('Preflight concluído; relatório:',target)
    return 0
if __name__=='__main__':raise SystemExit(main())
