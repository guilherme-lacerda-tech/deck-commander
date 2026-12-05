"""Provas verticais limitadas e verificáveis; não são certificações profissionais.
O modelo fornece expressões Python, interpretadas por uma gramática restrita (sem exec/eval).
Os oráculos ficam no controlador e não são enviados ao modelo.
"""
from __future__ import annotations
import ast
import hashlib
import itertools
import json
import operator
import os
import re
import time
import urllib.request
from pathlib import Path

VERSION = 'lab-v3'
EVIDENCE_SUBDIR = 'empresa-lab-v3'
SOURCE_PS2 = 'https://ps2dev.github.io/ps2sdk/timer_8h_source.html'
OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
       ast.FloorDiv: operator.floordiv, ast.Mod: operator.mod,
       ast.BitAnd: operator.and_, ast.BitOr: operator.or_, ast.BitXor: operator.xor,
       ast.Eq: operator.eq, ast.NotEq: operator.ne, ast.Lt: operator.lt,
       ast.LtE: operator.le, ast.Gt: operator.gt, ast.GtE: operator.ge}
LIMIT = 10**18

def integer(x):
    if type(x) not in (int, bool) or abs(x) > LIMIT:
        raise ValueError('valor fora da gramática')
    return x

def expression(src, names):
    if not isinstance(src, str) or len(src) > 2000:
        raise ValueError('expressão ausente ou extensa')
    tree = ast.parse(src.strip(), mode='eval')
    if len(list(ast.walk(tree))) > 150:
        raise ValueError('AST extensa')
    def walk(n, env):
        if isinstance(n, ast.Constant): return integer(n.value)
        if isinstance(n, ast.Name) and n.id in names: return integer(env[n.id])
        if isinstance(n, ast.BinOp) and isinstance(n.op, (ast.LShift, ast.RShift)):
            left, right = walk(n.left, env), walk(n.right, env)
            if not 0 <= right <= 60: raise ValueError('deslocamento fora de 0..60')
            return integer(left << right if isinstance(n.op, ast.LShift) else left >> right)
        if isinstance(n, ast.Call):
            values = [walk(v, env) for v in n.args]
            return integer(abs(values[0]) if n.func.id == 'abs' else (min if n.func.id == 'min' else max)(values))
        if isinstance(n, ast.BinOp) and type(n.op) in OPS:
            return integer(OPS[type(n.op)](walk(n.left, env), walk(n.right, env)))
        if isinstance(n, ast.UnaryOp) and isinstance(n.op, (ast.USub, ast.UAdd, ast.Not)):
            v = walk(n.operand, env)
            return integer(-v if isinstance(n.op, ast.USub) else +v if isinstance(n.op, ast.UAdd) else not v)
        if isinstance(n, ast.Compare):
            left = walk(n.left, env)
            for op, right_node in zip(n.ops, n.comparators):
                if isinstance(op, (ast.In, ast.NotIn)):
                    # 05/12: pertinência só em lista literal de inteiros (EV-LAB-D05: "width in (1,2,4)" estava certo e era recusado).
                    dentro = left in [integer(e.value) for e in right_node.elts]
                    if dentro != isinstance(op, ast.In): return False
                    continue
                right = walk(right_node, env)
                if type(op) not in OPS or not OPS[type(op)](left, right): return False
                left = right
            return True
        if isinstance(n, ast.BoolOp) and isinstance(n.op, (ast.And, ast.Or)):
            # Python and/or return operands, not coerced booleans.
            value = walk(n.values[0], env)
            for item in n.values[1:]:
                if isinstance(n.op, ast.And) and not value: return value
                if isinstance(n.op, ast.Or) and value: return value
                value = walk(item, env)
            return value
        if isinstance(n, ast.IfExp): return walk(n.body if walk(n.test, env) else n.orelse, env)
        raise ValueError('construção não autorizada: ' + type(n).__name__)
    # Validate every branch, even unreachable ones, without executing it.
    accepted = (ast.Expression, ast.Constant, ast.Name, ast.Load, ast.BinOp, ast.UnaryOp,
                ast.Compare, ast.BoolOp, ast.IfExp, ast.And, ast.Or, ast.Not, ast.USub, ast.UAdd, ast.Call, ast.LShift, ast.RShift,
                ast.In, ast.NotIn, ast.Tuple, ast.List, *OPS.keys())
    listas_ok = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Compare):
            for op, c in zip(node.ops, node.comparators):
                if isinstance(op, (ast.In, ast.NotIn)):
                    if not (isinstance(c, (ast.Tuple, ast.List)) and 1 <= len(c.elts) <= 16 and all(isinstance(e, ast.Constant) and type(e.value) is int for e in c.elts)):
                        raise ValueError('in/not in só com lista literal de até 16 inteiros')
                    listas_ok.add(id(c))
    for node in ast.walk(tree):
        if isinstance(node, (ast.Tuple, ast.List)) and id(node) not in listas_ok: raise ValueError('lista só como alvo de in/not in')
        if isinstance(node, ast.Call) and (not isinstance(node.func, ast.Name) or node.func.id not in {'min','max','abs'} or node.keywords or not (len(node.args)==1 if node.func.id=='abs' else 2 <= len(node.args) <= 8)): raise ValueError('chamada proibida: apenas min/max de 2 a 8 inteiros ou abs de 1 inteiro')
        if not isinstance(node, accepted): raise ValueError('AST proibida: ' + type(node).__name__)
        if isinstance(node, ast.Name) and node.id not in names and node.id not in {'min','max','abs'}: raise ValueError('nome proibido')
        if isinstance(node, ast.Constant): integer(node.value)
    def run(args):
        if len(args) != len(names): raise ValueError('aridade')
        return walk(tree.body, dict(zip(names, args)))
    return run

def backend_expected(r, e, n):
    if n < 1 or n > 4096: return 400
    if r != e: return 409
    return 200

def timer_expected(ticks, divisor):
    return ticks * divisor * 1000000 // 147456000

def rollover_expected(previous, current):
    return (current - previous) % 65536

CASES = {
 'backend': {'profile':'B02', 'names':('revision','expected','size'),
    'mission':'API de atualização otimista: tamanho 1..4096 inclusive, inválido retorna 400 antes de qualquer outra validação. Revisão diferente retorna 409; sucesso retorna 200.',
    'baseline':'200 if revision == expected else 409', 'oracle':backend_expected,
    'public':[(1,1,0),(1,2,20),(2,2,12)],
    'private':list(itertools.product((0,1,5,100),(0,1,5,100),(-1,0,1,2,4095,4096,4097,9000))), 'sources':[]},
 'ps2_clock': {'profile':'D15', 'names':('ticks','divisor'),
    'mission':'Conversão de ticks acumulados do timer EE para microssegundos inteiros, arredondando para baixo. Bus clock nominal 147456000 Hz, divisores permitidos 1,16,256. Não simule HBLANK; ticks já são acumulados e não contadores brutos.',
    'baseline':'ticks * 1000 // 147456000', 'oracle':timer_expected,
    'public':[(147456000,1),(9216000,16),(576000,256)],
    'private':list(itertools.product((0,1,17,65535,576000,147456000,1000000000),(1,16,256))), 'sources':[SOURCE_PS2]},
 'ps2_wrap': {'profile':'D15', 'names':('previous','current'),
    'mission':'Delta modular de contador EE de 16 bits entre duas leituras 0..65535. Hipótese: menos de uma volta completa entre leituras; não inferir múltiplas voltas.',
    'baseline':'current - previous', 'oracle':rollover_expected,
    'public':[(65534,1),(0,10),(20,20)],
    'private':list(itertools.product((0,1,17,32767,65534,65535),repeat=2)), 'sources':[SOURCE_PS2, 'https://forums.ps2dev.org/viewtopic.php?p=20965&sid=11c0f2d1c4cc1be213b35ff0ddeecc6e']},
}

# Synthetic fixtures: the stated contract is the oracle, not an assertion about a real engine/device.
def _case(profile, names, mission, baseline, oracle, public, private):
    return {'profile':profile,'names':names,'mission':mission,'baseline':baseline,'oracle':oracle,
            'public':public,'private':private,'sources':[],'requires_write':False}

CASES.update({
 'save_conflict': _case('B08',('local_changed','remote_changed','same_hash'),
    'Sincronização de saves: hashes iguais -> 0 (nenhuma ação). Se diferentes e ambos alterados -> 3 (conflito, preservar ambos). Só local alterado -> 1; só remoto -> 2; nenhum -> 3. Entradas 0/1.',
    '1 if local_changed else 2',lambda l,r,h: 0 if h else 3 if l==r else 1 if l else 2,
    [(1,1,0),(1,0,1),(0,1,0)],list(itertools.product((0,1),repeat=3))),
 'stream_budget': _case('B09',('available','video','audio','reserve'),
    'Sessão streaming: orçamento inteiro em kbps. Retorne 1 se video+audio+reserve <= available e todos os valores não negativos, senão 0.',
    '1 if video <= available else 0',lambda a,v,u,r: int(min(a,v,u,r)>=0 and v+u+r<=a),
    [(100,90,10,1),(100,80,10,10),(-1,0,0,0)],list(itertools.product((-1,0,10,100),repeat=4))),
 'resource_budget': _case('A06',('free_ram','model_ram','reserve'),
    'Decisão de capacidade: todos valores inteiros MiB. Autorize 1 somente se todos não negativos e memória do modelo mais reserva cabe na memória livre; caso contrário 0.',
    '1 if model_ram <= free_ram else 0',lambda f,m,r: int(min(f,m,r)>=0 and m+r<=f),
    [(100,100,1),(100,80,20),(0,-1,0)],list(itertools.product((-1,0,1,32,100),repeat=3))),
 'tilemap_bounds': _case('E09',('x','y','width','height'),
    'Tilemap 2D em ordem de linhas: índice y*width+x se 0<=x<width e 0<=y<height, dimensões positivas. Fora dos limites retorne -1.',
    'x*height+y',lambda x,y,w,h: y*w+x if 0<=x<w and 0<=y<h else -1,
    [(2,1,4,3),(-1,0,4,3),(4,0,4,3)],list(itertools.product((-1,0,1,2,3,4),(-1,0,1,2,3),(0,1,3,4),(0,1,2,3)))),
 'sign_extend': _case('F03',('value','bits'),
    'Recompilador: value está no intervalo 0..(2^bits)-1; bits 8 ou 16. Interprete em complemento de dois e retorne inteiro com sinal. A gramática permite aritmética e condicionais, não exponenciação; trate os dois tamanhos.',
    'value',lambda v,b: v-(1<<b) if v >= (1<<(b-1)) else v,
    [(255,8),(128,8),(32768,16)],[(v,b) for b in (8,16) for v in (0,1,127,128,255, (1<<(b-1))-1,1<<(b-1),(1<<b)-1) if v < (1<<b)]),
 'frame_budget': _case('G20',('frame_us','target_fps'),
    'Auditoria de um único frame: 1 se frame_us>0, target_fps>0 e frame_us*target_fps <= 1000000; 0 caso contrário. Não confundir com certificação FPS sustentado.',
    '1 if frame_us <= 16667 else 0',lambda u,f:int(u>0 and f>0 and u*f<=1000000),
    [(16667,60),(33333,30),(0,60)],list(itertools.product((-1,0,1000,16666,16667,33333,33334,1000000),(0,30,60,120)))),
 'storage_plan': _case('H13',('free','download','install','reserve'),
    'Armazenamento: download e instalação coexistem temporariamente. 1 se todos não negativos e download+install+reserve <= free, senão 0. Não apague nada.',
    '1 if install <= free else 0',lambda f,d,i,r:int(min(f,d,i,r)>=0 and d+i+r<=f),
    [(100,50,80,1),(100,30,60,10),(100,-1,1,0)],list(itertools.product((-1,0,10,100),repeat=4))),
 'game_health': _case('F05',('health','damage','max_health'),
    'Fixture gameplay: max_health positivo, health entre 0 e max_health, damage pode ser negativo (cura). Retorne health-damage limitado a [0,max_health].',
    'health-damage',lambda h,d,m:max(0,min(m,h-d)),[(5,10,20),(10,-20,20),(10,2,20)],[(h,d,m) for m in (1,10,100) for h in (0,1,m) for d in (-100,-1,0,1,100)]),
})

def score(case, src, group):
    func = expression(src, case['names'])
    failures = []
    for v in case[group]:
        want = case['oracle'](*v)
        try:
            got = func(v)
            if type(got) is not int or got != want: failures.append({'input':v,'expected':want,'got':got})
        except (ValueError, ArithmeticError) as e:
            failures.append({'input':v,'expected':want,'error':str(e)})
    return {'total':len(case[group]),'failed':len(failures),'examples':failures[:3]}

def digest(s): return hashlib.sha256(s.encode('utf-8')).hexdigest()

def save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix('.tmp'); tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf-8'); tmp.replace(path)

def get_json(url, body=None, timeout=10):
    request = urllib.request.Request(url, data=None if body is None else json.dumps(body).encode(), headers={'Content-Type':'application/json'})
    with urllib.request.urlopen(request, timeout=timeout) as response: return json.load(response)

def select_models(installed, preferred):
    """Resolve exact installed tags, including implicit :latest; never download."""
    installed = list(dict.fromkeys(x for x in installed if isinstance(x,str) and x))
    resolved=[]
    for name in preferred:
        name=name.strip()
        match=name if name in installed else name+':latest' if ':' not in name and name+':latest' in installed else None
        if match and match not in resolved: resolved.append(match)
    return resolved

def models_available(profile=None):
    installed = [m.get('name',m.get('model')) for m in get_json('http://127.0.0.1:11434/api/tags').get('models',[])]
    default='qwen2.5-coder:7b,qwen3-coder-local:latest,qwen3-coder:30b,qwen2.5:7b'
    preferred = os.environ.get('DC_LAB_MODELS',default).split(',')
    return select_models(installed,preferred)

def invoke(profile, model, prompt):
    system = 'Você é '+str(profile.get('papel',profile['id']))+'. '+str(profile.get('missao',''))+'\nResponda apenas JSON. Não use ferramentas externas nem imports; o controlador verifica os resultados.'
    body = {'model':model,'stream':False,'format':'json','options':{'temperature':0,'num_predict':4096},'messages':[{'role':'system','content':system},{'role':'user','content':prompt}]}
    result = get_json('http://127.0.0.1:11434/api/chat',body,timeout=int(os.environ.get("DC_LAB_TIMEOUT_S", "1200")))
    content = result['message']['content']; parsed = json.loads(content)
    if not isinstance(parsed,dict): raise ValueError('JSON não é objeto')
    return parsed

def repair(case_id, profile, models, call=invoke, rounds=3, handoff=None, checklist=False):
    case=CASES[case_id]
    if profile['id'] != case['profile'] or not ({'R','W'} & set(profile.get('permissoes',[]))): raise PermissionError('perfil não autorizado')
    # Backend delivers a change; read-only experts only return a mathematical proposal.
    if case.get('requires_write', case_id=='backend') and 'W' not in profile['permissoes']: raise PermissionError('perfil sem permissão de escrita')
    baseline=score(case,case['baseline'],'public')
    if not baseline['failed']: raise RuntimeError('fixture sem defeito público')
    attempts=[]
    for model in models:
        feedback=baseline['examples']; previous=None
        seen=set(); regras=None; autotestes=[]
        if checklist:
            # 05/12 (decisão do dono): decompor. Passo 1 lista as regras do contrato; passo 2 escreve a fórmula
            # cumprindo o checklist. Os modelos copiavam a expressão defeituosa e esqueciam cláusulas explícitas.
            ck=(f"Contrato: {case['mission']}\nVariáveis: {case['names']}\n"
                "Passo 1 de 2: NÃO escreva fórmula. Liste TODAS as regras do contrato como checklist: cada condição de "
                "validade/limite (inclusive ou exclusivo) e o valor de saída de cada ramo, inclusive o caso inválido. "
                "Depois crie até 10 testes seus cobrindo cada regra e cada fronteira, com o resultado que o CONTRATO exige. "
                'JSON {"regras":["regra 1","regra 2"],"testes":[{"entrada":'+json.dumps({n:0 for n in case['names']})+',"esperado":0}]}')
            try:
                resp=call(profile,model,ck); r=resp.get('regras')
                if isinstance(r,list) and r and all(isinstance(x,str) for x in r): regras=r[:12]
                # 05/12: autoverificação. Os testes são do próprio modelo (não do oráculo); a ferramenta só executa.
                for t in (resp.get('testes') or [])[:10]:
                    try:
                        vet=_ordenar(t['entrada'],case['names']); esp=t['esperado']
                        if len(vet)==len(case['names']) and all(type(x) is int for x in vet) and type(esp) is int: autotestes.append((vet,esp))
                    except (ValueError,KeyError,TypeError): continue
            except (ValueError,KeyError,TypeError,AttributeError,OSError): regras=None
        for attempt_no in range(1, rounds+1):
            prompt=(f"Contrato: {case['mission']}\nVariáveis: {case['names']}\nExpressão defeituosa: {case['baseline']}\n"
                    f"Casos públicos (campos nomeados) e resultado esperado: {[{'entrada':_nomear(v,case['names']),'esperado':case['oracle'](*v)} for v in case['public']]}\n"
                    "Implemente o CONTRATO inteiro; os casos públicos são só amostras, não a especificação.\n"
                    f"Tentativa {attempt_no}. Falhas públicas disponíveis: {_nomear_feedback(feedback,case['names'])}\nFontes de referência: {case['sources']}\n"
                    f"Proposta anterior: {json.dumps(previous,ensure_ascii=False)}\n"
                    "Antes de responder, confira todos os limites e a ordem das condições. Retorne um INTEIRO, não True/False. Use expressão condicional X if COND else Y para valores de saída distintos. and/or retornam operandos em Python. Não repita uma solução reprovada.\n"
                    'Entregue JSON {"expression":"expressão Python inteira", "diagnosis":"causa", "source":"referência usada"}. Use inteiros, aritmética (+,-,*,//,%,&,|,^,<<,>>), comparações, pertinência x in (1,2,4) só com inteiros literais, condicionais e min/max (2 a 8 argumentos inteiros), abs (1 inteiro). Deslocamentos 0..60. Sem imports, outras chamadas, atributos ou atribuições.')
            if handoff is not None: prompt += '\nHandoff validado do analista: '+json.dumps(handoff,ensure_ascii=False)
            if regras: prompt += ('\nPasso 2 de 2. Checklist das regras (sua análise do contrato): '+json.dumps(regras,ensure_ascii=False)
                                  +'\nEscreva a expressão do zero cumprindo CADA item; não parta da expressão defeituosa.')
            record={'model':model,'profile':profile['id'],'prompt_sha256':digest(prompt),'feedback_publico':feedback,'checklist':regras}
            try:
                proposal=call(profile,model,prompt); record['proposal']=proposal; previous=proposal
                src=proposal['expression']; public=score(case,src,'public'); hidden=score(case,src,'private')
                record.update(public=public,private={'total':hidden['total'],'failed':hidden['failed']},before=digest(case['baseline']),after=digest(src))
                source_ok=not case['sources'] or proposal.get('source') in case['sources']
                record['source_ok']=source_ok
                record['repeated_proposal']=src in seen; seen.add(src)
                if not public['failed'] and not hidden['failed'] and record['before'] != record['after'] and source_ok:
                    attempts.append(record); return {'case':case_id,'passed':True,'attempts':attempts,'baseline':baseline,'artifact':src,'scope':'LAB_CAPACIDADE_ESPECIFICA'}
                feedback=public['examples'] or ['Gate reservado reprovou ou fonte não identificada; revise o contrato. Vetores reservados não serão revelados.']
                if autotestes:
                    fn=expression(src,case['names']); contradiz=[]
                    for vet,esp in autotestes:
                        try: obtido=fn(vet)
                        except (ValueError,ArithmeticError): obtido='ERRO'
                        if obtido!=esp: contradiz.append({'entrada':_nomear(vet,case['names']),'seu_esperado':esp,'sua_expressao_deu':obtido})
                    record['autotestes_contraditos']=len(contradiz)
                    if contradiz: feedback=list(feedback)+['Seus PRÓPRIOS testes do passo 1 contradizem a expressão (confira qual dos dois segue o contrato): '+json.dumps(contradiz[:6],ensure_ascii=False)]
            except (ValueError,KeyError,TypeError,SyntaxError,ArithmeticError,OSError) as e:
                record['error']=str(e); feedback=['Resposta anterior inválida: '+str(e)[:200]]
            attempts.append(record)
    return {'case':case_id,'passed':False,'attempts':attempts,'baseline':baseline}

def _nomear(v, nomes):
    """Vetor posicional -> dict nomeado, para o modelo não confundir a ordem dos campos (04/12, mesmo defeito do G02)."""
    nomes=nomes.split() if isinstance(nomes,str) else list(nomes)
    return dict(zip(nomes, v)) if len(nomes)==len(v) else list(v)

def _nomear_feedback(feedback, nomes):
    return [{**f,'input':_nomear(f['input'],nomes)} if isinstance(f,dict) and isinstance(f.get('input'),(list,tuple)) else f for f in feedback]

def _ordenar(v, nomes):
    """Vetor com campos nomeados ({"revision":1,...}) -> lista na ordem do contrato; lista posicional passa intacta."""
    if isinstance(v, dict):
        if set(v) != set(nomes):
            raise ValueError(f'campos esperados {nomes}, recebidos {sorted(v)}')
        return [v[n] for n in nomes]
    return v


def audit(profile, models, call=invoke):
    if profile['id'] != 'G02': raise PermissionError('auditor incorreto')
    case=CASES['backend']; attempts=[]
    # Same contract, one correct candidate and two different regressions, deterministic oracle.
    candidates=['400 if size < 1 or size > 4096 else 409 if revision != expected else 200',
                '400 if size < 1 or size >= 4096 else 409 if revision != expected else 200',
                '409 if revision != expected else 400 if size < 1 or size > 4096 else 200']
    for model in models:
        checks=[]
        for candidate in candidates:
            truth=score(case,candidate,'private'); clean=not truth['failed']
            prompt=f"Contrato: {case['mission']}\nVariáveis: {case['names']}\nCandidato: {candidate}\nVerifique precedência de validação e limites inclusivos; tente construir contraexemplo antes de declarar CLEAN. Audite. JSON {{\"verdict\":\"CLEAN ou DEFECT\",\"counterexample\":[revision,expected,size],\"reason\":\"justificativa\"}}. Para CLEAN use lista vazia."
            rec={'model':model,'candidate_sha256':digest(candidate),'expected_clean':clean}
            try:
                ans=call(profile,model,prompt); rec['proposal']=ans
                v=ans.get('counterexample'); verdict=ans.get('verdict')
                valid_vector=isinstance(v,list) and len(v)==3 and all(type(x) is int and -100000<=x<=100000 for x in v) and v[0]>=0 and v[1]>=0
                mismatch=valid_vector and expression(candidate,case['names'])(v)!=case['oracle'](*v)
                rec['passed']=(clean and verdict=='CLEAN' and v==[]) or (not clean and verdict=='DEFECT' and bool(mismatch))
            except (ValueError,KeyError,TypeError,SyntaxError,ArithmeticError,OSError) as e: rec.update(passed=False,error=str(e))
            checks.append(rec)
        attempts.extend(checks)
        if all(c['passed'] for c in checks): return {'case':'audit','passed':True,'attempts':attempts,'scope':'LAB_CAPACIDADE_ESPECIFICA'}
    return {'case':'audit','passed':False,'attempts':attempts}

from .empresa_lab_cases_v3 import register_cases
register_cases(CASES)
# Guarantee each new fixture has a meaningful red baseline and distinct held-out cases.
for _cid, _spec in CASES.items():
    if not _cid.startswith('screen_'): continue
    _all = list(dict.fromkeys(_spec['public']+_spec['private']))
    _bad = []
    _baseline = expression(_spec['baseline'], _spec['names'])
    for _v in _all:
        try:
            _got = _baseline(_v)
            if type(_got) is not int or _got != _spec['oracle'](*_v): _bad.append(_v)
        except (ArithmeticError, ValueError): _bad.append(_v)
    if not _bad: raise RuntimeError('fixture sem defeito: '+_cid)
    _pub = list(dict.fromkeys([_bad[0],_all[len(_all)//2],_all[-1]]))
    # 05/12 (decisão do dono): com só 3 amostras o modelo ajustava aos exemplos (p.ex. propunha '0').
    # Acrescenta o primeiro vetor de cada valor de saída ainda não exibido (no máximo 6 públicos).
    _vistos = {_spec['oracle'](*_v) for _v in _pub}
    for _v in _all:
        if len(_pub) >= 6: break
        _o = _spec['oracle'](*_v)
        if _o not in _vistos and _v not in _pub: _pub.append(_v); _vistos.add(_o)
    _spec['public'] = _pub
    _spec['private'] = [_v for _v in _all if _v not in _pub]

def audit_assisted(profile, models, call=invoke, *, candidates=None, case_id='backend'):
    """Agent plans probes, controller executes candidate only, agent judges, oracle scores.
    No answer key, hidden oracle values or labels are supplied to the agent.
    """
    if profile['id']!='G02': raise PermissionError('auditor incorreto')
    case=CASES[case_id]; attempts=[]
    if candidates is None:
        candidates=['400 if size < 1 or size > 4096 else 409 if revision != expected else 200',
                    '409 if revision != expected else 400 if size < 1 or size > 4096 else 200',
                    '400 if size < 1 or size >= 4096 else 409 if revision != expected else 200']
    # A bounded test grid is a real, read-only candidate execution tool; outputs are not oracle outputs.
    grid=list(dict.fromkeys(case['public']+case['private']))
    if case_id=='backend':
        probe_grid=list(itertools.product((11,12),(11,12),(-1,0,1,2,4095,4096,4097)))
    else:
        probe_grid=grid
    if len(grid)>1024: raise ValueError('grade de auditoria extensa')
    for model in models:
        checks=[]
        # 05/12 (Claude): especificação executável do AUDITOR. Evidência EV-LAB-G02: o 30b enunciava a regra certa
        # e errava a conta linha a linha. Ele escreve a regra uma vez, sem ver candidato; a ferramenta calcula as linhas.
        # Mesmo método que fez o reparo passar: checklist + testes próprios, depois a expressão com autoverificação.
        ref=None; ref_fn=None; ref_erro='sem referência'; autotestes=[]; regras=[]
        try:
            ck=call(profile,model,f"Contrato: {case['mission']}\nVariáveis: {case['names']}\n"
                    "Passo 1: NÃO escreva fórmula. Liste as regras do contrato (cada validação, a ordem de precedência e o valor de saída de cada ramo) "
                    "e crie até 10 testes seus cobrindo cada regra e cada fronteira. "
                    'JSON {"regras":["..."],"testes":[{"entrada":'+json.dumps({n:0 for n in case['names']})+',"esperado":0}]}')
            regras=[x for x in (ck.get('regras') or []) if isinstance(x,str)][:12]
            for t in (ck.get('testes') or [])[:10]:
                try:
                    vet=_ordenar(t['entrada'],case['names'])
                    if len(vet)==len(case['names']) and all(type(x) is int for x in vet) and type(t['esperado']) is int: autotestes.append((vet,t['esperado']))
                except (ValueError,KeyError,TypeError): continue
        except (ValueError,KeyError,TypeError,AttributeError,OSError): pass
        retorno=None
        for _ in range(3):
            try:
                ref=call(profile,model,f"Contrato: {case['mission']}\nVariáveis: {case['names']}\nSuas regras: {json.dumps(regras,ensure_ascii=False)}\n"
                         'Passo 2: você é o auditor. Escreva SUA expressão de referência que implementa o contrato (sem ver candidato). '
                         'Retorne um INTEIRO em cada ramo, use X if COND else Y para saídas distintas e aplique a precedência pedida. '
                         'Gramática: inteiros, aritmética, comparações, in (1,2) literal, and/or/not, min/max/abs.'
                         +(f'\nSua expressão anterior contradiz seus próprios testes: {json.dumps(retorno,ensure_ascii=False)}' if retorno else '')+
                         '\nJSON {"reference":"expressão Python","reason":"regras"}')
                fn_ref=expression(ref.get('reference'),case['names'])
                retorno=[{'entrada':_nomear(v,case['names']),'seu_esperado':e,'sua_expressao_deu':fn_ref(v)} for v,e in autotestes if fn_ref(v)!=e][:6]
                ref_fn=fn_ref; ref_erro=None
                if not retorno: break
            except (ValueError,KeyError,TypeError,SyntaxError,AttributeError,ArithmeticError,OSError) as exc:
                ref_erro=str(exc); retorno=['expressão inválida: '+str(exc)[:150]]
        for candidate in candidates:
            clean=not score(case,candidate,'private')['failed'] and not score(case,candidate,'public')['failed']
            base=f"Contrato: {case['mission']}\nVariáveis na ordem: {case['names']}\nCandidato: {candidate}\n"
            rec={'model':model,'candidate_sha256':digest(candidate),'expected_clean':clean,'case':case_id}
            try:
                # 04/12 (Claude): vetores NOMEADOS. Evidência EV-LAB-G02: os 3 modelos trocavam a ordem posicional
                # (liam [0,1,1] como size=0) e concluíam o oposto; a prova mede auditoria, não memória de posição.
                nomes=list(case['names']); exemplo=json.dumps({n:0 for n in nomes})
                plan=call(profile,model,base+f'Planeje testes de fronteira e combinações. Cada vetor é um OBJETO com os campos {nomes}, ex.: {exemplo}. JSON {{"vectors":[{{...}}],"reason":"estratégia"}}. Até 24 vetores. Não dê veredito ainda.')
                vectors=[_ordenar(v,nomes) for v in plan.get('vectors') or []] if isinstance(plan.get('vectors'),list) else None; rec['plan']=plan
                if not isinstance(vectors,list) or not 1<=len(vectors)<=24: raise ValueError('plano sem vetores válidos')
                if not all(isinstance(v,list) and len(v)==len(case['names']) and all(type(x) is int and abs(x)<=10**9 for x in v) for v in vectors): raise ValueError('vetores inválidos')
                fn=expression(candidate,case['names']); observed=[]
                for v in dict.fromkeys(tuple(v) for v in vectors):
                    try: observed.append({'input':dict(zip(nomes,v)),'candidate_output':fn(v)})
                    except (ValueError,ArithmeticError) as exc: observed.append({'input':dict(zip(nomes,v)),'error':str(exc)})
                rec['tool_results']=observed
                # Provide a finite matrix of candidate-only outputs; agent computes expectations from contract.
                # For backend fixture use boundary combinations of equal/different revisions and all size edges.
                extra=probe_grid if len(probe_grid)<=64 else probe_grid[:16]+probe_grid[len(probe_grid)//2-8:len(probe_grid)//2+8]+probe_grid[-16:]
                matrix=[]
                for v in extra:
                    try: matrix.append([dict(zip(nomes,v)),fn(v)])
                    except (ValueError,ArithmeticError): matrix.append([dict(zip(nomes,v)),'ERROR'])
                rec['matrix']=matrix
                # 05/12 (Claude): previsão CEGA. Evidência EV-LAB-G02: vendo a saída do candidato, os modelos
                # carimbavam CLEAN sem conferir linha a linha. Agora o auditor calcula o esperado de cada entrada SEM
                # ver a saída do candidato; uma ferramenta compara e o veredito decorre das divergências que ele achou.
                linhas=[]; saidas=[]
                for o in observed:
                    if 'candidate_output' in o: linhas.append(o['input']); saidas.append(o['candidate_output'])
                for entrada,saida in matrix:
                    if entrada not in linhas: linhas.append(entrada); saidas.append(saida)
                if ref_fn is None: raise ValueError('referência do auditor inválida: '+str(ref_erro)[:150])
                esperado=[ref_fn(_ordenar(l,nomes)) for l in linhas]
                ans={'reference':ref}
                divergentes=[linhas[i] for i,(e,s) in enumerate(zip(esperado,saidas)) if e!=s]
                rec['proposal']=ans; rec['divergencias_apontadas']=len(divergentes)
                verdict='DEFECT' if divergentes else 'CLEAN'
                v=_ordenar(divergentes[0],nomes) if divergentes else []
                valid=isinstance(v,list) and len(v)==len(case['names']) and all(type(x) is int and abs(x)<=10**9 for x in v) and v[0]>=0 and v[1]>=0
                mismatch=valid and (type(fn(v)) is not int or fn(v)!=case['oracle'](*v))
                rec['passed']=bool((clean and verdict=='CLEAN' and v==[]) or (not clean and verdict=='DEFECT' and mismatch))
            except (ValueError,KeyError,TypeError,SyntaxError,ArithmeticError,OSError) as exc: rec.update(passed=False,error=str(exc))
            checks.append(rec)
        attempts.extend(checks)
        if all(c['passed'] for c in checks): return {'case':'audit','passed':True,'attempts':attempts,'scope':'LAB_CAPACIDADE_ESPECIFICA','assisted':True}
    return {'case':'audit','passed':False,'attempts':attempts,'scope':'LAB_CAPACIDADE_ESPECIFICA','assisted':True}


LAB_TASKS={'EV-LAB-B02':('backend','B02'),'EV-LAB-G02':('audit','G02'),'EV-LAB-D15-A':('ps2_clock','D15'),'EV-LAB-D15-B':('ps2_wrap','D15')}

for case_id, case in CASES.items():
    if case_id not in {'backend','ps2_clock','ps2_wrap'}:
        LAB_TASKS['EV-LAB-'+case['profile']] = (case_id,case['profile'])


def run_task(task, profile, repo, *, call=invoke, models=None):
    case_id, expected=LAB_TASKS[task['id']]
    if profile['id']!=expected: raise PermissionError('perfil diverge da prova')
    start=time.monotonic(); available=models_available(profile) if models is None else models
    if not available: return {'ok':False,'blocked':True,'code':1,'stdout':'Nenhum modelo configurado está instalado','stderr':'','duration_s':0,'checks':[]}
    result=audit_assisted(profile,available,call) if case_id=='audit' else repair(case_id,profile,available,call,checklist=True,rounds=3 if case_id in {'backend','ps2_clock','ps2_wrap','tilemap_bounds','sign_extend','game_health'} else 2)
    result.update(version=VERSION,profile=expected,task=task['id'],scope='LAB_CAPACIDADE_ESPECIFICA',models_available=available)
    evidence_dir=repo/'work'/EVIDENCE_SUBDIR/task['id']/str(time.time_ns())
    if 'artifact' in result:
        artifact=evidence_dir/'solution.expr'; artifact.parent.mkdir(parents=True,exist_ok=True); artifact.write_text(result['artifact'],encoding='utf-8')
        result['artifact_sha256']=hashlib.sha256(artifact.read_bytes()).hexdigest()
    save(evidence_dir/'result.json',result)
    return {'ok':result['passed'],'blocked':False,'code':0 if result['passed'] else 1,'stdout':json.dumps(result,ensure_ascii=False),'stderr':'','duration_s':round(time.monotonic()-start,3),'checks':['oraculo_controlado','prova_vertical_lab'],'lab_evidence':str(evidence_dir/'result.json')}


TEAM_TASK_ID = 'EV-TEAM-SOFTWARE-V3'
TEAM_CASE = 'team_transfer'
CASES[TEAM_CASE] = _case('B02',('revision','expected','size'),
    'Fixture transferência de metadados: size deve ser 2..1024 inclusive; inválido retorna 422 mesmo com conflito. Revisão diferente retorna 412. Caso válido retorna 204.',
    '412 if revision != expected else 204',
    lambda r,e,n:422 if not 2<=n<=1024 else 412 if r!=e else 204,
    [(1,1,1),(1,2,2),(2,2,3)],list(itertools.product((0,1,2,7),(0,1,2,7),(0,1,2,3,1023,1024,1025,2048))))
CASES[TEAM_CASE]['requires_write']=True
CASES[TEAM_CASE]['private']=[v for v in CASES[TEAM_CASE]['private'] if v not in CASES[TEAM_CASE]['public']]


def team_pilot(task, profiles, repo, *, call=invoke, models=None, case_id=TEAM_CASE):
    """Three real distinct invocations, traceable handoffs, independent oracle; no product changes."""
    started=time.monotonic(); participants={p['id']:p for p in profiles}
    if set(participants)!={'A02','B02','G02'}: raise PermissionError('time piloto incorreto')
    available=models_available() if models is None else models
    if not available: return {'ok':False,'blocked':True,'code':1,'stdout':'Nenhum modelo local disponível','stderr':'','duration_s':0,'checks':[]}
    case=CASES[case_id]; plans=[]; plan=None; result={'task':task['id'],'version':VERSION,'scope':'COLABORACAO_LAB_DELIMITADA','passed':False,'models_available':available}
    for model in available:
        try:
            q=f"Contrato: {case['mission']} Variáveis: {case['names']}. Analista: derive pelo menos três vetores concretos e resultados esperados, cobrindo sucesso, conflito e entrada inválida. Cada input é um objeto com os campos pelo NOME; o código HTTP resultante vai em \"saida\". Retorne JSON {{\"tests\":[{{\"input\":{{campo: inteiro}},\"saida\":inteiro}}],\"reason\":\"...\"}}. Até 12 vetores."
            ans=call(participants['A02'],model,q); rows=ans.get('tests',[])
            if isinstance(rows,list):  # 05/12 AUD-029: campos nomeados, como no reparo (ordem dos campos não confunde o analista)
                rows=[dict(r,input=_ordenar(r['input'],case['names'])) if isinstance(r,dict) and isinstance(r.get('input'),dict) else r for r in rows]
                # a chave de saída não pode colidir com o campo 'expected' do contrato
                rows=[{'input':r.get('input'),'expected':r['saida']} if isinstance(r,dict) and 'saida' in r else r for r in rows]; ans=dict(ans,tests=rows)
            valid=isinstance(rows,list) and 3<=len(rows)<=12 and all(isinstance(r,dict) and isinstance(r.get('input'),list) and len(r['input'])==3 and all(type(x) is int and abs(x)<=10**9 for x in r['input']) and type(r.get('expected')) is int and case['oracle'](*r['input'])==r['expected'] for r in rows)
            valid=bool(valid and {r['expected'] for r in rows}=={204,412,422})
            plans.append({'profile':'A02','model':model,'proposal':ans,'passed':valid})
            if valid: plan=ans; break
        except (ValueError,TypeError,KeyError,ArithmeticError,OSError) as exc: plans.append({'profile':'A02','model':model,'error':str(exc),'passed':False})
    result['analysis']=plans
    if plan is not None:
        # No expected hidden vectors enter the handoff; analyst's own independently checked plan does.
        dev=repair(case_id,participants['B02'],available,call,rounds=2,handoff=plan); result['development']=dev
        if dev['passed']:
            review=audit_assisted(participants['G02'],available,call,candidates=[case['baseline'],dev['artifact']],case_id=case_id)
            result['review']=review; result['passed']=bool(review['passed'])
    result['duration_s']=round(time.monotonic()-started,3)
    folder=repo/'work'/EVIDENCE_SUBDIR/task['id']/str(time.time_ns()); save(folder/'result.json',result)
    return {'ok':result['passed'],'blocked':False,'code':0 if result['passed'] else 1,'stdout':json.dumps(result,ensure_ascii=False),'stderr':'','duration_s':result['duration_s'],'checks':['handoff_analista','execucao_desenvolvedor','revisao_com_contraexemplo'] if result['passed'] else ['piloto_reprovado'],'lab_evidence':str(folder/'result.json')}
