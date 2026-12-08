"""Oráculo: dc/native/worker_ia.py — worker persistente que distribui microtarefas entre PS4, Ollama e CPU.

Não editar para passar. Usa só falsos (nenhuma rede, nenhum modelo real).
"""
import json
import subprocess
import threading
from pathlib import Path
from types import SimpleNamespace

from dc.native import fila, worker_ia


def _repo(tmp_path: Path) -> Path:
    r = tmp_path / "repo"
    (r / "specs").mkdir(parents=True)
    (r / "tests").mkdir()
    (r / "specs" / "s.md").write_text("faça f() que devolve 1", encoding="utf-8")
    (r / "tests" / "test_o.py").write_text("def test_o(): pass\n", encoding="utf-8")
    return r


def _tarefa_ia(paths, recurso="ps4", modelo="ps4-9b", etapa="ia-f"):
    return fila.pedir(paths, "dc", "ferramentas", etapa, recurso_preferido=recurso, max_tentativas=2,
                      orcamento={"tipo": "ia_codigo", "spec": "specs/s.md", "oraculo": "tests/test_o.py",
                                 "saida": "dc/f.py", "modelo": modelo, "contexto": [], "timeout_s": 60})


def _fake_chamar(texto="```python\ndef f():\n    return 1\n```", backend="ps4:Qwen3.5-9B"):
    chamadas = []

    def chamar(modelo, prompt, **kw):
        chamadas.append({"modelo": modelo, "prompt": prompt})
        return {"texto": texto, "backend": backend, "segundos": 0.5, "tokens_saida": 9}
    chamar.chamadas = chamadas
    return chamar


def _fake_rodar(codigo=0, saida="1 passed in 0.1s"):
    vistos = []

    def rodar(argv, **kw):
        vistos.append({"argv": argv, "cwd": kw.get("cwd")})
        return subprocess.CompletedProcess(argv, codigo, stdout=saida, stderr="")
    rodar.vistos = vistos
    return rodar


def _cfg(tmp_path, repo):
    return worker_ia.Config(base=tmp_path / "base", slots={"ps4": repo, "ollama": repo, "cpu": repo})


def test_ia_aprovada_grava_saida_conclui_e_registra_metrica(tmp_path):
    repo = _repo(tmp_path)
    cfg = _cfg(tmp_path, repo)
    paths = cfg.paths()
    t = _tarefa_ia(paths)
    chamar, rodar = _fake_chamar(), _fake_rodar()
    r = worker_ia.rodada(cfg, "ps4", chamar=chamar, rodar=rodar)
    assert r["estado"] == "concluida" and r["tarefa"] == t["id"]
    assert (repo / "dc/f.py").read_text(encoding="utf-8") == "def f():\n    return 1\n"
    assert chamar.chamadas[0]["modelo"] == "ps4-9b" and "faça f()" in chamar.chamadas[0]["prompt"]
    assert "tests/test_o.py" in " ".join(rodar.vistos[0]["argv"]).replace("\\", "/")
    assert [x["estado"] for x in fila.listar(paths)] == ["CONCLUIDA"]
    aprovado = cfg.base / "aprovados" / t["id"] / "dc" / "f.py"
    assert aprovado.exists()
    m = [json.loads(l) for l in (cfg.base / "metricas.jsonl").read_text(encoding="utf-8").splitlines()]
    assert m[-1]["tipo"] == "ia_local" and m[-1]["equipamento"] == "ps4" and m[-1]["backend"] == "ps4:Qwen3.5-9B"
    assert m[-1]["passou"] is True and m[-1]["tarefa"] == t["id"] and "duracao_s" in m[-1]


def test_falha_devolve_erro_para_a_proxima_tentativa(tmp_path):
    repo = _repo(tmp_path)
    cfg = _cfg(tmp_path, repo)
    paths = cfg.paths()
    _tarefa_ia(paths)
    r1 = worker_ia.rodada(cfg, "ps4", chamar=_fake_chamar(), rodar=_fake_rodar(1, "E   assert 2 == 1\n1 failed"))
    assert r1["estado"] == "falhou"
    t = fila.listar(paths)[0]
    assert t["estado"] == "PENDENTE" and "assert 2 == 1" in t["erro"]
    chamar = _fake_chamar()
    r2 = worker_ia.rodada(cfg, "ps4", chamar=chamar, rodar=_fake_rodar())
    assert r2["estado"] == "concluida"
    assert "assert 2 == 1" in chamar.chamadas[0]["prompt"]


def test_slot_so_pega_tarefa_do_seu_recurso(tmp_path):
    repo = _repo(tmp_path)
    cfg = _cfg(tmp_path, repo)
    _tarefa_ia(cfg.paths(), recurso="ollama", modelo="ollama:qwen2.5-coder:7b")
    assert worker_ia.rodada(cfg, "ps4", chamar=_fake_chamar(), rodar=_fake_rodar()) is None
    r = worker_ia.rodada(cfg, "ollama", chamar=_fake_chamar(backend="ollama:qwen2.5-coder:7b"), rodar=_fake_rodar())
    assert r["estado"] == "concluida"


def test_deterministico_so_roda_argv_permitido(tmp_path):
    repo = _repo(tmp_path)
    cfg = _cfg(tmp_path, repo)
    paths = cfg.paths()
    ok = fila.pedir(paths, "dc", "ferramentas", "det-ok", recurso_preferido="cpu",
                    orcamento={"tipo": "deterministico", "argv": ["python", "-m", "dc.receitas_formato", "x.bin"], "timeout_s": 30})
    ruim = fila.pedir(paths, "dc", "ferramentas", "det-ruim", recurso_preferido="cpu", max_tentativas=1,
                      orcamento={"tipo": "deterministico", "argv": ["cmd", "/c", "del", "*"], "timeout_s": 30})
    rodar = _fake_rodar()
    estados = {}
    for _ in range(2):
        r = worker_ia.rodada(cfg, "cpu", chamar=_fake_chamar(), rodar=rodar)
        estados[r["tarefa"]] = r["estado"]
    assert estados == {ok["id"]: "concluida", ruim["id"]: "falhou"}
    assert len(rodar.vistos) == 1 and rodar.vistos[0]["argv"][1:3] == ["-m", "dc.receitas_formato"]
    m = [json.loads(l) for l in (cfg.base / "metricas.jsonl").read_text(encoding="utf-8").splitlines()]
    assert {x["tipo"] for x in m} == {"deterministico"}


def test_saida_fora_do_repo_e_recusada(tmp_path):
    repo = _repo(tmp_path)
    cfg = _cfg(tmp_path, repo)
    paths = cfg.paths()
    fila.pedir(paths, "dc", "ferramentas", "fuga", recurso_preferido="ps4", max_tentativas=1,
               orcamento={"tipo": "ia_codigo", "spec": "specs/s.md", "oraculo": "tests/test_o.py",
                          "saida": "../fora.py", "modelo": "ps4-9b", "contexto": [], "timeout_s": 60})
    r = worker_ia.rodada(cfg, "ps4", chamar=_fake_chamar(), rodar=_fake_rodar())
    assert r["estado"] == "falhou"
    assert not (tmp_path / "fora.py").exists()


def test_oraculo_nao_pode_ser_saida(tmp_path):
    repo = _repo(tmp_path)
    cfg = _cfg(tmp_path, repo)
    fila.pedir(cfg.paths(), "dc", "ferramentas", "trapaça", recurso_preferido="ps4", max_tentativas=1,
               orcamento={"tipo": "ia_codigo", "spec": "specs/s.md", "oraculo": "tests/test_o.py",
                          "saida": "tests/test_o.py", "modelo": "ps4-9b", "contexto": [], "timeout_s": 60})
    r = worker_ia.rodada(cfg, "ps4", chamar=_fake_chamar("```python\ndef test_o(): pass\n```"), rodar=_fake_rodar())
    assert r["estado"] == "falhou"


def test_metricas_acumuladas(tmp_path):
    base = tmp_path / "b"
    base.mkdir()
    linhas = [{"tipo": "ia_local", "equipamento": "ps4", "passou": True, "duracao_s": 2},
              {"tipo": "ia_local", "equipamento": "ollama", "passou": False, "duracao_s": 3},
              {"tipo": "deterministico", "equipamento": "cpu", "passou": True, "duracao_s": 1},
              {"tipo": "claude", "equipamento": "nuvem", "passou": True, "duracao_s": 5}]
    (base / "metricas.jsonl").write_text("\n".join(json.dumps(l) for l in linhas) + "\n", encoding="utf-8")
    s = worker_ia.resumo_metricas(base)
    assert s["por_tipo"]["ia_local"] == {"total": 2, "passou": 1, "duracao_s": 5}
    assert s["por_tipo"]["claude"]["total"] == 1
    assert s["por_equipamento"]["ps4"]["passou"] == 1


def test_loop_para_com_evento_e_respeita_trava(tmp_path):
    repo = _repo(tmp_path)
    cfg = _cfg(tmp_path, repo)
    parar = threading.Event()
    parar.set()
    assert worker_ia.loop(cfg, parar=parar, chamar=_fake_chamar(), rodar=_fake_rodar(), intervalo=0.01) == 0
    from dc.native.trava_unica import TravaUnica
    with TravaUnica(cfg.base / "worker_ia.lock"):
        assert worker_ia.loop(cfg, parar=threading.Event(), chamar=_fake_chamar(), rodar=_fake_rodar(), intervalo=0.01) == 2


def test_rodar_slot_ocioso_respeita_intervalo(tmp_path, monkeypatch):
    import threading
    from dc.native import worker_ia
    monkeypatch.setattr(worker_ia, "rodada", lambda *a, **k: None)
    parar = threading.Event()
    esperas = []
    class P:
        def is_set(self): return bool(esperas)
        def wait(self, s): esperas.append(s); return True
    worker_ia._rodar_slot(worker_ia.Config(base=tmp_path, slots={}), "cpu", None, None, P(), 7)
    assert esperas == [7]


def test_resposta_cortada_avisa_modelo_e_registra_metrica_de_falha(tmp_path):
    import json
    repo = _repo(tmp_path)
    cfg = _cfg(tmp_path, repo)
    paths = cfg.paths()
    _tarefa_ia(paths)

    def chamar(modelo, prompt, **kw):
        return {"texto": "explico\n```python\ndef f(:\n", "backend": "ps4:x", "segundos": 2.0,
                "tokens_saida": 8192, "cortada": True}
    r = worker_ia.rodada(cfg, "ps4", chamar=chamar, rodar=_fake_rodar(1, "E SyntaxError\n1 error"))
    assert r["estado"] == "falhou"
    assert "CORTADA" in fila.listar(paths)[0]["erro"]
    linhas = [json.loads(l) for l in (cfg.base / "metricas.jsonl").read_text(encoding="utf-8").splitlines()]
    assert linhas[-1]["passou"] is False and linhas[-1]["cortada"] is True and linhas[-1]["tokens_saida"] == 8192


def test_retry_envia_codigo_anterior(tmp_path):
    repo = _repo(tmp_path)
    cfg = _cfg(tmp_path, repo)
    paths = cfg.paths()
    _tarefa_ia(paths)
    worker_ia.rodada(cfg, "ps4", chamar=_fake_chamar("```python\ndef f():\n    return 2\n```"),
                     rodar=_fake_rodar(1, "E   assert 2 == 1\n1 failed"))
    chamar = _fake_chamar()
    worker_ia.rodada(cfg, "ps4", chamar=chamar, rodar=_fake_rodar())
    p = chamar.chamadas[0]["prompt"]
    assert "CÓDIGO DA TENTATIVA ANTERIOR" in p and "return 2" in p and "assert 2 == 1" in p


def test_refacao_herda_erro_e_codigo_da_rodada_anterior(tmp_path):
    repo = _repo(tmp_path)
    cfg = _cfg(tmp_path, repo)
    herdado = tmp_path / "h.py"
    herdado.write_text("def f():\n    return 7\n")
    fila.pedir(cfg.paths(), "dc", "ferramentas", "ia-f-r2", recurso_preferido="ps4", max_tentativas=2,
               orcamento={"tipo": "ia_codigo", "spec": "specs/s.md", "oraculo": "tests/test_o.py", "saida": "dc/f.py",
                          "modelo": "ps4-27b", "contexto": [], "timeout_s": 60,
                          "herda_erro": "E   assert 7 == 1", "herda_codigo": str(herdado)})
    chamar = _fake_chamar()
    worker_ia.rodada(cfg, "ps4", chamar=chamar, rodar=_fake_rodar())
    p = chamar.chamadas[0]["prompt"]
    assert "return 7" in p and "assert 7 == 1" in p and chamar.chamadas[0]["modelo"] == "ps4-27b"


def test_slot_sobrevive_a_excecao_na_rodada(tmp_path, monkeypatch):
    repo = _repo(tmp_path)
    cfg = _cfg(tmp_path, repo)
    parar = threading.Event()
    chamadas = []

    def rodada_falha(cfg_, slot, chamar=None, rodar=None):
        chamadas.append(slot)
        if len(chamadas) >= 3:
            parar.set()
        raise ValueError("falha recusada: worker não possui a lease")

    monkeypatch.setattr(worker_ia, "rodada", rodada_falha)
    slot = next(iter(cfg.slots))
    worker_ia._rodar_slot(cfg, slot, _fake_chamar(), _fake_rodar(), parar, 0.01)
    assert len(chamadas) >= 3  # continuou após as exceções em vez de morrer na primeira
