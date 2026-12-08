import json, sys, sqlite3, subprocess, zipfile
from pathlib import Path
import pytest
from tools import deck_preflight_leve as p

def test_ledger(tmp_path):
    db=tmp_path/'budget.db'
    for i in range(75):assert p.reserve(db,'celular')==(i+1)*2_000_000
    with pytest.raises(ValueError):p.reserve(db,'celular')
    assert p.reserve(db,'outra')==2_000_000

def test_invalid_session(tmp_path):
    with pytest.raises(ValueError):p.reserve(tmp_path/'x','../../x')

@pytest.mark.parametrize('root',['relative','/a/../b','/a//b','/a;evil','//a'])
def test_root(root):
    with pytest.raises(ValueError):p.absolute(root)

def test_preflight_transport(tmp_path):
    calls=[]
    def fake(argv,data):
        calls.append((argv,data)); return (('banner\n'+p.MARK+json.dumps({'jogos':{j:{} for j in p.GAMES}})+'\n').encode(),b'')
    result=p.run('/home/deck/native/ps2-auto',tmp_path/'b','celular',identity_source='import os,re',transport=fake,argv=['ssh','fake'])
    assert len(calls)==1 and result['trafego']['reserva_acumulada_bytes']==2_000_000
    assert result['trafego']['payload_aplicacao_bytes']>0
    assert b"probe('/home/deck/native/ps2-auto'" in calls[0][1]
    assert result['trafego']['medicao_faturada'] is False

def test_fail_charged(tmp_path):
    def fail(*a):raise RuntimeError('offline')
    db=tmp_path/'b'
    with pytest.raises(RuntimeError):p.run('/home/deck/native/ps2-auto',db,'celular',identity_source='',transport=fail,argv=['ssh'])
    assert p.reserve(db,'celular')==4_000_000

def test_invalid_result(tmp_path):
    with pytest.raises(ValueError):p.run('/root',tmp_path/'b','x',identity_source='',transport=lambda *a:(b'bad',b''),argv=['ssh'])

def test_real_bounded_transport():
    a,b=p.bounded_transport([sys.executable,'-c','import sys; sys.stdout.buffer.write(sys.stdin.buffer.read())'],b'hello')
    assert a==b'hello' and b==b''

def test_output_cap():
    with pytest.raises(RuntimeError):p.bounded_transport([sys.executable,'-c','print("x"*10000)'],b'',cap=100)

def test_timeout():
    with pytest.raises(TimeoutError):p.bounded_transport([sys.executable,'-c','import time;time.sleep(3)'],b'',timeout=.1)

def test_remote_probe_missing_games(tmp_path):
    # Executes only the reviewed remote probe locally with synthetic folders.
    scope={'os':__import__('os'),'re':__import__('re'),'disco':lambda p: {},'sha256':lambda p:'','resolver_disco':__import__('dc.motor_ps2_identidade',fromlist=['x']).resolver_disco}
    exec(p.REMOTE,scope)
    result=scope['probe'](str(tmp_path),{})
    assert set(result['jogos'])==set(p.GAMES) and result['jogos_executados']==0
    assert not result['jogos']['gow1']['disco_presente'] and result['sandbox']['workspace_gravavel_testado'] is False
