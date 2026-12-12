"""Nó PS4 contra um Garlic LLM falso (mesma API: 503 quando ocupado, recarga ao trocar de modelo)."""
import json
import threading
import time
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from dc import no_ps4, no_ps4_bench

_URLOPEN_REAL = urllib.request.urlopen  # o conftest bloqueia a rede; aqui só 127.0.0.1 é liberado


def _so_local(req, *a, **k):
    url = req.full_url if hasattr(req, "full_url") else req
    if not url.startswith("http://127.0.0.1:"):
        raise OSError("sem rede nos testes")
    return _URLOPEN_REAL(req, *a, **k)


class GarlicFalso:
    def __init__(self, modelos=("qwen3.5-9b", "ternary-bonsai-2.5-27b"), atraso=0.05, atraso_troca=0.2, chave=""):
        self.modelos, self.atraso, self.atraso_troca, self.chave = list(modelos), atraso, atraso_troca, chave
        self.ordem, self.auth_vistos = [], []
        self.simultaneos = self.simultaneos_max = 0
        self.ligado, self.ocupado_externo = True, False
        self._carregado = None
        self._trava = threading.Lock()
        self._conta = threading.Lock()

    def iniciar(self):
        dono = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def _json(self, code, dados, extra=()):
                b = json.dumps(dados).encode()
                self.send_response(code)
                for k, v in extra:
                    self.send_header(k, v)
                self.send_header("Content-Length", str(len(b)))
                self.end_headers()
                self.wfile.write(b)

            def do_GET(self):
                if not dono.ligado:
                    self.close_connection = True
                    return
                if self.path == "/health":
                    return self._json(200, {"status": "ok"})
                if self.path == "/v1/models":
                    return self._json(200, {"object": "list", "data": [{"id": m} for m in dono.modelos]})
                if self.path == "/openapi.json":
                    return self._json(200, {"paths": {"/health": {}, "/v1/models": {}, "/v1/chat/completions": {}}})
                self._json(404, {})

            def do_POST(self):
                if not dono.ligado:
                    self.close_connection = True
                    return
                corpo = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                dono.auth_vistos.append(self.headers.get("Authorization"))
                if dono.chave and self.headers.get("Authorization") != f"Bearer {dono.chave}":
                    return self._json(401, {"error": {"message": "chave"}})
                if dono.ocupado_externo or not dono._trava.acquire(blocking=False):
                    return self._json(503, {"error": {"message": "busy"}}, [("Retry-After", "1")])
                try:
                    with dono._conta:
                        dono.simultaneos += 1
                        dono.simultaneos_max = max(dono.simultaneos_max, dono.simultaneos)
                    m = corpo.get("model")
                    if m not in dono.modelos:
                        return self._json(404, {"error": {"message": "modelo"}})
                    if m != dono._carregado:
                        time.sleep(dono.atraso_troca)
                        dono._carregado = m
                    time.sleep(dono.atraso)
                    dono.ordem.append(m)
                    msg = {"role": "assistant", "content": "<think>x</think>eco: " + corpo["messages"][-1]["content"]}
                    if corpo.get("tools"):
                        msg = {"role": "assistant", "content": None, "tool_calls": [{"id": "1", "type": "function",
                               "function": {"name": "rodar_testes", "arguments": json.dumps({"alvo": "tests/test_no_ps4.py"})}}]}
                    self._json(200, {"choices": [{"index": 0, "message": msg, "finish_reason": "stop"}],
                                     "usage": {"prompt_tokens": 10, "completion_tokens": 20, "total_tokens": 30}})
                finally:
                    with dono._conta:
                        dono.simultaneos -= 1
                    dono._trava.release()

        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        return f"http://127.0.0.1:{self.srv.server_address[1]}"

    def parar(self):
        self.srv.shutdown()
        self.srv.server_close()


class OllamaFalso(GarlicFalso):
    """Ollama pela API OpenAI: aceita qualquer modelo e marca quem respondeu."""

    def __init__(self):
        super().__init__(modelos=(), atraso=0.01, atraso_troca=0)
        self.modelos = _Tudo()


class _Tudo(list):
    def __contains__(self, x):
        return True


@pytest.fixture
def ambiente(tmp_path, monkeypatch):
    monkeypatch.setattr(urllib.request, "urlopen", _so_local)
    monkeypatch.setenv("NO_PS4_DIR", str(tmp_path))
    monkeypatch.delenv("DC_PS4_LLM", raising=False)
    monkeypatch.delenv("DC_PS4_LLM_CHAVE", raising=False)
    garlic, ollama = GarlicFalso(), OllamaFalso()
    cfg = no_ps4.carregar_config()
    cfg.update(endereco=garlic.iniciar(), ollama=ollama.iniciar(), heartbeat_s=0.2, prioridade_max_espera_s=0.3,
               troca_max_espera_s=5)
    no = no_ps4.No(cfg, chave="segredo-teste")
    garlic.chave = "segredo-teste"
    no.iniciar()
    srv = no_ps4.criar_servidor(no, 0)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    gw = f"http://127.0.0.1:{srv.server_address[1]}"
    yield {"no": no, "garlic": garlic, "ollama": ollama, "gw": gw, "pasta": tmp_path}
    no.parar.set()
    srv.shutdown()
    garlic.parar()
    ollama.parar()


def _pedir(gw, modelo, texto="oi", projeto="dc", extra=None):
    corpo = {"model": modelo, "messages": [{"role": "user", "content": texto}], **(extra or {})}
    r = urllib.request.Request(gw + "/v1/chat/completions", json.dumps(corpo).encode(),
                               {"Content-Type": "application/json", "X-Projeto": projeto})
    with urllib.request.urlopen(r, timeout=30) as resp:
        return json.load(resp)


def test_sondar_e_aliases(ambiente):
    r = no_ps4.sondar(ambiente["no"].cfg["endereco"])
    assert r["vivo"] and "qwen3.5-9b" in r["modelos"], r
    assert no_ps4.resolver_alias("ps4-9b", r["modelos"]) == "qwen3.5-9b"
    assert no_ps4.resolver_alias("ps4-27b", r["modelos"]) == "ternary-bonsai-2.5-27b"
    assert no_ps4.resolver_alias("ps4-9b", ["qwen3.5-19b"]) is None


def test_pedido_vai_ao_ps4_com_chave_e_sem_think(ambiente):
    d = _pedir(ambiente["gw"], "ps4-9b", "olá")
    assert d["x_no"]["backend"] == "ps4:qwen3.5-9b"
    assert no_ps4.limpar_resposta(d["choices"][0]["message"]["content"]) == "eco: olá"
    assert ambiente["garlic"].auth_vistos[-1] == "Bearer segredo-teste"
    logs = "".join(p.read_text("utf-8") for p in ambiente["pasta"].glob("*.jsonl"))
    assert "segredo-teste" not in logs and '"backend": "ps4"' in logs


def test_uma_inferencia_por_vez_entre_dois_projetos(ambiente):
    erros = []

    def um(i):
        try:
            _pedir(ambiente["gw"], "ps4-9b", f"p{i}", projeto="dc" if i % 2 else "gl")
        except Exception as e:
            erros.append(e)
    ts = [threading.Thread(target=um, args=(i,)) for i in range(8)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    assert not erros
    assert ambiente["garlic"].simultaneos_max == 1
    assert len(ambiente["garlic"].ordem) == 8


def test_agrupa_modelos_para_evitar_recarga(ambiente):
    no, g = ambiente["no"], ambiente["garlic"]
    g.atraso = 0.3
    ts = [threading.Thread(target=_pedir, args=(ambiente["gw"], m)) for m in
          ["ps4-9b", "ps4-27b", "ps4-9b", "ps4-27b", "ps4-9b", "ps4-27b"]]
    for t in ts:
        t.start()
        time.sleep(0.02)
    [t.join() for t in ts]
    trocas = sum(1 for a, b in zip(g.ordem, g.ordem[1:]) if a != b)
    assert trocas == 1, g.ordem


def test_deck_commander_passa_na_frente_do_gl(ambiente):
    no = ambiente["no"]
    p_gl = [no_ps4.Pedido("ps4-9b", {}, 1, "gl", "") for _ in range(3)]
    p_dc = no_ps4.Pedido("ps4-9b", {}, 0, "dc", "")
    no.fila = p_gl + [p_dc]
    no.modelo_atual = "ps4-9b"
    assert no._proximo() is p_dc


def test_prioridade_nao_fica_presa_e_ninguem_espera_para_sempre(ambiente):
    no = ambiente["no"]
    no.modelo_atual = "ps4-27b"
    gl = no_ps4.Pedido("ps4-27b", {}, 1, "gl", "")
    dc = no_ps4.Pedido("ps4-9b", {}, 0, "dc", "")
    no.fila = [gl, dc]
    assert no._proximo() is gl            # acabou de chegar: não troca de modelo só por prioridade
    dc.chegada -= 1                        # esperou mais que prioridade_max_espera_s
    assert no._proximo() is dc
    gl2 = no_ps4.Pedido("ps4-9b", {}, 1, "gl", "")
    gl2.chegada -= 10                      # outro modelo esperando além de troca_max_espera_s
    no.fila = [no_ps4.Pedido("ps4-27b", {}, 1, "gl", ""), gl2]
    assert no._proximo() is gl2


def test_ps4_desligado_vai_para_ollama_e_volta_sozinho(ambiente):
    no, g = ambiente["no"], ambiente["garlic"]
    no.cfg["tolerancia_queda_s"] = 0.1  # queda longa (a curta é tolerada: test_no_ps4_queda_curta)
    g.ligado = False
    time.sleep(0.6)
    assert not no.vivo
    d = _pedir(ambiente["gw"], "ps4-9b")
    assert d["x_no"]["backend"] == "ollama:qwen2.5:7b"
    assert "desvios.jsonl" in [p.name for p in ambiente["pasta"].iterdir()]
    g.ligado = True
    time.sleep(0.6)
    assert no.vivo
    assert _pedir(ambiente["gw"], "ps4-9b")["x_no"]["backend"].startswith("ps4:")
    hb = [json.loads(l) for l in (ambiente["pasta"] / "heartbeat.jsonl").read_text("utf-8").splitlines()]
    assert [h["vivo"] for h in hb][-2:] == [False, True]


def test_console_ocupado_por_fora_espera_retry_after(ambiente):
    g = ambiente["garlic"]
    g.ocupado_externo = True
    threading.Timer(1.5, lambda: setattr(g, "ocupado_externo", False)).start()
    d = _pedir(ambiente["gw"], "ps4-9b")
    assert d["x_no"]["backend"].startswith("ps4:")


def test_auto_so_usa_ps4_onde_foi_aprovado(ambiente):
    no = ambiente["no"]
    assert no_ps4.escolher_auto(no, "codigo") == ("ollama", "qwen3-coder:30b")
    comp = {"codigo": [{"backend": "ps4", "modelo": "ps4-9b", "aprovado": True},
                       {"backend": "ollama", "modelo": "qwen3-coder:30b", "aprovado": True, "titular": True}],
            "revisao": [{"backend": "ps4", "modelo": "ps4-27b", "aprovado": False},
                        {"backend": "ollama", "modelo": "qwen3-coder:30b", "aprovado": True, "titular": True}]}
    (ambiente["pasta"] / "competencias.json").write_text(json.dumps(comp), "utf-8")
    assert no_ps4.escolher_auto(no, "codigo") == ("ps4", "ps4-9b")
    assert no_ps4.escolher_auto(no, "revisao") == ("ollama", "qwen3-coder:30b")
    assert _pedir(ambiente["gw"], "auto:codigo")["x_no"]["backend"].startswith("ps4:")


def test_ollama_direto_continua_funcionando(ambiente):
    assert _pedir(ambiente["gw"], "ollama:qwen2.5:7b")["x_no"]["backend"] == "ollama:qwen2.5:7b"


def test_bench_aprova_so_com_ganho(ambiente):
    cfg = ambiente["no"].cfg
    bom = {"suite": {"codigo": [{"ok": True, "backend": "ps4:x"}] * 4}}
    fraco = {"suite": {"codigo": [{"ok": True, "backend": "ps4:x"}, {"ok": False, "backend": "ps4:x"}]}}
    caiu = {"suite": {"codigo": [{"ok": True, "backend": "ollama:y"}] * 4}}
    titular = {"suite": {"codigo": [{"ok": True}] * 3 + [{"ok": False}]}}
    comp = no_ps4_bench.decidir({"ps4-9b": bom, "ps4-27b": fraco, "ollama:qwen3-coder:30b": titular}, cfg)
    aprovados = [c["modelo"] for c in comp["codigo"] if c["aprovado"] and not c.get("titular")]
    assert aprovados == ["ps4-9b"]
    comp = no_ps4_bench.decidir({"ps4-9b": caiu, "ollama:qwen3-coder:30b": titular}, cfg)
    assert not comp["codigo"][0]["aprovado"]


def test_bench_ponta_a_ponta_no_falso(ambiente, monkeypatch):
    r = no_ps4_bench.suite(ambiente["gw"], "ps4-9b", lambda m: None)
    assert r["ferramentas"][0]["ok"]           # o falso sempre chama rodar_testes
    assert all(c["backend"].startswith("ps4:") for c in r["codigo"])
    v = no_ps4_bench.velocidade(ambiente["gw"], "ps4-9b", vezes=1)
    assert v["tok_s_medio"] and v["tok_s_medio"] > 0


def test_codigo_do_modelo_so_roda_se_for_seguro():
    assert no_ps4_bench.codigo_seguro("def f(x):\n    return x\n")[0]
    assert not no_ps4_bench.codigo_seguro("import os\nos.system('x')")[0]
    assert not no_ps4_bench.codigo_seguro("open('a','w')")[0]
    assert not no_ps4_bench.codigo_seguro("().__class__.__bases__")[0]
    ok, _ = no_ps4_bench.rodar_testes_escondidos("def clamp16(x):\n    return max(-32768, min(32767, x))\n",
                                                 no_ps4_bench.PROGRAMACAO[0][2])
    assert ok


@pytest.mark.skipif(no_ps4.os.name != "nt", reason="DPAPI só no Windows")
def test_chave_cifrada_dpapi(tmp_path, monkeypatch):
    monkeypatch.setenv("NO_PS4_DIR", str(tmp_path))
    no_ps4.guardar_chave("minha-chave-123")
    assert b"minha-chave-123" not in (tmp_path / "chave.dpapi").read_bytes()
    assert no_ps4.ler_chave() == "minha-chave-123"
