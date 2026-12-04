import pytest

from dc import empresa_lab as lab
from dc import empresa_worker as worker

GOOD='400 if size < 1 or size > 4096 else 409 if revision != expected else 200'

def test_alias_and_order():
    assert lab.select_models(['qwen3-coder-local:latest','qwen2.5-coder:7b'],['qwen2.5-coder:7b','qwen3-coder-local','qwen3-coder-local:latest','missing'])==['qwen2.5-coder:7b','qwen3-coder-local:latest']

def test_feedback_changes_even_same_failure():
    prompts=[]
    def call(p,m,q): prompts.append(q); return {'expression':'200'}
    result=lab.repair('backend',{'id':'B02','permissoes':['W']},['fake'],call)
    assert not result['passed'] and len(set(prompts))==3 and '"expression": "200"' in prompts[1]

def test_ps2_actual_readonly_profile():
    p=next(p for p in worker.catalogo()['perfis'] if p['id']=='D15')
    assert 'W' not in p['permissoes']
    result=lab.repair('ps2_wrap',p,['fake'],lambda *_:{'expression':'(current - previous) % 65536','source':lab.SOURCE_PS2})
    assert result['passed']

SOLUTIONS={
 'save_conflict':'0 if same_hash else 3 if local_changed == remote_changed else 1 if local_changed else 2',
 'stream_budget':'1 if available >= 0 and video >= 0 and audio >= 0 and reserve >= 0 and video + audio + reserve <= available else 0',
 'resource_budget':'1 if free_ram >= 0 and model_ram >= 0 and reserve >= 0 and model_ram + reserve <= free_ram else 0',
 'tilemap_bounds':'y*width+x if 0<=x<width and 0<=y<height else -1',
 'sign_extend':'value - (256 if bits == 8 else 65536) if value >= (128 if bits == 8 else 32768) else value',
 'frame_budget':'1 if frame_us > 0 and target_fps > 0 and frame_us*target_fps <= 1000000 else 0',
 'storage_plan':'1 if free>=0 and download>=0 and install>=0 and reserve>=0 and download+install+reserve<=free else 0',
 'game_health':'0 if health-damage<0 else max_health if health-damage>max_health else health-damage',
}
@pytest.mark.parametrize('case_id',SOLUTIONS)
def test_new_case_correct_and_wrong(case_id):
    c=lab.CASES[case_id]; p={'id':c['profile'],'permissoes':['R']}
    assert lab.repair(case_id,p,['fake'],lambda *_:{'expression':SOLUTIONS[case_id]})['passed']
    assert not lab.repair(case_id,p,['fake'],lambda *_:{'expression':c['baseline']},rounds=1)['passed']

def test_migrate_previous_failed_once(tmp_path):
    row={'id':'EV-LAB-B02','acao':'prova_vertical_lab','responsavel':'B02','estado':'FALHOU','tentativas':1,'ultima_evidencia':{'sha256':'old'},'evidencias':[{'sha256':'old'}]}
    f={'produto':'SUSPENSO','empresa_lab_version':'lab-v1','tarefas':[row]}
    worker.migrar_lab(f,tmp_path/'log'); worker.migrar_lab(f,tmp_path/'log')
    assert row['estado']=='PENDENTE' and row['tentativas']==0 and row['evidencias']==[{'sha256':'old'}]
    assert len(row['historico_requalificacao'])==1 and len(f['tarefas'])==len(lab.LAB_TASKS)
    assert f['produto']=='SUSPENSO'

def test_case_profiles_all_in_catalog():
    ids={p['id'] for p in worker.catalogo()['perfis']}
    assert len(ids)==122 and all(p in ids for _,p in lab.LAB_TASKS.values())
