"""Cópia automática dos saves de cada jogo: as 5 últimas versões, guardadas ANTES de o jogo abrir.

    python3 -m dc.copia_saves <game_id>                  -> guarda agora (o dc-launch chama sozinho, em segundo plano)
    python3 -m dc.copia_saves lista <game_id>            -> cópias guardadas (a 1 é a mais nova)
    python3 -m dc.copia_saves voltar <game_id> [n]       -> devolve a cópia n (padrão 1); o estado atual vira cópia antes

Pedido do usuário em 12/11/2026 ("não posso confiar no save rápido?"). Guarda o save do jogo (cartão de memória,
bateria do cartucho) e os saves rápidos, na memória interna (~/Backups/DeckCommander/saves/<jogo>/<data>/). Como a
cópia é feita antes de cada sessão, um save estragado durante o jogo, um emulador que atualizou ou um toque errado no
L4 nunca levam o progresso anterior: ele está na cópia. Só copia quando algo mudou desde a última cópia.
"""
from __future__ import annotations

import json
import re
import shutil
import sys
from datetime import datetime, timezone
from datetime import datetime as _datetime_real  # ler a data das cópias mesmo com o relógio trocado nos testes
from pathlib import Path

from .paths import Paths, get_paths

MANTER = 5
HISTORICO_PCSX2 = 10
_PCSX2_BACKUP = re.compile(r"^(?P<nome>.+)\.01\.p2s\.backup$")


def _pasta(paths: Paths, game_id: str) -> Path:
    return paths.backups / "saves" / game_id


def _saves(game_id: str) -> list[dict]:
    """[{origem, destino}] dos saves do jogo (a mesma lista da transferência Deck ↔ PC)."""
    from . import transferir
    man = transferir.preparar(game_id, com_hash=False, so_dados=True)
    return [{"origem": a["origem"], "destino": a["destino"]} for a in man.get("arquivos", [])
            if a.get("categoria") == "save" and Path(a["origem"]).is_file()]


def _assinatura(arqs: list[dict]) -> list:
    out = []
    for a in arqs:
        st = Path(a["origem"]).stat()
        out.append([a["destino"], st.st_size, int(st.st_mtime)])
    return sorted(out)


def copias(paths: Paths, game_id: str) -> list[Path]:
    """Cópias guardadas, a mais nova primeiro."""
    d = _pasta(paths, game_id)
    return sorted((p for p in d.iterdir() if (p / "copia.json").exists()), reverse=True) if d.exists() else []


def girar_historico_pcsx2(backup: Path, slots: int = HISTORICO_PCSX2) -> bool:
    """Promove o ``.01.p2s.backup`` nativo para Save2 e desloca Save2…Save10.

    Depois de cada L4, o PCSX2 renomeia o Save1 anterior para ``.backup`` antes de
    gravar o novo Save1. Só então deslocamos os arquivos, de trás para frente: o Save10
    mais antigo é substituído, os demais preservam a ordem cronológica e Save1 não é tocado.
    """
    m = _PCSX2_BACKUP.match(backup.name)
    if not m or slots < 2 or not backup.exists():
        return False
    base = m.group("nome")
    state_dir = backup.parent
    try:
        for n in range(slots, 2, -1):
            anterior = state_dir / f"{base}.{n - 1:02d}.p2s"
            destino = state_dir / f"{base}.{n:02d}.p2s"
            if anterior.exists():
                anterior.replace(destino)
        backup.replace(state_dir / f"{base}.02.p2s")
        return True
    except OSError:
        return False


def monitorar_pcsx2(parar, state_dir: Path | None = None, every: float = 1.0, confirmacoes: int = 3) -> None:
    """Enquanto o jogo PS2 está aberto, transforma cada backup nativo do L4 em histórico.

    Exige três leituras idênticas do ``.backup`` (por padrão, dois segundos de silêncio): o PCSX2
    compacta estados em segundo plano e um arquivo ainda crescendo jamais pode entrar no histórico.
    Isso também deixa o emulador terminar o Save1 antes das renomeações leves do histórico, em vez
    de disputar I/O no instante do L4.
    """
    state_dir = state_dir or (Path.home() / ".var/app/net.pcsx2.PCSX2/config/PCSX2/sstates")
    anterior: dict[Path, tuple[int, int]] = {}
    estaveis: dict[tuple[Path, tuple[int, int]], int] = {}
    ja_existiam: set[tuple[Path, tuple[int, int]]] = set()
    try:
        for p in state_dir.glob("*.01.p2s.backup"):
            st = p.stat()
            ja_existiam.add((p, (st.st_size, st.st_mtime_ns)))
    except OSError:
        pass
    while not parar.wait(every):
        atual: dict[Path, tuple[int, int]] = {}
        try:
            for p in state_dir.glob("*.01.p2s.backup"):
                if _PCSX2_BACKUP.match(p.name):
                    st = p.stat()
                    atual[p] = (st.st_size, st.st_mtime_ns)
        except OSError:
            continue
        for p, assinatura in atual.items():
            chave = (p, assinatura)
            estaveis[chave] = estaveis.get(chave, 0) + 1 if anterior.get(p) == assinatura else 1
            if estaveis[chave] >= max(3, confirmacoes) and chave not in ja_existiam:
                if girar_historico_pcsx2(p):
                    ja_existiam.add(chave)
        estaveis = {chave: n for chave, n in estaveis.items() if chave[0] in atual and chave[0] in anterior}
        anterior = atual


# ---- Time Machine (2.0 §14): retenção por idade, não só "as 5 últimas" ------------------------------------------
# Um erro percebido dias depois precisa de uma cópia de dias atrás. Fica: as 5 mais novas sempre; além delas, tudo
# das últimas 48 h (até 10), 1 por dia
# na última semana, 1 por semana nas últimas 8 semanas, e as protegidas (/proteger) para sempre. Nunca apaga a única.
RECENTES_H, RECENTES_MAX, DIAS, SEMANAS = 48, 10, 7, 8


def _quando(pasta: Path) -> float:
    try:
        return _datetime_real.strptime(pasta.name[:19], "%Y-%m-%d_%H-%M-%S").replace(tzinfo=timezone.utc).timestamp()
    except ValueError:
        return pasta.stat().st_mtime


def protegida(pasta: Path) -> bool:
    return (pasta / "PROTEGIDA").exists()


def reter(pastas: list[Path], agora: float) -> set[Path]:
    """Quais cópias ficam (as outras podem ser apagadas)."""
    ordenadas = sorted(pastas, key=_quando, reverse=True)
    fica = {x for x in ordenadas if protegida(x)}
    fica.update(ordenadas[:MANTER])  # as 5 mais novas SEMPRE ficam (sem isto, 2 semanas sem jogar = 1 cópia só)
    recentes = [x for x in ordenadas if agora - _quando(x) < RECENTES_H * 3600][:RECENTES_MAX]
    fica.update(recentes)
    dias, semanas = set(), set()
    for x in ordenadas:
        idade = agora - _quando(x)
        d, w = int(idade // 86400), int(idade // (7 * 86400))
        if d < DIAS and d not in dias:
            dias.add(d); fica.add(x)
        elif d >= DIAS and w < SEMANAS and w not in semanas:
            semanas.add(w); fica.add(x)
    if ordenadas:
        fica.add(ordenadas[0])  # a mais nova sempre fica
    return fica


def _limpar(paths: Paths, game_id: str, tambem_manter: set | None = None, agora: float | None = None) -> None:
    import time as _t
    todas = copias(paths, game_id)
    fica = reter(todas, agora or _t.time()) | (tambem_manter or set())
    for velha in todas:
        if velha not in fica:
            shutil.rmtree(velha, ignore_errors=True)


def proteger(paths: Paths, game_id: str, n: int, ligar: bool = True) -> str:
    lista = copias(paths, game_id)
    if not 1 <= n <= len(lista):
        raise ValueError(f"não há a cópia {n} (há {len(lista)})")
    marca = lista[n - 1] / "PROTEGIDA"
    if ligar:
        marca.write_text("protegida pelo dono: nunca é apagada pela limpeza automática\n", "utf-8")
    else:
        marca.unlink(missing_ok=True)
    return f"Cópia {n} ({lista[n - 1].name} UTC) " + ("protegida: nunca será apagada sozinha." if ligar else "sem proteção.")


def historico(paths: Paths, game_id: str) -> list[dict]:
    out = []
    for i, c in enumerate(copias(paths, game_id), 1):
        try:
            n = len(json.loads((c / "copia.json").read_text("utf-8"))["arquivos"])
        except (OSError, ValueError, KeyError):
            n = 0
        out.append({"n": i, "quando": _quando(c), "arquivos": n, "protegida": protegida(c)})
    return out


def guardar(paths: Paths, game_id: str, manter: int = MANTER, listar=_saves, preservar: set | None = None) -> Path | None:
    """Guarda uma cópia se os saves mudaram desde a última. Devolve a pasta criada (ou None)."""
    arqs = listar(game_id)
    if not arqs:
        return None
    assin = _assinatura(arqs)
    antigas = copias(paths, game_id)
    if antigas:
        try:
            if json.loads((antigas[0] / "copia.json").read_text("utf-8"))["assinatura"] == assin:
                return None  # nada mudou desde a última cópia
        except (OSError, ValueError, KeyError):
            pass
    nome = datetime.now(timezone.utc).strftime("%Y-%m-%d_%H-%M-%S")
    dest = _pasta(paths, game_id) / nome
    # Um "voltar" pode guardar o estado atual no mesmo segundo em que a cópia anterior foi criada.
    # Não sobrescreva aquela pasta: mantém o horário legível e acrescenta só um sufixo se necessário.
    serie = 2
    while dest.exists():
        dest = _pasta(paths, game_id) / f"{nome}-{serie}"
        serie += 1
    nome = dest.name
    tmp = dest.with_name(nome + ".parcial")
    shutil.rmtree(tmp, ignore_errors=True)
    for a in arqs:
        alvo = tmp / a["destino"].replace("{EMU}", "emulador").lstrip("/")
        alvo.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(a["origem"], alvo)
        a["copia"] = str(alvo.relative_to(tmp))
    (tmp / "copia.json").write_text(json.dumps({"jogo": game_id, "arquivos": arqs, "assinatura": assin},
                                               ensure_ascii=False, indent=1), "utf-8")
    tmp.replace(dest)  # só vira cópia "de verdade" quando está inteira
    _limpar(paths, game_id, tambem_manter=preservar)
    return dest


def voltar(paths: Paths, game_id: str, n: int = 1, listar=_saves) -> str:
    """Devolve a cópia n. Antes, o estado atual também vira cópia (voltar nunca perde nada)."""
    lista = copias(paths, game_id)
    if not 1 <= n <= len(lista):
        raise ValueError(f"não há a cópia {n} (há {len(lista)})")
    escolhida = lista[n - 1]  # escolhida antes de guardar o atual, que entra como mais nova
    guardar(paths, game_id, manter=MANTER + 1, listar=listar, preservar={escolhida})  # a escolhida não pode sumir
    info = json.loads((escolhida / "copia.json").read_text("utf-8"))
    for a in info["arquivos"]:
        Path(a["origem"]).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(escolhida / a["copia"], a["origem"])
    # `guardar(..., MANTER + 1)` acima abre uma vaga temporária para proteger o save que estava
    # ativo. Voltar para a cópia mais antiga não pode fazê-la ser a sexta removida por engano;
    # conservamos a escolhida e as cópias mais novas até completar o limite normal de cinco.
    _limpar(paths, game_id, tambem_manter={escolhida})  # a escolhida e o estado de antes ficam
    return f"{len(info['arquivos'])} arquivo(s) de save voltaram para a cópia de {escolhida.name} (UTC)"


def main(argv: list[str]) -> int:
    paths = get_paths()
    if len(argv) >= 2 and argv[0] == "lista":
        for i, c in enumerate(copias(paths, argv[1]), 1):
            print(i, c.name)
        return 0
    if len(argv) >= 2 and argv[0] == "voltar":
        print(voltar(paths, argv[1], int(argv[2]) if len(argv) > 2 else 1))
        return 0
    if len(argv) == 1:
        d = guardar(paths, argv[0])
        print(d or "nada mudou desde a última cópia")
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
