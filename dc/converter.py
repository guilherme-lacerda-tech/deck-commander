"""Conversão automática para o formato que o emulador do Deck lê (pedido do dono, 29/11/2026: "deixe isso automático
pro projeto como um todo; quando eu for selecionar na biblioteca não pode dar pau").

Hoje: Switch 2 em .nup (pacote) -> dump solto (base/exefs/main, updates/, dlc/), que é o que o Lichii abre e o que a
biblioteca do Steam reconhece. A ferramenta é a do PRÓPRIO Lichii (`eden-cli --unpack-nup`, oficial, a mesma build do
emulador): o AppImage é extraído uma vez para ~/.local/share/deck-commander/lichii-cli/<build>/ e reaproveitado.

Regras: nunca com jogo aberto; confere espaço antes (o dump tem o tamanho do pacote); confere o resultado
(base/exefs/main) antes de mexer no original; o original vai para a quarentena do Deck Commander (dá para voltar), não
é apagado; a ferramenta roda com configuração própria (não mexe nos ajustes do seu Lichii); uma conversão por vez.
Para acrescentar outro formato: uma entrada em REGRAS.
"""
from __future__ import annotations

import os
import shutil
import struct
import subprocess
import time
from pathlib import Path

try:
    from .arquivo_json import gravar, ler
except Exception:  # standalone
    def gravar(path, data):
        raise RuntimeError("arquivo_json indisponível")

    def ler(path, padrao=None):
        return padrao if padrao is not None else {}

APPIMAGE = Path.home() / "Emulation/Lichii/lichii-linux-x86_64-pgo.AppImage"
# console -> (extensão do pacote, função que converte). A pasta de destino é a pasta do próprio pacote.
REGRAS = {"switch2": (".nup",)}
FOLGA = 5 * 10**9


def converter_gtf_para_dds(origem, destino, texture_id=None):
    """GTF PS3 DXT1 -> DDS válido; payload idêntico, origem só leitura.

    Sem texture_id, converte a primeira textura; com texture_id, só a
    textura com aquele ID. Ignora campos não utilizados do cabeçalho/entrada.
    """
    src = Path(origem)
    dst = Path(destino)

    with open(src, "rb") as f:
        header = f.read(12)
        if len(header) != 12:
            raise ValueError("GTF truncado")
        _ver, _declared, count = struct.unpack(">III", header)
        if count < 1 or count > 1024:
            raise ValueError("GTF inválido/sem texturas")

        selected = None
        for i in range(count):
            entry = f.read(36)
            if len(entry) != 36:
                raise ValueError("GTF truncado")
            (ident, offset, size, fmt, _mips, _dim, _cube, _remap, w, h,
             _depth, _loc, _pad, _pitch, _rsx) = struct.unpack(">IIIBBBBIHHHBBII", entry)

            if texture_id is None:
                if i == 0:
                    selected = (offset, size, fmt, w, h)
            elif ident == texture_id:
                selected = (offset, size, fmt, w, h)
                break

        if selected is None:
            raise ValueError("textura não encontrada")

        offset, size, fmt, w, h = selected
        if (fmt & ~0x20) != 0x86:
            raise ValueError("formato não DXT1")
        if w <= 0 or h <= 0 or size <= 0:
            raise ValueError("dimensões/tamanho inválidos")

        f.seek(offset)
        payload = f.read(size)
        if len(payload) != size:
            raise ValueError("payload truncado")

    fourcc = struct.unpack("<I", b"DXT1")[0]
    linear_size = ((w + 3) // 4) * ((h + 3) // 4) * 8
    flags = 0x1007 | 0x80000
    dds_header = b"DDS " + struct.pack(
        "<31I", 124, flags, h, w, linear_size, 0, 1,
        *([0] * 11), 32, 4, fourcc, 0, 0, 0, 0, 0, 0x1000, 0, 0, 0, 0,
    )

    with open(dst, "xb") as out:
        out.write(dds_header + payload)


def _estado(paths) -> Path:
    return paths.data / "conversoes.json"


def ferramenta(paths, appimage: Path = APPIMAGE, run=subprocess.run) -> Path | None:
    """eden-cli do Lichii, extraído do AppImage (de novo só quando o AppImage muda)."""
    if not appimage.is_file():
        return None
    marca = f"{appimage.stat().st_size}-{int(appimage.stat().st_mtime)}"
    base = paths.data / "lichii-cli" / marca
    cli = base / "squashfs-root/usr/bin/eden-cli"
    if cli.is_file():
        return cli
    shutil.rmtree(paths.data / "lichii-cli", ignore_errors=True)  # build antiga
    base.mkdir(parents=True)
    r = run([str(appimage), "--appimage-extract"], cwd=base, capture_output=True, timeout=600)
    return cli if r.returncode == 0 and cli.is_file() else None


def pendentes(raizes: list[Path]) -> list[tuple[str, Path]]:
    out = []
    for raiz in raizes:
        for console, exts in REGRAS.items():
            pasta = raiz / console
            if not pasta.is_dir():
                continue
            for ext in exts:
                for f in sorted(pasta.rglob("*" + ext)):
                    if f.is_file() and not f.name.endswith(".parcial"):
                        out.append((console, f))
    return out


def converter_nup(paths, nup: Path, cli: Path, run=subprocess.run) -> str:
    destino = nup.parent if nup.parent.name != "switch2" else nup.parent / nup.stem.split(" [")[0]
    if (destino / "base/exefs/main").is_file():
        raise RuntimeError("já existe um dump nesta pasta; não sobrescrevo")
    livre = shutil.disk_usage(nup.parent).free
    if livre < nup.stat().st_size + FOLGA:
        raise RuntimeError(f"sem espaço: precisa de {(nup.stat().st_size + FOLGA) / 1e9:.0f} GB livres")
    tmp = destino.parent / (destino.name + ".convertendo")
    shutil.rmtree(tmp, ignore_errors=True)
    raiz = cli.parents[2]
    env = dict(os.environ, LD_LIBRARY_PATH=f"{raiz}/usr/lib", XDG_CONFIG_HOME=str(paths.data / "lichii-cli/config"),
               XDG_DATA_HOME=str(paths.data / "lichii-cli/dados"))
    r = run([str(cli), "--unpack-nup", str(nup), str(tmp)], capture_output=True, text=True, timeout=6 * 3600, env=env)
    if r.returncode != 0 or not (tmp / "base/exefs/main").is_file():
        shutil.rmtree(tmp, ignore_errors=True)
        raise RuntimeError("o Lichii não conseguiu extrair: " + ((r.stderr or r.stdout) or "").strip()[-200:])
    destino.mkdir(parents=True, exist_ok=True)
    for item in tmp.iterdir():
        os.replace(item, destino / item.name)
    tmp.rmdir()
    from .quarantine import quarantine
    q = quarantine(nup, paths.quarantine, "convertido para dump (formato do Lichii)")
    return f"{destino.name}: convertido para o formato do Lichii (original guardado na quarentena: {q.name})"


def rodar(paths, raizes: list[Path] | None = None, jogo_aberto=None, run=subprocess.run, cli: Path | None = None) -> list[str]:
    """Converte o que estiver pendente. Devolve avisos (para o Telegram). Seguro para chamar a toda hora."""
    from .ops import game_running
    if (jogo_aberto or game_running)():
        return []
    if raizes is None:
        from .syncer import rom_roots
        raizes = rom_roots()
    pend = pendentes(raizes)
    if not pend:
        return []
    trava = _travar(paths)
    if trava is None:  # outra conversão rodando (bot + pedido manual): falha real 29/11/2026, uma apagava a da outra
        return []
    try:
        return _rodar(paths, pend, run, cli)
    finally:
        trava.close()


def _travar(paths):
    """Uma conversão por vez entre processos (flock). None se já há outra rodando."""
    f = open(paths.state / "converter.lock", "a+")  # noqa: SIM115 — fica aberto enquanto converte
    try:
        import fcntl
        fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except ImportError:  # Windows (testes no PC): sem flock
        pass
    except OSError:
        f.close()
        return None
    return f


def _rodar(paths, pend, run, cli) -> list[str]:
    est = ler(_estado(paths), {})
    avisos = []
    for console, f in pend:
        chave = str(f)
        if est.get(chave, {}).get("erro") and time.time() - est[chave].get("em", 0) < 86400:
            continue  # falhou há pouco: tenta de novo amanhã, sem repetir o aviso
        ferr = cli or ferramenta(paths, run=run)
        if not ferr:
            est[chave] = {"erro": "Lichii (AppImage) não encontrado", "em": time.time()}
            continue
        try:
            avisos.append("🎮 " + converter_nup(paths, f, ferr, run=run))
            est.pop(chave, None)
        except Exception as e:  # noqa: BLE001 — um jogo que falha não para os outros
            est[chave] = {"erro": str(e)[:300], "em": time.time()}
            avisos.append(f"Não consegui converter {f.name}: {e}")
    gravar(_estado(paths), est)
    if any(a.startswith("🎮") for a in avisos):
        try:
            from .receber import _biblioteca
            avisos.append(_biblioteca())
        except Exception:  # noqa: BLE001, S110 — o /sync põe na biblioteca depois
            pass
    return avisos


def main(argv: list[str]) -> int:
    from .paths import get_paths
    for a in rodar(get_paths().ensure()):
        print(a)
    return 0


if __name__ == "__main__":
    import sys
    raise SystemExit(main(sys.argv[1:]))
