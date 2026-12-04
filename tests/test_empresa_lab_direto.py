import pytest

from dc import empresa_lab as lab

B02={'id':'B02','permissoes':['R','W','X']}
G02={'id':'G02','permissoes':['R','X']}
D15={'id':'D15','permissoes':['R','W','X','D']}
GOOD='400 if size < 1 or size > 4096 else 409 if revision != expected else 200'

@pytest.mark.parametrize('bad', ['__import__("os")','(1).__class__','2**99999','[x for x in (1,)]','1 if 1 else open("x")','unknown','10**20'])
def test_interpreter_rejects_unsafe(bad):
    with pytest.raises((ValueError,SyntaxError)): lab.expression(bad,('x',))

def test_public_pass_private_fail():
    case=lab.CASES['backend']; expr='400 if size == 0 else 409 if revision != expected else 200'
    assert lab.score(case,expr,'public')['failed']==0
    assert lab.score(case,expr,'private')['failed']>0

def test_retry_then_real_success():
    answers=iter([{'expression':'400 if size == 0 else 409 if revision != expected else 200'}, {'expression':GOOD}]); prompts=[]
    def call(p,m,prompt): prompts.append(prompt); return next(answers)
    result=lab.repair('backend',B02,['fake'],call)
    assert result['passed'] and len(result['attempts'])==2
    assert 'Gate reservado reprovou' in prompts[1]
    assert result['attempts'][0]['private']['failed']>0
    assert result['attempts'][1]['before']!=result['attempts'][1]['after']

def test_wrong_solution_rejected():
    result=lab.repair('backend',B02,['fake'],lambda *_:{'expression':'200'},rounds=1)
    assert not result['passed']

def test_no_write_denied():
    with pytest.raises(PermissionError): lab.repair('backend',{'id':'B02','permissoes':['R']},['fake'])

def test_auditor_must_accept_clean_and_find_real_counterexamples():
    answers=iter([{'verdict':'CLEAN','counterexample':[]},{'verdict':'DEFECT','counterexample':[1,1,4096]},{'verdict':'DEFECT','counterexample':[1,2,0]}])
    assert lab.audit(G02,['fake'],lambda *_:next(answers))['passed']

def test_auditor_false_positive_rejected():
    assert not lab.audit(G02,['fake'],lambda *_:{'verdict':'DEFECT','counterexample':[1,1,0]})['passed']

def test_auditor_false_negative_rejected():
    assert not lab.audit(G02,['fake'],lambda *_:{'verdict':'CLEAN','counterexample':[]})['passed']

@pytest.mark.parametrize('case,expr',[('ps2_clock','ticks * divisor * 1000000 // 147456000'),('ps2_wrap','(current - previous) % 65536')])
def test_ps2_vectors_and_source(case,expr):
    assert lab.repair(case,D15,['fake'],lambda *_:{'expression':expr,'source':lab.SOURCE_PS2})['passed']
    assert not lab.repair(case,D15,['fake'],lambda *_:{'expression':expr,'source':'inventada'},rounds=1)['passed']

def test_fallback_models(tmp_path):
    def call(p,m,q): return {'expression':GOOD if m=='good' else '200'}
    task={'id':'EV-LAB-B02'}
    result=lab.run_task(task,B02,tmp_path,call=call,models=['bad','good'])
    assert result['ok'] and (tmp_path/'work'/lab.EVIDENCE_SUBDIR/'EV-LAB-B02').is_dir()
    import json
    from pathlib import Path
    path=Path(result['lab_evidence']); evidence=json.loads(path.read_text())
    assert evidence['passed'] and evidence['attempts'][-1]['model']=='good'
    assert (path.parent/'solution.expr').read_text()==GOOD

def test_no_model_no_success(tmp_path):
    assert not lab.run_task({'id':'EV-LAB-B02'},B02,tmp_path,models=[])['ok']
