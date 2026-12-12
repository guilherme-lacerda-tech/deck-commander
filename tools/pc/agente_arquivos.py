"""Agente de arquivos do PC para o Commander Web (navegar fontes autorizadas + transferir com hash e retomada).

Segurança (mesmo padrão do túnel da IA, tools/pc/tunel-ia.ps1):
  - escuta só em 127.0.0.1:8767 do PC; nada é aberto na rede/firewall;
  - o próprio agente abre um túnel SSH REVERSO para o Deck (no Deck, 127.0.0.1:8767 = este agente);
  - toda chamada exige o token de ~/.deck-commander/agente_arquivos.json (o Deck guarda o mesmo em
    ~/.config/deck-commander/commander-web.json -> "agente_pc_token"; o agente grava lá ao conectar);
  - só as pastas de "fontes" são visíveis; nenhum caminho do pedido vira raiz; links simbólicos são ignorados;
  - a origem NUNCA é alterada nem apagada.

Transferência PC -> Deck (e Deck -> PC): blocos de 32 MiB por SSH, arquivo parcial `.dc-parcial` no destino;
interrompida (rede caiu, pausa, PC reiniciou) retoma do tamanho já gravado; no fim SHA-256 dos dois lados
e só então renomeia. Estado persistente em ~/.deck-commander/transferencias.json.

Uso: python tools/pc/agente_arquivos.py            (serve + túnel; tarefa agendada "DeckCommander Agente Arquivos")
     python tools/pc/agente_arquivos.py --instalar (cria a tarefa no logon, sem admin)
"""
from __future__ import annotations

import hashlib
import json
import os
import secrets
import shutil
import subprocess
import sys
import threading
import time
import urllib.parse
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

PORTA = 8767
BLOCO = 32 * 1024 * 1024
DIR = Path.home() / ".deck-commander"
CFG = DIR / "agente_arquivos.json"
ESTADO = DIR / "transferencias.json"
CHAVE = Path.home() / ".ssh" / "deck_commander_ed25519"
PADRAO_FONTES = {"jogos_pc": r"D:\Nova pasta\Jogos"}
_trava = threading.Lock()


def _host() -> str | None:
    h = os.environ.get("DC_DECK_SSH")
    if h:
        return h
    p = Path.home() / ".config" / "deck-commander" / "deck_ssh"
    return p.read_text("utf-8").strip() if p.is_file() else None


def config() -> dict:
    DIR.mkdir(parents=True, exist_ok=True)
    try:
        c = json.loads(CFG.read_text("utf-8"))
    except (OSError, ValueError):
        c = {}
    mudou = False
    if not c.get("token"):
        c["token"], mudou = secrets.token_urlsafe(32), True
    if "fontes" not in c:
        c["fontes"], mudou = dict(PADRAO_FONTES), True
    if mudou:
        CFG.write_text(json.dumps(c, ensure_ascii=False, indent=1), "utf-8")
    return c


def fontes(c: dict) -> dict[str, Path]:
    out = {}
    for nome, bruto in (c.get("fontes") or {}).items():
        p = Path(bruto)
        if p.is_absolute() and p.is_dir() and not p.is_symlink():
            out[str(nome)[:40]] = p.resolve()
    return out


def dentro(raiz: Path, rel: str) -> Path:
    if not isinstance(rel, str) or len(rel) > 1024 or "\x00" in rel:
        raise ValueError("caminho inválido")
    alvo = (raiz / rel.replace("\\", "/").lstrip("/")).resolve()
    try:
        alvo.relative_to(raiz)
    except ValueError as e:
        raise ValueError("caminho fora da fonte autorizada") from e
    if alvo.is_symlink():
        raise ValueError("links simbólicos não são navegáveis")
    return alvo


def listar(c: dict, fonte: str, rel: str) -> dict:
    raiz = fontes(c).get(fonte)
    if raiz is None:
        raise ValueError("fonte não autorizada")
    alvo = dentro(raiz, rel or "")
    if not alvo.is_dir():
        raise ValueError("pasta não encontrada")
    itens = []
    for p in sorted(alvo.iterdir(), key=lambda p: (not p.is_dir(), p.name.casefold()))[:1000]:
        if p.is_symlink():
            continue
        try:
            st = p.stat()
        except OSError:
            continue
        itens.append({"nome": p.name, "caminho": p.relative_to(raiz).as_posix(), "pasta": p.is_dir(),
                      "bytes": None if p.is_dir() else st.st_size, "modificado": st.st_mtime})
    livre = shutil.disk_usage(raiz).free
    rel_out = "" if alvo == raiz else alvo.relative_to(raiz).as_posix()
    return {"fonte": fonte, "caminho": rel_out, "itens": itens, "livre_bytes": livre}


# ---------------- transferências ----------------

def _ler() -> list[dict]:
    try:
        return json.loads(ESTADO.read_text("utf-8"))
    except (OSError, ValueError):
        return []


def _gravar(lista: list[dict]) -> None:
    tmp = ESTADO.with_suffix(".tmp")
    tmp.write_text(json.dumps(lista, ensure_ascii=False, indent=1), "utf-8")
    os.replace(tmp, ESTADO)


def _atualizar(tid: str, **k) -> dict | None:
    with _trava:
        lista = _ler()
        for t in lista:
            if t["id"] == tid:
                t.update(k, atualizado=time.time())
                _gravar(lista)
                return t
    return None


def _destino_ok(caminho: str) -> bool:
    return caminho.startswith("/home/deck/") and ".." not in caminho.split("/") and "\x00" not in caminho


def _sh(s: str) -> str:
    return "'" + s.replace("'", "'\\''") + "'"


def ssh(cmd: str, entrada=None, timeout=120):
    return subprocess.run(["ssh", "-i", str(CHAVE), "-o", "BatchMode=yes", "-o", "ConnectTimeout=15",
                           "-o", "ServerAliveInterval=20", _host(), cmd], input=entrada, capture_output=True, timeout=timeout)


def _sha_local(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda: f.read(BLOCO), b""):
            h.update(b)
    return h.hexdigest()


def _equip():
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import equipamentos
    return equipamentos


def dispositivos(c: dict) -> dict:
    """id -> adaptador; inclui o Deck (absoluto em /home/deck) e os configurados com endereço."""
    E = _equip()
    out = {}
    if _host():
        out["deck"] = E.SSH("Steam Deck", _host(), {}, str(CHAVE))
    for k, d in ({**E.PADRAO_DISPOSITIVOS, **(c.get("dispositivos") or {})}).items():
        if d.get("alvo"):
            try:
                out[k] = E.construir(k, d)
            except (ValueError, KeyError):
                pass
    return out


_CACHE_EQ: dict = {"ts": 0.0, "lista": None}


def estado_dispositivos(c: dict) -> list[dict]:
    """Resposta imediata (cache de até 2 min, atualizado em segundo plano): aparelho offline faz ssh/adb esperarem
    o tempo limite, e isso não pode travar as telas (12/12: aba Commander do app ficava vazia ~45 s)."""
    if _CACHE_EQ["lista"] is None:
        E = _equip()
        return [{"id": k, "nome": d.get("nome", k), "tipo": d.get("tipo"), "configurado": bool(d.get("alvo")), "online": False,
                 "raizes": [], "situacao": "verificando…"} for k, d in {**E.PADRAO_DISPOSITIVOS, **(c.get("dispositivos") or {})}.items()]
    return _CACHE_EQ["lista"]


def _sondar_dispositivos(c: dict) -> list[dict]:
    from concurrent.futures import ThreadPoolExecutor
    E = _equip()
    todos = {**E.PADRAO_DISPOSITIVOS, **(c.get("dispositivos") or {})}
    vivos = dispositivos(c)
    with ThreadPoolExecutor(max_workers=8) as ex:
        online = dict(zip(todos, ex.map(lambda k: bool(vivos.get(k) and vivos[k].online()), todos)))
    out = []
    for k, d in todos.items():
        on = online[k]
        out.append({"id": k, "nome": d.get("nome", k), "tipo": d.get("tipo"), "configurado": bool(d.get("alvo")),
                    "online": on, "raizes": list((d.get("raizes") or {}).keys()) if on else [],
                    "situacao": "pronto" if on else ("offline: transferências esperam ele voltar" if d.get("alvo")
                                                     else "aguardando endereço (Tailscale/SSH ou adb sem fio)")})
    return out


def _ponto(c: dict, dev: str):
    if dev == "pc":
        return _equip().Local()
    ad = dispositivos(c).get(dev)
    if ad is None:
        raise ValueError(f"equipamento '{dev}' não configurado")
    return ad


def _resolver_item(c: dict, it: dict) -> list[dict]:
    dev = str(it.get("dispositivo") or "pc")
    if dev == "pc":
        raiz = fontes(c).get(str(it.get("fonte")))
        if raiz is None:
            raise ValueError("fonte não autorizada")
        p = dentro(raiz, str(it.get("caminho", "")))
        base = p.parent
        alvos = [p] if p.is_file() else [x for x in p.rglob("*") if x.is_file() and not x.is_symlink()]
        return [{"de": "pc", "origem": str(a), "rel": a.relative_to(base).as_posix(), "bytes": a.stat().st_size} for a in alvos]
    ad = _ponto(c, dev)
    if dev == "deck":
        p = str(it.get("absoluto", ""))
        if not _destino_ok(p):
            raise ValueError("no Deck só pastas autorizadas pelo Commander")
    else:
        base = ad.raizes.get(str(it.get("fonte")))
        if base is None:
            raise ValueError("pasta não autorizada neste equipamento")
        p = _equip().dentro_posix(base, str(it.get("caminho", "")))
    return [{"de": dev, "origem": o, "rel": r, "bytes": n} for o, r, n in ad.expandir(p)]


def _resolver_destino(c: dict, d) -> tuple[str, str]:
    if isinstance(d, str):  # formato antigo: pasta do Deck resolvida pelo Commander
        if not _destino_ok(d):
            raise ValueError("destino no Deck precisa ser uma pasta autorizada (resolvida pelo Commander)")
        return "deck", d.rstrip("/")
    dev = str(d.get("dispositivo") or "")
    if dev == "deck":
        return _resolver_destino(c, str(d.get("absoluto", "")))
    if dev == "pc":
        raiz = fontes(c).get(str(d.get("fonte")))
        if raiz is None:
            raise ValueError("destino não autorizado no PC")
        p = dentro(raiz, str(d.get("caminho", "")))
        if not p.is_dir():
            raise ValueError("pasta de destino não existe")
        return "pc", str(p)
    ad = _ponto(c, dev)
    base = ad.raizes.get(str(d.get("fonte")))
    if base is None:
        raise ValueError("destino não autorizado neste equipamento")
    return dev, _equip().dentro_posix(base, str(d.get("caminho", "")))


def criar(c: dict, corpo: dict) -> dict:
    """{"itens": [item], "destino": "/home/deck/..." | {"dispositivo", "fonte", "caminho"} | {"dispositivo":"deck","absoluto"},
    "apos": null|"importar", "prioridade": 0}. item = {"fonte","caminho"} (PC) | {"dispositivo","fonte","caminho"} |
    {"dispositivo":"deck","absoluto"}."""
    para, dest = _resolver_destino(c, corpo.get("destino", ""))
    itens = corpo.get("itens")
    if not isinstance(itens, list) or not 1 <= len(itens) <= 200:
        raise ValueError("selecione de 1 a 200 itens")
    arquivos = []
    for it in itens:
        for a in _resolver_item(c, it):
            if a["de"] == para:
                raise ValueError("origem e destino no mesmo equipamento: use mover/copiar do próprio sistema")
            arquivos.append(a | {"feito": 0, "estado": "pendente"})
    if not arquivos:
        raise ValueError("nada para transferir (pastas vazias)")
    apos = corpo.get("apos") if corpo.get("apos") in ("importar",) and para == "deck" else None
    t = {"id": uuid.uuid4().hex[:12], "direcao": f"{arquivos[0]['de']}->{para}", "para": para, "destino": dest.rstrip("/"),
         "arquivos": arquivos, "bytes": sum(a["bytes"] for a in arquivos), "feito": 0, "estado": "fila",
         "prioridade": int(corpo.get("prioridade") or 0), "apos": apos, "criado": time.time(),
         "atualizado": time.time(), "velocidade_bps": 0, "erro": None, "historico": [],
         "pedido_por": str(corpo.get("pedido_por") or "")[:40]}
    with _trava:
        lista = _ler()
        lista.append(t)
        _gravar(lista)
    return t


def acao(tid: str, nome: str, valor=None) -> dict:
    estados = {"pausar": "pausada", "retomar": "fila", "cancelar": "cancelada"}
    if nome == "prioridade":
        t = _atualizar(tid, prioridade=int(valor or 0))
    elif nome in estados:
        t = _atualizar(tid, estado=estados[nome])
    else:
        raise ValueError("ação desconhecida")
    if t is None:
        raise ValueError("transferência não encontrada")
    return t


def _parar(tid: str) -> bool:
    t = next((x for x in _ler() if x["id"] == tid), None)
    return t is None or t["estado"] in ("pausada", "cancelada")


def _join(ponto, d: str, rel: str) -> str:
    return str(Path(d) / rel) if ponto.tipo == "local" else d.rstrip("/") + "/" + rel


def _copiar_arquivo(c: dict, t: dict, i: int) -> None:
    a = t["arquivos"][i]
    de, para = _ponto(c, a.get("de", "pc")), _ponto(c, t.get("para", "deck"))
    final = _join(para, t["destino"], a["rel"])
    parcial = final + ".dc-parcial"
    para.preparar_pasta(os.path.dirname(final) if para.tipo == "local" else final.rsplit("/", 1)[0])
    feito = para.tam(parcial)
    if feito > a["bytes"]:
        para.remover(parcial)
        feito = 0
    while feito < a["bytes"]:
        if _parar(t["id"]):
            return
        t0 = time.time()
        bloco = de.ler(a["origem"], feito, BLOCO)
        if not bloco:
            raise OSError(f"origem encolheu ou sumiu: {a['rel']}")
        para.anexar(parcial, bloco)
        feito += len(bloco)
        a["feito"] = feito
        vel = len(bloco) / max(time.time() - t0, 0.001)
        _atualizar(t["id"], arquivos=t["arquivos"], feito=sum(x["feito"] for x in t["arquivos"]), velocidade_bps=vel)
    if not para.existe_arquivo(parcial) and a["bytes"] == 0:
        para.anexar(parcial, b"")
    h_origem, h_destino = de.sha(a["origem"]), para.sha(parcial)
    if not h_origem or h_origem != h_destino:
        para.remover(parcial)
        a["feito"] = 0
        raise OSError(f"hash diferente em {a['rel']}: parcial descartado, será enviado de novo")
    para.trocar(parcial, final)
    a["estado"], a["sha256"] = "ok", h_origem


def executar(t: dict, c: dict | None = None) -> None:
    c = c or config()
    pontos = {t.get("para", "deck")} | {a.get("de", "pc") for a in t["arquivos"] if a["estado"] != "ok"}
    try:
        fora = [p for p in pontos if not _ponto(c, p).online()]
    except ValueError as e:
        _atualizar(t["id"], estado="erro", erro=str(e))
        return
    if fora:  # equipamento desligado: espera voltar sem gastar tentativas (pedido 12/12: instalação quando voltar)
        _atualizar(t["id"], estado="aguardando_equipamento", erro="aguardando " + ", ".join(sorted(fora)) + " ficar online",
                   velocidade_bps=0)
        return
    _atualizar(t["id"], estado="transferindo", erro=None)
    try:
        for i, a in enumerate(t["arquivos"]):
            if a["estado"] == "ok":
                continue
            _copiar_arquivo(c, t, i)
            if _parar(t["id"]):
                return
            _atualizar(t["id"], arquivos=t["arquivos"])
        estado = "concluida"
        if t.get("apos") == "importar":
            r = ssh(f"cd ~/deck-commander && python3 -m dc.pkg_processor processar {_sh(t['destino'])}", timeout=3600)
            estado = "concluida_importada" if r.returncode == 0 else "concluida_importacao_falhou"
        _atualizar(t["id"], estado=estado, velocidade_bps=0, concluida=time.time())
        _aviso(f"✅ Transferência concluída ({t.get('direcao', '')}): {len(t['arquivos'])} arquivo(s), {t['bytes'] / 1e9:.2f} GB, "
               f"hash conferido → {t['destino']}")
    except Exception as e:  # noqa: BLE001 - erro fica visível e a transferência volta para a fila depois
        n = int(t.get("tentativas") or 0) + 1
        _atualizar(t["id"], estado="erro" if n >= 20 else "fila", erro=str(e)[:400], tentativas=n, velocidade_bps=0)
        if n in (1, 20):
            _aviso(f"⚠️ Transferência {'interrompida' if n == 1 else 'parada após 20 tentativas'}: {e}"[:300], urgente=n == 20)


def _aviso(texto: str, urgente: bool = False) -> None:
    try:
        ssh("mkdir -p ~/.local/state/deck-commander && cat >> ~/.local/state/deck-commander/fabrica_avisos.jsonl",
            entrada=(json.dumps({"ts": time.time(), "tipo": "transferencia", "texto": texto, "urgente": urgente},
                                ensure_ascii=False) + "\n").encode(),
            timeout=30)
    except Exception:  # noqa: BLE001
        pass


def laco_transferencias(parar: threading.Event) -> None:
    for t in _ler():  # o agente caiu no meio: volta para a fila e retoma do parcial
        if t["estado"] == "transferindo":
            _atualizar(t["id"], estado="fila")
    while not parar.is_set():
        fila = sorted((t for t in _ler() if (t["estado"] == "fila" and time.time() - t.get("atualizado", 0) > 5) or
                       (t["estado"] == "aguardando_equipamento" and time.time() - t.get("atualizado", 0) > 120)),
                      key=lambda t: (-t.get("prioridade", 0), t["criado"]))
        if fila:
            executar(fila[0])
        else:
            parar.wait(5)


# ---------------- HTTP (só 127.0.0.1; o Deck chega pelo túnel reverso) ----------------

def app(c: dict):
    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _resp(self, cod, obj):
            d = json.dumps(obj, ensure_ascii=False).encode()
            self.send_response(cod)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(d)))
            self.end_headers()
            self.wfile.write(d)

        def _ok(self):
            return secrets.compare_digest(self.headers.get("X-DC-Token", ""), c["token"])

        def do_GET(self):
            if not self._ok():
                return self._resp(401, {"erro": "token"})
            u = urllib.parse.urlparse(self.path)
            q = {k: v[0] for k, v in urllib.parse.parse_qs(u.query).items()}
            try:
                if u.path == "/fontes":
                    return self._resp(200, {"fontes": [{"id": k, "caminho": str(v), "livre_bytes": shutil.disk_usage(v).free}
                                                       for k, v in fontes(c).items()]})
                if u.path == "/arquivos":
                    dev = q.get("dispositivo") or "pc"
                    if dev == "pc":
                        return self._resp(200, listar(c, q.get("fonte", ""), q.get("caminho", "")))
                    if dev == "deck":
                        raise ValueError("o Deck é listado pelo próprio Commander")
                    return self._resp(200, _ponto(c, dev).listar(q.get("fonte", ""), q.get("caminho", "")) | {"fonte": q.get("fonte")})
                if u.path == "/dispositivos":
                    return self._resp(200, {"dispositivos": estado_dispositivos(c)})
                if u.path == "/transferencias":
                    return self._resp(200, {"transferencias": sorted(_ler(), key=lambda t: -t["criado"])[:100]})
            except (ValueError, OSError) as e:
                return self._resp(409, {"erro": str(e)})
            return self._resp(404, {"erro": "rota"})

        def do_POST(self):
            if not self._ok():
                return self._resp(401, {"erro": "token"})
            try:
                n = int(self.headers.get("Content-Length") or 0)
                corpo = json.loads(self.rfile.read(min(n, 1_000_000)) or b"{}")
                p = urllib.parse.urlparse(self.path).path.strip("/").split("/")
                if p == ["transferencias"]:
                    return self._resp(200, criar(c, corpo))
                if len(p) == 3 and p[0] == "transferencias":
                    return self._resp(200, acao(p[1], p[2], corpo.get("valor")))
            except (ValueError, OSError) as e:
                return self._resp(409, {"erro": str(e)})
            return self._resp(404, {"erro": "rota"})
    return H


def _publicar_token(c: dict) -> None:
    """Grava o token no commander-web.json do Deck (sem apagar as outras chaves)."""
    script = ("import json,pathlib,sys;p=pathlib.Path.home()/'.config/deck-commander/commander-web.json';"
              "d=json.loads(p.read_text()) if p.is_file() else {};d['agente_pc_token']=sys.stdin.read().strip();"
              "d.setdefault('agente_pc','http://127.0.0.1:8767');p.parent.mkdir(parents=True,exist_ok=True);"
              "p.write_text(json.dumps(d,indent=1))")
    ssh("python3 -c " + _sh(script), entrada=c["token"].encode(), timeout=30)


def preparar_android_usb() -> list[str]:
    """Celular/RG505 ligado no USB (depuração já autorizada pelo dono): liga o ADB sem fio na porta 5555 para o
    agente alcançar o aparelho pelo Tailscale depois de desplugar. Não pede nada na tela; só o que já é permitido."""
    adb = _equip().ADB("x", "", {})._adb()
    try:
        out = subprocess.run([adb, "devices"], capture_output=True, text=True, timeout=20).stdout
    except (OSError, subprocess.TimeoutExpired):
        return []
    feitos = []
    for ln in out.splitlines()[1:]:
        serial, _, estado = ln.partition("\t")
        if estado.strip() == "device" and ":" not in serial:
            r = subprocess.run([adb, "-s", serial, "tcpip", "5555"], capture_output=True, text=True, timeout=30)
            if r.returncode == 0:
                feitos.append(serial)
    return feitos


def laco_equipamentos(parar: threading.Event) -> None:
    ja = set()
    ult = 0.0
    while not parar.is_set():
        try:
            _CACHE_EQ.update(lista=_sondar_dispositivos(config()), ts=time.time())
        except Exception:  # noqa: BLE001
            pass
        if time.time() - ult < 300:
            parar.wait(60)
            continue
        ult = time.time()
        for s in preparar_android_usb():
            if s not in ja:
                ja.add(s)
                _aviso(f"📱 Aparelho Android {s} preparado para transferências sem fio (ADB pelo Tailscale)")
        parar.wait(300)


def laco_tunel(parar: threading.Event, c: dict) -> None:
    while not parar.is_set():
        try:
            _publicar_token(c)
            subprocess.run(["ssh", "-i", str(CHAVE), "-o", "BatchMode=yes", "-o", "ServerAliveInterval=30",
                            "-o", "ServerAliveCountMax=3", "-o", "ExitOnForwardFailure=yes", "-o", "ConnectTimeout=15",
                            "-N", "-R", f"127.0.0.1:{PORTA}:127.0.0.1:{PORTA}", _host()], capture_output=True)
        except Exception:  # noqa: BLE001
            pass
        parar.wait(60)


def instalar() -> int:
    """Tarefa do usuário (sem admin): no logon e a cada 10 min; se já está rodando, a nova instância sai sozinha."""
    py = Path(sys.executable).with_name("pythonw.exe")
    exe = str(py if py.is_file() else Path(sys.executable))
    ps = ("$a=New-ScheduledTaskAction -Execute '{exe}' -Argument '\"{arq}\"';"
          "$g=@((New-ScheduledTaskTrigger -AtLogOn -User $env:USERNAME),"
          "(New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(1) -RepetitionInterval (New-TimeSpan -Minutes 10)));"
          "$c=New-ScheduledTaskSettingsSet -MultipleInstances IgnoreNew -StartWhenAvailable -DontStopIfGoingOnBatteries "
          "-AllowStartIfOnBatteries -ExecutionTimeLimit (New-TimeSpan -Days 0);"
          "Register-ScheduledTask -TaskName 'DeckCommander Agente Arquivos' -Action $a -Trigger $g -Settings $c -Force | Out-Null;"
          "'instalada'").format(exe=exe, arq=Path(__file__).resolve())
    r = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True)
    print(r.stdout or r.stderr)
    return r.returncode


def main(argv=None) -> int:
    argv = argv or sys.argv[1:]
    if "--instalar" in argv:
        return instalar()
    c = config()
    try:
        srv = ThreadingHTTPServer(("127.0.0.1", PORTA), app(c))
    except OSError:
        return 0  # já existe um agente rodando (a tarefa repete a cada 10 min)
    parar = threading.Event()
    threading.Thread(target=laco_transferencias, args=(parar,), daemon=True).start()
    threading.Thread(target=laco_equipamentos, args=(parar,), daemon=True).start()
    if _host():
        threading.Thread(target=laco_tunel, args=(parar, c), daemon=True).start()
    srv.serve_forever()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
