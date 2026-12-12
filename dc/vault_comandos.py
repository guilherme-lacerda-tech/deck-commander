"""Comando Telegram /vault, sem duplicar as regras de Commander Vault."""
from __future__ import annotations

from pathlib import Path

from . import pkg_processor as pp
from . import vault

AJUDA = ("🗄️ /vault — acervo administrativo\n"
         "/vault adicionar <arquivo-ou-pasta> [; outro] — registra e verifica tecnicamente\n"
         "/vault confirmar <id> <procedência> — confirma este dump e encaminha se estiver apto\n"
         "/vault revalidar <id> — refaz somente a verificação técnica")


def _linha(x: dict) -> str:
    t = x.get("tecnico", {})
    adm = x.get("administrativo", {})
    enc = x.get("encaminhamento", {}).get("estado", "não encaminhado")
    return (f"{'✅' if adm.get('confirmado') else '◻️'} {x['id']} · {x['nome']}\n"
            f"  hash {x['identidade'][:12]} · técnico: {'apto' if t.get('apto') else t.get('motivo', 'pendente')} · {enc}")


def responder(paths, roms_root: Path, args: list[str]) -> str:
    cfg = pp.config(paths, Path(roms_root))
    if not args:
        itens = vault.listar(cfg)[-12:]
        return ("🗄️ Commander Vault vazio.\n" if not itens else "🗄️ Commander Vault:\n" + "\n".join(_linha(x) for x in itens)) + "\n\n" + AJUDA
    acao = args[0].lower()
    try:
        if acao in ("adicionar", "add") and len(args) > 1:
            caminhos = [Path(x.strip()) for x in " ".join(args[1:]).split(";") if x.strip()]
            itens = vault.registrar_varios(caminhos, cfg)
            return "🗄️ Registrado:\n" + "\n".join(_linha(x) for x in itens)
        if acao == "confirmar" and len(args) > 2:
            x = vault.confirmar(cfg, args[1], " ".join(args[2:]))
            return "🗄️ Confirmação registrada:\n" + _linha(x)
        if acao == "revalidar" and len(args) == 2:
            return "🗄️ Verificação técnica refeita:\n" + _linha(vault.revalidar(cfg, args[1]))
    except (ValueError, OSError, pp.Falha) as exc:
        return f"⚠️ Vault: {exc}"
    return AJUDA
