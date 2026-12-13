"""Correções estruturais da Empresa Virtual (13/12/2026): trava da fila, portão no mesmo commit,
recuperação de paradas/órfãs, escalonamento por causa, autoria real e guarda de privacidade."""
import json
import multiprocessing as mp
import os
import subprocess
import sys
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

from dc.native import fila
from tools import escalar_pago, integrar_implementacoes as integ, publicar_aprovados as pub, recuperar_falhas as rec

SUITE_OK = lambda r: {"completo": True, "falhas": [], "resumo": "1 passed"}


# --------------------------------------------------------------------------- 1. concorrência da fila
def _segura_trava(state: str, segundos: float, pronto) -> None:
    import msvcrt
    lock = Path(state) / "native" / "fila.lock"
    lock.parent.mkdir(parents=True, exist_ok=True)
    with lock.open("a+b") as f:
        f.seek(0, 2)
        if f.tell() == 0:
            f.write(b"0"); f.flush()
        f.seek(0)
        msvcrt.locking(f.fileno(), msvcrt.LK_LOCK, 1)
        pronto.set()
        time.sleep(segundos)
        f.seek(0)
        msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)


def _produtor(state: str, n: int, tag: str) -> None:
    paths = SimpleNamespace(state=Path(state))
    for i in range(n):
        t = fila.pedir(paths, "dc", "e", f"{tag}-{i}", orcamento={"tipo": "x"})
        r = fila.reservar(paths, f"w-{tag}", lease_segundos=60)
        if r:
            fila.concluir(paths, r["id"], f"w-{tag}")


@pytest.mark.skipif(os.name != "nt", reason="trava msvcrt só existe no Windows")
def test_trava_espera_alem_dos_10s_do_msvcrt_e_nao_perde_tarefas(tmp_path):
    """Antes: LK_LOCK desistia em ~10 s com OSError 36 "Resource deadlock avoided" (derrubou slots e o publicador)."""
    state = tmp_path / "estado"
    ctx = mp.get_context("spawn")
    pronto = ctx.Event()
    dono = ctx.Process(target=_segura_trava, args=(str(state), 12.0, pronto))
    dono.start()
    assert pronto.wait(30)
    prods = [ctx.Process(target=_produtor, args=(str(state), 15, f"p{k}")) for k in range(4)]
    for p in prods:
        p.start()
    for p in prods + [dono]:
        p.join(180)
    assert all(p.exitcode == 0 for p in prods), [p.exitcode for p in prods]
    tarefas = fila.listar(SimpleNamespace(state=state))
    assert len(tarefas) == 60 and len({t["etapa"] for t in tarefas}) == 60  # nenhuma atualização perdida
    assert all(t["estado"] == fila.CONCLUIDA for t in tarefas)


def test_trava_expira_com_timeout_explicito_e_nao_com_falso_deadlock():
    class Msvcrt:
        LK_NBLCK = 2
        def locking(self, *a):
            raise OSError(36, "Resource deadlock avoided")
    class F:
        def seek(self, *a): pass
        def fileno(self): return 0
    with pytest.raises(TimeoutError):
        fila._travar_arquivo(F(), Msvcrt(), espera_s=0.3)


def test_leitura_momentaneamente_bloqueada_nunca_vira_fila_vazia(tmp_path, monkeypatch):
    """Ler a fila durante a troca atômica (Windows) devolvia [] e a gravação seguinte apagaria a fila inteira."""
    paths = SimpleNamespace(state=tmp_path / "estado")
    fila.pedir(paths, "dc", "e", "A", orcamento={"tipo": "x"})
    real = Path.read_text
    falhas = {"n": 0}
    def read_text(self, *a, **k):
        if self.name == "fila.json" and falhas["n"] < 3:
            falhas["n"] += 1
            raise PermissionError(13, "Acesso negado")
        return real(self, *a, **k)
    monkeypatch.setattr(Path, "read_text", read_text)
    fila.pedir(paths, "dc", "e", "B", orcamento={"tipo": "x"})
    monkeypatch.undo()
    assert {t["etapa"] for t in fila.listar(paths)} == {"A", "B"}


def test_atualizar_externo_respeita_a_trava(tmp_path):
    paths = SimpleNamespace(state=tmp_path / "estado")
    t = fila.pedir(paths, "dc", "e", "A", orcamento={"tipo": "x"})
    fila.atualizar(paths, lambda ts: [x.update(prioridade=7) for x in ts if x["id"] == t["id"]])
    assert fila.listar(paths)[0]["prioridade"] == 7


# --------------------------------------------------------------------------- 2. portão no mesmo commit
def _git(cwd, *a):
    return subprocess.run(["git", *a], cwd=cwd, check=True, capture_output=True, text=True).stdout


def _repo(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init", "-q"); _git(repo, "config", "user.email", "t@t"); _git(repo, "config", "user.name", "t")
    (repo / "tests").mkdir()
    (repo / "tests" / "test_a.py").write_text("def test_a():\n    pass\n")
    (repo / "dc").mkdir()
    (repo / "dc" / "a.py").write_text("def velha():\n    return 1\n")
    _git(repo, "add", "-A"); _git(repo, "commit", "-q", "-m", "base")
    return repo


def _candidato(base, autor=None):
    paths = SimpleNamespace(state=base / "estado")
    t = fila.pedir(paths, "dc", "pacote", "A", orcamento={"tipo": "ia_codigo", "saida": "dc/a.py",
                                                          "oraculo": "tests/test_a.py", "modelo": "qwen"})
    r = fila.reservar(paths, "w", lease_segundos=60)
    fila.concluir(paths, r["id"], "w")
    if autor:
        fila.atualizar(paths, lambda ts: [x.update(autor_impl=autor, worker=integ.worker_de(autor)) for x in ts])
    ap = base / "aprovados" / t["id"] / "dc" / "a.py"
    ap.parent.mkdir(parents=True)
    ap.write_text("def velha():\n    return 1\n\ndef nova():\n    return 2\n")
    return paths


def _suite_por_arquivos(copia):
    """Falha todo test_novo_*.py presente na cópia (oráculo de trabalho futuro, ainda sem implementação)."""
    falhas = sorted(f"tests/{p.name}::test_x" for p in (Path(copia) / "tests").glob("test_novo_*.py"))
    return {"completo": True, "falhas": falhas, "resumo": "ok"}


def test_oraculo_novo_commitado_durante_validacao_nao_vira_falsa_regressao(tmp_path):
    repo = _repo(tmp_path)
    base = tmp_path / "base"
    _candidato(base)
    def oraculo_e_planejador_commitam(r, o):
        # o planejador commita um oráculo novo (que falha) enquanto o portão valida o candidato
        (repo / "tests" / "test_novo_c2.py").write_text("def test_x():\n    assert False\n")
        _git(repo, "add", "tests/test_novo_c2.py"); _git(repo, "commit", "-q", "-m", "Planeja C2")
        return True
    rel = pub.publicar(base, repo, {}, fila, rodar_oraculo=oraculo_e_planejador_commitam, rodar_suite=_suite_por_arquivos)
    assert rel["publicadas"] == ["A"], rel.get("motivos")


def test_edicao_nao_commitada_de_outra_sessao_nao_entra_na_suite(tmp_path):
    repo = _repo(tmp_path)
    base = tmp_path / "base"
    _candidato(base)
    (repo / "tests" / "test_novo_sujo.py").write_text("def test_x():\n    assert False\n")  # não rastreado
    rel = pub.publicar(base, repo, {}, fila, rodar_oraculo=lambda r, o: True, rodar_suite=_suite_por_arquivos)
    assert rel["publicadas"] == ["A"], rel.get("motivos")


def test_regressao_real_do_candidato_continua_barrada(tmp_path):
    repo = _repo(tmp_path)
    base = tmp_path / "base"
    _candidato(base)
    def suite(copia):
        quebrou = "nova" in (Path(copia) / "dc" / "a.py").read_text()
        return {"completo": True, "falhas": ["tests/test_a.py::test_a"] if quebrou else [], "resumo": ""}
    rel = pub.publicar(base, repo, {}, fila, rodar_oraculo=lambda r, o: True, rodar_suite=suite)
    assert rel["recusadas"] == ["A"] and "test_a.py::test_a" in rel["motivos"]["A"]


@pytest.mark.parametrize("autor,esperado", [(None, "IA local qwen"), ("codex", "implementação Codex"),
                                             ("chatgpt", "implementação ChatGPT"), ("claude", "implementação Claude")])
def test_commit_registra_a_ia_que_produziu(tmp_path, autor, esperado):
    repo = _repo(tmp_path)
    base = tmp_path / "base"
    _candidato(base, autor)
    rel = pub.publicar(base, repo, {}, fila, rodar_oraculo=lambda r, o: True, rodar_suite=SUITE_OK)
    assert rel["publicadas"] == ["A"]
    msg = _git(repo, "log", "-1", "--format=%B")
    assert msg.startswith(f"Publica A ({esperado}, oráculo tests/test_a.py)")
    assert f"Implementado-por: {autor or 'qwen'}" in msg


# --------------------------------------------------------------------------- 3/4. recuperação e escalonamento
def _rodada(paths, etapa, recurso, modelo, erro, estado="FALHOU"):
    t = fila.pedir(paths, "dc", "e", etapa, max_tentativas=1, recurso_preferido=recurso,
                   orcamento={"tipo": "ia_codigo", "saida": "dc/x.py", "oraculo": "tests/test_x.py", "modelo": modelo})
    r = fila.reservar(paths, "w", lease_segundos=60, recursos={recurso})
    assert r["id"] == t["id"]
    fila.falhar(paths, t["id"], "w", erro)
    return t


ERRO_C4 = "FAILED tests/test_oraculo.py::test_ancora_c4 - Failed: DID NOT RAISE ValueError\n1 failed, 3 passed"


@pytest.fixture
def base_slots(tmp_path, monkeypatch):
    base = tmp_path / "base"
    slots = {"ollama": tmp_path / "o", "ps4": tmp_path / "p", "nuvem": tmp_path / "n"}
    from dc.native import roteador
    def escolher(b, livres, etapa="", *, excluir_modelo=None, **k):
        ordem = [s for s in ("nuvem", "ollama", "ps4") if s in livres]
        return (ordem[0], roteador.PADRAO[ordem[0]][0]) if ordem else None
    monkeypatch.setattr(roteador, "escolher", escolher)
    return base, slots


def test_mesma_falha_com_modelos_diferentes_encerra_a_abordagem(base_slots):
    base, slots = base_slots
    paths = SimpleNamespace(state=base / "estado")
    _rodada(paths, "PLAN-X-C4-v1", "nuvem", "nuvem:auto", ERRO_C4)
    _rodada(paths, "PLAN-X-C4-v1-r2", "ollama", "ollama:qwen3-coder:30b", ERRO_C4.replace("3 passed", "2 passed"))
    _rodada(paths, "PLAN-X-C4-v1-r3", "ps4", "ps4-27b", ERRO_C4)
    rel = rec.recuperar(base, slots, fila)
    assert rel["criadas"] == [] and rel["revisao"] == ["PLAN-X-C4-v1"]
    rev = json.loads((base / "revisao_oraculo.json").read_text(encoding="utf-8"))
    assert "mesma falha em 3 rodadas" in rev["PLAN-X-C4-v1"]["motivo"]


def test_falhas_diferentes_ainda_ganham_refacao_com_2_tentativas(base_slots):
    base, slots = base_slots
    paths = SimpleNamespace(state=base / "estado")
    _rodada(paths, "PLAN-Y-C1-v1", "ollama", "ollama:qwen3-coder:30b", "FAILED tests/t.py::test_a - AssertionError")
    rel = rec.recuperar(base, slots, fila)
    assert rel["criadas"] == ["PLAN-Y-C1-v1-r2"]
    nova = [t for t in fila.listar(paths) if t["etapa"] == "PLAN-Y-C1-v1-r2"][0]
    assert nova["max_tentativas"] == rec.TENTATIVAS_REFACAO == 2
    assert nova["orcamento"]["causa_anterior"] == "assercao"


def test_falha_de_privacidade_nao_gasta_rodada_e_tira_a_nuvem(base_slots):
    base, slots = base_slots
    paths = SimpleNamespace(state=base / "estado")
    _rodada(paths, "PLAN-Z-C4-v1", "nuvem", "nuvem:auto",
            "PermissionError: prompt contém dado pessoal/caminho local; não enviado à nuvem")
    rel = rec.recuperar(base, slots, fila)
    nova = [t for t in fila.listar(paths) if t["etapa"] == rel["criadas"][0]][0]
    assert nova["recurso_preferido"] != "nuvem"
    assert rec.causa(nova["orcamento"]["herda_erro"]) == "privacidade"


def test_refacao_cancelada_pelo_vigia_nao_fica_orfa(base_slots):
    """Antes: CANCELADA contava como "viva", a etapa ficava aguardando_recuperacao para sempre e a fila esvaziava."""
    base, slots = base_slots
    paths = SimpleNamespace(state=base / "estado")
    _rodada(paths, "PLAN-W-C2-v1", "ollama", "ollama:qwen3-coder:30b", "FAILED tests/t.py::test_a - AssertionError")
    t = fila.pedir(paths, "dc", "e", "PLAN-W-C2-v1-r2", recurso_preferido="ps4",
                   orcamento={"tipo": "ia_codigo", "saida": "dc/x.py", "oraculo": "tests/test_x.py", "modelo": "ps4-27b"})
    fila.cancelar(paths, t["id"], "cancelada pelo vigia: 8 reprovações em 24 h (repetição improdutiva)")
    rel = rec.recuperar(base, slots, fila)
    assert rel["revisao"] == ["PLAN-W-C2-v1"] and rel["criadas"] == []
    assert fila.listar(paths)[-1]["erro"].startswith("cancelada pelo vigia")


def test_tarefa_pausada_ha_dias_sem_dono_volta_para_a_fila(base_slots):
    base, slots = base_slots
    paths = SimpleNamespace(state=base / "estado")
    velha = fila.pedir(paths, "dc", "e", "M03-06-pak", orcamento={"tipo": "ia_codigo"})
    fila.pausar(paths, velha["id"])
    recente = fila.pedir(paths, "dc", "e", "M03-07-cpk", orcamento={"tipo": "ia_codigo"})
    fila.pausar(paths, recente["id"])
    dep = fila.pedir(paths, "dc", "e", "M04-01-dep", orcamento={"tipo": "ia_codigo", "depende": ["M09-viva"]})
    fila.pausar(paths, dep["id"])
    fila.pedir(paths, "dc", "e", "M09-viva", orcamento={"tipo": "ia_codigo"})  # dependência ainda pendente
    agora = time.time()
    fila.atualizar(paths, lambda ts: [x.update(atualizado_em=agora - 6 * 86400) for x in ts if x["id"] in (velha["id"], dep["id"])])
    rel = rec.retomar_paradas(base, slots, fila, agora)
    assert rel["retomadas"] == ["M03-06-pak"]
    est = {t["etapa"]: t["estado"] for t in fila.listar(paths)}
    assert est == {"M03-06-pak": "PENDENTE", "M03-07-cpk": "PAUSADA", "M04-01-dep": "PAUSADA", "M09-viva": "PENDENTE"}
    (base / "drenagem.json").write_text("[]")
    fila.pausar(paths, velha["id"])
    fila.atualizar(paths, lambda ts: [x.update(atualizado_em=agora - 6 * 86400) for x in ts if x["id"] == velha["id"]])
    assert rec.retomar_paradas(base, slots, fila, agora)["retomadas"] == []  # drenagem em curso manda


def test_pendente_para_slot_inexistente_e_reatribuida(base_slots):
    base, slots = base_slots
    paths = SimpleNamespace(state=base / "estado")
    fila.pedir(paths, "dc", "e", "PLAN-Q-C1-v1", recurso_preferido="gpu-velha",
               orcamento={"tipo": "ia_codigo", "saida": "dc/q.py", "oraculo": "tests/test_q.py", "modelo": "x"})
    rel = rec.retomar_paradas(base, slots, fila)
    assert rel["reatribuidas"] == ["PLAN-Q-C1-v1"]
    assert fila.listar(paths)[0]["recurso_preferido"] in slots


# --------------------------------------------------------------------------- escalonamento pago (crédito oficial)
def _gov(tmp_path, **codex):
    g = tmp_path / "gov"
    (g / "estado").mkdir(parents=True)
    agora = time.time()
    q = {"session_percent": 16.0, "weekly_percent": 53.0, "desatualizado": False, "limite_oficial_ate": None,
         "coletado_em": time.strftime("%Y-%m-%dT%H:%M:%S+00:00", time.gmtime(agora - 600))}
    q.update(codex)
    (g / "estado" / "snapshot.json").write_text(json.dumps({"quotas": {"codex": q}}))
    return g


def test_credito_codex_so_com_dado_oficial_recente(tmp_path):
    assert escalar_pago.credito_codex(_gov(tmp_path / "a"))[0] is True
    assert escalar_pago.credito_codex(_gov(tmp_path / "b", desatualizado=True))[0] is False
    assert escalar_pago.credito_codex(_gov(tmp_path / "c", session_percent=80.0))[0] is False
    assert escalar_pago.credito_codex(_gov(tmp_path / "d", weekly_percent=95.0))[0] is False
    futuro = time.strftime("%Y-%m-%dT%H:%M:%S+00:00", time.gmtime(time.time() + 3600))
    assert escalar_pago.credito_codex(_gov(tmp_path / "e", limite_oficial_ate=futuro))[0] is False
    velho = time.strftime("%Y-%m-%dT%H:%M:%S+00:00", time.gmtime(time.time() - 5 * 3600))
    assert escalar_pago.credito_codex(_gov(tmp_path / "f", coletado_em=velho))[0] is False


def test_sem_credito_nao_lanca_nada(tmp_path, monkeypatch):
    base = tmp_path / "base"; base.mkdir()
    monkeypatch.setattr(escalar_pago, "candidatos", lambda *a: [{"criterio": "PLAN-X-C1", "etapa": "PLAN-X-C1-v1"}])
    lancados = []
    r = escalar_pago.ciclo(base, Path("."), _gov(tmp_path, session_percent=90.0), lancar=lancados.append,
                           fila=SimpleNamespace(listar=lambda p: []))
    assert r["estado"] == "sem_credito" and lancados == []


def test_com_credito_lanca_uma_vez_e_respeita_intervalo(tmp_path, monkeypatch):
    repo = _repo(tmp_path)
    base = tmp_path / "base"; base.mkdir()
    monkeypatch.setenv("DC_ESCALA_WT", str(tmp_path / "wt"))
    it = {"criterio": "PLAN-X-C1", "etapa": "PLAN-X-C1-v1", "saida": "dc/a.py", "oraculo": "tests/test_a.py",
          "spec": None, "contexto": [], "erro": "x"}
    monkeypatch.setattr(escalar_pago, "candidatos", lambda *a: [it])
    lancados = []
    vazia = SimpleNamespace(listar=lambda p: [])
    r = escalar_pago.ciclo(base, repo, _gov(tmp_path), lancar=lambda w: lancados.append(w) or 4242, fila=vazia,
                           vivo=lambda pid: pid == 4242)
    assert r["estado"] == "lancado" and len(lancados) == 1
    assert "PLAN-X-C1-v1" in (tmp_path / "wt" / "ESCALONAMENTO.md").read_text(encoding="utf-8")
    r2 = escalar_pago.ciclo(base, repo, _gov(tmp_path / "g2"), lancar=lancados.append, fila=vazia, vivo=lambda pid: pid == 4242)
    assert r2["estado"] == "em_execucao" and len(lancados) == 1
    r3 = escalar_pago.ciclo(base, repo, _gov(tmp_path / "g3"), lancar=lancados.append, fila=vazia, vivo=lambda pid: False)
    assert r3["estado"] == "aguardando_intervalo"
    _git(repo, "worktree", "remove", "--force", str(tmp_path / "wt"))


# --------------------------------------------------------------------------- integrador e privacidade
def test_checagem_estatica_so_barra_o_que_a_implementacao_acrescenta():
    antes = "import subprocess\ndef f():\n    return subprocess.run(['x'])\n"
    so_acrescenta = antes + "\ndef nova(x):\n    return x + 1\n"
    assert integ.achados_novos(so_acrescenta, antes) == []
    assert integ.achados_novos(so_acrescenta + "import shutil\n", antes) == ["import proibido: shutil"]
    assert integ.achados_novos(so_acrescenta, None) == ["import proibido: subprocess"]


def test_guarda_de_privacidade_nao_confunde_decorador_com_email():
    from dc.native import ia_nuvem
    ia_nuvem.verificar_prompt("def f():\\n    pass\\n@pytest.mark.parametrize('v', [1])\\n@functools.cache")
    for proibido in ("contato: fulano@exemplo.com.br", "C:\\Users\\alguem\\x", "(11) 91234-5678"):
        with pytest.raises(PermissionError):
            ia_nuvem.verificar_prompt(proibido)


def test_recusa_por_privacidade_nao_bloqueia_criterio(tmp_path, monkeypatch):
    from dc.native import planejador_aberto as pa
    base = tmp_path / "base"
    obj = {"pesos": {"ps4": 100}, "objetivos": [{"id": "OBJ", "plataforma": "ps4", "modulo": "dc/o.py",
                                                 "criterios": ["c1"]}]}
    monkeypatch.setattr(pa, "_objetivos", lambda: obj)
    for _ in range(6):
        pa._registro(base, {"tipo": "plano_recusado", "etapa": "PLAN-OBJ-C1",
                            "motivo": "PermissionError: prompt contém dado pessoal/caminho local; não enviado à nuvem"})
    assert pa.situacao(base, [])["PLAN-OBJ-C1"]["estado"] == "pendente"
    for _ in range(6):
        pa._registro(base, {"tipo": "plano_recusado", "etapa": "PLAN-OBJ-C1", "motivo": "ValueError: teste inválido"})
    assert pa.situacao(base, [])["PLAN-OBJ-C1"]["estado"] == "bloqueado"
