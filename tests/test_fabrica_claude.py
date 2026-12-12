import json
import random
import subprocess
from types import SimpleNamespace
from pathlib import Path

import pytest

from dc.native import coordenacao as co
from dc.native import roteador, remaster_fabrica as rf, necessidades as ne


def test_reivindicacao_conflita_e_expira(tmp_path):
    assert co.reivindicar(tmp_path, "codex", ["dc/ps4/"], horas=1, agora=1000) == []
    c = co.reivindicar(tmp_path, "claude-worker", ["dc/ps4/loader.py"], agora=1001)
    assert c and c[0]["agente"] == "codex"
    assert co.conflitos(tmp_path, "claude-worker", ["dc/bot.py"], agora=1001) == []
    assert co.conflitos(tmp_path, "claude-worker", ["dc/ps4/x.py"], agora=1000 + 3601) == []  # expirou
    assert co.liberar(tmp_path, "codex") == 1


def test_reserva_de_recurso(tmp_path):
    assert co.reservar(tmp_path, "codex", "ollama", 30, agora=100) is None
    assert co.livre_para(tmp_path, "codex", "ollama", agora=101)
    assert not co.livre_para(tmp_path, "claude-worker", "ollama", agora=101)
    assert co.reservar(tmp_path, "claude-worker", "ollama", 5, agora=101)["agente"] == "codex"
    assert co.livre_para(tmp_path, "claude-worker", "ollama", agora=100 + 1801)
    with pytest.raises(ValueError):
        co.reservar(tmp_path, "x", "impressora", 1)


def _handoff(**k):
    h = {c: [] for c in co.HANDOFF_CAMPOS}
    h.update(jogo="Jogo Teste", plataforma="ps4", versao="01.09", commit="abc12345ff", fps=None,
             build={"caminho_deck": "/home/deck/x", "comando": ["./rodar.sh"], "bench_s": 60},
             executavel_confirmado=True)
    h.update(k)
    return h


def test_handoff_valido_e_invalido(tmp_path):
    import os, time
    d = co._dir(tmp_path) / "handoff" / "entrada"
    (d / "bom.json").write_text(json.dumps(_handoff()), "utf-8")
    (d / "ruim.json").write_text(json.dumps({"jogo": "x"}), "utf-8")
    for p in d.iterdir():
        os.utime(p, (time.time() - 60, time.time() - 60))
    rec = co.receber_handoffs(tmp_path)
    assert [h["_id"] for h in rec] == ["bom"]
    rej = co._dir(tmp_path) / "handoff" / "rejeitados"
    assert (rej / "ruim.json").is_file() and "executavel_confirmado" in (rej / "ruim.motivo").read_text("utf-8")


def _metricas(base, linhas):
    import time
    with (base / "metricas.jsonl").open("w", encoding="utf-8") as f:
        for modelo, etapa, ok, seg in linhas:
            f.write(json.dumps({"tipo": "ia_local", "ts": time.time(), "modelo": modelo, "etapa": etapa,
                                "passou": ok, "inferencia_s": seg}) + "\n")


def test_roteador_bloqueia_braco_improdutivo_e_prefere_aprovacao_por_hora(tmp_path):
    _metricas(tmp_path, [("ollama:a", "X-r2", False, 300)] * 60 + [("ps4-27b", "X-r3", i % 5 == 0, 600) for i in range(40)]
              + [("nuvem:auto", "X-r2", True, 60)] * 10)
    (tmp_path / "roteador.json").write_text(json.dumps({"ollama": ["ollama:a"], "ps4": ["ps4-27b"], "nuvem": ["nuvem:auto"]}), "utf-8")
    assert roteador.escolher(tmp_path, ["ollama"], "Y-r2", rng=random.Random(1)) is None  # 0/60: bloqueado
    assert roteador.escolher(tmp_path, ["ollama", "ps4", "nuvem"], "Y-r2", rng=random.Random(1)) == ("nuvem", "nuvem:auto")
    # reparo evita o modelo que acabou de falhar quando há outro viável
    assert roteador.escolher(tmp_path, ["ps4", "nuvem"], "Y-r2", excluir_modelo="nuvem:auto", rng=None)[0] == "ps4"
    assert roteador.fase("A-C1-v1") == "inicial" and roteador.fase("A-C1-v1-r3") == "reparo"


def _run(fps, low, p99=20.0, travou=None, gpu=95, nucleo=60, xr=0):
    return {"mangohud": {"valido": True, "fps_medio": fps, "low_1pct": low, "frametime_p99_ms": p99},
            "gpu_medio": gpu, "nucleo_max_medio": nucleo, "xruns_audio": xr, "travou": travou}


def test_remaster_fluxo_completo_aprova_so_com_ganho_medido(tmp_path):
    h = _handoff(ajustes=[{"nome": "res 90", "tipo": "desempenho", "foco": "gpu", "env": {"RES": "0.9"}},
                          {"nome": "texturas hd", "tipo": "visual", "env": {"HD": "1"}}])
    port = rf.registrar_handoff(tmp_path, h)
    assert port["politica"] == "preservar" and all(v["id"] != "texturas-hd" for v in port["variantes"])  # PS4 preserva
    medidas = {"original": [_run(48, 40), _run(50, 41)], "res-90": [_run(55, 47), _run(56, 48)],
               "limite-60-mangohud": [_run(48, 40), _run(49, 40)], "cache-shader-4g": [None, None]}
    def medir(p, v):
        return medidas[v["id"]].pop(0) or {"mangohud": {"valido": False}}
    for _ in range(20):
        port = rf.avancar(tmp_path, port, medir)
    assert port["estado"] == "concluido"
    st = {v["id"]: v["status"] for v in port["variantes"]}
    assert st["res-90"] == "aprovada" and st["limite-60-mangohud"] == "rejeitada" and st["cache-shader-4g"] == "rejeitada"
    assert port["aprovada"] == "res-90" and "GPU no limite" in port["diagnostico"]["hipoteses"][0]
    assert port["variantes"][0]["status"] == "referencia"  # original preservado


def test_remaster_visual_ps2_nunca_aprova_sozinho_e_travamento_rejeita(tmp_path):
    assert rf.politica("ps2") == "modernizar"
    ref = {"fps": 60, "low1": 55, "p99_ms": 18, "xruns": 0, "travou": False}
    assert rf.comparar(ref, dict(ref, fps=60), "visual")[0] == "requer_revisao_visual"
    assert rf.comparar(ref, dict(ref, travou=True), "desempenho")[0] == "rejeitada"
    assert rf.comparar(ref, dict(ref, fps=59), "desempenho")[0] == "rejeitada"
    assert rf.comparar(ref, dict(ref, p99_ms=12), "desempenho")[0] == "aprovada"  # frametime melhor, FPS igual
    alto = {"fps": 72, "low1": 44, "p99_ms": 30, "xruns": 0, "travou": False}
    assert rf.comparar(alto, dict(alto, fps=60, low1=56, p99_ms=18), "desempenho", "frametime")[0] == "aprovada"
    assert rf.comparar({"fps": 16000, "low1": 8000, "p99_ms": 0.1, "xruns": 0, "travou": False},
                       {"fps": 60, "low1": 59, "p99_ms": 17, "xruns": 0, "travou": False}, "desempenho", "frametime")[0] == "rejeitada"


def test_remaster_referencia_sem_mangohud_bloqueia(tmp_path):
    port = rf.registrar_handoff(tmp_path, _handoff(plataforma="ps3"))
    for _ in range(3):
        port = rf.avancar(tmp_path, port, lambda p, v: {"mangohud": {"valido": False}})
    assert port["estado"] == "bloqueado"


def test_necessidades_orfaos_e_regressao(tmp_path):
    repo = tmp_path / "r"
    (repo / "dc").mkdir(parents=True); (repo / "tests").mkdir()
    (repo / "dc" / "usado.py").write_text("def f():\n    return 1\n", "utf-8")
    (repo / "dc" / "orfao.py").write_text("def g():\n    return 2\n", "utf-8")
    (repo / "dc" / "app.py").write_text("from dc.usado import f\n", "utf-8")
    objs = [{"modulo": "dc/usado.py"}, {"modulo": "dc/orfao.py"}]
    assert ne.orfaos(repo, objs) == ["dc/orfao.py"]
    (repo / "tests" / "test_usado.py").write_text(
        "from dc.usado import f\n\ndef test_um(tmp_path):\n    assert f() == 1\n\ndef test_dois(monkeypatch):\n    pass\n", "utf-8")
    o = ne.objetivo_regressao(repo, {"id": "REP-USADO", "arquivo": "tests/test_usado.py", "testes": ["test_um", "test_dois"]})
    assert o["modulo"] == "dc/usado.py" and o["funcao"] == "f" and o["criterios"] == ["test_um volta a passar"]
    ns = {}
    compile(o["ancoras"][0], "<a>", "exec"); assert "test_um" in o["ancoras"][0]  # oráculo = teste existente embutido
    assert ne.area_codex(tmp_path, "dc/ps4/loader.py") and not ne.area_codex(tmp_path, "dc/bot.py")


def test_fabrica_status_texto(tmp_path):
    from dc import fabrica_status
    assert "ainda sem resumo" in fabrica_status.texto(tmp_path)
    (tmp_path / "fabrica_status.json").write_text(json.dumps({"ts": 1000, "ias": [{"slot": "ps4", "n_24h": 5, "ok_24h": 2, "atual": "X"}],
        "ci": {"commit": "abcdef123", "rc": 0}, "planejador": {"pendentes": 3, "ultimo": "plano_enfileirado A"},
        "ports": [{"id": "ps4-bb", "estado": "concluido", "fps": 58.2, "low1": 50, "aprovada": "res-90"}]}), "utf-8")
    t = fabrica_status.texto(tmp_path, agora=1000 + 120)
    assert "ps4: 2/5" in t and "tudo passou" in t and "58 FPS" in t and "res-90" in t


def test_ci_extrai_falhas():
    from dc.native import ci
    s = "x\nFAILED tests/test_a.py::test_x - AssertionError\nERROR tests/test_b.py::test_y\n1 failed"
    assert ci.falhas(s) == ["tests/test_a.py::test_x", "tests/test_b.py::test_y"]


def _rv(validacao, fps=60.0):
    return {"validacao": validacao, "mangohud": {"valido": True, "fps_medio": fps}}


def test_remaster_validacao_imagem_audio_controles():
    from dc.native import remaster_fabrica as rf
    bom = {"audio_ativo": True, "controle_aberto": True, "capturas": [{"arquivo": "a.png", "tela_preta_provavel": False}]}
    v = rf.validar([_rv(bom)] * 2, [_rv(bom)] * 2)
    assert v["ok"] and not v["falhas"] and not v["revisao"]
    mudo = dict(bom, audio_ativo=False)
    preta = dict(bom, capturas=[{"arquivo": "b.png", "tela_preta_provavel": True}])
    sem_ctl = dict(bom, controle_aberto=False)
    assert "áudio" in rf.validar([_rv(bom)], [_rv(mudo)])["falhas"][0]
    assert "imagem" in rf.validar([_rv(bom)], [_rv(preta)])["falhas"][0]
    assert "controles" in rf.validar([_rv(bom)], [_rv(sem_ctl)])["falhas"][0]
    sem_cap = dict(bom, capturas=[{"arquivo": None}])
    v = rf.validar([_rv(bom)], [_rv(sem_cap)])
    assert v["ok"] and "revisão" in v["revisao"][0]


def test_experimental_lancador_seguro_e_rollback(tmp_path, monkeypatch):
    from types import SimpleNamespace
    from dc import experimental as ex
    monkeypatch.setattr(ex, "RAIZ", tmp_path / "Games")
    paths = SimpleNamespace(data=tmp_path / "data")
    pedidos = []
    b = {"caminho_deck": "/home/deck/native/gow", "comando": "./gow --scale 2"}
    s = ex.lancador(b, {"DXVK_HUD": "fps", "X": "a b'c"})
    assert "cd /home/deck/native/gow" in s and "export X='a b'\"'\"'c'" in s and "exec ./gow --scale 2" in s
    with pytest.raises(ValueError):
        ex.lancador(b, {"bad;rm": "1"})
    with pytest.raises(ValueError):
        ex.lancador({"caminho_deck": "/etc", "comando": "x"}, {})
    e = ex.instalar(paths, {"port": "gow1", "jogo": "God of War", "variante": "cache_shader_4g", "build": b,
                            "env": {"MESA_SHADER_CACHE_MAX_SIZE": "4G"}}, enqueue=lambda p, rows, with_art: pedidos.extend(rows))
    assert pedidos[0]["LaunchOptions"] == "dcexp-gow1-cache-shader-4g" and "Remaster" in pedidos[0]["AppName"]
    assert Path(e["script"]).is_file()
    monkeypatch.setattr("dc.plugin_bridge.marcar_removido", lambda *a, **k: True)
    assert ex.remover(paths, "dcexp-gow1-cache-shader-4g") and not Path(e["script"]).exists()
    assert ex.lista(paths) == {}


def test_remaster_rollback_pelo_deck(tmp_path, monkeypatch):
    from dc.native import remaster_fabrica as rf, ci
    h = {"jogo": "GoW", "plataforma": "ps2", "versao": "1", "commit": "c", "build": {"caminho_deck": "/home/deck/x", "comando": "./x"},
         "dependencias": [], "logs": "", "testes": "", "fps": 60, "problemas": [], "proximas_melhorias": [], "executavel_confirmado": True}
    p = rf.registrar_handoff(tmp_path, h)
    p["instalada"] = "cache_shader_4g"
    rf.salvar(tmp_path, p)
    cmds = []
    monkeypatch.setattr(ci, "host", lambda: "deck@x")
    ok = rf.rollback(tmp_path, p["id"], ssh=lambda host, cmd, **k: (cmds.append(cmd), SimpleNamespace(returncode=0))[1])
    assert ok and "dc.experimental remover" in cmds[0] and "perfil.json" in cmds[0]
    assert rf.carregar(tmp_path)[0]["instalada"] is None
