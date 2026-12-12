"""/pkg no Telegram: estado, nova tentativa, auditoria do acervo e rollback do pós-processamento PS3/PS4."""
from __future__ import annotations

import json
from pathlib import Path

from . import pkg_processor as pp

AJUDA = ("📦 /pkg — pós-processamento PS3/PS4\n"
         "/pkg — últimos itens e o que falta em cada um\n"
         "/pkg tentar <id> — processa de novo (o original nunca foi tocado)\n"
         "/pkg auditar — matriz do acervo: o que dá para reaproveitar sem refazer no console\n"
         "/pkg reverter <id> — desfaz uma importação (a pasta vai para a quarentena, nada é apagado)")


def responder(paths, roms_root: Path, args: list[str]) -> str:
    cfg = pp.config(paths, Path(roms_root))
    if not args:
        js = [j for j in pp.jobs(cfg) if j.get("fase") != "revertido"][-10:]
        if not js:
            return "📦 Nenhum PS3/PS4 processado ainda. Baixe com /add ps4 <link> (ou ps3) e o /sync encaminha.\n\n" + AJUDA
        linhas = ["📦 Últimos PS3/PS4:"]
        for j in reversed(js):
            d = j.get("deteccao") or {}
            nome = d.get("titulo") or d.get("title_id") or j.get("nome")
            if j.get("fase") == "concluido":
                linhas.append(f"✅ {nome} {d.get('versao', '')} — port: {(j.get('port') or {}).get('estado', '-').replace('_', ' ')}")
            elif j.get("fase") == "falha":
                linhas.append(f"⚠️ {nome} — {pp.TEXTO_FALHA.get(j.get('falha'), j.get('falha'))} · id {j['id']}")
            else:
                linhas.append(f"⏳ {nome} — {j.get('fase')} · id {j['id']}")
        return "\n".join(linhas)
    acao = args[0].lower()
    if acao == "tentar" and len(args) > 1:
        j = next((x for x in pp.jobs(cfg) if x.get("id", "").startswith(args[1])), None)
        if not j:
            return f"Não achei o id {args[1]}. /pkg lista os itens."
        pp.agendar(cfg, Path(j["origem"]), None, j.get("nome", ""))
        pp.iniciar_fila(Path(roms_root))
        return f"🔁 {j.get('nome')}: processando de novo em segundo plano. Aviso aqui quando terminar."
    if acao == "auditar":
        pastas = [p for p in (Path(cfg["acervo"]) / "ps4", Path(cfg["acervo"]) / "ps3",
                              Path(cfg["biblioteca"]["ps4"]), Path(cfg["biblioteca"]["ps3"])) if p.is_dir()]
        if not pastas:
            return "Nada para auditar ainda (acervo e biblioteca PS3/PS4 vazios)."
        r = pp.auditar(pastas)
        saida = Path(cfg["acervo"]) / "auditoria.md"
        saida.write_text(pp.auditoria_md(r), "utf-8")
        (saida.with_suffix(".json")).write_text(json.dumps(r, ensure_ascii=False, indent=1), "utf-8")
        s = r["resumo"]
        return (f"🔎 Auditoria: {s['total']} itens · {s['reaproveitaveis']} reaproveitáveis sem refazer no console · "
                f"{s['novo_dump']} precisam de novo dump.\nMotivos: {s['por_motivo']}\nMatriz completa: {saida}")
    if acao == "reverter" and len(args) > 1:
        j = next((x for x in pp.jobs(cfg) if x.get("id", "").startswith(args[1])), None)
        if not j:
            return f"Não achei o id {args[1]}."
        try:
            q = pp.reverter(cfg, j["id"], Path(paths.quarantine))
        except ValueError as e:
            return f"❌ {e}"
        return f"↩️ Importação desfeita. A pasta foi para a quarentena: {q}"
    return AJUDA
