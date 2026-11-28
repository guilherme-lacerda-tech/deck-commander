"""Smart Storage — conta de espaço ANTES de baixar (2.0 §15, melhoria aprovada 7).

Espaço necessário = download + extração (arquivo compactado vira jogo do mesmo tamanho ou maior) + folga de
tradução/backup (10%) + margem fixa. Do espaço livre sai o que os downloads em andamento ainda vão ocupar
(reserva), para dois downloads juntos não esgotarem o disco. Tamanho desconhecido não bloqueia: só avisa.
"""
from __future__ import annotations

import re
import shutil
from pathlib import Path

GB = 1_000_000_000
MARGEM_MIN = 5 * GB          # nunca deixar o disco abaixo disso
COMPACTADO = re.compile(r"\.(zip|7z|rar)$|\b(zip|7z|rar)\b", re.I)


def necessario(tamanho: int | None, titulo: str = "") -> int | None:
    if not tamanho or tamanho <= 0:
        return None
    extra = tamanho if COMPACTADO.search(titulo or "") else 0  # extrair ao lado do arquivo baixado
    return int(tamanho + extra + tamanho * 0.10)


def reservado(torrents: list[dict]) -> int:
    """O que os downloads ainda não terminados vão ocupar (amount_left do qBittorrent)."""
    return sum(int(t.get("amount_left") or 0) for t in torrents if (t.get("progress") or 0) < 1)


def checar(tamanho: int | None, titulo: str, livre: int, reserva: int = 0, total: int | None = None) -> tuple[bool, str]:
    """(pode_baixar, mensagem). Mensagem vazia = cabe com folga e não precisa dizer nada."""
    precisa = necessario(tamanho, titulo)
    margem = max(MARGEM_MIN, int((total or 0) * 0.05))
    sobra = livre - reserva - margem
    if precisa is None:
        return True, ("Tamanho desconhecido: confira o espaço depois (livre agora: "
                      f"{livre / GB:.0f} GB)." if sobra < 20 * GB else "")
    if precisa > sobra:
        return False, (f"Sem espaço: esse precisa de ~{precisa / GB:.1f} GB (download"
                       + (", extração" if COMPACTADO.search(titulo or "") else "") + " e folga), "
                       f"livre {livre / GB:.1f} GB" + (f", {reserva / GB:.1f} GB já reservados para downloads em andamento"
                                                       if reserva else "")
                       + ". Libere espaço (/disk mostra o que dá para tirar) e peça de novo.")
    return True, ""


def livre_em(pasta: Path) -> tuple[int, int]:
    p = Path(pasta)
    while not p.exists() and p != p.parent:
        p = p.parent
    u = shutil.disk_usage(p)
    return u.free, u.total
