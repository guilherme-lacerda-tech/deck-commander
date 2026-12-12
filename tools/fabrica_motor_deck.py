"""Liga a fábrica ao motor C++ real (ps2run no Deck) via runner_deck_ps2 + motor_ps2_sessao.

Bootstrap confiável do host. Nada roda no Deck sem: proveniência do build (sidecar
ps2run.provenance.json comprovado no Deck), bwrap no dcbuild e uma autorização explícita
por execução (arquivo JSON escrito pelo operador, com validade). Padrão: negar.
"""
import json
import time
from pathlib import Path

from dc import motor_ps2_sessao as sessao
from tools.runner_deck_ps2 import RunnerDeckPS2


def runner_factory(*, raiz, recursos, sessao_grafica=None, condicoes=None, axis_revisado=False, transport=None, rootfs=None, build_path=None, disc_roots=None, ledger=None, session_budget=None, evidence_limit=8_000_000, include_media=False, podman_unshare=False):
    """runner_factory(cena, build) para executar_tres: um RunnerDeckPS2 novo por repetição."""
    def fabrica(cena, build):
        return RunnerDeckPS2(raiz=raiz, cena=cena, build=build, axis_revisado=axis_revisado, recursos=recursos,
                             sessao=sessao_grafica, condicoes=condicoes, transport=transport, rootfs=rootfs, build_path=build_path, disc_roots=disc_roots, ledger=ledger, session_budget=session_budget, evidence_limit=evidence_limit, include_media=include_media, podman_unshare=podman_unshare)
    return fabrica


def autorizacao_por_arquivo(caminho, *, agora=time.time):
    """Autoriza só se o arquivo existir e casar jogo, build, prefixo do run e validade.

    Formato: {"jogo": "gow1", "build_sha256": "<64>", "run_prefixo": "gow1-navio",
              "expira_epoch": 1765000000, "confirmacao_fisica": true}
    """
    caminho = Path(caminho)

    def autorizar(pedido):
        try:
            if caminho.is_symlink() or not caminho.is_file() or caminho.stat().st_size > 4096:
                return False
            a = json.loads(caminho.read_text(encoding="utf-8"))
            req = pedido["request"]
            return (a.get("jogo") == req["plano"]["jogo"]
                    and a.get("build_sha256") == pedido["build"]["sha256"]
                    and isinstance(a.get("run_prefixo"), str) and a["run_prefixo"]
                    and req["run_id"].startswith(a["run_prefixo"] + "-")
                    and type(a.get("expira_epoch")) is int and agora() < a["expira_epoch"]
                    and a.get("confirmacao_fisica") is pedido["confirmacao_fisica"])
        except (OSError, ValueError, KeyError, TypeError):
            return False
    return autorizar


def negar(_pedido):
    return False


def planejar(perfil, config, *, cena, build):
    """Dry-run das 3 repetições: não toca no Deck nem grava evidência."""
    return sessao.executar_tres(perfil, config, cena=cena, build=build, runner_factory=None, autorizar=None, dry_run=True)


def registrar(handlers, verificar_legado, *, perfil, config, cena, build, fabrica_runner, autorizar=negar,
              confirmar_deck=False, usar_gate_triplo=False):
    """Registry da fábrica com a etapa motor_ps2 (três execuções) antes do gate_deck."""
    return sessao.registrar_triplo(handlers, verificar_legado, perfil=perfil, config=config, cena=cena, build=build,
                                   runner_factory=fabrica_runner, autorizar=autorizar, confirmar_deck=confirmar_deck,
                                   usar_gate_triplo=usar_gate_triplo)
