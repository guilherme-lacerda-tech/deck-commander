import json
from types import SimpleNamespace

from dc.native import fila
from tools import recuperar_falhas as rf


def _falhar(paths, etapa, recurso="ps4", erro="E boom"):
    orc = {"tipo": "ia_codigo", "saida": "dc/x.py", "oraculo": "tests/test_x.py", "modelo": "ps4-9b"}
    t = fila.pedir(paths, "dc", "pacote", etapa, max_tentativas=1, recurso_preferido=recurso, orcamento=orc, prioridade=4)
    fila.reservar(paths, "w", lease_segundos=60, recursos={recurso})
    fila.falhar(paths, t["id"], "w", erro)
    return t


def _metricas(base, linhas):
    import time
    with (base / "metricas.jsonl").open("w", encoding="utf-8") as f:
        for modelo, n, ok in linhas:
            for i in range(n):
                f.write(json.dumps({"tipo": "ia_local", "ts": time.time(), "modelo": modelo, "etapa": "A-r2",
                                    "passou": i < ok, "inferencia_s": 120}) + "\n")


def test_cria_r2_herdando_erro_e_codigo_e_respeita_rotacao(tmp_path):
    """Reparo vai para o braço de maior aprovação/hora medida (roteador), não para uma rotação fixa."""
    paths = SimpleNamespace(state=tmp_path / "estado")
    _metricas(tmp_path, [("nuvem:auto", 20, 18), ("ps4-27b", 40, 0)])
    slot = tmp_path / "slot_ps4"
    (slot / "dc").mkdir(parents=True)
    (slot / "dc" / "x.py").write_text("def f():\n    return 2\n")
    _falhar(paths, "M09-01-x")
    rel = rf.recuperar(tmp_path, {"ps4": slot, "nuvem": slot}, fila)
    assert rel["criadas"] == ["M09-01-x-r2"]
    novo = [t for t in fila.listar(paths) if t["etapa"] == "M09-01-x-r2"][0]
    assert novo["recurso_preferido"] == "nuvem" and novo["orcamento"]["modelo"] == "nuvem:auto"
    assert novo["prioridade"] == 5 and "E boom" in novo["orcamento"]["herda_erro"]
    assert "return 2" in open(novo["orcamento"]["herda_codigo"]).read()
    assert rf.recuperar(tmp_path, {"ps4": slot}, fila)["criadas"] == []   # r2 viva: nada novo


def test_r3_vai_para_ollama_e_apos_r4_vai_para_revisao(tmp_path):
    """Sem braço com chance medida (todos ≥ 30 reparos e < 3%), a etapa vai direto à revisão do oráculo."""
    paths = SimpleNamespace(state=tmp_path / "estado")
    _metricas(tmp_path, [("ollama:qwen3-coder:30b", 300, 3), ("ps4-27b", 40, 0)])
    _falhar(paths, "M09-03-z-r4", recurso="ps4")
    rel = rf.recuperar(tmp_path, {"ollama": tmp_path, "ps4": tmp_path}, fila)
    assert "M09-03-z" in rel["revisao"] and "M09-03-z-r5" not in rel["criadas"]
    assert "M09-03-z" in json.loads((tmp_path / "revisao_oraculo.json").read_text())
    _falhar(paths, "M09-02-y-r2", recurso="ollama")
    rel = rf.recuperar(tmp_path, {"ollama": tmp_path, "ps4": tmp_path}, fila)
    assert rel["criadas"] == [] and "M09-02-y" in rel["revisao"]
    _metricas(tmp_path, [("ps4-27b", 40, 20)])
    _falhar(paths, "M09-04-w-r2", recurso="ollama")
    assert rf.recuperar(tmp_path, {"ollama": tmp_path, "ps4": tmp_path}, fila)["criadas"] == ["M09-04-w-r3"]
    t3 = [t for t in fila.listar(paths) if t["etapa"] == "M09-04-w-r3"][0]
    assert t3["recurso_preferido"] == "ps4" and t3["orcamento"]["modelo"] == "ps4-27b"



def test_falha_de_infraestrutura_nao_gasta_rodada_do_modelo():
    assert rf._infra("Erro ao ler arquivos: [Errno 2] No such file or directory: 'C:\\\\dev\\\\dc-ws-ps4\\\\specs\\\\x.md'")
    assert rf._infra("PermissionError: prompt contém dado pessoal/caminho local; não enviado à nuvem")
    assert not rf._infra("Erro no oráculo: Oráculo falhou: 1 failed")
    assert not rf._infra("")
