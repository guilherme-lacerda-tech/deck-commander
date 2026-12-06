"""Acha e bloqueia sozinho as texturas HD que estragam a imagem no desenhador do PCSX2 (roda no Deck).

Como funciona: toca um trecho gravado do jogo (dump do PS2_GS_DUMP) três vezes por grupo — sem HD e com partes do
pacote — e compara uma região da tela que não deve mudar com o HD (ex.: o HUD). Divide os grupos ao meio até achar cada
culpada. As culpadas saem de textures_index.tsv e vão para textures_index.bloqueadas.tsv (nada é apagado).

Exemplo (GoW1, barra de vida estragava):
  python3 bloqueia_trocas_ruins.py --pacote ~/native/ps2-auto/games/gow1/tex_hd --dump ~/native/dumps/gow1.gsraw \
      --quadro 6000 --regiao 140,40,560,140
"""
import argparse, os, shutil, subprocess

H = os.path.expanduser("~")
LIB = H + "/native/ext/pcsx2gs/linux/build/pgs_replay"


def ppm(p):
    b = open(p, "rb").read(); cab, resto = b.split(b"\n", 1); f = cab.split()
    return int(f[1]), int(f[2]), resto


def tocar(pasta, dump, quadro, saida):
    if os.path.exists(f"{saida}_{quadro}.ppm"): os.remove(f"{saida}_{quadro}.ppm")
    env = f"PGS_TEX={pasta} " if pasta else ""
    subprocess.run(["distrobox", "enter", "dcbuild", "--", "bash", "-lc",
                    f"{env}PGS_SNAP={saida} timeout 300 {LIB} {dump} 2 {quadro} {quadro} >/dev/null 2>&1"],
                   env=dict(os.environ, DISPLAY=os.environ.get("DISPLAY", ":0"), XDG_RUNTIME_DIR="/run/user/1000"))
    return ppm(f"{saida}_{quadro}.ppm")


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--pacote", required=True); a.add_argument("--dump", required=True)
    a.add_argument("--quadro", type=int, required=True); a.add_argument("--regiao", required=True)
    a.add_argument("--limiar", type=int, default=3000, help="diferença somada na região que conta como estrago")
    a.add_argument("--rodadas", type=int, default=6)
    a.add_argument("--so-usadas", help="arquivo com nomes de PNG trocados no trecho (PS2_PCSX2GS_TEX_LOG); acelera")
    o = a.parse_args()
    x0, y0, x1, y1 = map(int, o.regiao.split(","))
    idx = os.path.join(o.pacote, "textures_index.tsv")
    linhas = [l for l in open(idx) if not l.startswith("#")]
    if o.so_usadas:
        usadas = {l.strip().split("/")[-1] for l in open(o.so_usadas) if l.strip()}
        cand = [l for l in linhas if l.rstrip("\n").split("\t")[5] in usadas]
    else:
        cand = linhas
    w, h, ref = tocar(None, o.dump, o.quadro, "/tmp/hdv_ref")
    tmp = "/tmp/hdv_pacote"

    def estraga(sub):
        shutil.rmtree(tmp, ignore_errors=True); os.makedirs(tmp)
        with open(tmp + "/textures_index.tsv", "w") as f:
            for l in sub:
                f.write(l); r = l.rstrip("\n").split("\t")[5]
                if not os.path.exists(f"{tmp}/{r}"): os.symlink(os.path.join(o.pacote, r), f"{tmp}/{r}")
        _, _, img = tocar(tmp, o.dump, o.quadro, "/tmp/hdv")
        d = 0
        for y in range(y0, y1):
            i0 = (y * w + x0) * 3
            for i in range(i0, i0 + (x1 - x0) * 3): d += abs(img[i] - ref[i])
        print(f"  {len(sub)} texturas: diferença {d}", flush=True)
        return d > o.limiar

    def acha(sub):
        if not estraga(sub): return []
        if len(sub) == 1: return sub
        m = len(sub) // 2
        return acha(sub[:m]) + acha(sub[m:])

    # Rodadas: algumas trocas só estragam em conjunto com outras; repete até a região ficar limpa com o pacote inteiro.
    bloqueadas = []
    for rodada in range(1, o.rodadas + 1):
        print(f"rodada {rodada}: {len(cand)} candidatas", flush=True)
        if not estraga(cand):
            print("região limpa com todas as trocas restantes", flush=True)
            break
        ruins = acha(cand)
        if not ruins:  # só estraga com o conjunto todo: tira a metade que mais pesa e tenta de novo
            m = len(cand) // 2
            ruins = cand[:m] if estraga(cand[:m]) else cand[m:]
        bloqueadas += ruins
        chaves = {l.split(chr(9))[0] for l in ruins}
        cand = [l for l in cand if l.split(chr(9))[0] not in chaves]
        with open(os.path.join(o.pacote, "textures_index.bloqueadas.tsv"), "a") as f:
            for l in ruins: f.write(l)
        todas = open(idx).readlines()
        with open(idx, "w") as f:
            for l in todas:
                if l.startswith("#") or l.split(chr(9))[0] not in chaves: f.write(l)
        print("BLOQUEADAS:", " ".join(l.rstrip(chr(10)).split(chr(9))[5] for l in ruins), flush=True)
    print(f"FIM: {len(bloqueadas)} bloqueadas, {len(cand)} trocas mantidas", flush=True)


if __name__ == "__main__":
    main()
