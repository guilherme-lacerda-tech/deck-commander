"""Explorador de texturas: joga sozinho (andar, girar a câmera, atacar, pular) com o port nativo gravando as texturas.

Gera um roteiro aleatório mas reprodutível (semente) de movimentos para o ps2run e roda no Deck com PS2_TEX_DUMP ligado.
Cada sessão encontra texturas que a simulação de menu não alcança; o dc.texhd depois aumenta só as novas.

Limite honesto: um jogador aleatório não resolve quebra-cabeças nem avança muito na história. A cobertura do jogo
inteiro vem de (1) várias sessões com sementes diferentes, (2) as sessões do dono, porque o atalho do port grava
as texturas novas enquanto ele joga, e (3) no futuro, extração direta dos arquivos do disco por motor de jogo.

Uso (no PC):  python -m dc.explorador_texturas gow1 --minutos 20 --semente 7 [--extra=--ntsc]
"""
from __future__ import annotations

import argparse
import os
import random
import subprocess
import sys

DECK = os.environ.get("TEXHD_DECK", "deck@deck")
CHAVE = os.path.expanduser(os.environ.get("TEXHD_CHAVE", "~/.ssh/deck_commander_ed25519"))

# Botões típicos de ação em 3ª pessoa no PS2. Jogos diferentes ignoram o que não usam.
ATAQUES = ["square", "triangle", "circle", "square+triangle"]
ABERTURA = ["300:start", "780:cross", "1260:cross", "1740:cross", "2220:cross", "2700:cross", "3180:cross"]


def roteiro(quadros: int, semente: int, inicio: int = 3600) -> list[str]:
    """Argumentos --press/--axis do ps2run para `quadros` quadros (60 por segundo)."""
    rnd = random.Random(semente)
    args: list[str] = []
    for p in ABERTURA:
        f, b = p.split(":")
        args += ["--press", f"{f}:{b}:8"]
    t = inicio
    while t < quadros:
        dur = rnd.randint(40, 150)
        ang = rnd.choice([0, 45, 90, 135, 180, 225, 270, 315])
        import math
        lx = int(0x80 + 0x7F * math.sin(math.radians(ang)))
        ly = int(0x80 - 0x7F * math.cos(math.radians(ang)))
        args += ["--axis", f"{t}:lx:{max(0, min(255, lx))}:{dur}", "--axis", f"{t}:ly:{max(0, min(255, ly))}:{dur}"]
        if rnd.random() < 0.35:  # girar a câmera (stick direito) para ver mais do cenário
            args += ["--axis", f"{t}:rx:{rnd.choice([0x00, 0xFF])}:{rnd.randint(20, 60)}"]
        for k in range(rnd.randint(0, 6)):  # rajada de ataques
            args += ["--press", f"{t + 10 + k * 12}:{rnd.choice(ATAQUES)}:8"]
        if rnd.random() < 0.3:
            args += ["--press", f"{t + dur // 2}:cross:8"]  # pular / confirmar diálogos
        if rnd.random() < 0.08:
            args += ["--press", f"{t + dur - 5}:start:8", "--press", f"{t + dur + 20}:start:8"]  # pausa e volta (telas de menu)
        t += dur + rnd.randint(0, 20)
    return args


def explorar(jogo: str, minutos: int, semente: int, extra: str = "") -> str:
    quadros = minutos * 60 * 60
    args = " ".join(roteiro(quadros, semente))
    seg = minutos * 60 + 30
    # O roteiro tem ~90 KB: vai pela entrada padrão para um arquivo no Deck (a linha de comando do Windows aceita só 32 KB).
    arq = f"/tmp/roteiro-{jogo}-{semente}.txt"
    cmd = (f'cat > {arq}; AUTO_ENV="PS2_TEX_DUMP=/home/deck/native/texdump/{jogo}" '
           f'bash ~/native/auto_simular.sh {jogo} {seg} explora{semente} {extra} $(cat {arq}) | tail -1; '
           f'echo "texturas: $(ls ~/native/texdump/{jogo} | grep -c png)"')
    r = subprocess.run(["ssh", "-o", "ConnectTimeout=20", "-i", CHAVE, DECK, cmd], input=args.encode(),
                       capture_output=True, timeout=seg + 300)
    return r.stdout.decode(errors="replace").strip()


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="explorador_texturas")
    ap.add_argument("jogo")
    ap.add_argument("--minutos", type=int, default=20)
    ap.add_argument("--semente", type=int, default=1)
    ap.add_argument("--extra", default="", help="argumentos extras do ps2run, ex.: --ntsc")
    a = ap.parse_args(argv)
    print(explorar(a.jogo, a.minutos, a.semente, a.extra))
    return 0


if __name__ == "__main__":
    sys.exit(main())
