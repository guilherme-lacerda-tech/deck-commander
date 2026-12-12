from dc.native.backlog_ppu_local import expandir
from dc.native.backlog_ps4_local import expandir as expandir_ps4

def test_expansao_idempotente_e_oraculos_independentes(tmp_path):
    repo=tmp_path/'repo'; a=tmp_path/'a'; b=tmp_path/'b'
    for path in (repo,a,b): path.mkdir()
    first=expandir(repo,{'ollama':a,'ps4':b})
    assert [task['id'] for task in first]==['DYN-PS3-PPU-ORIS','DYN-PS3-PPU-XORI','DYN-PS3-PPU-XORIS']
    assert first[1]['depends']==first[0]['id']
    assert expandir(repo,{'ollama':a,'ps4':b})==first
    for task in first:
        assert (repo/task['test']).read_bytes()==(a/task['test']).read_bytes()==(b/task['test']).read_bytes()

def test_correcao_ps4_tem_predecessor_e_oraculo(tmp_path):
    repo=tmp_path/'repo'; slot=tmp_path/'slot'; repo.mkdir(); slot.mkdir()
    task=expandir_ps4(repo,{'ps4':slot})[0]
    assert task['depends']=='AUTO-PS4-MEM-TYPES-FIX'
    assert (repo/task['test']).read_bytes()==(slot/task['test']).read_bytes()
    assert expandir_ps4(repo,{'ps4':slot})[0]==task
