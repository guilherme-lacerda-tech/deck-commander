"""Nó de inferência PS4 (Garlic LLM 1.22): gateway local compartilhado entre Deck Commander e GL Games.

Por que um gateway e não cada projeto falar direto com o console:
- o Garlic atende UMA inferência por vez e devolve 503 quando ocupado; dois projetos sem coordenação brigam;
- trocar entre Qwen3.5 9B e Bonsai 27B recarrega o modelo; a fila agrupa pedidos do mesmo modelo;
- a chave da API fica só aqui (DPAPI do Windows), nunca no código, no repositório ou nos logs;
- se o PS4 estiver desligado, o pedido vai para o Ollama do PC sem o agente perceber.

Uso (o gateway escuta só em 127.0.0.1, API compatível com OpenAI):
    python -m dc.no_ps4 configurar --endereco http://<ip-do-ps4>:8080      (ou: descobrir)
    python -m dc.no_ps4 definir-chave        (você digita a chave; ela é cifrada com DPAPI)
    python -m dc.no_ps4 servir               (gateway em http://127.0.0.1:8091/v1)
    python -m dc.no_ps4 estado
Modelos aceitos no gateway: "ps4-9b", "ps4-27b", "ollama:<tag>" e "auto:<papel>" (papel = codigo,
revisao, raciocinio, ferramentas, traducao, pesquisa). "auto" só usa o PS4 num papel em que ele foi
APROVADO no benchmark (dc.no_ps4_bench); sem aprovação, o papel continua no Ollama como hoje.
Cabeçalho opcional X-Projeto: dc (prioridade) ou gl.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import ctypes
import http.client
import ipaddress
import json
import os
import re
import socket
import sys
import threading
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

PAPEIS = {
    "codigo": "Escreva apenas o código pedido, completo, sem explicações.",
    "revisao": "Revise o código: liste só bugs concretos, cada um com o número da linha. Sem comentários de estilo.",
    "raciocinio": "Resolva com cuidado. Na última linha escreva só: RESPOSTA: <valor>.",
    "ferramentas": "Use as ferramentas disponíveis quando elas resolverem o pedido.",
    "traducao": "Traduza o texto de jogo para português do Brasil. Mantenha intactos marcadores como ⟦1⟧, {x} e %s. "
                "Responda só com a tradução.",
    "pesquisa": "Resuma a ferramenta ou repositório para um projeto de ports nativos de PS2 no Steam Deck: o que faz, "
                "licença, se serve, em até 5 linhas curtas.",
}
ALIASES = ("ps4-9b", "ps4-27b")
PADRAO = {
    "endereco": "",
    "porta_gateway": 8091,
    "ollama": "http://127.0.0.1:11434",
    # papel -> modelo do Ollama usado quando nenhum backend foi aprovado (comportamento atual)
    "ollama_padrao": {"codigo": "qwen3-coder:30b", "revisao": "qwen3-coder:30b", "raciocinio": "qwen2.5:7b",
                      "ferramentas": "qwen2.5:7b", "traducao": "qwen2.5:7b", "pesquisa": "qwen2.5:7b"},
    # alias do PS4 -> modelo do Ollama quando o PS4 cai no meio do serviço
    "ollama_reserva": {"ps4-9b": "qwen2.5:7b", "ps4-27b": "qwen3-coder:30b"},
    "heartbeat_s": 15,
    "tolerancia_queda_s": 90,     # Garlic fica fora do ar alguns segundos ao trocar de modelo
    "troca_max_espera_s": 600,     # pedido do outro modelo esperando mais que isso força a troca
    "prioridade_max_espera_s": 120,
    "fila_max": 50,
    "espera_maxima_auto_s": 300,   # auto:<papel> evita o PS4 se a fila estimada passar disso
}


# ----------------------------------------------------------------------------- configuração e chave
def pasta() -> Path:
    base = os.environ.get("NO_PS4_DIR") or os.path.join(os.environ.get("LOCALAPPDATA", str(Path.home())), "no-ps4")
    p = Path(base)
    p.mkdir(parents=True, exist_ok=True)
    return p


def carregar_config() -> dict:
    cfg = json.loads(json.dumps(PADRAO))
    f = pasta() / "config.json"
    if f.exists():
        for k, v in json.loads(f.read_text("utf-8")).items():
            cfg[k] = {**cfg[k], **v} if isinstance(cfg.get(k), dict) and isinstance(v, dict) else v
    if os.environ.get("DC_PS4_LLM"):
        cfg["endereco"] = os.environ["DC_PS4_LLM"]
    cfg["endereco"] = cfg["endereco"].rstrip("/").removesuffix("/v1")
    return cfg


def salvar_config(mudancas: dict) -> Path:
    f = pasta() / "config.json"
    atual = json.loads(f.read_text("utf-8")) if f.exists() else {}
    atual.update(mudancas)
    f.write_text(json.dumps(atual, indent=2, ensure_ascii=False), "utf-8")
    return f


class _Blob(ctypes.Structure):
    _fields_ = [("cbData", ctypes.c_uint32), ("pbData", ctypes.POINTER(ctypes.c_ubyte))]


def _dpapi(dados: bytes, cifrar: bool) -> bytes:
    if os.name != "nt":
        raise RuntimeError("a chave cifrada só existe no Windows (DPAPI); use DC_PS4_LLM_CHAVE em outro sistema")
    buf = ctypes.create_string_buffer(dados, len(dados))
    entrada = _Blob(len(dados), ctypes.cast(buf, ctypes.POINTER(ctypes.c_ubyte)))
    saida = _Blob()
    fn = ctypes.windll.crypt32.CryptProtectData if cifrar else ctypes.windll.crypt32.CryptUnprotectData
    if not fn(ctypes.byref(entrada), None, None, None, None, 0, ctypes.byref(saida)):
        raise RuntimeError("DPAPI falhou")
    try:
        return ctypes.string_at(saida.pbData, saida.cbData)
    finally:
        ctypes.windll.kernel32.LocalFree(saida.pbData)


def guardar_chave(chave: str) -> Path:
    f = pasta() / "chave.dpapi"
    f.write_bytes(_dpapi(chave.encode("utf-8"), True))
    return f


def ler_chave() -> str:
    f = pasta() / "chave.dpapi"
    if f.exists():
        return _dpapi(f.read_bytes(), False).decode("utf-8")
    return os.environ.get("DC_PS4_LLM_CHAVE", "")


def mascarar(texto: str, chave: str) -> str:
    return texto.replace(chave, "***") if chave else texto


# ----------------------------------------------------------------------------- HTTP
class Ocupado(Exception):
    def __init__(self, espera: float):
        super().__init__(f"PS4 ocupado, tentar em {espera:.0f} s")
        self.espera = espera


class Indisponivel(Exception):
    pass


def _req(url: str, corpo: dict | None = None, chave: str = "", timeout: float = 10) -> dict:
    cab = {"Content-Type": "application/json", "User-Agent": "dc-no-ps4"}
    if chave:
        cab["Authorization"] = f"Bearer {chave}"
    r = urllib.request.Request(url, data=None if corpo is None else json.dumps(corpo).encode(), headers=cab,
                               method="GET" if corpo is None else "POST")
    try:
        with urllib.request.urlopen(r, timeout=timeout) as resp:
            bruto = resp.read()
            return json.loads(bruto) if bruto.strip() else {}
    except urllib.error.HTTPError as e:
        if e.code == 503:
            raise Ocupado(float(e.headers.get("Retry-After") or 5)) from e
        corpo_erro = e.read()[:300].decode("utf-8", "replace")
        raise RuntimeError(mascarar(f"HTTP {e.code}: {corpo_erro}", chave)) from e
    except (OSError, http.client.HTTPException, ValueError) as e:
        raise Indisponivel(mascarar(str(e) or type(e).__name__, chave)) from e


def sondar(endereco: str, chave: str = "", timeout: float = 3) -> dict:
    """/health + /v1/models do Garlic. Devolve {"vivo", "modelos", "health"}."""
    if not endereco:
        return {"vivo": False, "modelos": [], "motivo": "sem endereço configurado"}
    try:
        health = _req(endereco + "/health", chave=chave, timeout=timeout)
    except RuntimeError:
        health = {}
    except Ocupado:
        health = {"status": "ocupado"}
    except Indisponivel as e:
        return {"vivo": False, "modelos": [], "motivo": str(e)}
    try:
        modelos = [m["id"] for m in _req(endereco + "/v1/models", chave=chave, timeout=timeout).get("data", [])]
    except (RuntimeError, Indisponivel, Ocupado, KeyError, TypeError) as e:
        return {"vivo": bool(health), "modelos": [], "health": health, "motivo": str(e)}
    return {"vivo": True, "modelos": modelos, "health": health}


def resolver_alias(alias: str, modelos: list[str]) -> str | None:
    """ps4-9b / ps4-27b -> id real servido pelo console (os ids exatos só se sabem com ele ligado)."""
    alvo = {"ps4-9b": "9b", "ps4-27b": "27b"}[alias]
    for m in modelos:
        if re.search(rf"(?<![0-9.]){alvo}", m.lower()):
            return m
    return None


def descobrir(porta: int = 8080, timeout: float = 0.6) -> list[str]:
    """Varre a rede local (/24 do PC) atrás de um Garlic respondendo /health."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("10.255.255.255", 1))
        meu_ip = s.getsockname()[0]
    finally:
        s.close()
    rede = ipaddress.ip_network(meu_ip + "/24", strict=False)

    def testa(ip):
        with socket.socket() as c:
            c.settimeout(timeout)
            if c.connect_ex((str(ip), porta)) != 0:
                return None
        r = sondar(f"http://{ip}:{porta}", timeout=2)
        return f"http://{ip}:{porta}" if r["vivo"] else None

    with concurrent.futures.ThreadPoolExecutor(64) as ex:
        return [x for x in ex.map(testa, rede.hosts()) if x]


# ----------------------------------------------------------------------------- registro
class Registro:
    def __init__(self, base: Path):
        self.base = base
        self.trava = threading.Lock()

    def anotar(self, arquivo: str, **dados):
        dados = {"ts": round(time.time(), 3), **dados}
        with self.trava, open(self.base / arquivo, "a", encoding="utf-8") as f:
            f.write(json.dumps(dados, ensure_ascii=False) + "\n")


def competencias() -> dict:
    f = pasta() / "competencias.json"
    return json.loads(f.read_text("utf-8")) if f.exists() else {}


# ----------------------------------------------------------------------------- fila do console
@dataclass
class Pedido:
    alias: str
    corpo: dict
    prioridade: int            # 0 = Deck Commander, 1 = GL Games / outros
    projeto: str
    papel: str
    chegada: float = field(default_factory=time.monotonic)
    pronto: threading.Event = field(default_factory=threading.Event)
    resposta: dict | None = None
    erro: Exception | None = None
    backend: str = ""


class No:
    """Um console = um despachante. Nunca há duas inferências simultâneas no PS4."""

    def __init__(self, cfg: dict | None = None, chave: str | None = None, http=_req):
        self.cfg = cfg or carregar_config()
        self.chave = ler_chave() if chave is None else chave
        self.http = http
        self.reg = Registro(pasta())
        self.fila: list[Pedido] = []
        self.cond = threading.Condition()
        self.vivo = False
        self.modelos: list[str] = []
        self.modelo_atual: str | None = None   # alias carregado por último
        self.ocupado_ate = 0.0
        self.em_andamento: Pedido | None = None
        self.velocidade: dict[str, float] = {}  # alias -> tokens/s médio recente
        self.parar = threading.Event()
        self.trocas = 0

    # --- heartbeat
    def batimento(self) -> dict:
        r = sondar(self.cfg["endereco"], self.chave)
        # o Garlic recusa conexões por alguns segundos ao trocar de modelo: queda curta não é morte
        if r["vivo"]:
            self._falha_desde = None
        elif self.vivo:
            agora = time.monotonic()
            if getattr(self, "_falha_desde", None) is None:
                self._falha_desde = agora
            if agora - self._falha_desde < float(self.cfg.get("tolerancia_queda_s", 90)):
                self._escrever_estado()
                return {**r, "vivo": True, "queda_tolerada": True}
        mudou = r["vivo"] != self.vivo
        with self.cond:
            self.vivo, self.modelos = r["vivo"], r.get("modelos", [])
            self.cond.notify_all()
        if mudou:
            self.reg.anotar("heartbeat.jsonl", vivo=r["vivo"], modelos=r.get("modelos", []), motivo=r.get("motivo", ""))
        self._escrever_estado()
        return r

    def _laco_batimento(self):
        while not self.parar.wait(self.cfg["heartbeat_s"]):
            try:
                self.batimento()
            except Exception as e:  # o batimento nunca derruba o gateway
                self.reg.anotar("heartbeat.jsonl", vivo=False, motivo=f"erro no batimento: {e}")

    def estado(self) -> dict:
        with self.cond:
            return {"endereco_configurado": bool(self.cfg["endereco"]), "vivo": self.vivo, "modelos": self.modelos,
                    "modelo_atual": self.modelo_atual, "fila": len(self.fila), "trocas_de_modelo": self.trocas,
                    "em_andamento": self.em_andamento.alias if self.em_andamento else None,
                    "velocidade_tok_s": self.velocidade, "competencias": competencias()}

    def _escrever_estado(self):
        (pasta() / "estado.json").write_text(json.dumps({**self.estado(), "ts": time.time()}, ensure_ascii=False, indent=1),
                                             "utf-8")

    # --- escolha do próximo pedido (sem trocar de modelo à toa)
    def _proximo(self) -> Pedido | None:
        if not self.fila:
            return None
        agora = time.monotonic()
        mesmos = [p for p in self.fila if p.alias == self.modelo_atual]
        outros = [p for p in self.fila if p.alias != self.modelo_atual]
        chave = lambda p: (p.prioridade, p.chegada)
        if not mesmos:
            return min(self.fila, key=chave)
        if outros:
            melhor_mesmo = min(mesmos, key=chave)
            velho = min(outros, key=lambda p: p.chegada)
            espera = agora - velho.chegada
            prioritario = min(outros, key=chave)
            if espera > self.cfg["troca_max_espera_s"]:
                return velho              # ninguém espera para sempre pelo outro modelo
            if prioritario.prioridade < melhor_mesmo.prioridade and \
                    agora - prioritario.chegada > self.cfg["prioridade_max_espera_s"]:
                return prioritario        # Deck Commander não fica preso atrás do lote do GL Games
        return min(mesmos, key=chave)

    def _laco_despacho(self):
        while not self.parar.is_set():
            with self.cond:
                while not self.parar.is_set() and not self.fila:
                    self.cond.wait(1)
                if self.parar.is_set():
                    return
                if not self.vivo:   # PS4 caiu com pedidos na fila: todos vão para o Ollama
                    pendentes, self.fila = self.fila, []
                else:
                    p = self._proximo()
                    self.fila.remove(p)
                    pendentes = []
                    self.em_andamento = p
            for q in pendentes:
                self._reserva(q, "ps4 indisponível")
            if pendentes:
                continue
            self._executar_no_ps4(p)
            with self.cond:
                self.em_andamento = None
                self.cond.notify_all()

    def _executar_no_ps4(self, p: Pedido):
        modelo = resolver_alias(p.alias, self.modelos)
        if not modelo:
            self._reserva(p, f"{p.alias} não está carregado no console")
            return
        if self.modelo_atual and self.modelo_atual != p.alias:
            self.trocas += 1
            self.reg.anotar("trocas.jsonl", de=self.modelo_atual, para=p.alias)
        corpo = {**{k: v for k, v in p.corpo.items() if not k.startswith("_")}, "model": modelo, "stream": False}
        espera_fila = time.monotonic() - p.chegada
        inicio = time.monotonic()
        tentativas = 0
        falha_desde = None
        while True:
            try:
                resp = self.http(self.cfg["endereco"] + "/v1/chat/completions", corpo, self.chave,
                                 timeout=float(p.corpo.get("_timeout", 1800)))
                break
            except Ocupado as e:  # o console está em uso por outra coisa (teclado, voz, Python): espera
                tentativas += 1
                if tentativas > 120:
                    self._reserva(p, "PS4 ocupado por muito tempo")
                    return
                time.sleep(min(e.espera, 30))
            except Indisponivel as e:
                agora = time.monotonic()
                falha_desde = falha_desde or agora
                restante = float(self.cfg.get("tolerancia_queda_s", 90)) - (agora - falha_desde)
                if restante > 0:  # troca de modelo no Garlic: espera ele voltar em vez de desviar
                    time.sleep(min(0.5, restante))
                    continue
                with self.cond:
                    self.vivo = False
                self.reg.anotar("heartbeat.jsonl", vivo=False, motivo=f"caiu durante inferência: {e}")
                self._reserva(p, "PS4 caiu durante a inferência")
                return
            except RuntimeError as e:
                self._concluir(p, None, e, "ps4", modelo, espera_fila, inicio)
                return
        self.modelo_atual = p.alias
        self._concluir(p, resp, None, "ps4", modelo, espera_fila, inicio)

    def _reserva(self, p: Pedido, motivo: str):
        modelo = self.cfg["ollama_reserva"].get(p.alias) or self.cfg["ollama_padrao"].get(p.papel, "qwen2.5:7b")
        if p.corpo.get("_sem_reserva"):
            self._concluir(p, None, Indisponivel(motivo), "ps4", p.alias, time.monotonic() - p.chegada, time.monotonic())
            return
        self.reg.anotar("desvios.jsonl", alias=p.alias, para=f"ollama:{modelo}", motivo=motivo, projeto=p.projeto)
        inicio = time.monotonic()
        try:
            resp = chamar_ollama(self.cfg, modelo, p.corpo)
            self._concluir(p, resp, None, "ollama", modelo, inicio - p.chegada, inicio)
        except Exception as e:
            self._concluir(p, None, e, "ollama", modelo, inicio - p.chegada, inicio)

    def _concluir(self, p, resp, erro, backend, modelo, espera, inicio):
        dur = time.monotonic() - inicio
        uso = (resp or {}).get("usage") or {}
        saida = int(uso.get("completion_tokens", 0) or 0)
        tok_s = round(saida / dur, 2) if dur > 0 and saida else None
        if backend == "ps4" and tok_s:
            antiga = self.velocidade.get(p.alias)
            self.velocidade[p.alias] = round(tok_s if antiga is None else 0.7 * antiga + 0.3 * tok_s, 2)
        self.reg.anotar("desempenho.jsonl", projeto=p.projeto, papel=p.papel, alias=p.alias, backend=backend,
                        modelo=modelo, espera_s=round(espera, 2), duracao_s=round(dur, 2),
                        tokens_entrada=uso.get("prompt_tokens"), tokens_saida=saida or None, tok_s=tok_s,
                        ok=erro is None, erro=mascarar(str(erro), self.chave)[:300] if erro else None)
        p.resposta, p.erro, p.backend = resp, erro, backend
        if resp is not None:
            resp.setdefault("x_no", {})["backend"] = f"{backend}:{modelo}"
        p.pronto.set()
        self._escrever_estado()

    # --- entrada
    def espera_estimada(self, alias: str) -> float:
        with self.cond:
            n = len(self.fila) + (1 if self.em_andamento else 0)
        return n * 512 / max(self.velocidade.get(alias, 20.0), 1.0)

    def enviar(self, alias: str, corpo: dict, projeto="dc", papel="", timeout: float = 3600) -> Pedido:
        p = Pedido(alias, corpo, 0 if projeto == "dc" else 1, projeto, papel)
        with self.cond:
            if len(self.fila) >= self.cfg["fila_max"]:
                raise Ocupado(30)
            if self.vivo:
                self.fila.append(p)
                self.cond.notify_all()
                enfileirado = True
            else:
                enfileirado = False
        if not enfileirado:
            self._reserva(p, "ps4 indisponível")
        if not p.pronto.wait(timeout):
            with self.cond:
                if p in self.fila:
                    self.fila.remove(p)
            raise TimeoutError("o pedido esperou demais na fila do PS4")
        return p

    def iniciar(self):
        self.batimento()
        for alvo in (self._laco_batimento, self._laco_despacho):
            threading.Thread(target=alvo, daemon=True).start()
        return self


def chamar_ollama(cfg: dict, modelo: str, corpo: dict) -> dict:
    """Ollama pela API compatível com OpenAI que ele mesmo expõe; não mexe na integração atual."""
    limpo = {k: v for k, v in corpo.items() if not k.startswith("_")}
    return _req(cfg["ollama"].rstrip("/") + "/v1/chat/completions", {**limpo, "model": modelo, "stream": False},
                timeout=float(corpo.get("_timeout", 1800)))


def escolher_auto(no: No, papel: str) -> tuple[str, str]:
    """auto:<papel> -> ("ps4", alias) ou ("ollama", tag). Só usa o PS4 onde ele foi aprovado."""
    for c in competencias().get(papel, []):
        if not c.get("aprovado"):
            continue
        if c["backend"] == "ps4":
            if no.vivo and resolver_alias(c["modelo"], no.modelos) and \
                    no.espera_estimada(c["modelo"]) <= no.cfg["espera_maxima_auto_s"]:
                return "ps4", c["modelo"]
        else:
            return "ollama", c["modelo"]
    return "ollama", no.cfg["ollama_padrao"].get(papel, "qwen2.5:7b")


# ----------------------------------------------------------------------------- servidor
def criar_servidor(no: No, porta: int | None = None) -> ThreadingHTTPServer:
    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):  # sem log de requisição: o desempenho já vai para desempenho.jsonl
            pass

        def _json(self, code, dados, extra=None):
            b = json.dumps(dados, ensure_ascii=False).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            for k, v in (extra or {}).items():
                self.send_header(k, v)
            self.send_header("Content-Length", str(len(b)))
            self.end_headers()
            self.wfile.write(b)

        def do_GET(self):
            if self.path == "/health":
                return self._json(200, {"status": "ok", "ps4": no.vivo})
            if self.path == "/no/estado":
                return self._json(200, no.estado())
            if self.path == "/v1/models":
                ids = list(ALIASES) + [f"auto:{p}" for p in PAPEIS]
                return self._json(200, {"object": "list", "data": [{"id": i, "object": "model"} for i in ids]})
            self._json(404, {"error": {"message": "rota desconhecida"}})

        def do_POST(self):
            if self.path not in ("/v1/chat/completions", "/chat/completions"):
                return self._json(404, {"error": {"message": "rota desconhecida"}})
            try:
                corpo = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
            except ValueError:
                return self._json(400, {"error": {"message": "JSON inválido"}})
            projeto = (self.headers.get("X-Projeto") or "dc").lower()
            modelo = corpo.pop("model", "auto:codigo")
            papel = self.headers.get("X-Papel", "")
            if corpo.get("stream"):
                corpo["stream"] = False   # o gateway responde inteiro; streaming não é necessário aos agentes
            if modelo.startswith("auto:"):
                papel = modelo[5:]
                backend, modelo = escolher_auto(no, papel)
                modelo = modelo if backend == "ps4" else f"ollama:{modelo}"
            try:
                if modelo in ALIASES:
                    p = no.enviar(modelo, corpo, projeto, papel)
                    if p.erro:
                        raise p.erro
                    return self._json(200, p.resposta)
                if modelo.startswith("ollama:"):
                    inicio = time.monotonic()
                    p = Pedido(modelo, corpo, 0, projeto, papel)
                    try:
                        resp = chamar_ollama(no.cfg, modelo[7:], corpo)
                        no._concluir(p, resp, None, "ollama", modelo[7:], 0, inicio)
                    except Exception as e:
                        no._concluir(p, None, e, "ollama", modelo[7:], 0, inicio)
                        raise
                    return self._json(200, resp)
                return self._json(400, {"error": {"message": f"modelo desconhecido: {modelo}"}})
            except Ocupado as e:
                return self._json(503, {"error": {"message": str(e)}}, {"Retry-After": str(int(e.espera))})
            except TimeoutError as e:
                return self._json(504, {"error": {"message": str(e)}})
            except Exception as e:
                return self._json(502, {"error": {"message": mascarar(str(e), no.chave)[:300]}})

    return ThreadingHTTPServer(("127.0.0.1", porta if porta is not None else no.cfg["porta_gateway"]), H)


# ----------------------------------------------------------------------------- cliente para os agentes
def perguntar(papel: str, texto: str, *, projeto="dc", max_tokens=1024, modelo: str | None = None,
              gateway: str | None = None, timeout: float = 3600, **extra) -> str:
    """Atalho para os agentes: manda pelo gateway (que decide PS4 ou Ollama) e devolve só o texto."""
    url = (gateway or f"http://127.0.0.1:{carregar_config()['porta_gateway']}") + "/v1/chat/completions"
    corpo = {"model": modelo or f"auto:{papel}", "max_tokens": max_tokens, "temperature": 0.2,
             "messages": [{"role": "system", "content": PAPEIS.get(papel, "")}, {"role": "user", "content": texto}],
             **extra}
    r = urllib.request.Request(url, json.dumps(corpo).encode(), {"Content-Type": "application/json", "X-Projeto": projeto})
    with urllib.request.urlopen(r, timeout=timeout) as resp:
        return limpar_resposta(json.load(resp)["choices"][0]["message"].get("content") or "")


def limpar_resposta(texto: str) -> str:
    # só o raciocínio do INÍCIO da resposta: "<think>" dentro de código gerado não pode ser apagado
    return re.sub(r"^\s*<think>.*?</think>", "", texto, count=1, flags=re.S).strip()


# ----------------------------------------------------------------------------- linha de comando
def main(argv=None):
    ap = argparse.ArgumentParser(prog="python -m dc.no_ps4", description="Nó de inferência PS4 (Garlic LLM)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("configurar")
    c.add_argument("--endereco", required=True, help="http://<ip-do-ps4>:8080")
    sub.add_parser("descobrir")
    sub.add_parser("definir-chave")
    sub.add_parser("sondar")
    sub.add_parser("estado")
    s = sub.add_parser("servir")
    s.add_argument("--porta", type=int)
    a = ap.parse_args(argv)
    cfg = carregar_config()
    if a.cmd == "configurar":
        print("salvo em", salvar_config({"endereco": a.endereco.rstrip("/")}))
    elif a.cmd == "descobrir":
        achados = descobrir()
        print("\n".join(achados) or "nenhum Garlic LLM respondeu na rede local (API ligada com L3 na tela de chat?)")
        if len(achados) == 1:
            print("salvo em", salvar_config({"endereco": achados[0]}))
    elif a.cmd == "definir-chave":
        import getpass
        chave = getpass.getpass("Chave da API do Garlic (não aparece na tela): ").strip()
        print("guardada cifrada em", guardar_chave(chave) if chave else "(nada digitado)")
    elif a.cmd == "sondar":
        r = sondar(cfg["endereco"], ler_chave())
        try:
            r["openapi_rotas"] = sorted(_req(cfg["endereco"] + "/openapi.json", chave=ler_chave()).get("paths", {}))
        except Exception as e:
            r["openapi_rotas"] = f"indisponível: {e}"
        print(json.dumps(r, ensure_ascii=False, indent=1))
    elif a.cmd == "estado":
        try:
            print(json.dumps(_req(f"http://127.0.0.1:{cfg['porta_gateway']}/no/estado"), ensure_ascii=False, indent=1))
        except Exception:
            print("gateway parado; último estado gravado:")
            f = pasta() / "estado.json"
            print(f.read_text("utf-8") if f.exists() else "(nenhum)")
    elif a.cmd == "servir":
        no = No(cfg).iniciar()
        srv = criar_servidor(no, a.porta)
        print(f"gateway em http://127.0.0.1:{srv.server_address[1]}/v1  |  PS4 {'vivo' if no.vivo else 'fora do ar'}",
              flush=True)
        try:
            srv.serve_forever()
        finally:
            no.parar.set()


if __name__ == "__main__":
    sys.exit(main())
