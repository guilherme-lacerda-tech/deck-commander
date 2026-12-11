"""Recuperação real da fila entre processos, em diretório temporário."""
import json
import subprocess
import sys
from types import SimpleNamespace
from dc.native import fila

def test_lease_sobrevive_a_fim_de_processo(tmp_path):
    paths = SimpleNamespace(state=tmp_path)
    original = fila.pedir(paths, 'teste', 'ps3', 'recuperar', recurso_preferido='ollama')
    script = '''from pathlib import Path
from types import SimpleNamespace
from dc.native import fila
import sys
p=SimpleNamespace(state=Path(sys.argv[1]))
t=fila.reservar(p, "processo-morto", recursos={"ollama"}, agora=10, lease_segundos=5)
print(t["id"])
'''
    child = subprocess.run([sys.executable, '-c', script, str(tmp_path)], capture_output=True, text=True, check=True)
    assert child.stdout.strip() == original['id']
    assert fila.recuperar_leases(paths, agora=16) == [original['id']]
    restarted = fila.reservar(paths, 'novo-processo', recursos={'ollama'}, agora=17)
    assert restarted['id'] == original['id']
    assert restarted['erro'] == 'lease expirado; retomável'

def test_escritores_concorrentes_preservam_todas_tarefas(tmp_path):
    script = '''from pathlib import Path
from types import SimpleNamespace
from dc.native import fila
import sys
p=SimpleNamespace(state=Path(sys.argv[1]))
for i in range(12):
    fila.pedir(p, "concorrencia", "ps3", sys.argv[2]+"-"+str(i))
'''
    processes = [subprocess.Popen([sys.executable,'-c',script,str(tmp_path),str(i)]) for i in range(4)]
    assert all(p.wait(timeout=30) == 0 for p in processes)
    records = fila.listar(SimpleNamespace(state=tmp_path))
    assert len(records) == 48
    assert len({t['etapa'] for t in records}) == 48
