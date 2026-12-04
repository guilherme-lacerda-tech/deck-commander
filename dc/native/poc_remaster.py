"""Contrato auditável para uma POC de Remastered integrada ao runtime."""
from __future__ import annotations

import hashlib
import json
import re

from . import evidencias

_HASH = re.compile(r"[0-9a-f]{64}\Z")
COMPARACOES = {"original", "emulado", "comunidade", "commander"}
MELHORIAS_REAIS = {"materiais", "iluminacao", "geometria", "efeitos", "interface", "audio"}


def validar(manifesto: dict) -> dict:
    """Valida as alegações mínimas de uma POC sem a promover a edição final."""
    if not isinstance(manifesto, dict):
        raise TypeError("manifesto da POC inválido")
    if not isinstance(manifesto.get("cena"), str) or not manifesto["cena"].strip():
        raise ValueError("POC exige uma cena jogável identificada")
    if manifesto.get("integrada_runtime") is not True:
        raise ValueError("POC precisa estar integrada ao runtime")
    melhorias = set(manifesto.get("melhorias", []))
    if not melhorias & MELHORIAS_REAIS:
        raise ValueError("POC exige melhoria real além de resolução ou upscale")
    recursos = manifesto.get("recursos")
    if not isinstance(recursos, list) or not recursos:
        raise ValueError("POC exige recursos com proveniência")
    for recurso in recursos:
        if not isinstance(recurso, dict) or not isinstance(recurso.get("origem"), str) or not recurso["origem"].strip():
            raise ValueError("recurso sem proveniência")
        if not isinstance(recurso.get("sha256"), str) or not _HASH.fullmatch(recurso["sha256"]):
            raise ValueError("recurso sem hash SHA-256")
    comparacoes = manifesto.get("comparacoes")
    if not isinstance(comparacoes, dict) or set(comparacoes) != COMPARACOES:
        raise ValueError("POC exige comparação original, emulada, comunidade e Commander")
    if not all(isinstance(valor, str) and valor.strip() for valor in comparacoes.values()):
        raise ValueError("comparações da POC inválidas")
    return manifesto


def pronta_para_remastered(medicao_deck: dict) -> dict:
    """Aplica critérios mensuráveis sem fingir certificação sem dados físicos."""
    obrigatorios = {"resolucao_interna", "fps_medio", "fps_1pct_low", "frametime_p99_ms",
                    "controles", "audio", "saves", "gaming_mode", "cena"}
    faltantes = sorted(obrigatorios - set(medicao_deck))
    if faltantes:
        return {"aprovada": False, "motivos": [f"faltam medições: {', '.join(faltantes)}"]}
    motivos = []
    if not isinstance(medicao_deck["resolucao_interna"], str) or medicao_deck["resolucao_interna"] not in {"720p", "1280x800"}:
        motivos.append("resolução interna abaixo do perfil mínimo")
    if medicao_deck["fps_1pct_low"] < 50 or medicao_deck["frametime_p99_ms"] > 20:
        motivos.append("frame pacing ou 1% low abaixo do gate Deck")
    if not all(bool(medicao_deck[chave]) for chave in ("controles", "audio", "saves", "gaming_mode")):
        motivos.append("controle, áudio, saves ou Gaming Mode sem validação")
    return {"aprovada": not motivos, "motivos": motivos}


def registrar(paths, projeto: str, manifesto: dict) -> dict:
    """Registra uma POC válida como evidência, mantendo seu status experimental."""
    manifesto = validar(manifesto)
    bruto = json.dumps(manifesto, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    assinatura = hashlib.sha256(bruto.encode()).hexdigest()
    return evidencias.registrar(paths, projeto, "poc_remaster_integrada", "manifesto POC validado",
                                f"POC integrada da cena {manifesto['cena']}; não certifica Remastered.",
                                metadados={"manifesto_sha256": assinatura, "situacao": "experimental"})
