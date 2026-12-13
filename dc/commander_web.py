"""Rotas do Commander Web.

Esta camada não é um segundo importador nem uma nova fila: ela adapta o
Vault, o processador, o Painel e a fila de transferência já existentes para
uma interface HTTP autenticada.  Arquivos só podem ser vistos sob raízes
explicitamente permitidas em ``commander-web.json``.
"""
from __future__ import annotations

import json
import time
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


def avisos(paths, desde: float = 0.0, limite: int = 100) -> dict:
    """Histórico único de avisos (o mesmo que o bot manda ao Telegram): app, Deck e web leem daqui."""
    itens = []
    for f in (Path(paths.state) / "avisos_historico.jsonl", Path(paths.state) / "fabrica_avisos.jsonl"):
        try:
            linhas = f.read_text("utf-8").splitlines()[-2000:]
        except OSError:
            continue
        for ln in linhas:
            try:
                a = json.loads(ln)
            except ValueError:
                continue
            if float(a.get("ts") or 0) > desde:
                itens.append({k: a.get(k) for k in ("ts", "tipo", "texto", "urgente")})
    vistos, unicos = set(), []
    for a in sorted(itens, key=lambda x: x["ts"] or 0):
        k = (a["ts"], a["texto"])
        if k not in vistos:
            vistos.add(k); unicos.append(a)
    return {"avisos": unicos[-limite:], "agora": time.time()}


def backups(paths) -> dict:
    from . import backup
    out = []
    try:
        for s in backup.list_snapshots(Path(paths.backups)):
            m = s / "manifest.json"
            meta = ler(m, {}) if m.is_file() else {}
            out.append({"nome": s.name, "tipo": meta.get("kind") or (s.name.split("-")[1] if s.name.count("-") >= 2 else ""), "ts": s.stat().st_mtime,
                        "arquivos": len(meta.get("files") or {}) or None})
    except OSError as e:
        return {"snapshots": [], "erro": str(e), "pasta": str(paths.backups)}
    return {"snapshots": sorted(out, key=lambda x: -x["ts"])[:60], "pasta": str(paths.backups)}


def rotear(paths, metodo: str, rota: str, q: dict, corpo: dict) -> tuple[int, dict]:
    if metodo == "GET" and rota == "/v1/web/avisos":
        try:
            desde = float(q.get("desde") or 0)
        except ValueError:
            desde = 0.0
        return 200, avisos(paths, desde)
    if metodo == "GET" and rota == "/v1/web/app":
        from . import app_android
        return 200, {"android": app_android.info(paths)}
    if metodo == "GET" and rota == "/v1/web/backups":
        return 200, backups(paths)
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
    if rota in ("/v1/web/bibliotecas", "/v1/web/plataformas", "/v1/web/rankings", "/v1/web/pesquisa") \
            or rota.startswith(("/v1/web/telegram/", "/v1/web/pesquisa/")):
        return bibliotecas_web(paths, metodo, rota, q, corpo or {})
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
        for f in _pc(paths, "GET", "/fontes", timeout=4)["fontes"]:
            out["fontes"].append({"id": "pc:" + f["id"], "nome": f["id"].replace("_", " ").title(), "caminho": f["caminho"],
                                  "disponivel": True, "dispositivo": "PC", "livre_bytes": f.get("livre_bytes")})
        out["equipamentos"] = _pc(paths, "GET", "/dispositivos", timeout=5)["dispositivos"]
        for e in out["equipamentos"]:
            for raiz in e["raizes"]:
                out["fontes"].append({"id": f"eq:{e['id']}:{raiz}", "nome": raiz.replace("_", " ").title(), "caminho": raiz,
                                      "disponivel": True, "dispositivo": e["nome"]})
    except (OSError, ValueError) as e:
        out["pc_erro"] = str(e)
    return out


def arquivos_todos(paths, q: dict) -> dict:
    fonte = q.get("fonte", "")
    if fonte.startswith("eq:"):
        import urllib.parse
        _, dev, raiz = (fonte.split(":", 2) + ["", ""])[:3]
        r = _pc(paths, "GET", "/arquivos?" + urllib.parse.urlencode({"dispositivo": dev, "fonte": raiz,
                                                                     "caminho": q.get("caminho", "")}), timeout=60)
        r["fonte"] = fonte
        return r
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
            cel = transferencias_celular(paths)
            try:
                d = _pc(paths, "GET", "/transferencias")
            except (ValueError, OSError) as exc:
                d = {"transferencias": [], "pc_erro": f"PC indisponível ({exc}); as do PC aparecem quando ele voltar"}
            d["transferencias"] = sorted(d["transferencias"] + cel, key=lambda t: -float(t.get("criado") or 0))
            return 200, d
        partes = rota.strip("/").split("/")  # v1 web transferencias [id acao]
        if len(partes) == 5:
            return 200, _pc(paths, "POST", f"/transferencias/{partes[3]}/{partes[4]}", {"valor": corpo.get("valor")})
        itens = corpo.get("itens") or []
        if not itens:
            raise ValueError("selecione arquivos ou pastas")
        _, cfg = _pkg(paths)
        roots = _roots(paths, cfg)

        def ponto(f: str, caminho: str, destino: bool = False) -> dict:
            """Deck: caminho absoluto validado aqui; pc:<id> e eq:<equip>:<raiz>: o agente do PC valida de novo."""
            if f.startswith("pc:"):
                return {"dispositivo": "pc", "fonte": f[3:], "caminho": caminho}
            if f.startswith("eq:"):
                _, dev, raiz = (f.split(":", 2) + ["", ""])[:3]
                return {"dispositivo": dev, "fonte": raiz, "caminho": caminho}
            raiz = roots.get(f)
            if raiz is None:
                raise ValueError("fonte não autorizada")
            p = _within(raiz, caminho)
            if destino and not p.is_dir():
                raise ValueError("pasta de destino não existe")
            return {"dispositivo": "deck", "absoluto": str(p)}
        d = corpo.get("destino") or {}
        dest = ponto(str(d.get("fonte", "")), str(d.get("caminho", "")), destino=True)
        apos = corpo.get("apos") if corpo.get("apos") in ("importar",) and dest["dispositivo"] == "deck" else None
        return 200, _pc(paths, "POST", "/transferencias", {
            "itens": [ponto(str(i.get("fonte", "")), str(i.get("caminho", ""))) for i in itens], "destino": dest, "apos": apos,
            "prioridade": int(corpo.get("prioridade") or 0), "pedido_por": str(corpo.get("pedido_por") or "web")[:40]})
    except (ValueError, OSError) as exc:
        return 409, {"erro": str(exc)}


ACOES_FABRICA = {"pausar", "retomar", "reiniciar_seguro", "prioridade", "remaster_rollback", "cotas"}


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


# ---------------- celular <-> Deck pelo app (o Android entrega só os arquivos que o dono escolheu no seletor) -------
CELULAR = "transferencias_celular.json"


def _reg_celular(paths, tid: str, **k) -> None:
    f = Path(paths.state) / CELULAR
    lista = ler(f, [])
    t = next((x for x in lista if x.get("id") == tid), None)
    if t is None:
        t = {"id": tid, "criado": time.time()}
        lista.append(t)
    t.update(k, atualizado=time.time())
    lista = sorted(lista, key=lambda x: -x.get("criado", 0))[:200]
    tmp = f.with_suffix(".tmp")
    tmp.write_text(json.dumps(lista, ensure_ascii=False), "utf-8")
    tmp.replace(f)


def destino_upload(paths, q: dict) -> tuple[Path, Path]:
    """(parcial, final) dentro de uma raiz do Commander; nome sem barras."""
    _, cfg = _pkg(paths)
    raiz = _roots(paths, cfg).get(q.get("fonte", ""))
    if raiz is None:
        raise ValueError("destino não autorizado")
    pasta = _within(raiz, q.get("caminho", ""))
    nome = str(q.get("nome", ""))
    if not nome or "/" in nome or "\\" in nome or nome in (".", "..") or len(nome) > 255 or "\x00" in nome:
        raise ValueError("nome de arquivo inválido")
    if not pasta.is_dir():
        raise ValueError("pasta de destino não existe")
    final = pasta / nome
    return final.with_name(nome + ".dc-parcial"), final


def receber_bloco(paths, q: dict, leitor, n: int, origem: str) -> dict:
    """Anexa um bloco ao parcial. q: fonte, caminho, nome, total, sha256, offset, id. Retoma pelo tamanho do parcial."""
    import hashlib
    parcial, final = destino_upload(paths, q)
    total, offset = int(q.get("total") or -1), int(q.get("offset") or 0)
    atual = parcial.stat().st_size if parcial.is_file() else 0
    if offset != atual:
        return {"ok": False, "feito": atual, "erro": "offset diferente do já recebido; retome deste ponto"}
    if total < 0 or atual + n > total or n > 64 * 1024**2:
        raise ValueError("tamanho inválido")
    with parcial.open("ab") as f:
        falta = n
        while falta:
            b = leitor(min(falta, 1 << 20))
            if not b:
                raise OSError("conexão caiu no meio do bloco")
            f.write(b)
            falta -= len(b)
    feito = atual + n
    tid = str(q.get("id") or "")[:40] or final.name
    _reg_celular(paths, tid, origem=origem, destino=str(final), bytes=total, feito=feito, estado="transferindo", direcao="celular->deck")
    if feito < total:
        return {"ok": True, "feito": feito}
    h = hashlib.sha256()
    with parcial.open("rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    if q.get("sha256") and h.hexdigest() != q["sha256"]:
        parcial.unlink()
        _reg_celular(paths, tid, estado="erro", erro="hash diferente; envie de novo", feito=0)
        return {"ok": False, "feito": 0, "erro": "hash diferente; parcial descartado"}
    if final.exists():
        final.replace(final.with_name(final.name + ".dc-anterior"))
    parcial.replace(final)
    _reg_celular(paths, tid, estado="concluida", sha256=h.hexdigest(), concluida=time.time())
    with (Path(paths.state) / "fabrica_avisos.jsonl").open("a", encoding="utf-8") as f:
        f.write(json.dumps({"ts": time.time(), "tipo": "transferencia",
                            "texto": f"✅ Do celular para o Deck: {final.name} ({total / 1e6:.1f} MB, hash conferido)"},
                           ensure_ascii=False) + "\n")
    return {"ok": True, "feito": feito, "concluido": True, "sha256": h.hexdigest()}


def arquivo_para_baixar(paths, q: dict) -> Path:
    _, cfg = _pkg(paths)
    raiz = _roots(paths, cfg).get(q.get("fonte", ""))
    if raiz is None:
        raise ValueError("fonte não autorizada")
    f = _within(raiz, q.get("caminho", ""))
    if not f.is_file():
        raise ValueError("arquivo não encontrado")
    return f


def transferencias_celular(paths) -> list[dict]:
    return ler(Path(paths.state) / CELULAR, [])


# ---------------- COMMANDER — BIBLIOTECAS E FONTES (dc/bibliotecas.py, dc/plataformas.py, dc/telegram_fontes.py) ----------------

TELEGRAM_OPS = {"estado", "configurar", "enviar_codigo", "confirmar", "senha", "revogar", "conversas"}


def bibliotecas_web(paths, metodo: str, rota: str, q: dict, corpo: dict) -> tuple[int, dict]:
    from . import bibliotecas as B
    from . import plataformas as P
    try:
        if rota == "/v1/web/plataformas":
            if metodo == "GET":
                return 200, {"plataformas": P.todas(paths)}
            a = corpo.get("acao", "salvar")
            if a == "salvar":
                return 200, {"ok": True, "plataforma": P.salvar(paths, corpo.get("id", ""), corpo.get("dados") or {})}
            if a == "remover":
                return 200, {"ok": P.remover(paths, str(corpo.get("id", "")))}
            if a == "restaurar":
                return 200, {"ok": P.restaurar(paths, str(corpo.get("id", "")))}
        if rota == "/v1/web/rankings":
            return 200, B.rankings(paths, q.get("plataforma") or None, q.get("biblioteca") or None)
        if rota == "/v1/web/pesquisa/estado":
            return 200, B.estado_pesquisa(str(q.get("id") or ""))
        if rota == "/v1/web/pesquisa/cancelar" and metodo == "POST":
            return 200, B.cancelar_pesquisa(str(corpo.get("id") or ""))
        if rota == "/v1/web/pesquisa/mais" and metodo == "POST":
            try:
                return 200, B.mais(paths, str(corpo.get("biblioteca", "")), str(corpo.get("termo", "")),
                                   int(corpo.get("msg_id") or 0), int(corpo.get("desde") or 2))
            except (TypeError, ValueError):
                return 400, {"ok": False, "erro": "pedido inválido"}
        if rota == "/v1/web/pesquisa":
            termo = str(q.get("q") or corpo.get("q") or "").strip()
            if len(termo) < 2:
                return 400, {"erro": "digite pelo menos 2 letras"}
            plats = [x for x in str(q.get("plataformas") or "").split(",") if x] or None
            libs = [x for x in str(q.get("bibliotecas") or "").split(",") if x] or None
            filtros = {k: q.get(k) or corpo.get(k) for k in ("regiao", "idioma", "sem_demo", "so_autorizadas")
                       if q.get(k) or corpo.get(k)}
            if q.get("progressivo") or corpo.get("progressivo"):
                return 200, B.iniciar_pesquisa(paths, termo, plats, libs, filtros)
            return 200, B.pesquisar(paths, termo, plats, libs, filtros=filtros)
        if rota.startswith("/v1/web/telegram/"):
            op = rota.rsplit("/", 1)[-1]
            if op == "entregas":
                from . import telegram_entregas as TE
                if metodo not in ("GET", "POST"):
                    return 405, {"ok": False, "erro": "método não permitido"}
                result = TE.get_entregas(paths) if metodo == "GET" else TE.post_entregas(paths, corpo)
                return (200 if result.get("ok") else 400), result
            if op in ("conversa", "conversa_enviar", "conversa_clicar", "conversa_foto") and metodo == "POST":
                return 200, B.conversa(paths, op, corpo)
            if op == "descobrir" and metodo == "POST":
                return 200, B.descobrir(paths)
            if op == "aprovar" and metodo == "POST":
                return 200, B.aprovar(paths, list(corpo.get("bibliotecas") or []))
            if op == "sugerir" and metodo == "POST":
                return 200, B.sugerir(paths, str(corpo.get("conversa") or ""))
            if op not in TELEGRAM_OPS or (op != "estado" and metodo != "POST"):
                return 404, {"erro": "operação desconhecida"}
            return 200, B.telegram(paths, op, corpo)
        if metodo == "GET":
            return 200, {"bibliotecas": B.listar(paths), "tipos": B.TIPOS, "formato_padrao": B.FORMATO_PADRAO,
                         "lojas": list(B.LOJAS), "historico": B.historico(paths, q.get("id") or None)}
        a = corpo.get("acao", "salvar")
        bid = corpo.get("id") or None
        if a == "salvar":
            return 200, {"ok": True, "biblioteca": B.salvar(paths, corpo.get("dados") or {}, bid)}
        if a in ("ativar", "desativar"):
            return 200, {"ok": True, "biblioteca": B.salvar(paths, {"ativa": a == "ativar"}, bid)}
        if a == "remover":
            return 200, {"ok": B.remover(paths, str(bid))}
        if a == "previa":
            return 200, {"ok": True, **B.previa(paths, corpo)}
        if a == "exportar":
            return 200, {"ok": True, "config": B.exportar(paths)}
        if a == "importar":
            return 200, {"ok": True, **B.importar(paths, corpo.get("config") or {})}
        b = B.obter(paths, str(bid))
        if not b:
            return 404, {"erro": "biblioteca não encontrada"}
        if a == "testar_conexao":
            if b["tipo"] == "telegram":
                r = B.telegram(paths, "testar", {"conversa": b.get("conversa")})
            else:
                r = B.pesquisar_em(paths, b, "a", usar_cache=False)
                r = {"ok": r["ok"], "erro": r.get("erro"), "texto": "fonte acessível" if r["ok"] else None}
            B._marcar_estado(paths, b["id"], "conectada" if r.get("ok") else "erro: " + str(r.get("erro"))[:120])
            B._registrar(paths, b["id"], "teste_conexao", ok=r.get("ok"), erro=r.get("erro"))
            return 200, r
        if a == "testar_pesquisa":
            r = B.pesquisar_em(paths, b, str(corpo.get("termo") or "god"), usar_cache=False)
            return 200, {**r, "jogos": B.consolidar(r.get("itens", []))}
        if a == "testar_cover":
            return 200, B.cover(paths, b["id"], corpo.get("item") or {})
        if a == "coletar_rankings":
            return 200, {"ok": True, "novas": B.coletar_rankings(paths)}
    except ValueError as e:
        return 400, {"erro": str(e)}
    return 404, {"erro": "ação desconhecida"}
