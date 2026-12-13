"""Commander API v1 — contrato único para o app Android, o Decky e outros aparelhos (2.0 Mobile §33).

Segurança (Mobile §11/§30):
- escuta SÓ no IP do Tailscale do Deck e em 127.0.0.1 (nunca 0.0.0.0): fora da sua rede Tailscale ninguém alcança;
- cada aparelho tem o próprio token, obtido por pareamento com código de uso único gerado no bot (/parear);
  no disco fica só o hash do token; /revogar <aparelho> corta o acesso na hora;
- autorização por operação: um aparelho só publica o PRÓPRIO batimento; nada aqui executa comando no sistema;
- POST com "Idempotency-Key" não repete a mesma ação (toque duplo/reenvio da rede);
- corpo limitado a 4 MB; JSON inválido = 400.

Catálogo ≠ arquivos (Mobile §2): /v1/biblioteca e /v1/jogo mostram onde cada jogo ESTÁ e o que dá para fazer em
cada aparelho; nenhum arquivo é copiado por aparecer no catálogo. Instalar é sempre um pedido explícito (/v1/instalar).
"""
from __future__ import annotations

import hashlib
import json
import shutil
import re
import secrets
import subprocess
import threading
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import universal as U
from .arquivo_json import gravar, ler

PORTA = 8766
CELULAR = {"psp", "psx", "ps2", "gba", "gb", "gbc", "nes", "snes", "n64", "nds", "genesis", "sms", "mastersystem",
           "n3ds", "3ds", "gc", "wii", "dc"}  # consoles que emuladores Android rodam (a compatibilidade real é por jogo)
VERSAO_API = 1
MAX_CORPO = 4 * 1024 * 1024
CODIGO_VALIDADE = 10 * 60
_trava = threading.Lock()


# ---------------- tokens e pareamento -----------------------------------------------------------------------------

def _tokens_path(paths):
    return paths.secrets / "api-tokens.json"


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def novo_codigo(paths, dispositivo: str, agora: float | None = None) -> str:
    """Código de 6 dígitos, uso único, 10 min. Gerado pelo bot (/parear <aparelho>)."""
    if not U._ID.match(dispositivo):
        raise ValueError("nome de aparelho inválido (use letras minúsculas, números e hífen)")
    codigo = f"{secrets.randbelow(10**6):06d}"
    with _trava:
        d = ler(paths.state / "api-pareamento.json", {})
        agora = agora or time.time()
        d = {k: v for k, v in d.items() if agora - v["em"] < CODIGO_VALIDADE}
        d[_hash(codigo)] = {"dispositivo": dispositivo, "em": agora}
        gravar(paths.state / "api-pareamento.json", d)
    return codigo


def parear(paths, codigo: str, agora: float | None = None) -> tuple[str, str] | None:
    """Troca o código por um token do aparelho. None se o código não vale (errado, vencido ou já usado)."""
    agora = agora or time.time()
    with _trava:
        d = ler(paths.state / "api-pareamento.json", {})
        e = d.pop(_hash(str(codigo).strip()), None)
        gravar(paths.state / "api-pareamento.json", d)
        if not e or agora - e["em"] >= CODIGO_VALIDADE:
            return None
        token = secrets.token_urlsafe(32)
        t = ler(_tokens_path(paths), {})
        t = {h: v for h, v in t.items() if v["dispositivo"] != e["dispositivo"]}  # um token vivo por aparelho
        t[_hash(token)] = {"dispositivo": e["dispositivo"], "criado": agora}
        paths.secrets.mkdir(parents=True, exist_ok=True)
        gravar(_tokens_path(paths), t)
    return e["dispositivo"], token


def revogar(paths, dispositivo: str) -> bool:
    with _trava:
        t = ler(_tokens_path(paths), {})
        novo = {h: v for h, v in t.items() if v["dispositivo"] != dispositivo}
        gravar(_tokens_path(paths), novo)
    return len(novo) != len(t)


def autenticar(paths, cabecalho: str | None) -> str | None:
    m = re.match(r"^Bearer ([A-Za-z0-9_\-]{20,100})$", cabecalho or "")
    if not m:
        return None
    e = ler(_tokens_path(paths), {}).get(_hash(m.group(1)))
    return e["dispositivo"] if e else None


def dispositivo_web_privado(paths, caminho: str, endereco: str) -> str | None:
    """Bypass opcional e estreito para o Commander Web na própria tailnet."""
    rota = urllib.parse.urlparse(caminho).path.rstrip("/")
    if not (rota == "/v1/web" or rota.startswith("/v1/web/")):
        return None
    if endereco != "127.0.0.1" and not re.fullmatch(r"100\.\d+\.\d+\.\d+", endereco or ""):
        return None
    from . import commander_web
    return "web-rede-privada" if commander_web.rede_privada_sem_pareamento(paths) else None


# ---------------- respostas (regras de negócio vêm de dc.universal: as mesmas do bot) ---------------------------

def _jogo_publico(x: dict, aparelhos: list[dict]) -> dict:
    """Uma linha do catálogo com o estado em cada aparelho (Mobile §3)."""
    from . import dispositivos as D
    por = {}
    for d in aparelhos:
        did = d["id"]
        if did in x["aparelhos"]:
            por[did] = "instalado"
            continue
        console = {"mastersystem": "sms", "3ds": "n3ds"}.get(x["console"], x["console"])
        if did == "rg505" and console in U.IMPOSSIVEL_RG505:
            por[did] = "incompativel"
        elif any(d.get("id") == did and d.get("tipo") == "celular" for d in aparelhos):
            # celular: emulação local dos consoles que o Android roda; o arquivo vem do Deck (sob demanda)
            por[did] = ("disponivel_para_instalar" if console in CELULAR and "deck" in x["aparelhos"]
                        else "incompativel" if console in ("switch2", "x360", "ps3", "pc") else "compatibilidade_desconhecida")
        elif did in ("deck", "rg505"):
            nivel, _ = D.compatibilidade(did, console)
            por[did] = {"bom": "disponivel_para_instalar", "varia": "compatibilidade_duvidosa",
                        "nao": "incompativel"}.get(nivel, "compatibilidade_desconhecida")
        else:
            por[did] = "compatibilidade_desconhecida"
    tamanho = None
    if "deck" in x["aparelhos"]:
        try:
            from pathlib import Path as _P
            f = _P(x["aparelhos"]["deck"])
            tamanho = f.stat().st_size if f.is_file() else None
        except OSError:
            pass
    return {"chave": x["chave"], "titulo": x["titulo"], "console": x["console"], "tamanho": tamanho,
            "console_nome": U.CONSOLES.get(x["console"], x["console"]), "estado": x.get("estado"),
            "favorito": x.get("favorito", False), "ultima": x.get("ultima"), "aparelhos": por,
            # extensão do arquivo no Deck: o celular salva com ela para o emulador reconhecer (falha real 29/11: "Anguna" sem .gba)
            "extensao": __import__("pathlib").Path(x["aparelhos"].get("deck", "")).suffix.lower() if "deck" in x["aparelhos"] else "",
            "streaming": "nao_configurado"}


def rotear(paths, metodo: str, caminho: str, corpo: dict | None, dispositivo: str | None,
           idem: dict | None = None, chave_idem: str | None = None) -> tuple[int, dict]:
    url = urllib.parse.urlparse(caminho)
    q = {k: v[0] for k, v in urllib.parse.parse_qs(url.query).items()}
    rota = url.path.rstrip("/")
    if metodo == "GET" and rota == "/v1/saude":
        return 200, {"ok": True, "api": VERSAO_API}
    if metodo == "POST" and rota == "/v1/parear":
        r = parear(paths, str((corpo or {}).get("codigo", "")))
        return (200, {"dispositivo": r[0], "token": r[1]}) if r else (403, {"erro": "código inválido ou vencido"})
    if not dispositivo:
        return 401, {"erro": "não autenticado"}
    if metodo == "POST" and chave_idem and idem is not None and (dispositivo, chave_idem) in idem:
        return idem[(dispositivo, chave_idem)]
    r = _rotear_autenticado(paths, metodo, rota, q, corpo or {}, dispositivo)
    if metodo == "POST" and chave_idem and idem is not None and r[0] < 500:
        idem[(dispositivo, chave_idem)] = r
    return r


def _rotear_autenticado(paths, metodo, rota, q, corpo, dispositivo):
    if rota == "/v1/web" or rota.startswith("/v1/web/"):
        from . import commander_web
        return commander_web.rotear(paths, metodo, rota, q, corpo)
    if metodo == "GET" and rota == "/v1/dispositivos":
        ds = U.dispositivos(paths)
        return 200, {"dispositivos": [{k: d.get(k) for k in ("id", "nome", "so", "tipo", "online", "visto", "bateria",
                                                            "armazenamento", "versao_agente")} | {"jogos": len(d.get("jogos", []))}
                                      for d in ds]}
    if metodo == "GET" and rota == "/v1/biblioteca":
        ds = U.dispositivos(paths)
        itens = U.filtrar(U.biblioteca(paths), q.get("filtro", "") + " " + q.get("q", ""))
        ini, n = int(q.get("inicio", 0) or 0), min(int(q.get("limite", 100) or 100), 500)
        return 200, {"total": len(itens), "jogos": [_jogo_publico(x, ds) for x in itens[ini:ini + n]]}
    if metodo == "GET" and rota.startswith("/v1/jogo/"):
        chave = urllib.parse.unquote(rota[len("/v1/jogo/"):])
        x = next((x for x in U.biblioteca(paths) if x["chave"] == chave), None)
        return (200, _jogo_publico(x, U.dispositivos(paths))) if x else (404, {"erro": "jogo não está no catálogo"})
    if metodo == "GET" and rota == "/v1/oquejogar":
        ds = U.dispositivos(paths)
        return 200, {"jogos": [_jogo_publico(x, ds) for x in U.o_que_jogar(paths, n=int(q.get("n", 8) or 8))]}
    if rota in ("/v1/entregas", "/v1/entregas/confirmar"):  # entregas DESTE aparelho (dc.entregas_destino)
        from . import entregas_destino as ED
        from .store import Store
        store = Store(paths.db)
        try:
            if metodo == "GET" and rota == "/v1/entregas":
                return 200, {"entregas": ED.para_aparelho(store, dispositivo)}
            if metodo == "POST" and rota == "/v1/entregas/confirmar":
                sha, tam = corpo.get("sha256"), corpo.get("bytes")
                if not isinstance(sha, str) or not isinstance(tam, int) or isinstance(tam, bool):
                    return 400, {"erro": "confirmação exige sha256 e bytes"}
                ok, msg = ED.confirmar(store, str(corpo.get("id") or ""), dispositivo, sha.lower(), tam)
                return (200 if ok else 409), {"ok": ok, "mensagem": msg}
        finally:
            store.close()
    if metodo == "POST" and rota == "/v1/batimento":
        if corpo.get("id") != dispositivo:
            return 403, {"erro": "um aparelho só publica o próprio estado"}
        U.gravar_batimento(paths, corpo)
        return 200, {"ok": True}
    if metodo == "POST" and rota == "/v1/instalar":
        x = next((x for x in U.biblioteca(paths) if x["chave"] == corpo.get("chave")), None)
        if not x:
            return 404, {"erro": "jogo não está no catálogo"}
        msg, _ = U.pedir_instalacao(paths, str(corpo.get("destino", "")), x["titulo"])
        return (200 if msg.startswith("Na fila") else 409), {"mensagem": msg}
    if metodo == "GET" and rota == "/v1/streaming":  # anfitriões (2.0 Mobile §8): o serviço, não o ping
        from . import pc_remoto
        cfg = pc_remoto.carregar_config(paths)
        host = pc_remoto.online(cfg, timeout=1.5) if cfg else None
        pc = next((d for d in U.dispositivos(paths) if d["id"] == "pc"), {})
        return 200, {"anfitrioes": [{"id": "pc", "nome": "PC", "pronto": bool(host), "endereco": host,
                                     "pode_acordar": bool(cfg.get("mac") or cfg.get("porteiro")) if cfg else False,
                                     "gpus": (pc.get("streaming") or {}).get("gpus", []),
                                     "encoder": (pc.get("streaming") or {}).get("encoder")}]}
    if metodo == "POST" and rota == "/v1/streaming/preparar":  # acorda o PC e espera o Sunshine (até ~90 s)
        from . import pc_remoto
        cfg = pc_remoto.carregar_config(paths)
        if not cfg:
            return 409, {"erro": "PC remoto ainda não configurado no Deck (/pc no bot)."}
        ok, msg = pc_remoto.acordar(cfg)
        if not ok:
            return 503, {"erro": msg}
        host = pc_remoto.esperar_pronto(cfg, limite=float(corpo.get("espera_s", 90) or 90))
        return (200, {"pronto": True, "endereco": host, "mensagem": "PC pronto para o Moonlight."}) if host else \
            (504, {"erro": "O PC não ficou pronto a tempo (Sunshine não respondeu)."})
    if metodo == "GET" and rota == "/v1/vitrine":  # "Netflix de jogos": prateleiras (dc/vitrine.py)
        from . import vitrine as V
        pr = q.get("prateleira", "aparelhos")
        try:
            itens = (V.aparelhos(paths) if pr == "aparelhos" else V.desejos(paths) if pr == "desejos"
                     else V.melhores(paths, q.get("console") or None, q.get("genero") or None))
        except OSError as e:
            return 503, {"erro": f"Wikidata fora do ar agora ({e})"}
        return 200, {"prateleira": pr, "itens": itens, "consoles": V.CONSOLES_TOP}
    if metodo == "GET" and rota == "/v1/vitrine/detalhes":
        from . import vitrine as V
        if not q.get("ref") or not q.get("titulo"):
            return 400, {"erro": "faltam ref e titulo"}
        return 200, V.detalhes(paths, q["ref"], q["titulo"], q.get("console") or None)
    if metodo == "POST" and rota == "/v1/vitrine/baixar":  # para o DECK; RG505/PC por cópia, o resto pela busca do bot
        from . import vitrine as V
        try:
            return 200, {"mensagem": V.baixar(paths, str(corpo.get("ref", "")))}
        except ValueError as e:
            return 409, {"erro": str(e)}
    if rota.startswith("/v1/play/"):  # Commander Play (dc/play.py)
        return _play(paths, metodo, rota[len("/v1/play/"):], q, corpo)
    if metodo == "POST" and rota == "/v1/marcar":
        x = next((x for x in U.biblioteca(paths) if x["chave"] == corpo.get("chave")), None)
        if not x:
            return 404, {"erro": "jogo não está no catálogo"}
        msg, _ = U.marcar(paths, x["titulo"], str(corpo.get("estado", "")))
        return 200, {"mensagem": msg}
    return 404, {"erro": "rota desconhecida"}


def _play(paths, metodo, sub, q, corpo):
    from . import play
    if metodo == "GET" and sub == "native":
        from .native import consulta
        if not q.get("titulo"):
            return 200, {"projetos": consulta.todos(paths)}
        return 200, consulta.por_titulo(paths, q["titulo"])
    if metodo == "GET" and sub == "home":
        return 200, play.home(paths)
    if metodo == "GET" and sub == "fileira":
        try:
            return 200, play.fileira(paths, q.get("id", ""))
        except OSError as e:
            return 503, {"erro": f"fonte fora do ar ({e})"}
    if metodo == "GET" and sub == "jogo":
        if not q.get("titulo"):
            return 400, {"erro": "falta o título"}
        return 200, play.jogo(paths, q.get("ref", ""), q["titulo"], q.get("console") or None, com_rede=q.get("rapido") != "1")
    if metodo == "GET" and sub == "trailer":
        return 200, play.trailer(paths, q.get("titulo", ""))
    if metodo == "GET" and sub == "buscar":
        return 200, play.buscar(paths, q.get("q", ""))
    if metodo == "GET" and sub == "bibliotecas":  # bibliotecas cadastradas (Telegram leva até ~20 s; cache de 6 h)
        from . import bibliotecas as B
        termo = q.get("q", "").strip()
        if len(termo) < 2:
            return 400, {"erro": "digite pelo menos 2 letras"}
        from . import vitrine as V
        _n = V._norm
        try:  # "devi king" -> "Devil Kings": as bibliotecas recebem o nome certo (cache de identificação)
            ident = V.identificar(paths, termo)
        except Exception:  # noqa: BLE001
            ident = None
        filtros = {k: q.get(k) for k in ("regiao", "idioma", "sem_demo") if q.get(k)}
        corrigido = ident["titulo"] if ident and _n(ident["titulo"]) != _n(termo) else None
        if q.get("progressivo"):  # cada fonte aparece quando responde (bibliotecas_estado); dá para cancelar
            r = B.iniciar_pesquisa(paths, ident["titulo"] if ident else termo,
                                   [q["console"]] if q.get("console") else None, None, filtros)
            return 200, r | {"corrigido": corrigido}
        r = B.pesquisar(paths, ident["titulo"] if ident else termo, [q["console"]] if q.get("console") else None,
                        timeout=40, **({"filtros": filtros} if filtros else {}))
        r["corrigido"] = corrigido
        return 200, r
    if metodo == "GET" and sub == "bibliotecas_estado":
        from . import bibliotecas as B
        return 200, B.estado_pesquisa(q.get("id", ""))
    if metodo == "POST" and sub == "bibliotecas_cancelar":
        from . import bibliotecas as B
        return 200, B.cancelar_pesquisa(str(corpo.get("id", "")))
    if metodo == "POST" and sub == "bibliotecas_mais":  # próximas páginas de uma lista paginada, sob demanda
        from . import bibliotecas as B
        try:
            return 200, B.mais(paths, str(corpo.get("biblioteca", "")), str(corpo.get("termo", "")),
                               int(corpo.get("msg_id") or 0), int(corpo.get("desde") or 2))
        except (TypeError, ValueError):
            return 400, {"ok": False, "erro": "pedido inválido"}
    if metodo == "GET" and sub == "agora":
        return 200, play.agora_sugestoes(paths, q.get("tempo", ""), q.get("intencao", ""))
    if metodo == "GET" and sub == "descobrir":
        return 200, play.descobrir(paths)
    if metodo == "GET" and sub == "relacionados":
        try:
            return 200, play.relacionados(paths, q.get("titulo", ""), q.get("tipo", "parecidos"))
        except OSError as e:
            return 503, {"erro": f"fonte fora do ar ({e})"}
    if metodo == "GET" and sub == "perfil":
        return 200, play.perfil_completo(paths)
    if metodo == "POST" and sub == "perfil":
        return 200, play.salvar_perfil(paths, corpo)
    if metodo == "POST" and sub == "acao":
        r = play.acao(paths, corpo)
        return (200 if r.get("ok") else 409), r
    return 404, {"erro": "rota desconhecida"}


PLAY_DIR = __import__("pathlib").Path(__file__).resolve().parent / "play"
WEB_DIR = __import__("pathlib").Path(__file__).resolve().parent / "web"
TIPOS = {".html": "text/html; charset=utf-8", ".css": "text/css; charset=utf-8", ".js": "text/javascript; charset=utf-8",
         ".svg": "image/svg+xml", ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp",
         ".woff2": "font/woff2"}


def arquivo_play(caminho: str):
    """/play/<arquivo> -> Path dentro de dc/play (nunca fora dela)."""
    nome = urllib.parse.unquote(caminho[len("/play"):].split("?")[0]).lstrip("/") or "index.html"
    alvo = (PLAY_DIR / nome).resolve()
    if PLAY_DIR.resolve() not in alvo.parents or not alvo.is_file() or alvo.suffix not in TIPOS:
        return None
    return alvo


def arquivo_web(caminho: str):
    """/web/<arquivo> -> Path dentro de dc/web (nunca fora dela)."""
    nome = urllib.parse.unquote(caminho[len("/web"):].split("?")[0]).lstrip("/") or "index.html"
    alvo = (WEB_DIR / nome).resolve()
    if WEB_DIR.resolve() not in alvo.parents or not alvo.is_file() or alvo.suffix not in TIPOS:
        return None
    return alvo


# ---------------- arquivo do jogo para outro aparelho (2.0 Mobile §15: instalação sob demanda) ---------------------
# Só jogos que estão no Deck, só um arquivo (jogo em pasta/vários discos ainda não), nunca um caminho vindo do pedido:
# o caminho sai da biblioteca pela chave. Aceita Range para retomar download interrompido.
TAMANHO_MAX = 8 * 1024**3
# índices de jogo em vários arquivos: o arquivo em si quase não tem dados (falha real 29/11/2026: .cue de 0 MB
# aparecia como "baixar no celular" e iria sem os .bin)
INDICES = {".cue", ".m3u", ".gdi", ".ccd", ".toc", ".mds"}


def arquivo_do_jogo(paths, chave: str):
    """(Path, nome) ou (None, motivo)."""
    from pathlib import Path as _P
    x = next((x for x in U.biblioteca(paths) if x["chave"] == chave), None)
    if not x or "deck" not in x["aparelhos"]:
        return None, "esse jogo não está no Deck"
    f = _P(x["aparelhos"]["deck"])
    if not f.is_file() or f.suffix.lower() in INDICES:
        return None, "o jogo é uma pasta ou vários arquivos: mandar para o celular ainda não é possível"
    if f.stat().st_size > TAMANHO_MAX:
        return None, "arquivo grande demais para mandar ao celular"
    return f, f.name


def arquivo_do_jogo_info(caminho: str) -> tuple[bool, str]:
    """Mesmas regras de arquivo_do_jogo, a partir do caminho no Deck (para a página do Play saber se oferece)."""
    from pathlib import Path as _P
    f = _P(caminho)
    if not f.is_file() or f.suffix.lower() in INDICES:
        return False, "pasta ou vários arquivos"
    if f.stat().st_size > TAMANHO_MAX:
        return False, "grande demais"
    return True, ""


def intervalo(cabecalho: str | None, tamanho: int) -> tuple[int, int] | None:
    """Range "bytes=ini-[fim]" -> (ini, fim) inclusivo; None se não pediu ou é inválido."""
    import re as _re
    m = _re.match(r"^bytes=(\d+)-(\d*)$", (cabecalho or "").strip())
    if not m:
        return None
    ini = int(m.group(1))
    fim = int(m.group(2)) if m.group(2) else tamanho - 1
    if ini >= tamanho or fim < ini:
        return None
    return ini, min(fim, tamanho - 1)


def tamanho_corpo(cabecalho: str | None) -> int:
    """Converte Content-Length sem deixar tamanho negativo consumir o stream inteiro."""
    if cabecalho is None:
        return 0
    valor = cabecalho.strip()
    if not re.fullmatch(r"\d+", valor):
        raise ValueError("Content-Length inválido")
    return int(valor)


def _abrir_servidores(endpoints: list[str], porta: int, handler) -> list[ThreadingHTTPServer]:
    """Abre todos os endpoints ou falha visivelmente, sem um serviço parcialmente disponível."""
    servidores = []
    for ip in endpoints:
        try:
            servidores.append(ThreadingHTTPServer((ip, porta), handler))
        except OSError as erro:
            for servidor in servidores:
                servidor.server_close()
            raise OSError(f"não foi possível abrir a API em {ip}:{porta}") from erro
    return servidores


# ---------------- servidor -----------------------------------------------------------------------------------------

def enderecos() -> list[str]:
    """127.0.0.1 e o IPv4 do Tailscale, se houver. Nunca 0.0.0.0."""
    out = ["127.0.0.1"]
    for exe in ("tailscale", "/opt/tailscale/tailscale"):
        try:
            r = subprocess.run([exe, "ip", "-4"], capture_output=True, text=True, timeout=10, check=False)
        except (OSError, subprocess.TimeoutExpired):
            continue
        ip = r.stdout.strip().splitlines()[0] if r.returncode == 0 and r.stdout.strip() else ""
        if re.fullmatch(r"100\.\d+\.\d+\.\d+", ip):
            out.append(ip)
            break
    return out


def servir(paths, porta: int = PORTA) -> None:
    idem: dict = {}

    class H(BaseHTTPRequestHandler):
        server_version = "DeckCommander"

        def log_message(self, *a):  # sem log de cada pedido (pode conter consulta pessoal)
            pass

        def _responder(self, codigo: int, dados: dict):
            corpo = json.dumps(dados, ensure_ascii=False).encode()
            self.send_response(codigo)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(corpo)))
            self.end_headers()
            self.wfile.write(corpo)

        def _tratar(self, metodo):
            corpo = None
            if metodo == "POST":
                try:
                    n = tamanho_corpo(self.headers.get("Content-Length"))
                except ValueError:
                    return self._responder(400, {"erro": "Content-Length inválido"})
                if n > MAX_CORPO:
                    return self._responder(413, {"erro": "corpo grande demais"})
                try:
                    corpo = json.loads(self.rfile.read(n) or b"{}")
                    if not isinstance(corpo, dict):
                        raise TypeError
                except (TypeError, ValueError):
                    return self._responder(400, {"erro": "JSON inválido"})
            disp = (autenticar(paths, self.headers.get("Authorization")) or self._local()
                    or dispositivo_web_privado(paths, self.path, self.client_address[0]))
            if len(idem) > 2000:
                idem.clear()
            try:
                codigo, dados = rotear(paths, metodo, self.path, corpo, disp, idem, self.headers.get("Idempotency-Key"))
            except Exception as e:  # noqa: BLE001 - erro interno não derruba o servidor
                codigo, dados = 500, {"erro": type(e).__name__}
            self._responder(codigo, dados)

        def _local(self):
            """O próprio Deck (Commander Play aberto no Firefox do Deck): 127.0.0.1 + cabeçalho próprio. Um site de
            fora não consegue mandar esse cabeçalho para cá (o navegador exige CORS, que esta API não responde)."""
            if self.client_address[0] == "127.0.0.1" and self.headers.get("X-DC-Local") == "1":
                return "deck"
            return None

        def _bytes(self, codigo, tipo, dados, cache="no-cache"):
            self.send_response(codigo)
            self.send_header("Content-Type", tipo)
            self.send_header("Content-Length", str(len(dados)))
            self.send_header("Cache-Control", cache)
            self.end_headers()
            self.wfile.write(dados)

        def do_GET(self):
            if self.path.startswith("/v1/web/receber"):  # quanto já chegou (retomada do envio do celular)
                from . import commander_web
                if not self._autorizado_web():
                    return self._responder(401, {"erro": "não autenticado"})
                q = {k: v[0] for k, v in urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query).items()}
                try:
                    parcial, final = commander_web.destino_upload(paths, q)
                except ValueError as e:
                    return self._responder(409, {"erro": str(e)})
                return self._responder(200, {"feito": parcial.stat().st_size if parcial.is_file() else 0,
                                             "existe": final.is_file()})
            if self.path.startswith("/v1/web/baixar"):  # Deck -> celular (DownloadManager do app; aceita Range)
                from . import commander_web
                if not self._autorizado_web():
                    return self._responder(401, {"erro": "não autenticado"})
                q = {k: v[0] for k, v in urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query).items()}
                try:
                    f = commander_web.arquivo_para_baixar(paths, q)
                except ValueError as e:
                    return self._responder(404, {"erro": str(e)})
                tam = f.stat().st_size
                r = intervalo(self.headers.get("Range"), tam)
                ini, fim = r if r else (0, tam - 1)
                self.send_response(206 if r else 200)
                self.send_header("Content-Type", "application/octet-stream")
                self.send_header("Content-Disposition", "attachment; filename*=UTF-8''" + urllib.parse.quote(f.name))
                self.send_header("Accept-Ranges", "bytes")
                self.send_header("Content-Length", str(max(fim - ini + 1, 0)))
                if r:
                    self.send_header("Content-Range", f"bytes {ini}-{fim}/{tam}")
                self.end_headers()
                with f.open("rb") as x:
                    x.seek(ini)
                    falta = fim - ini + 1
                    while falta > 0:
                        b = x.read(min(falta, 1 << 20))
                        if not b:
                            break
                        self.wfile.write(b)
                        falta -= len(b)
                return None
            if self.path.startswith("/v1/arquivo"):
                return self._arquivo()
            if self.path == "/web" or self.path.startswith("/web/"):
                f = arquivo_web(self.path)
                if not f:
                    return self._responder(404, {"erro": "não existe"})
                return self._bytes(200, TIPOS[f.suffix], f.read_bytes())
            if self.path.split("?")[0] in ("/app/android.json", "/app/commander.apk"):  # atualização do app (rede privada)
                from . import app_android
                if self.path.startswith("/app/android.json"):
                    i = app_android.info(paths)
                    return self._responder(200, i) if i else self._responder(404, {"erro": "nenhum APK publicado"})
                f = app_android.apk(paths)
                if not f:
                    return self._responder(404, {"erro": "nenhum APK publicado"})
                self.send_response(200)
                self.send_header("Content-Type", "application/vnd.android.package-archive")
                self.send_header("Content-Disposition", 'attachment; filename="deck-commander.apk"')
                self.send_header("Content-Length", str(f.stat().st_size))
                self.end_headers()
                with f.open("rb") as x:
                    shutil.copyfileobj(x, self.wfile, 1 << 20)
                return None
            if self.path == "/play" or self.path.startswith("/play/"):
                f = arquivo_play(self.path)
                if not f:
                    return self._responder(404, {"erro": "não existe"})
                return self._bytes(200, TIPOS[f.suffix], f.read_bytes())
            if self.path.startswith("/v1/play/imagem"):  # capa/fundo: metadado público dentro da sua rede
                from . import play
                q = {k: v[0] for k, v in urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query).items()}
                try:
                    f = play.imagem(paths, q.get("titulo", "")[:200], q.get("tipo", "capa"), q.get("gid") or None)
                except (ValueError, OSError):
                    f = None
                if not f:
                    return self._bytes(404, "text/plain", b"")
                return self._bytes(200, TIPOS.get(f.suffix.lower(), "image/jpeg"), f.read_bytes(), "max-age=604800")
            self._tratar("GET")

        def _arquivo(self):
            disp = autenticar(paths, self.headers.get("Authorization"))
            if not disp:
                return self._responder(401, {"erro": "não autenticado"})
            q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            f, nome = arquivo_do_jogo(paths, (q.get("chave") or [""])[0])
            if not f:
                return self._responder(404, {"erro": nome})
            tam = f.stat().st_size
            r = intervalo(self.headers.get("Range"), tam)
            ini, fim = r if r else (0, tam - 1)
            self.send_response(206 if r else 200)
            self.send_header("Content-Type", "application/octet-stream")
            self.send_header("Content-Disposition", "attachment; filename*=UTF-8''" + urllib.parse.quote(nome))
            self.send_header("Accept-Ranges", "bytes")
            self.send_header("Content-Length", str(fim - ini + 1))
            if r:
                self.send_header("Content-Range", f"bytes {ini}-{fim}/{tam}")
            self.end_headers()
            with f.open("rb") as fh:
                fh.seek(ini)
                falta = fim - ini + 1
                while falta > 0:
                    bloco = fh.read(min(1024 * 1024, falta))
                    if not bloco:
                        break
                    try:
                        self.wfile.write(bloco)
                    except (BrokenPipeError, ConnectionResetError):
                        return  # o celular parou (Wi-Fi caiu): ele retoma pelo Range
                    falta -= len(bloco)

        def do_POST(self):
            self._tratar("POST")

        def _autorizado_web(self):
            return (autenticar(paths, self.headers.get("Authorization")) or self._local()
                    or dispositivo_web_privado(paths, self.path, self.client_address[0]))

        def do_PUT(self):
            """Celular -> Deck pelo app: PUT /v1/web/receber?fonte&caminho&nome&total&offset&sha256&id (corpo = bloco)."""
            from . import commander_web
            if not self.path.startswith("/v1/web/receber"):
                return self._responder(404, {"erro": "não existe"})
            disp = self._autorizado_web()
            if not disp:
                return self._responder(401, {"erro": "não autenticado"})
            q = {k: v[0] for k, v in urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query).items()}
            try:
                n = tamanho_corpo(self.headers.get("Content-Length"))
                r = commander_web.receber_bloco(paths, q, self.rfile.read, n, disp)
                return self._responder(200 if r.get("ok") else 409, r)
            except (ValueError, OSError) as e:
                return self._responder(409, {"erro": str(e)})

    def batimento_do_deck():  # o próprio Deck: sem isto ele aparecia "desligado" no app (visto 28/11/2026)
        while True:
            try:
                U.gravar_batimento(paths, U.batimento_deck(paths))
            except Exception:  # noqa: BLE001, S110 - tenta de novo no próximo ciclo
                pass
            time.sleep(300)
    servidores = _abrir_servidores(enderecos(), porta, H)
    threading.Thread(target=batimento_do_deck, daemon=True).start()
    for s in servidores:
        threading.Thread(target=s.serve_forever, daemon=True).start()
    while True:
        time.sleep(3600)


def main(argv: list[str]) -> int:
    from .paths import get_paths
    paths = get_paths().ensure()
    if argv[:1] == ["parear"] and len(argv) > 1:
        print(novo_codigo(paths, argv[1]))
        return 0
    servir(paths)
    return 0


if __name__ == "__main__":
    import sys
    raise SystemExit(main(sys.argv[1:]))
