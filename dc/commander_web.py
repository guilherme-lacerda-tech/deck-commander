"""Rotas do Commander Web.

Esta camada não é um segundo importador nem uma nova fila: ela adapta o
Vault, o processador, o Painel e a fila de transferência já existentes para
uma interface HTTP autenticada.  Arquivos só podem ser vistos sob raízes
explicitamente permitidas em ``commander-web.json``.
"""
from __future__ import annotations

import json
import urllib.error
from pathlib import Path

from .arquivo_json import ler


def rede_privada_sem_pareamento(paths) -> bool:
    """Opção local do dono: elimina só o pareamento do Commander Web.

    A API móvel, envio de arquivos e as demais rotas continuam com token. O
    servidor ainda escuta exclusivamente em localhost e no IP Tailscale.
    """
    return bool(ler(paths.config / "commander-web.json", {}).get("rede_privada_sem_pareamento"))


def _pkg(paths):
    from . import pkg_processor as pp
    from . import syncer
    return pp, pp.config(paths, Path(syncer._cfg(paths)["roms_root"]))


def _roots(paths, cfg: dict) -> dict[str, Path]:
    """Raízes navegáveis. Configuração extra só entra se for absoluta e existente.

    Nunca usamos um caminho enviado pelo navegador como raiz; ``rel`` sempre é
    relativo a uma destas entradas. Assim, a tela não vira um explorador de
    todo o sistema nem dá acesso acidental a segredos.
    """
    base = {
        "acervo": Path(cfg["acervo"]),
        "ps4": Path(cfg["biblioteca"]["ps4"]),
        "ps3": Path(cfg["biblioteca"]["ps3"]),
        "dados": Path(paths.data),
    }
    extra = ler(paths.config / "commander-web.json", {}).get("fontes", {})
    if isinstance(extra, dict):
        for nome, bruto in extra.items():
            if not isinstance(nome, str) or not isinstance(bruto, str):
                continue
            p = Path(bruto).expanduser()
            if p.is_absolute() and p.exists() and p.is_dir() and not p.is_symlink():
                base[nome[:40]] = p.resolve()
    return base


def _within(root: Path, rel: str) -> Path:
    if not isinstance(rel, str) or len(rel) > 1024:
        raise ValueError("caminho inválido")
    candidate = (root / rel.lstrip("/\\")).resolve()
    try:
        candidate.relative_to(root.resolve())
    except ValueError as exc:
        raise ValueError("caminho fora da fonte autorizada") from exc
    if candidate.is_symlink():
        raise ValueError("links simbólicos não são navegáveis")
    return candidate


def fontes(paths) -> dict:
    pp, cfg = _pkg(paths)
    del pp
    return {"fontes": [{"id": k, "nome": k.replace("_", " ").title(), "caminho": str(v),
                          "disponivel": v.exists()} for k, v in _roots(paths, cfg).items()]}


def arquivos(paths, q: dict) -> dict:
    pp, cfg = _pkg(paths)
    del pp
    roots = _roots(paths, cfg)
    root = roots.get(q.get("fonte", ""))
    if not root:
        raise ValueError("fonte não autorizada")
    alvo = _within(root, q.get("caminho", ""))
    if not alvo.exists() or not alvo.is_dir():
        raise ValueError("pasta não encontrada")
    itens = []
    for item in sorted(alvo.iterdir(), key=lambda p: (not p.is_dir(), p.name.casefold()))[:500]:
        if item.is_symlink():
            continue
        try:
            st = item.stat()
        except OSError:
            continue
        itens.append({"nome": item.name, "caminho": str(item.relative_to(root)).replace("\\", "/"),
                      "pasta": item.is_dir(), "bytes": None if item.is_dir() else st.st_size})
    return {"fonte": q.get("fonte"), "caminho": str(alvo.relative_to(root)).replace("\\", "/"), "itens": itens,
            "limitado": len(list(alvo.iterdir())) > len(itens)}


def _origens(paths, cfg: dict, corpo: dict) -> list[Path]:
    roots = _roots(paths, cfg)
    recebidos = corpo.get("origens")
    if not isinstance(recebidos, list) or not recebidos or len(recebidos) > 100:
        raise ValueError("selecione de um a 100 jogos")
    out = []
    for x in recebidos:
        if not isinstance(x, dict):
            raise ValueError("origem inválida")
        root = roots.get(x.get("fonte", ""))
        if not root:
            raise ValueError("fonte não autorizada")
        p = _within(root, x.get("caminho", ""))
        if not p.exists():
            raise ValueError("uma origem não existe mais")
        out.append(p)
    return out


def vault(paths, metodo: str, rota: str, corpo: dict) -> tuple[int, dict]:
    from . import vault as v
    pp, cfg = _pkg(paths)
    del pp
    if metodo == "GET" and rota == "/v1/web/vault":
        return 200, {"itens": v.listar(cfg)[-200:]}
    try:
        if rota == "/v1/web/vault/registrar":
            itens = v.registrar_varios(_origens(paths, cfg, corpo), cfg)
            return 200, {"itens": itens, "mensagem": f"{len(itens)} registro(s) criado(s)."}
        prefixo = str(corpo.get("id", ""))
        if rota == "/v1/web/vault/confirmar":
            item = v.confirmar(cfg, prefixo, str(corpo.get("procedencia", "")))
        elif rota == "/v1/web/vault/revalidar":
            item = v.revalidar(cfg, prefixo)
        elif rota == "/v1/web/vault/encaminhar":
            item = v.encaminhar(cfg, prefixo)
        else:
            return 404, {"erro": "rota web desconhecida"}
        return 200, {"item": item}
    except (ValueError, OSError) as exc:
        return 409, {"erro": str(exc)}


def resumo(paths) -> dict:
    """Estado para o painel inicial; falhas de subsistemas ficam explícitas."""
    from . import pkg_processor as pp
    from . import transferir
    from . import universal as u
    _, cfg = _pkg(paths)
    try:
        port = ler(Path(cfg["acervo"]) / "port_fila.json", {"itens": []}).get("itens", [])
        jobs = pp.jobs(cfg)[-30:]
    except OSError:
        port, jobs = [], []
    try:
        transfers = transferir.ler_fila()[-30:]
    except OSError:
        transfers = []
    return {"dispositivos": u.dispositivos(paths), "biblioteca": len(u.biblioteca(paths)),
            "vault": __import__("dc.vault", fromlist=["listar"]).listar(cfg)[-50:],
            "port": port[-50:], "jobs": jobs, "transferencias": transfers}


def painel(paths, acao: str, corpo: dict) -> tuple[int, dict]:
    """Lista fechada: não há terminal ou execução de argumentos arbitrários pela Web."""
    from . import painel as p
    permitidas = {"downloads", "downloads_pausar", "downloads_retomar", "transferir", "transferir_preparar",
                  "transferir_enviar", "trazer_preparar", "trazer_enviar", "ports", "saude", "diagnostico",
                  "resumo", "status", "safe_mode"}
    if acao not in permitidas:
        return 403, {"erro": "ação não permitida pela interface web"}
    # Cada ação já valida seus próprios campos. Esta tela nunca recebe comandos de shell.
    r = p.executar(acao, corpo, paths=paths)
    return (200 if r.get("ok") else 409), r


def rotear(paths, metodo: str, rota: str, q: dict, corpo: dict) -> tuple[int, dict]:
    if metodo == "GET" and rota == "/v1/web/resumo":
        return 200, resumo(paths)
    if metodo == "GET" and rota == "/v1/web/fontes":
        return 200, fontes_todas(paths)
    if rota == "/v1/web/transferencias" or rota.startswith("/v1/web/transferencias/"):
        return transferencias(paths, metodo, rota, corpo)
    if rota == "/v1/web/fabrica":
        return fabrica(paths, metodo, corpo or {})
    if metodo == "GET" and rota == "/v1/web/arquivos":
        try:
            return 200, arquivos_todos(paths, q)
        except (ValueError, OSError) as exc:
            return 409, {"erro": str(exc)}
    if rota == "/v1/web/vault" or rota.startswith("/v1/web/vault/"):
        return vault(paths, metodo, rota, corpo)
    if rota.startswith("/v1/web/painel/") and metodo == "POST":
        return painel(paths, rota.rsplit("/", 1)[-1], corpo)
    return 404, {"erro": "rota web desconhecida"}


# ---------------- PC (agente tools/pc/agente_arquivos.py pelo túnel SSH reverso) e Empresa Virtual ----------------

def _agente(paths) -> tuple[str, str] | None:
    c = ler(paths.config / "commander-web.json", {})
    if not c.get("agente_pc_token"):
        return None
    url = str(c.get("agente_pc") or "http://127.0.0.1:8767")
    if not url.startswith("http://127.0.0.1:"):
        return None  # o agente só é alcançado pelo túnel local, nunca por endereço de rede
    return url, c["agente_pc_token"]


def _pc(paths, metodo: str, caminho: str, corpo: dict | None = None, timeout: float = 15) -> dict:
    import urllib.request
    a = _agente(paths)
    if a is None:
        raise OSError("agente de arquivos do PC não conectado (PC desligado ou agente parado)")
    req = urllib.request.Request(a[0] + caminho, method=metodo, headers={"X-DC-Token": a[1], "Content-Type": "application/json"},
                                 data=json.dumps(corpo).encode() if corpo is not None else None)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        raise ValueError(json.loads(e.read() or b"{}").get("erro", f"agente respondeu {e.code}")) from e
    except (urllib.error.URLError, TimeoutError) as e:
        raise OSError("agente de arquivos do PC não respondeu (PC desligado ou fora da rede)") from e


def fontes_todas(paths) -> dict:
    out = fontes(paths)
    for f in out["fontes"]:
        f["dispositivo"] = "Steam Deck"
    try:
        for f in _pc(paths, "GET", "/fontes", timeout=5)["fontes"]:
            out["fontes"].append({"id": "pc:" + f["id"], "nome": f["id"].replace("_", " ").title(), "caminho": f["caminho"],
                                  "disponivel": True, "dispositivo": "PC", "livre_bytes": f.get("livre_bytes")})
    except (OSError, ValueError) as e:
        out["pc_erro"] = str(e)
    return out


def arquivos_todos(paths, q: dict) -> dict:
    fonte = q.get("fonte", "")
    if fonte.startswith("pc:"):
        import urllib.parse
        r = _pc(paths, "GET", "/arquivos?" + urllib.parse.urlencode({"fonte": fonte[3:], "caminho": q.get("caminho", "")}))
        r["fonte"] = fonte
        return r
    r = arquivos(paths, q)
    try:
        import shutil
        _, cfg = _pkg(paths)
        r["livre_bytes"] = shutil.disk_usage(_roots(paths, cfg)[fonte]).free
    except (OSError, KeyError):
        pass
    return r


def transferencias(paths, metodo: str, rota: str, corpo: dict) -> tuple[int, dict]:
    try:
        if metodo == "GET":
            return 200, _pc(paths, "GET", "/transferencias")
        partes = rota.strip("/").split("/")  # v1 web transferencias [id acao]
        if len(partes) == 5:
            return 200, _pc(paths, "POST", f"/transferencias/{partes[3]}/{partes[4]}", {"valor": corpo.get("valor")})
        itens = corpo.get("itens") or []
        if not itens or any(not str(i.get("fonte", "")).startswith("pc:") for i in itens):
            raise ValueError("por enquanto a origem precisa ser uma fonte do PC (Deck → PC usa Transferir jogo)")
        d = corpo.get("destino") or {}
        _, cfg = _pkg(paths)
        raiz = _roots(paths, cfg).get(str(d.get("fonte", "")))
        if raiz is None:
            raise ValueError("destino não autorizado")
        destino = _within(raiz, str(d.get("caminho", "")))
        if not destino.is_dir():
            raise ValueError("pasta de destino não existe")
        apos = corpo.get("apos") if corpo.get("apos") in ("importar",) else None
        return 200, _pc(paths, "POST", "/transferencias", {"itens": [{"fonte": i["fonte"][3:], "caminho": i.get("caminho", "")}
                                                                     for i in itens], "destino": str(destino), "apos": apos,
                                                           "prioridade": int(corpo.get("prioridade") or 0)})
    except (ValueError, OSError) as exc:
        return 409, {"erro": str(exc)}


ACOES_FABRICA = {"pausar", "retomar", "reiniciar_seguro", "prioridade"}


def fabrica(paths, metodo: str, corpo: dict) -> tuple[int, dict]:
    """Empresa Virtual: resumo real enviado pelo PC; ações viram pedidos que o worker do PC valida e aplica."""
    import time
    if metodo == "GET":
        d = ler(paths.state / "fabrica_status.json", None)
        if d is None:
            return 200, {"disponivel": False, "motivo": "o PC ainda não enviou o resumo (worker parado ou PC desligado)"}
        d["disponivel"], d["idade_s"] = True, time.time() - d.get("ts", 0)
        return 200, d
    a = str(corpo.get("acao", ""))
    if a not in ACOES_FABRICA:
        return 403, {"erro": "ação não permitida"}
    pedido = {"ts": time.time(), "acao": a, "slot": corpo.get("slot"), "tarefa": corpo.get("tarefa"),
              "valor": corpo.get("valor")}
    with (paths.state / "fabrica_pedidos.jsonl").open("a", encoding="utf-8") as f:
        f.write(json.dumps(pedido, ensure_ascii=False) + "\n")
    return 200, {"ok": True, "mensagem": "Pedido registrado; o PC aplica em até ~1 min (se estiver ligado)."}
