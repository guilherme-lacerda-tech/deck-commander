import pytest
from dc import fabrica_execucao_cli as m
import json
def test_cli(tmp_path,capsys):
 p=tmp_path/'p.json';c=tmp_path/'checkpoint';p.write_text(json.dumps(dict(jogo='gow1',etapas=[dict(id='a',depende=[],fingerprint='x')])))
 a=['gow1','--ate','a','--plano',str(p),'--checkpoint',str(c)]
 assert m.main(a+['--dry-run'])==0 and json.loads(capsys.readouterr().out)==[dict(id='a',estado='executar')] and not c.exists()
 assert m.main(a)==2 and not c.exists()
 assert m.main(a,{'a':lambda:'a'*64},lambda k,s:True)==0 and c.exists()
