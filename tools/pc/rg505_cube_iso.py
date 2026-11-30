"""GameCube no RG505: .7z (o Dolphin do Android não abre) -> .iso, um jogo por vez, sem apagar nada.

Para cada .7z em <SD>/CUBE: traz para o PC, extrai com o 7-Zip, confere o .iso, devolve para CUBE, confere o tamanho
no RG505 e só então move o .7z para <SD>/CUBE_7z_originais (fora da pasta que o Daijishō lê). Usa o cabo USB se o
RG505 estiver nele (bem mais rápido), senão o ADB pelo Tailscale. Pode ser interrompido e rodado de novo: continua.
Uso: python tools/pc/rg505_cube_iso.py
"""
from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

SD = "/storage/7629-D7E8"
SEVEN = r"C:\Program Files\7-Zip\7z.exe"


def dispositivo() -> str:
    linhas = subprocess.run(["adb", "devices"], capture_output=True, text=True).stdout.splitlines()
    usb = [ln.split()[0] for ln in linhas if ln.endswith("\tdevice") and ln.startswith("RG505")]
    import os
    return usb[0] if usb else os.environ.get("RG505_ADB", "")  # endereço real fora do repositório (auditoria A-03)


def q(s: str) -> str:
    """Aspas para o shell do Android, inclusive nome com apóstrofo (falha real 29/11: "Luigi's Mansion")."""
    return "'" + s.replace("'", "'\"'\"'") + "'"


def adb(d, *a, timeout=36000):
    r = subprocess.run(["adb", "-s", d, *a], capture_output=True, text=True, encoding="utf-8", errors="replace",
                       timeout=timeout)
    if r.returncode != 0:
        raise RuntimeError((r.stderr or r.stdout).strip()[-300:])
    return r.stdout


def main() -> int:
    d = dispositivo()
    print("RG505 por", "cabo USB" if not d.startswith("100.") else "Tailscale (lento)", flush=True)
    adb(d, "shell", f"mkdir -p {SD}/CUBE_7z_originais")
    arquivos = [ln.strip() for ln in adb(d, "shell", f"ls {SD}/CUBE/").splitlines() if ln.strip().endswith(".7z")]
    print(len(arquivos), "jogo(s) em .7z", flush=True)
    for nome in arquivos:
        with tempfile.TemporaryDirectory(prefix="dc-cube-", dir="D:/") as tmp:
            local = Path(tmp) / nome
            print("trazendo", nome, flush=True)
            adb(d, "pull", f"{SD}/CUBE/{nome}", str(local))
            r = subprocess.run([SEVEN, "x", "-y", f"-o{tmp}\\x", str(local)], capture_output=True, text=True)
            isos = [p for p in (Path(tmp) / "x").rglob("*") if p.suffix.lower() in (".iso", ".gcm", ".rvz", ".ciso")]
            if r.returncode != 0 or len(isos) != 1:
                print("  ERRO ao extrair (fica como está):", r.stderr.strip()[-200:] or isos, flush=True)
                continue
            iso = isos[0]
            destino = f"{SD}/CUBE/{iso.name}"
            print("  devolvendo", iso.name, f"({iso.stat().st_size / 1e9:.2f} GB)", flush=True)
            adb(d, "push", str(iso), destino)
            remoto = adb(d, "shell", f"stat -c %s {q(destino)}").strip()
            if remoto != str(iso.stat().st_size):
                print("  ERRO: tamanho no RG505 não bate; o .7z fica onde está", flush=True)
                continue
            adb(d, "shell", f"mv {q(SD + '/CUBE/' + nome)} {q(SD + '/CUBE_7z_originais/' + nome)}")
            print("  pronto", flush=True)
    print("fim", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
