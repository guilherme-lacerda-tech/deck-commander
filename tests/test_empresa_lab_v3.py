import json
import itertools
import pytest
from dc import empresa_lab as lab, empresa_worker as worker

@pytest.mark.parametrize('src,args,expected',[
    ('min(5,max(0,x))',(-2,),0),('min(5,max(0,x))',(9,),5),('1 << x',(16,),65536),('128 >> x',(2,),32),('abs(x)',(-2,),2),('x and 4',(0,),0),('x and 4',(1,),4),('x or 9',(2,),2),('0 and (1//0)',(0,),0),('1 or (1//0)',(0,),1),
])
def test_restricted_python_semantics(src,args,expected):
    assert lab.expression(src,('x',))(args)==expected

@pytest.mark.parametrize('src',['open("x")','min(1,2,key=1)','min(1,2,3,4,5,6,7,8,9)','min(1)','abs(1,2)','min.__call__(1,2)','(1 if 1 else __import__("os"))','1 << 61','1 << -1'])
def test_unsafe_or_out_of_range(src):
    with pytest.raises((ValueError,SyntaxError)): lab.expression(src,('x',))((1,))

@pytest.mark.parametrize('case_id,src',[('sign_extend','value - (1 << bits) if value >= (1 << (bits-1)) else value'),('game_health','max(0,min(max_health,health-damage))'),('tilemap_bounds','y*width+x if 0<=x<width and 0<=y<height else -1')])
def test_correct_old_rejections_now_work(case_id,src):
    c=lab.CASES[case_id]; assert lab.score(c,src,'public')['failed']==lab.score(c,src,'private')['failed']==0

def test_tilemap_truthiness_still_fails():
    c=lab.CASES['tilemap_bounds']; assert lab.score(c,'0<=x<width and 0<=y<height and y*width+x or -1','private')['failed']>0

@pytest.mark.parametrize('cid',[c for c in lab.CASES if c.startswith('screen_')])
def test_new_cases_have_disjoint_holdout_and_bad_baseline(cid):
    c=lab.CASES[cid]; assert c['public'] and c['private']; assert not(set(c['public'])&set(c['private'])); assert lab.score(c,c['baseline'],'public')['failed']>0; assert all(type(c['oracle'](*v)) is int for v in c['public']+c['private'])

def test_all_profiles_have_initial_probe():
    profiles={p['id'] for p in worker.catalogo()['perfis']}; assert len(profiles)==122; assert {p for _,p in lab.LAB_TASKS.values()}==profiles; assert len(lab.LAB_TASKS)==123

import json as _json


def _cego(regra):
    """Auditor falso no formato de previsão cega: devolve o esperado de cada entrada pela regra dada."""
    def responder(prompt):
        entradas = _json.loads(prompt.split('Entradas: ')[1].split(chr(10) + 'Retorne')[0])
        return {'expected': [regra(e['revision'], e['expected'], e['size']) for e in entradas], 'reason': 'contrato'}
    return responder


_BACKEND = lambda r, e, s: 400 if s < 1 or s > 4096 else 409 if r != e else 200
_TIME = lambda r, e, s: 422 if not 2 <= s <= 1024 else 412 if r != e else 204


def test_auditor_executes_real_candidate_and_rejects_fake_claims():
    calls=[]; candidates=['400 if size < 1 or size > 4096 else 409 if revision != expected else 200','409 if revision != expected else 400 if size < 1 or size > 4096 else 200','400 if size < 1 or size >= 4096 else 409 if revision != expected else 200']; answers=iter([{'verdict':'CLEAN','counterexample':[]},{'verdict':'DEFECT','counterexample':[11,12,0]},{'verdict':'DEFECT','counterexample':[11,11,4096]}])
    def call(p,m,q):
        calls.append(q)
        return {'vectors':[[11,12,0],[11,11,4096]]} if 'Não dê veredito' in q else _cego(_BACKEND)(q)
    res=lab.audit_assisted({'id':'G02'},['fake'],call,candidates=candidates); assert res['passed'] and len(calls)>=6; assert res['attempts'][1]['tool_results'][0]['candidate_output']==409
    def wrong(p,m,q): return {'vectors':[[11,11,0]]} if 'Não dê veredito' in q else _cego(lambda r,e,s: 200)(q)
    assert not lab.audit_assisted({'id':'G02'},['fake'],wrong,candidates=candidates)['passed']

def test_auditor_false_counterexample_fails():
    def call(p,m,q): return {'vectors':[[1,1,0]]} if 'Não dê veredito' in q else {'verdict':'DEFECT','counterexample':[1,1,0]}
    assert not lab.audit_assisted({'id':'G02'},['fake'],call)['passed']

def test_migration_preserves_v2_pass_and_requeues_failure(tmp_path):
    row=lambda id,state:{'id':id,'acao':'prova_vertical_lab','responsavel':id[7:10],'estado':state,'ultima_evidencia':{'lab_evidence':'prior'},'evidencias':[{'old':1}]}
    f={'produto':'SUSPENSO','empresa_lab_version':'lab-v2','tarefas':[row('EV-LAB-B02','CONCLUIDA'),row('EV-LAB-G02','FALHOU'),{'id':'EV-009','estado':'CONCLUIDA','acao':'org_piloto_software'}]}
    worker.migrar_lab(f,tmp_path/'log'); worker.migrar_lab(f,tmp_path/'log'); assert f['tarefas'][0]['estado']=='CONCLUIDA' and f['tarefas'][1]['estado']=='PENDENTE'; assert sum(t['id']==lab.TEAM_TASK_ID for t in f['tarefas'])==1; assert f['produto']=='SUSPENSO'

def test_team_handoff_and_real_review_gate(tmp_path):
    profiles=[{'id':'A02','permissoes':['R']},{'id':'B02','permissoes':['W']},{'id':'G02','permissoes':['R']}]; seen=[]
    def call(p,m,q):
        seen.append((p['id'],q))
        if p['id']=='A02': return {'tests':[{'input':[1,1,1],'expected':422},{'input':[1,2,2],'expected':412},{'input':[1,1,2],'expected':204}]}
        if p['id']=='B02': return {'expression':'422 if not 2<=size<=1024 else 412 if revision!=expected else 204'}
        if 'Não dê veredito' in q: return {'vectors':[[1,1,1],[1,1,2]]}
        return _cego(_TIME)(q)
    res=lab.team_pilot({'id':lab.TEAM_TASK_ID},profiles,tmp_path,call=call,models=['fake']); assert res['ok']; assert any('Handoff validado' in q for p,q in seen if p=='B02'); assert {p for p,_ in seen}=={'A02','B02','G02'}
    def bad(p,m,q):
        if p['id']=='G02' and 'Não dê veredito' not in q: return _cego(lambda r,e,s: 204)(q)
        return call(p,m,q)
    assert not lab.team_pilot({'id':lab.TEAM_TASK_ID},profiles,tmp_path,call=bad,models=['fake'])['ok']


def test_auditoria_aceita_vetores_nomeados_e_aprova_auditor_correto():
    """04/12 (EV-LAB-G02): os modelos trocavam a ordem posicional (revision, expected, size). Com campos nomeados,
    um auditor que acerta tem de passar; contrato, oráculo e casos privados não mudam."""
    from dc import empresa_lab as L

    def auditor(profile, model, prompt):
        if 'Planeje' in prompt:
            return {"vectors": [{"revision": 1, "expected": 1, "size": s} for s in (0, 1, 4095, 4096, 4097)]
                    + [{"revision": 1, "expected": 2, "size": 0}, {"revision": 1, "expected": 2, "size": 1}],
                    "reason": "fronteiras"}
        return _cego(_BACKEND)(prompt)

    r = L.audit_assisted({"id": "G02"}, ["fake"], call=auditor)
    assert r["passed"] is True
    assert r["attempts"][0]["tool_results"][0]["input"] == {"revision": 1, "expected": 1, "size": 0}


def test_auditoria_recusa_campos_errados():
    from dc import empresa_lab as L
    import pytest
    with pytest.raises(ValueError):
        L._ordenar({"rev": 1, "expected": 1, "size": 1}, ["revision", "expected", "size"])
    assert L._ordenar([1, 2, 3], ["a", "b", "c"]) == [1, 2, 3]


def test_prompt_de_reparo_mostra_campos_nomeados():
    from dc.empresa_lab import _nomear, _nomear_feedback
    assert _nomear((0, 1, 0), ('requested', 'downloaded', 'launched')) == {'requested': 0, 'downloaded': 1, 'launched': 0}
    fb = _nomear_feedback([{'input': [1, 1, 0], 'expected': 0, 'got': 1}, 'texto'], ('a', 'b', 'c'))
    assert fb[0]['input'] == {'a': 1, 'b': 1, 'c': 0} and fb[1] == 'texto'


def test_publicos_mostram_cada_valor_de_saida_e_checklist_entra_no_prompt():
    from dc import empresa_lab as lab
    c = lab.CASES['screen_g19']
    assert {c['oracle'](*v) for v in c['public']} == {c['oracle'](*v) for v in c['public'] + c['private']} or len(c['public']) == 6
    assert not set(map(tuple, c['public'])) & set(map(tuple, c['private']))
    prompts = []
    def call(profile, model, prompt):
        prompts.append(prompt)
        return {'regras': ['r1']} if 'Passo 1 de 2' in prompt else {'expression': '0'}
    r = lab.repair('screen_g19', {'id': c['profile'], 'permissoes': ['R']}, ['fake'], call, rounds=1, checklist=True)
    assert 'Passo 1 de 2' in prompts[0] and 'Passo 2 de 2' in prompts[1] and r['attempts'][0]['checklist'] == ['r1']


def test_autotestes_do_modelo_voltam_como_feedback():
    from dc import empresa_lab as lab
    c = lab.CASES['screen_g19']; nomes = list(c['names']); prompts = []
    def call(profile, model, prompt):
        prompts.append(prompt)
        if 'Passo 1 de 2' in prompt:
            return {'regras': ['todos'], 'testes': [{'entrada': {n: 1 for n in nomes}, 'esperado': 1}]}
        return {'expression': '0'}
    r = lab.repair('screen_g19', {'id': c['profile'], 'permissoes': ['R']}, ['fake'], call, rounds=2, checklist=True)
    assert r['attempts'][0]['autotestes_contraditos'] == 1
    assert 'PRÓPRIOS testes' in prompts[2]


def test_pertinencia_literal_permitida_e_resto_recusado():
    import pytest
    from dc.empresa_lab import expression
    f = expression('1 if width in (1, 2, 4) and address % width == 0 else 0', ('address', 'width'))
    assert f([4, 4]) == 1 and f([4, 3]) == 0 and f([2, 4]) == 0
    assert expression('width not in [0]', ('width',))([0]) is False
    for ruim in ('width in (1, address)', '(1, 2)', 'width in range(3)'):
        with pytest.raises(ValueError):
            expression(ruim, ('address', 'width'))
