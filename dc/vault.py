"""Commander Vault: procedência administrativa separada da aptidão técnica.

O Vault nunca altera a origem.  A confirmação do administrador é um evento
permanente; a inspeção técnica pode ser refeita e só ela libera o processador
de PKG/Commander Port.
"""
from __future__ import annotations

import hashlib
import json
import time
from dataclasses import asdict
from pathlib import Path

from . import pkg_processor as pp
from .arquivo_json import gravar

SCHEMA = "dc.commander-vault.v1"


def _arquivo(cfg: dict) -> Path:
    return Path(cfg["acervo"]) / "commander-vault.json"


def _ler(cfg: dict) -> dict:
    try:
        d = json.loads(_arquivo(cfg).read_text("utf-8"))
        if d.get("schema") == SCHEMA and isinstance(d.get("itens"), list):
            return d
        raise ValueError("Vault com esquema inválido; registro preservado")
    except FileNotFoundError:
        return {"schema": SCHEMA, "itens": []}


def _salvar(cfg: dict, vault: dict) -> None:
    Path(cfg["acervo"]).mkdir(parents=True, exist_ok=True)
    gravar(_arquivo(cfg), vault)


def _hash_arquivos(origem: Path, arquivos: dict[str, int]) -> tuple[str, list[dict]]:
    """Hash completo e determinístico, usado para duplicatas — nunca como prova de procedência."""
    h = hashlib.sha256()
    itens = []
    for rel in sorted(arquivos):
        p = pp._abs(origem, rel)
        sha = pp._sha(p)
        h.update(rel.encode("utf-8") + b"\0" + sha.encode("ascii") + b"\n")
        itens.append({"caminho": rel, "bytes": arquivos[rel], "sha256": sha})
    return h.hexdigest(), itens


def _tecnico(origem: Path, arquivos: dict[str, int], cfg: dict) -> dict:
    """Leitura técnica, sem inferir procedência e sem executar conteúdo do jogo."""
    try:
        dets = pp.detectar(origem, arquivos)
        if not dets:
            return {"apto": False, "motivo": pp.FORMATO_DESCONHECIDO, "candidatos": []}
        cat = pp.catalogo(cfg)
        candidatos = []
        for det in dets:
            try:
                val = pp.validar(origem, det, list(arquivos), cat)
                # "legível" diferente de claro (por exemplo, cifrado) nunca é
                # acessível só porque o cabeçalho foi reconhecido.
                ex = val.get("executavel") or {}
                acessivel = det.tipo != "base" or ex.get("legivel") == "claro"
                candidatos.append({"deteccao": asdict(det), "validacao": val,
                                    "apto": not det.protegido and acessivel,
                                    **({} if acessivel else {"motivo": pp.PROTEGIDO})})
            except pp.Falha as exc:
                candidatos.append({"deteccao": asdict(det), "apto": False,
                                    "motivo": exc.tipo, "detalhe": exc.detalhe})
        aptos = [c for c in candidatos if c["apto"]]
        return {"apto": bool(aptos), "motivo": None if aptos else candidatos[0].get("motivo", pp.PROTEGIDO),
                "candidatos": candidatos}
    except (OSError, pp.Falha) as exc:
        return {"apto": False, "motivo": pp.INTEGRIDADE, "detalhe": str(exc), "candidatos": []}
    except ImportError as exc:
        return {"apto": False, "motivo": pp.SEM_ADAPTADOR, "detalhe": str(exc), "candidatos": []}


def registrar(origem: Path, cfg: dict, *, nome: str = "") -> dict:
    """Inclui uma origem no Vault; ainda não a autoriza nem a importa."""
    origem = Path(origem).expanduser()
    arquivos = pp.listar(origem)
    identidade, hashes = _hash_arquivos(origem, arquivos)
    vault = _ler(cfg)
    existente = next((x for x in vault["itens"] if x.get("identidade") == identidade), None)
    if existente:
        return {**existente, "duplicado": True}
    agora = time.time()
    duplos = [x["id"] for x in vault["itens"] if x.get("identidade") == identidade]
    item = {
        "id": hashlib.sha256((str(origem.resolve()) + "\0" + identidade).encode("utf-8")).hexdigest()[:16],
        "nome": nome or origem.name, "origem": str(origem), "identidade": identidade,
        "hashes": hashes, "arquivos": len(hashes), "bytes": sum(a["bytes"] for a in hashes),
        "administrativo": {"confirmado": False, "historico": []},
        "tecnico": _tecnico(origem, arquivos, cfg),
        "duplicatas": duplos, "criado_em": agora, "atualizado_em": agora,
    }
    item["eventos"] = [{"em": agora, "tipo": "registrado", "origem": str(origem)}]
    vault["itens"].append(item)
    _salvar(cfg, vault)
    return item


def registrar_varios(origens: list[Path], cfg: dict) -> list[dict]:
    return [registrar(Path(origem), cfg) for origem in origens]


def listar(cfg: dict) -> list[dict]:
    return _ler(cfg)["itens"]


def _item(cfg: dict, prefixo: str) -> tuple[dict, dict]:
    vault = _ler(cfg)
    achados = [x for x in vault["itens"] if x["id"].startswith(prefixo)]
    if len(achados) != 1:
        raise ValueError("Registro do Vault não encontrado ou ambíguo")
    return vault, achados[0]


def revalidar(cfg: dict, prefixo: str) -> dict:
    vault, item = _item(cfg, prefixo)
    origem = Path(item["origem"])
    arquivos = pp.listar(origem)
    identidade, hashes = _hash_arquivos(origem, arquivos)
    agora = time.time()
    anterior = item.get("identidade")
    if anterior != identidade:
        adm = item.setdefault("administrativo", {"confirmado": False, "historico": []})
        if adm.get("confirmado"):
            adm["confirmado"] = False
            item.setdefault("eventos", []).append({"em": agora, "tipo": "confirmacao_invalida_identidade_alterada",
                                                   "identidade_anterior": anterior, "identidade": identidade})
    item.update(identidade=identidade, hashes=hashes, arquivos=len(hashes), bytes=sum(x["bytes"] for x in hashes),
                tecnico=_tecnico(origem, arquivos, cfg), atualizado_em=agora)
    item.setdefault("eventos", []).append({"em": agora, "tipo": "revalidado", "identidade": identidade})
    _salvar(cfg, vault)
    return item


def confirmar(cfg: dict, prefixo: str, procedencia: str) -> dict:
    """Registra somente a declaração administrativa e então encaminha se o gate técnico aprovar."""
    procedencia = procedencia.strip()
    if not procedencia:
        raise ValueError("Informe a procedência individual do dump")
    # Vincule a confirmação aos bytes atuais, não a um hash antigo do cadastro.
    revalidar(cfg, prefixo)
    vault, item = _item(cfg, prefixo)
    agora = time.time()
    adm = item.setdefault("administrativo", {"confirmado": False, "historico": []})
    evento = {"em": agora, "tipo": "confirmacao_administrativa", "procedencia": procedencia,
              "identidade": item["identidade"]}
    adm["confirmado"] = True
    adm.setdefault("historico", []).append(evento)
    item.setdefault("eventos", []).append(evento)
    item["atualizado_em"] = agora
    _salvar(cfg, vault)
    return encaminhar(cfg, item["id"])


def encaminhar(cfg: dict, prefixo: str) -> dict:
    """Passa apenas dump confirmado e tecnicamente apto ao processador existente."""
    vault, item = _item(cfg, prefixo)
    if not item.get("administrativo", {}).get("confirmado"):
        raise ValueError("A confirmação administrativa individual é obrigatória")
    item = revalidar(cfg, item["id"])
    vault, item = _item(cfg, item["id"])
    if not item.get("administrativo", {}).get("confirmado"):
        item["encaminhamento"] = {"estado": "aguardando_confirmacao_administrativa", "em": time.time()}
        _salvar(cfg, vault)
        return item
    if not item.get("tecnico", {}).get("apto"):
        item["encaminhamento"] = {"estado": "bloqueado_tecnico", "motivo": item["tecnico"].get("motivo"), "em": time.time()}
        _salvar(cfg, vault)
        return item
    resultados = pp.processar(Path(item["origem"]), cfg, nome=item["nome"])
    item["encaminhamento"] = {"estado": "encaminhado", "em": time.time(), "jobs": resultados}
    item.setdefault("eventos", []).append({"em": time.time(), "tipo": "encaminhado_commander_port",
                                              "jobs": [j.get("id") for j in resultados]})
    _salvar(cfg, vault)
    return item
