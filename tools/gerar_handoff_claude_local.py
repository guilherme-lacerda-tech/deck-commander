"""Handoff sanitizado de evidências locais; nunca copia jogos ou credenciais."""
from __future__ import annotations
import hashlib
import json
import subprocess
import sys
import zipfile
from datetime import datetime
from pathlib import Path

DEST = Path(r'C:\dev\CLAUDE_HANDOFF_DECK_COMMANDER')
ARCHIVE = Path(r'C:\dev\CLAUDE_HANDOFF_DECK_COMMANDER.zip')
ROOTS = [Path(p) for p in (r'C:\dev\dc-retomada',r'C:\dev\dc-operacao-nativa',r'C:\dev\dc-consolida',r'C:\dev\dc-ws-campanha-ps34',r'C:\dev\dc-ws-ollama',r'C:\dev\dc-ws-ps4')]
BASE = Path(r'C:\dev\dc-consolida\work\retomada-local')
def git(repo, *args):
    p=subprocess.run(['git','-C',str(repo),*args],capture_output=True,text=True,timeout=30)
    return p.stdout.strip() if p.returncode == 0 else 'indisponível'
def main():
    refresh = '--refresh' in sys.argv[1:]
    if refresh:
        if not DEST.is_dir() or not ARCHIVE.is_file():
            raise FileNotFoundError('snapshot anterior ausente')
        manifest=DEST/'MANIFESTO_SHA256.txt'
        lines=manifest.read_text(encoding='utf8').splitlines()
        expected={line[66:] for line in lines} | {'MANIFESTO_SHA256.txt'}
        if expected != {f.name for f in DEST.iterdir()} or any(hashlib.sha256((DEST/line[66:]).read_bytes()).hexdigest()!=line[:64] for line in lines):
            raise ValueError('snapshot anterior foi alterado; não sobrescrever')
    else:
        if DEST.exists() or ARCHIVE.exists():
            raise FileExistsError('handoff ou ZIP já existe; não sobrescrever')
        DEST.mkdir(parents=False)
    repos=[]
    for root in ROOTS:
        if root.is_dir():
            repos.append({'path':str(root),'top':git(root,'rev-parse','--show-toplevel'),
              'branch':git(root,'branch','--show-current'),'head':git(root,'rev-parse','HEAD'),
              'status':git(root,'status','--short'),'worktrees':git(root,'worktree','list','--porcelain')})
    queue=BASE/'estado'/'native'/'fila.json'
    tasks=json.loads(queue.read_text(encoding='utf-8')) if queue.exists() else []
    records=[{k:t.get(k) for k in ('id','etapa','estado','worker','tentativas','recurso_preferido','atualizado_em')} for t in tasks if t.get('projeto') in ('operacao-local','operacao-autonoma')]
    status={'generated_at':datetime.now().astimezone().isoformat(),'repositories':repos,'tasks':records,
            'limits':['expansão determinística limitada; não comprova trabalho até 15h','60 minutos de produtividade contínua não comprovados','nenhum gameplay PS3/PS4 comprovado','sandbox tem limites por processo, não limites agregados demonstrados'],
            'incident':{'worker_inicio':'2026-12-10 22:50 BRT','ollama_inferencias':11,'ollama_segundos':582.6,'garlic_inferencias':5,'garlic_segundos':559,'ultimo_resultado':'23:48:53 BRT','revisao':'23:50:21 BRT'}}
    productivity=BASE/'autonomia-produtividade.json'
    if productivity.is_file():
        status['productivity']=json.loads(productivity.read_text(encoding='utf8'))
    reports=sorted(BASE.glob('validacao-60m-*.json'),key=lambda p:p.stat().st_mtime,reverse=True)
    if reports:
        report=json.loads(reports[0].read_text(encoding='utf8'))
        status['validation_60m']={k:report.get(k) for k in ('schema','inicio','previsto_fim','at','estado','inferencias','commits_observados','aprovacao_autonomia','motivo','avisos')}
        status['validation_60m']['report_path']=str(reports[0])
    metric_path=BASE/'metricas.jsonl'; metrics=[]
    if metric_path.is_file():
        with metric_path.open(encoding='utf8') as f:
            for line in f:
                try: item=json.loads(line)
                except ValueError: continue
                if str(item.get('etapa','')).startswith(('AUTO-','DYN-')):
                    metrics.append({k:item.get(k) for k in ('ts','tipo','equipamento','modelo','backend','tarefa','etapa','passou','duracao_s','inferencia_s','teste')})
    status['sanitized_metrics']=metrics[-200:]
    status['recent_commits']={str(root):git(root,'log','-15','--format=%h %cs %s') for root in ROOTS[:4] if root.is_dir()}
    build=Path(r'C:\dev\dc-operacao-nativa\build\linux-x86_64\ps34_scene_stage')
    if build.is_file():
        status['fixture_build']={'path':str(build),'bytes':build.stat().st_size,'sha256':hashlib.sha256(build.read_bytes()).hexdigest(),'scope':'cena própria de fixture; não jogo'}
    docs={
     '00_LEIA_PRIMEIRO':'Evidências são parciais e devem ser verificadas. Nenhum port comercial PS3/PS4 foi demonstrado. Leia 06, 07, 21, 23 e 24 antes de alterar a operação.',
     '01_OBJETIVOS_E_REQUISITOS':'Desenvolvimento local PS3/PS4; preservação de jogos, saves, GL Games, SSH, TLS, orçamento R$ 0; não contornar DRM; gameplay e 60 FPS exigem evidência física.',
     '02_INVENTARIO_PROJETO':'Confira STATUS_CONSOLIDADO.json para branches, HEADs, alterações pendentes e worktrees. Inventário de arquivos é limitado a nomes rastreados filtrados.',
     '03_HISTORICO_CAMPANHAS':'Consulte C:\\dev\\dc-operacao-nativa\\HANDOFF_OPERACAO_NATIVA.md e C:\\dev\\dc-consolida\\work\\retomada-local. Dados históricos não foram revalidados integralmente.',
     '04_ARQUITETURA_ATUAL':'C:\\dev\\dc-retomada: dc/native/fila.py:pedir,reservar,recuperar_leases mantém fila JSON; worker_ia.py:rodada,loop chama ia_tarefa.py:chamar no gateway e oraculo_isolado.py:executar. tools/supervisor_local.py chama publicar_aprovados e recuperar_falhas; planejador_local.py:ciclo cria tarefas com contratos. Há coordenador separado em dc-operacao-nativa/dc/native/coordenador.py com SQLite e RUNNERS restritos; as duas filas não são equivalentes.',
     '05_EMPRESA_VIRTUAL':'A qualificação dos 122 agentes não é prioridade. Não reativar operação organizacional anterior sem instrução atual.',
     '06_INCIDENTE_AUTONOMIA':'10/12: processo iniciado 22h50, Ollama 11 inferências/582,6 s/0 aprovações, Garlic 5/559 s/1 aprovação. Última inferência 23h48min53s; revisão final 23h50min21s. Cerca de 6h49 sem resultados de desenvolvimento até consulta. Entrega 07h não cumprida.',
     '07_SEGURANCA_EXECUTOR':'dc/native/oraculo_isolado.py:executar inicia WSL Ubuntu, bubblewrap --unshare-all, rede isolada, código e oráculo ro, /tmp limitado, prlimit, timeout e head de saída. tests/test_native_sandbox_probe.py testa /mnt/c, HOME, rede, ro e rlimits. Worker e publicar_aprovados usam esse caminho; integrar_implementacoes:_oraculo_padrao também. Worker possui via determinística legada para outros projetos; tools/integrar_implementacoes usa fila._ler/_gravar sem trava transacional completa. C/C++, execução direta de binários, cgroups agregados e todos os caminhos não foram comprovados. Não usar fallback.',
     '08_INFRAESTRUTURA_E_IAS':'Gateway local 127.0.0.1:8091; Ollama qwen3-coder:30b e Garlic ps4-27b observados. Cofre DPAPI e credenciais excluídos. Cloud permanece desativada nesta operação.',
     '09_COMMANDER_PORT_PS2':'Verificar runtime, isolamento e build existentes antes de alterar. GoW1 possui biblioteca GS no Deck; estado de cena e execução não revalidados aqui.',
     '10_COMMANDER_PORT_PS3':'GoW III BCES00510 copiado para área experimental Deck; EBOOT e PARAM.SFO conferidos, não jogo iniciado. PUP não encontrado nos locais então pesquisados. dc/ps3_ppu_exec_local.py implementa ADDI/ADDIS/ORI/ORIS/XORI/XORIS sob testes de referência; dc-operacao-nativa/dc/ps3_port_mount.py valida faixas autorizadas. Os contratos specs/integracao_ps3_ppu_programa_local.md e specs/integracao_ps3_branch_local.md aguardam implementação e aprovação local. Não são gameplay.',
     '11_COMMANDER_PORT_PS4':'Bloodborne, RE4 Remake e Miles identificados em PKG; não há executável acessível/backend validado comprovado. dc/elf_segmentos.py:resumir e dc/ps4_vm_guard_local.py:validar_segmentos são componentes aprovados. specs/integracao_ps4_elf_mapa_local.md e integracao_ps4_reloc_local.md definem integração ainda em execução/pendente. dc-operacao-nativa/dc/ps4_backend_preflight.py detecta backend sem o instalar; shadPS4 seria emulação, não port nativo.',
     '12_STATUS_INDIVIDUAL_JOGOS':'Fonte anterior C:\\dev\\dc-operacao-nativa\\STATUS_JOGOS.json pode estar desatualizada. Nenhum dos seis jogos prioritários tem gameplay ou FPS comprovado nesta operação.',
     '13_STEAM_DECK':'Cópia isolada /home/deck/Games/Commander-Experimental/ps3/BCES00510, 97 arquivos. EBOOT SHA256 49e894c2c9ca9d87824292a93eded16b733bdaf0eef4d28918483007f9bc35b0. SSH estrito; não alterar saves.',
     '14_COMMANDER_REMASTER_E_MODULOS':'C:\\dev\\dc-operacao-nativa contém módulos dc, tools, mobile e biblioteca; a correção de identidade multiplataforma e cenário Silksong havia avançado, mas não foi revalidada com Deck nesta coleta. Commander Play, Remaster, catálogo, downloads, mobile e streaming não foram auditados integralmente. Não presumir conclusão nem reverter alterações existentes.',
     '15_TESTES_E_REGRESSOES':'Validados anteriormente: 48 escritas concorrentes; retomada de lease entre processos; sandbox pytest; correção ORI e tipos PS4 publicada. Suíte integral e cenários A–P permanecem incompletos.',
     '16_BACKLOG_PRIORIZADO':'specs/backlog_operacao_local.json contém estágios PPU e memória, integração PS3 com LWZ/STW, fluxo de branch, integração ELF PS4/memória e relocação; backlog_ppu_local.py gera três estágios PPC e backlog_ps4_local.py gera um limite de segmentos. Expansão limitada; não produz novas famílias a partir dos modelos.',
     '17_BLOQUEIOS_E_DEPENDENCIAS':'Sem backend PS4 e executáveis legalmente acessíveis comprovados; firmware RPCS3 não identificado no perfil isolado; execução de código original ainda não demonstrada. Não adquirir nem contornar proteções.',
     '18_COMANDOS_E_CAMINHOS':'Repo executor C:\\dev\\dc-retomada; produto C:\\dev\\dc-operacao-nativa; estado C:\\dev\\dc-consolida\\work\\retomada-local; fila estado/native/fila.json, métricas metricas.jsonl, produtividade autonomia-produtividade.json e logs supervisor.log/worker-integracao.*. Testes: python -m pytest -q tests/test_planejador_local.py tests/test_autonomia_recuperacao.py tests/test_worker_ia.py. Atualização: C:\\dev\\ATUALIZAR_HANDOFF_CLAUDE.cmd. Não expor segredos.',
     '19_HANDOFF_EXECUTIVO_CLAUDE':'Recuperar autonomia com tarefas técnicas sustentáveis, oráculos independentes e sandbox completo. O progresso atual é parcial; não prometer ports ou 60 FPS.',
     '20_PROMPT_INICIAL_CLAUDE':'Revise arquitetura e evidências, sem presumir que instruções incrementais sejam a melhor estratégia. Compare ports anteriores, recompilação estática e dinâmica, tradução binária, camadas de compatibilidade e runtimes abertos disponíveis, inclusive licenças e viabilidade no Deck. Objetivo: ports legítimos funcionais com qualidade original e 60 FPS; não criar emulador completo por inércia. Você pode substituir componentes, mas preserve histórico, dados, GL Games, SSH, TLS, testes independentes e orçamento zero. Não confie em alegações sem prova.',
     '21_VALIDACAO_AUTONOMIA':'A: liberação real observada; B: falha, tentativas e troca de modelo observadas; C: fila vazia cria tarefa de catálogo predefinido em teste; D: não comprovado por falha real; E: lease entre processos em teste temporário; F: não comprovado; G: várias rodadas reais limitadas; H: módulos Python testados e publicados, sem integração com jogo; I: quatro tarefas geradas por regras finitas, não expansão aberta; J: bloqueio sem sandbox não coberto de ponta a ponta; K: não comprovado; L: não comprovado; M: idempotência parcial, não publicação após reinício; N: não comprovado; O: montagem readonly testada, não todos os caminhos; P: workers locais observados, independência total não comprovada. Monitor local de 60 minutos iniciado: consultar validation_60m em STATUS_CONSOLIDADO.json. Compilação de runtime não demonstrada.',
     '22_CORRECOES_POS_INCIDENTE':'098a958 isolamento, fff3f90 backlog/planejador limitado, 3285ca1 concorrência, ef3890e ORI corrigido, 1b0d7bd booleanos PS4 corrigidos, ff3ec4a amplia isolamento e registra produtividade, 78e78c2 e c8ee143 geram tarefas limitadas. Verificar HEAD e alterações ainda não commitadas.',
     '23_PLANEJADOR_BACKLOG_SUPERVISOR':'dc/native/planejador_local.py:ciclo lê specs/backlog_operacao_local.json e chama fila.pedir; backlog_ppu_local.py:expandir e backlog_ps4_local.py:expandir geram quatro tarefas com oráculos fixos, após dependências. worker_ia.py:loop chama planejador e produtividade_local.atualizar. ia_tarefa.py:chamar acessa gateway local 8091 para código; modelos não planejam novas famílias. Sem novos templates a fila esgota. recuperar_falhas.py troca modelos até limite e depois registra revisão. PS4 foi enfileirada por chamada manual ao ciclo; processo carregado pode ser anterior ao código atual.',
     '24_RESULTADOS_OPERACAO_ATUAL':'Consulte fila resumida em STATUS_CONSOLIDADO.json. Handoff não é certificação de autonomia, build de jogo ou medição física. Resultados após geração exigem nova coleta.'}
    for name,body in docs.items():
        (DEST/(name+'.md')).write_text('# '+name.replace('_',' ')+'\n\n'+body+'\n',encoding='utf-8')
    (DEST/'STATUS_CONSOLIDADO.json').write_text(json.dumps(status,ensure_ascii=False,indent=2),encoding='utf-8')
    forbidden=('secret','credential','token','password','senha','vault','key','private','id_rsa','dpapi')
    inventory=[]
    for root in ROOTS[:4]:
        if not root.is_dir(): continue
        out=git(root,'ls-files','-z')
        paths=[x for x in out.split('\0') if x and not any(s in x.lower() for s in forbidden)] if out!='indisponível' else []
        inventory.append({'repo':str(root),'tracked_files_filtered':paths,'note':'somente nomes rastreados filtrados; não é inventário completo do disco'})
    (DEST/'INVENTARIO_ARQUIVOS.json').write_text(json.dumps(inventory,ensure_ascii=False,indent=2),encoding='utf-8')
    files=sorted(f for f in DEST.iterdir() if f.name!='MANIFESTO_SHA256.txt')
    (DEST/'MANIFESTO_SHA256.txt').write_text(''.join(hashlib.sha256(f.read_bytes()).hexdigest()+'  '+f.name+'\n' for f in files),encoding='utf-8')
    with zipfile.ZipFile(ARCHIVE,'w' if refresh else 'x',compression=zipfile.ZIP_DEFLATED) as z:
        for f in sorted(DEST.iterdir()): z.write(f,f.name)
    print(json.dumps({'directory':str(DEST),'zip':str(ARCHIVE),'files':len(list(DEST.iterdir())),'zip_sha256':hashlib.sha256(ARCHIVE.read_bytes()).hexdigest()}))
if __name__=='__main__': main()
