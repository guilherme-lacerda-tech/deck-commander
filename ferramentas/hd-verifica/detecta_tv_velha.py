"""Procura quadros com cara de "TV velha" (linhas alternadas / chiado) numa sequência de fotos PPM do tocador.

Mede em cada foto:
  pente = média|linha y - linha y+1| - média|linha y - linha y+2|  (alto quando linhas vizinhas brigam: entrelaçado/campo errado)
  salto = diferença média para a foto anterior (picos isolados = quadro estragado no meio da cena)
Uso: python3 detecta_tv_velha.py <pasta> [prefixo]   (roda no dcbuild, que tem numpy)
"""
import glob, os, re, sys
import numpy as np


def ler(p):
    b = open(p, "rb").read(); cab, resto = b.split(b"\n", 1); f = cab.split()
    w, h = int(f[1]), int(f[2])
    return np.frombuffer(resto[: w * h * 3], np.uint8).reshape(h, w, 3).astype(np.float32).mean(axis=2)


def main():
    pasta = sys.argv[1]; pre = sys.argv[2] if len(sys.argv) > 2 else ""
    fs = sorted(glob.glob(os.path.join(pasta, pre + "*.ppm")), key=lambda f: int(re.findall(r"_(\d+)\.ppm$", f)[0]))
    linhas, ant = [], None
    for f in fs:
        g = ler(f)
        d1 = np.abs(g[1:] - g[:-1]).mean(); d2 = np.abs(g[2:] - g[:-2]).mean()
        pente = float(d1 - d2)
        salto = float(np.abs(g - ant).mean()) if ant is not None else 0.0
        ant = g
        linhas.append((int(re.findall(r"_(\d+)\.ppm$", f)[0]), pente, salto))
    pentes = np.array([l[1] for l in linhas]); saltos = np.array([l[2] for l in linhas])
    mp, sp = float(np.median(pentes)), float(np.std(pentes)) or 1.0
    print(f"{len(linhas)} fotos; pente mediano {mp:.2f}")
    print("maiores pentes (vsync, pente, salto):")
    for l in sorted(linhas, key=lambda l: -l[1])[:12]: print(f"  {l[0]:6d} {l[1]:6.2f} {l[2]:6.2f}")
    print("saltos isolados (maior que os dois vizinhos x3):")
    for i in range(1, len(linhas) - 1):
        if saltos[i] > 3 * max(saltos[i - 1], 1) and saltos[i + 1] > 3 * max(saltos[i - 1], 1) * 0.5:
            print(f"  {linhas[i][0]:6d} salto {saltos[i]:.1f} (antes {saltos[i-1]:.1f}, depois {saltos[i+1]:.1f})")


if __name__ == "__main__":
    main()
