"""Acervo autorizado do Commander servido pelo bot do próprio Commander (13/12).

É a fonte Telegram de teste e de uso real para conteúdo com direito de distribuição comprovado: só itens de
`catalogo_downloads.autorizados` (incorporado + fontes autorizadas importadas, com licença, URL HTTPS e SHA-256).
Nada de bot novo nem canal novo: o bot do Commander responde ao dono (lista `allowed`, já pareada), e o lado que
recebe é o fluxo de distribuidor que já existe (telegram_catalogo + telegram_fontes._entrega_dinamica), que confere
tudo de novo antes de instalar.

Comandos do bot (só o dono):
  /acervo <termo>               lista os títulos autorizados, no formato que a biblioteca lê
  /distribuir <id>              manda um .torrent v1 com web seed (a URL oficial do item): passa pelo qBittorrent
  /distribuirarq <id>           manda o próprio arquivo (até 49 MB, limite do Bot API)

`python -m dc.telegram_distribuidor configurar` cadastra a biblioteca e os dois distribuidores (idempotente, com
backup dos arquivos antes de mudar).
"""
from __future__ import annotations

import hashlib
import json
import re
import shutil
import time
from pathlib import Path

LIMITE_ARQUIVO = 49 * 1024 ** 2  # Bot API: sendDocument até 50 MB
COMANDO_TORRENT = "/distribuir"
COMANDO_ARQUIVO = "/distribuirarq"
COMANDO_ACERVO = "/acervo"
NOME_BIBLIOTECA = "Acervo autorizado do Commander"
ID_TORRENT = "acervo-torrent"
ID_ARQUIVO = "acervo-arquivo"
# o que a biblioteca lê nas respostas do /acervo (uma entrada por título; a plataforma vem na própria linha)
ENTRADA = (r"(?m)^(?P<titulo>[^\n\[]+?) \[(?P<tamanho>[\d.,]+ ?[KMGT]?B)\] \((?P<plataforma>[a-z0-9_]+)\)\n"
           r"/distribuir (?P<id_item>[a-z0-9-]+)")
SO_ACERVO = r"\A(?![\s\S]*\n/distribuir )"  # ignora qualquer outra mensagem do bot (avisos, APK...)


def _tamanho(n: int) -> str:
    for un in ("B", "KB", "MB", "GB"):
        if n < 1024 or un == "GB":
            return f"{n:.0f} {un}" if un == "B" else f"{n:.1f} {un}"
        n /= 1024
    return f"{n} B"


def _autorizados(paths) -> dict:
    from . import catalogo_downloads as CD
    return {k: v for k, v in CD.autorizados(paths).items() if not v.get("archive_member")}


def acervo(paths, termo: str, limite: int = 30) -> str:
    from . import catalogo_downloads as CD
    chave = CD._key(termo or "")
    if len(chave) < 2:
        return "Uso: /acervo <nome do jogo>"
    achados = [x for x in _autorizados(paths).values()
               if any(chave in CD._key(n) for n in [x["titulo"], *x.get("aliases", [])])]
    achados.sort(key=lambda x: (CD._key(x["titulo"]) != chave, x["titulo"].lower()))
    if not achados:
        return f"Nenhum título autorizado com \"{termo}\"."
    linhas = [f"✅Jogos encontrados: {len(achados)}✅", ""]
    for x in achados[:limite]:
        linhas += [f"{x['titulo']} [{_tamanho(x['size'])}] ({x['console']})", f"/distribuir {x['id']}", ""]
    if len(achados) > limite:
        linhas.append(f"(+{len(achados) - limite}; refine o termo)")
    return "\n".join(linhas).strip()


def _item(paths, ident: str) -> dict:
    if not re.fullmatch(r"[a-z0-9-]{1,100}", ident or ""):
        raise ValueError("identificador inválido")
    item = _autorizados(paths).get(ident)
    if not item:
        raise ValueError("título não consta do catálogo autorizado")
    return item


def _arquivo(paths, item) -> Path:
    """Baixa da URL oficial (cache do catálogo, conferido pelo SHA-256)."""
    from . import catalogo_downloads as CD
    f = CD._download(paths, item)
    if f.stat().st_size != item["size"] or CD._digest(f) != item["sha256"]:
        raise ValueError("arquivo diverge do catálogo")
    return f


def _bencode(x) -> bytes:
    if isinstance(x, int):
        return b"i%de" % x
    if isinstance(x, str):
        x = x.encode()
    if isinstance(x, bytes):
        return b"%d:%s" % (len(x), x)
    if isinstance(x, list):
        return b"l" + b"".join(_bencode(v) for v in x) + b"e"
    if isinstance(x, dict):
        return b"d" + b"".join(_bencode(k) + _bencode(x[k]) for k in sorted(x)) + b"e"
    raise TypeError(type(x))


def torrent(item, arquivo: Path) -> bytes:
    """Torrent v1 de arquivo único com web seed (BEP 19) na URL oficial: o qBittorrent baixa sem depender de pares."""
    tam = item["size"]
    peca = 16 * 1024
    while tam / peca > 1500 and peca < 4 * 1024 ** 2:
        peca *= 2
    pecas = bytearray()
    with arquivo.open("rb") as f:
        while bloco := f.read(peca):
            pecas += hashlib.sha1(bloco).digest()
    meta = {"comment": f"Deck Commander: {item['titulo']} ({item.get('license', '')[:120]})",
            "created by": "Deck Commander", "creation date": 0,
            "info": {"length": tam, "name": item["filename"], "piece length": peca, "pieces": bytes(pecas)},
            "url-list": [item["url"]]}
    return _bencode(meta)


def documento(paths, ident: str, modo: str = "torrent") -> tuple[str, bytes, str]:
    """(nome, conteúdo, legenda) do que o bot manda para /distribuir ou /distribuirarq."""
    item = _item(paths, ident)
    arq = _arquivo(paths, item)
    if modo == "arquivo":
        if item["size"] > LIMITE_ARQUIVO:
            raise ValueError("arquivo grande demais para o Telegram; use /distribuir (torrent)")
        return item["filename"], arq.read_bytes(), f"{item['titulo']} ({item['console']}) · SHA-256 {item['sha256'][:16]}…"
    dados = torrent(item, arq)
    return f"{ident}.torrent", dados, f"{item['titulo']} ({item['console']}) · torrent com web seed oficial"


def enviar_documento(bot, chat: int, nome: str, dados: bytes, legenda: str) -> bool:
    import urllib.request
    from .app_android import _multipart
    corpo, b = _multipart({"chat_id": chat, "caption": legenda[:1000]}, ("document", nome, dados))
    r = urllib.request.Request(f"https://api.telegram.org/bot{bot.token}/sendDocument", data=corpo,
                               headers={"Content-Type": f"multipart/form-data; boundary={b}"})
    with urllib.request.urlopen(r, timeout=120) as x:
        return bool(json.loads(x.read()).get("ok"))


def comando(bot, chat: int, cmd: str, args: list[str]) -> str:
    """Chamado pelo bot (já restrito ao dono)."""
    if cmd == COMANDO_ACERVO:
        return acervo(bot.paths, " ".join(args))
    if not args:
        return f"Uso: {cmd} <id do catálogo autorizado>"
    try:
        nome, dados, legenda = documento(bot.paths, args[0], "arquivo" if cmd == COMANDO_ARQUIVO else "torrent")
        ok = enviar_documento(bot, chat, nome, dados, legenda)
    except (ValueError, OSError) as e:
        return f"Não consegui distribuir {args[0]}: {e}"
    return "" if ok else "O Telegram recusou o envio; tente de novo."


# ---------------------------------------------------------------------------------------------- cadastro
def _backup(f: Path) -> None:
    if f.exists():
        shutil.copy2(f, f.with_name(f.name + f".antes-acervo-{time.strftime('%Y%m%d-%H%M%S')}"))


def configurar(paths, bot_id: str) -> dict:
    """Biblioteca + dois distribuidores (torrent e arquivo). Idempotente."""
    from . import bibliotecas as B
    if not re.fullmatch(r"\d{5,20}", str(bot_id)):
        raise ValueError("ID do bot inválido")
    existente = next((b for b in B.listar(paths) if b.get("tipo") == "telegram" and b.get("conversa") == str(bot_id)), None)
    formato = {"entrada": ENTRADA, "ignorar": SO_ACERVO, "espera_s": 15, "silencio_s": 3}
    if not existente or existente.get("formato", {}).get("entrada") != ENTRADA:
        _backup(paths.data / "bibliotecas.json")
        existente = B.salvar(paths, {"nome": NOME_BIBLIOTECA, "tipo": "telegram", "conversa": str(bot_id),
                                     "plataforma": None, "comando_pesquisa": COMANDO_ACERVO + " {q}",
                                     "formato": formato}, existente["id"] if existente else None)
    f = paths.config / "telegram-catalog-transport.json"
    dados = json.loads(f.read_text("utf-8")) if f.exists() else {"version": 1, "entregas": []}
    dists = [d for d in dados.get("distribuidores", []) if d.get("id") not in (ID_TORRENT, ID_ARQUIVO)]
    novos = [{"id": ID_TORRENT, "biblioteca": existente["id"], "conversa": str(bot_id),
              "comando_modelo": COMANDO_TORRENT + " {catalogo_id}"},
             {"id": ID_ARQUIVO, "biblioteca": existente["id"], "conversa": str(bot_id),
              "comando_modelo": COMANDO_ARQUIVO + " {catalogo_id}"}]
    if [d for d in dados.get("distribuidores", []) if d.get("id") in (ID_TORRENT, ID_ARQUIVO)] != novos:
        _backup(f)
        dados["distribuidores"] = dists + novos
        tmp = f.with_name(f.name + ".tmp")
        tmp.write_text(json.dumps(dados, ensure_ascii=False, indent=1), "utf-8")
        tmp.replace(f)
    return {"biblioteca": existente["id"], "distribuidores": [ID_TORRENT, ID_ARQUIVO]}


def main(argv=None) -> int:
    import sys
    from .paths import get_paths
    a = list(sys.argv[1:] if argv is None else argv)
    if a[:1] != ["configurar"]:
        print("uso: python -m dc.telegram_distribuidor configurar")
        return 2
    paths = get_paths().ensure()
    token = (paths.secrets / "telegram").read_text("utf-8").strip()  # mesmo arquivo que o bot lê (dc.bot.main)
    print(json.dumps(configurar(paths, token.split(":", 1)[0]), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
