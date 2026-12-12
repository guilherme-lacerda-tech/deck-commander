"""Conferência dos pacotes HD: 7ª coluna do textures_index.tsv = FNV-1a 64 bits dos bytes RGBA da textura ORIGINAL.

A chave do motor só amostra ~64 pontos da textura, então duas texturas diferentes podem ter a mesma chave. O desenhador
(PCSX2 GS do Deck Commander) recalcula este número da textura real e só troca pelo HD quando bate. Roda sozinho no
'texhd instalar'; o resultado de cada PNG fica guardado (cache) para não recalcular a cada ciclo.
"""
import argparse
import json
import os
from PIL import Image


def rgba_hash(png_path) -> int:
    """FNV-1a 64 bits sobre os bytes RGBA (linha a linha) do PNG; igual a DCEngineKey::RgbaHash no desenhador."""
    im = Image.open(png_path).convert("RGBA")
    h = 0xcbf29ce484222325
    for b in im.tobytes():
        h ^= b
        h = (h * 0x100000001b3) & 0xFFFFFFFFFFFFFFFF
    return h


def marcar(indice_tsv, pasta_orig, cache=None) -> tuple[int, int]:
    """Reescreve o índice com a 7ª coluna onde houver PNG original do mesmo tamanho. Devolve (feitos, sem_original)."""
    memo = {}
    if cache and os.path.exists(cache):
        try:
            memo = json.load(open(cache, encoding="utf-8"))
        except Exception:
            memo = {}
    feitos = sem_original = 0
    with open(indice_tsv, "r", encoding="utf-8") as f:
        lines = f.readlines()
    with open(indice_tsv, "w", encoding="utf-8") as f:
        for line in lines:
            if line.startswith("#"):
                f.write(line)
                continue
            parts = line.rstrip("\r\n").split("\t")
            if len(parts) < 6:
                f.write(line)
                continue
            parts = parts[:6]  # a conferência antiga é sempre refeita
            _, width, height, _, _, rel_path = parts
            orig = os.path.join(pasta_orig, rel_path)
            valor = None
            if os.path.exists(orig):
                st = os.stat(orig)
                marca = f"{st.st_size}:{int(st.st_mtime)}:{width}x{height}"
                if rel_path in memo and memo[rel_path][0] == marca:
                    valor = memo[rel_path][1]
                else:
                    with Image.open(orig) as im:
                        tamanho_ok = im.size == (int(width), int(height))
                    valor = format(rgba_hash(orig), "016x") if tamanho_ok else ""
                    memo[rel_path] = [marca, valor]
            if valor:
                parts.append(valor)
                feitos += 1
            else:
                sem_original += 1
            f.write("\t".join(parts) + "\n")
    if cache:
        json.dump(memo, open(cache, "w", encoding="utf-8"))
    return feitos, sem_original


def main():
    parser = argparse.ArgumentParser(description="Acrescenta a conferência (7ª coluna) ao textures_index.tsv de um pacote HD.")
    parser.add_argument("indice", help="textures_index.tsv do pacote")
    parser.add_argument("pasta_orig", help="pasta com os PNGs originais (mesmos nomes)")
    parser.add_argument("--cache", help="arquivo json para guardar os resultados")
    args = parser.parse_args()
    feitos, sem_original = marcar(args.indice, args.pasta_orig, args.cache)
    print(f"Feitos: {feitos}")
    print(f"Sem original: {sem_original}")


if __name__ == "__main__":
    main()
