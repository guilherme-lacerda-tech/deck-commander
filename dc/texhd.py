"""Texturas HD automáticas para os ports nativos de PS2 (ps2-native-recomp).

Linha de produção, sem trabalho manual:
  1. coletar   — traz do Deck as texturas que o port gravou (PS2_TEX_DUMP) enquanto o jogo rodava
                 (simulação noturna ou o dono jogando: o atalho grava as texturas novas sozinho).
  2. aumentar  — aumenta cada textura nova com IA (Real-ESRGAN ncnn/Vulkan, roda na placa de vídeo).
                 Só processa o que ainda não foi feito (cache por nome = chave de conteúdo da textura).
  3. instalar  — monta o pacote (textures_index.tsv original + PNGs HD com o mesmo nome) e envia ao Deck
                 em games/<jogo>/tex_hd; o atalho liga PS2_TEX_OVERRIDE_DIR para essa pasta.
  4. tudo      — 1+2+3 e relatório.

Como o port decide usar a textura HD (runtime/src/gs/gpu/gpu.cpp, resolve_tex_override):
  - o índice guarda tamanho e data originais de cada PNG; arquivo com tamanho diferente = "modificado" → usado;
  - o PNG HD precisa ter exatamente 2x, 4x ou 8x a largura/altura original.
  - a memória de texturas HD na placa é 112 MB (kDecodedOverrideWords); se estourar, o port recarrega do disco
    (engasgo). Por isso o padrão é 2x; 4x só depois de medir.

Uso (no PC):  python -m dc.texhd tudo gow1 [--escala 2] [--modelo realesrgan-x4plus]
              python -m dc.texhd estado
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

RAIZ = Path(os.environ.get("TEXHD_RAIZ", r"D:/DeckCommander/texhd"))
ESRGAN = Path(os.environ.get("TEXHD_ESRGAN", r"D:/DeckCommander/ferramentas/realesrgan-win/realesrgan-ncnn-vulkan.exe"))
DECK = os.environ.get("TEXHD_DECK", "deck@deck")  # endereço real vem do ambiente; nunca gravar IP no repositório
CHAVE = os.path.expanduser(os.environ.get("TEXHD_CHAVE", "~/.ssh/deck_commander_ed25519"))
DUMP_DECK = "native/texdump"          # relativo ao home do Deck
PORT_DECK = "native/ps2-auto/games"   # games/<jogo>/tex_hd
MIN_LADO_IA = 16                      # menores que isso: ampliação simples (a IA inventa chiado em texturas minúsculas)
# Escolhido por comparação lado a lado em texturas do GoW1 (05/12/2026): Siax preserva grão e detalhe; x4plus alisa demais
# (rosto "de cera"); Nomos8kSC fica no meio; RealESRGAN_General_x4_v3 sai corrompido neste binário ncnn (não usar).
MODELO_PADRAO = "4x_NMKD-Siax_200k"
MODELOS = ["4x_NMKD-Siax_200k", "4xNomos8kSC", "realesrgan-x4plus", "4xLSDIRCompactC3", "realesrgan-x4plus-anime"]


def _ssh(cmd: str, timeout: int = 600) -> subprocess.CompletedProcess:
    return subprocess.run(["ssh", "-o", "ConnectTimeout=20", "-i", CHAVE, DECK, cmd],
                          capture_output=True, timeout=timeout)


def pastas(jogo: str) -> dict:
    base = RAIZ / jogo
    p = {"orig": base / "orig", "hd": base / "hd", "pacote": base / "pacote", "relatorio": base / "relatorio.json"}
    for k in ("orig", "hd", "pacote"):
        p[k].mkdir(parents=True, exist_ok=True)
    return p


# ---------- 1. coletar ----------
def coletar(jogo: str) -> int:
    """Traz só os arquivos novos (tar pelo ssh; o Windows não tem rsync)."""
    p = pastas(jogo)
    tem = {f.name for f in p["orig"].glob("*.png")}
    r = _ssh(f"cd ~/{DUMP_DECK}/{jogo} 2>/dev/null && ls", timeout=120)
    no_deck = [n for n in r.stdout.decode(errors="replace").split() if n.endswith(".png")]
    novos = [n for n in no_deck if n not in tem]
    lista = novos + ["textures_index.tsv"]
    # Lista pela entrada padrão (com milhares de nomes a linha de comando do Windows estoura em 32 KB).
    for i in range(0, len(lista), 3000):
        parte = chr(10).join(lista[i:i + 3000]).encode()
        tar = subprocess.run(["ssh", "-i", CHAVE, DECK, f"cd ~/{DUMP_DECK}/{jogo} && tar cf - -T -"],
                             input=parte, capture_output=True, timeout=3600)
        subprocess.run(["tar", "xf", "-", "-C", str(p["orig"])], input=tar.stdout, check=True)
    return len(novos)


# ---------- 2. aumentar ----------
def _escala_simples(src: Path, dst: Path, escala: int) -> None:
    from PIL import Image
    im = Image.open(src)
    im.resize((im.width * escala, im.height * escala), Image.NEAREST).save(dst)


def _juntar(orig, hd, escala: int):
    """Saída 4x da IA -> textura final na escala pedida.

    A cor é reduzida SEM o alfa: a IA também refaz o alfa (chega a 0 em pontos soltos) e o redimensionamento do PIL em
    RGBA pesa a cor pelo alfa, o que abria pontos pretos no chão do SotC. O alfa vem sempre da original.
    """
    from PIL import Image
    alvo = (orig.width * escala, orig.height * escala)
    cor = hd.convert("L" if orig.mode == "L" else "RGB")
    if cor.size != alvo:
        cor = cor.resize(alvo, Image.LANCZOS)
    if "A" in orig.getbands():  # sem meio-tons inventados em recortes
        cor.putalpha(orig.getchannel("A").resize(alvo, Image.BICUBIC))
    return cor


def aumentar(jogo: str, escala: int = 2, modelo: str = MODELO_PADRAO) -> dict:
    """Aumenta as texturas novas. A IA trabalha em 4x; depois reduz para a escala pedida (melhor que pedir 2x direto)."""
    from PIL import Image
    p = pastas(jogo)
    feitos = {f.name for f in p["hd"].glob("*.png")}
    pend = [f for f in sorted(p["orig"].glob("*.png")) if f.name not in feitos]
    est = {"pendentes": len(pend), "ia": 0, "simples": 0, "falhas": 0}
    if not pend:
        return est
    with tempfile.TemporaryDirectory() as tmp:
        ent, sai = Path(tmp) / "in", Path(tmp) / "out"
        ent.mkdir(); sai.mkdir()
        for f in pend:
            with Image.open(f) as im:
                pequeno = min(im.size) < MIN_LADO_IA
            if pequeno:
                _escala_simples(f, p["hd"] / f.name, escala); est["simples"] += 1
            else:
                shutil.copy2(f, ent / f.name)
        if any(ent.iterdir()):
            cmd = [str(ESRGAN), "-i", str(ent), "-o", str(sai), "-n", modelo, "-s", "4", "-f", "png"]
            r = subprocess.run(cmd, capture_output=True, cwd=ESRGAN.parent, timeout=6 * 3600)
            for f in ent.iterdir():
                o = sai / f.name
                try:
                    with Image.open(f) as orig, Image.open(o) as hd:
                        _juntar(orig, hd, escala).save(p["hd"] / f.name)
                    est["ia"] += 1
                except Exception:
                    _escala_simples(f, p["hd"] / f.name, escala); est["falhas"] += 1
            if r.returncode != 0:
                est["erro_ia"] = r.stderr.decode(errors="replace")[-400:]
    return est


# ---------- 2b. checar ----------
LADO_MIN_IA_SEGURO = 16  # abaixo disso a IA inventa chiado (barra de vida do GoW1): ampliação simples


def checar_hd(pasta_orig: Path, pasta_hd: Path, limiar: float = 12.0) -> dict:
    """Reduz cada HD ao tamanho original e compara com a original. Se não bate:
    - textura pequena (lado < 16) ou que a IA já refez uma vez: ampliação simples (Lanczos);
    - senão o HD vai para <hd>/../hd_rejeitadas (nada é apagado) e o próximo 'aumentar' refaz pela IA.

    Achado de 06/12/2026: a maioria dos HD do pacote não correspondia mais à original de mesmo nome (a original mudou
    depois do HD, e 'aumentar' não refaz HD existente) e a IA corrompe texturas muito pequenas. Erro = diferença média
    de cor (pesada pelo alfa original) + metade da diferença de alfa, em 0..255. Cache em .checagem.json.
    """
    import json
    import numpy as np
    from PIL import Image
    cache_arq = pasta_hd / ".checagem.json"
    rejeitadas = pasta_hd.parent / "hd_rejeitadas"
    try:
        cache = json.loads(cache_arq.read_text(encoding="utf-8"))
    except Exception:
        cache = {}
    tentativas = cache.setdefault("_tentativas", {})
    conferidas, refeitas, para_ia = 0, [], 0
    for fo in sorted(pasta_orig.glob("*.png")):
        fh = pasta_hd / fo.name
        if not fh.exists():
            continue
        marca = f"{fo.stat().st_size}:{int(fo.stat().st_mtime)}:{fh.stat().st_size}:{int(fh.stat().st_mtime)}"
        if cache.get(fo.name) == marca:
            continue
        conferidas += 1
        with Image.open(fo) as io_, Image.open(fh) as ih:
            o = io_.convert("RGBA"); h = ih.convert("RGBA")
        on = np.asarray(o, dtype=np.float32)
        rn = np.asarray(h.resize(o.size, Image.BOX), dtype=np.float32)
        w = on[..., 3] / 255.0
        erro = float((w * np.abs(rn[..., :3] - on[..., :3]).mean(axis=2)).sum() / max(float(w.sum()), 1.0))
        erro += float(np.abs(rn[..., 3] - on[..., 3]).mean()) * 0.5
        if erro > limiar:
            if min(o.size) < LADO_MIN_IA_SEGURO or tentativas.get(fo.name, 0) >= 1:
                o.resize(h.size, Image.LANCZOS).save(fh)
                refeitas.append((round(erro, 1), fo.name))
            else:
                rejeitadas.mkdir(exist_ok=True)
                shutil.move(str(fh), str(rejeitadas / fo.name))  # 'aumentar' refaz pela IA no próximo ciclo
                tentativas[fo.name] = tentativas.get(fo.name, 0) + 1
                para_ia += 1
                continue
        cache[fo.name] = f"{fo.stat().st_size}:{int(fo.stat().st_mtime)}:{fh.stat().st_size}:{int(fh.stat().st_mtime)}"
    cache_arq.write_text(json.dumps(cache), encoding="utf-8")
    refeitas.sort(reverse=True)
    return {"conferidas": conferidas, "simples": len(refeitas), "para_ia": para_ia, "piores": refeitas[:10]}


# ---------- 2c. sombra pontilhada ----------
def sombra_suave(orig, hd):
    """Troca a sombra PONTILHADA do PS2 (preto e transparente alternados, que a TV misturava) por sombra translúcida.

    No HD o pontilhado vira riscos pretos duros (espada da vida do GoW1, 06/12/2026). Recebe imagens PIL e devolve o HD
    corrigido, ou None quando a textura não tem pontilhado (contorno preto simples de 1 pixel não conta).
    """
    import numpy as np
    from PIL import Image
    if "A" not in orig.getbands():
        return None
    o = np.asarray(orig.convert("RGBA"))
    preto = (o[..., 3] >= 96) & (o[..., :3].max(axis=2) < 24)
    vazio = o[..., 3] < 16

    # Só arte 2D recortada com sombra em volta: bastante fundo transparente e a borda do recorte quase toda preta.
    # (Pele/cabelo de personagem quase não tem fundo; folha de árvore tem borda colorida; grade tem preto maciço.)
    c = np.pad(vazio, 1)
    na_borda = c[:-2, 1:-1] | c[2:, 1:-1] | c[1:-1, :-2] | c[1:-1, 2:]
    cheio = preto[1:, 1:] & preto[1:, :-1] & preto[:-1, 1:] & preto[:-1, :-1]  # blocos 2x2 pretos
    q = np.pad(cheio, 1)
    macico = q[1:, 1:] | q[1:, :-1] | q[:-1, 1:] | q[:-1, :-1]
    if (vazio.mean() < 0.2 or (preto & na_borda).sum() <= ((o[..., 3] >= 96) & ~preto & na_borda).sum()
            or (preto & ~macico).sum() < 0.25 * preto.sum()):
        return None

    def soma(m, raio):
        n = 2 * raio + 1
        q = np.pad(m.astype(np.float32), raio)
        q = np.pad(q.cumsum(0).cumsum(1), ((1, 0), (1, 0)))
        return q[n:, n:] - q[:-n, n:] - q[n:, :-n] + q[:-n, :-n]

    troca = np.zeros(preto.shape, np.float32)  # trocas preto<->vazio entre vizinhos
    for eixo in (0, 1):
        a, b = [slice(None)] * 2, [slice(None)] * 2
        a[eixo], b[eixo] = slice(0, -1), slice(1, None)
        t = (preto[tuple(a)] & vazio[tuple(b)]) | (vazio[tuple(a)] & preto[tuple(b)])
        troca[tuple(a)] += t
    # numa janela 5x5, um contorno simples dá ~10 trocas; pontilhado (linhas ou xadrez de 1 pixel) dá 20 a 40
    zona = (soma(troca, 2) >= 14) & (soma(preto, 2) >= 5) & (soma(vazio, 2) >= 5)
    zona = (soma(zona, 1) > 0) & (preto | vazio)
    if int((zona & preto).sum()) < 24:
        return None
    alfa = soma(preto & zona, 1) / np.maximum(soma(zona, 1), 1.0)  # fração de preto ao redor = opacidade da sombra
    alfa = Image.fromarray((np.clip(alfa, 0, 1) * 255 * zona).astype(np.uint8)).resize(hd.size, Image.BILINEAR)
    marca = Image.fromarray(zona.astype(np.uint8) * 255).resize(hd.size, Image.NEAREST)
    h = np.asarray(hd.convert("RGBA")).copy()
    m = np.asarray(marca) > 0
    h[m, :3] = 0
    h[m, 3] = np.asarray(alfa)[m]
    return Image.fromarray(h)


def _para_pacote(orig: Path, hd: Path, destino: Path) -> bool:
    """Copia o HD para o pacote (com a sombra suavizada quando há pontilhado). Devolve True se o arquivo mudou."""
    import io
    from PIL import Image
    dados = None
    if orig.exists():
        with Image.open(orig) as o, Image.open(hd) as h:
            novo = sombra_suave(o, h)
        if novo is not None:
            buf = io.BytesIO(); novo.save(buf, "PNG"); dados = buf.getvalue()
    if dados is None:
        dados = hd.read_bytes()
    mudou = not destino.exists() or destino.read_bytes() != dados
    if mudou:
        destino.write_bytes(dados)
    # Textura com lado que não é potência de 2 (HUD): o GS do PCSX2 estica o PNG sobre a textura declarada inteira, então
    # ele precisa de uma versão preenchida até a potência de 2 (<nome>.pot.png).
    if orig.exists():
        with Image.open(orig) as o:
            w, h = o.size
        pw, ph = (1 << (w - 1).bit_length()), (1 << (h - 1).bit_length())
        pot = destino.with_suffix(".pot.png")
        if (pw, ph) != (w, h) and (mudou or not pot.exists()):
            with Image.open(io.BytesIO(dados)) as hd:
                hd = hd.convert("RGBA")
                tela = Image.new("RGBA", (hd.width * pw // w, hd.height * ph // h), (0, 0, 0, 0))
                tela.paste(hd, (0, 0))
                tela.save(pot)
            mudou = True
    return mudou


# ---------- 3. instalar ----------
def instalar(jogo: str) -> int:
    """Pacote = índice original + PNGs HD com o mesmo nome. Envia ao Deck em games/<jogo>/tex_hd."""
    p = pastas(jogo)
    idx = p["orig"] / "textures_index.tsv"
    if not idx.exists():
        raise SystemExit(f"{jogo}: sem textures_index.tsv — rode 'coletar' primeiro")
    shutil.copy2(idx, p["pacote"] / "textures_index.tsv")
    # HD estragado pela IA (texturas pequenas) é refeito por ampliação simples antes de ir para o pacote.
    chk = checar_hd(p["orig"], p["hd"])
    if chk["simples"] or chk["para_ia"]:
        print(f"{jogo}: HD que não batiam com a original: {chk['simples']} por ampliação simples, "
              f"{chk['para_ia']} voltam para a IA", flush=True)
    # Conferência (7ª coluna): o desenhador só troca quando a textura inteira bate com a original (ver dc/texverif.py).
    from dc import texverif
    texverif.marcar(str(p["pacote"] / "textures_index.tsv"), str(p["orig"]), cache=str(p["pacote"] / ".conferencia.json"))
    # Bloqueadas no Deck por ferramentas/hd-verifica (estragam a imagem no PCSX2): continuam fora do índice.
    r = _ssh(f"cat ~/{PORT_DECK}/{jogo}/tex_hd/textures_index.bloqueadas.tsv 2>/dev/null", timeout=60)
    bloq = {l.split("\t")[0] for l in r.stdout.decode(errors="replace").splitlines() if l and not l.startswith("#")}
    # Só entra no índice quem tem HD válido agora (rejeitado aguardando a IA fica de fora; o PNG velho no Deck não é usado).
    com_hd = {f.name for f in p["hd"].glob("*.png")}
    pi = p["pacote"] / "textures_index.tsv"
    linhas = pi.read_text(encoding="utf-8").splitlines(keepends=True)
    pi.write_text("".join(l for l in linhas if l.startswith("#") or (
        l.split("\t")[0] not in bloq and len(l.split("\t")) >= 6 and l.split("\t")[5].strip() in com_hd)), encoding="utf-8")
    n = 0
    for f in p["hd"].glob("*.png"):
        n += _para_pacote(p["orig"] / f.name, f, p["pacote"] / f.name)
    # envio: tar do pacote inteiro (só PNG novos mudam de verdade, mas o tar é simples e robusto)
    _ssh(f"mkdir -p ~/{PORT_DECK}/{jogo}/tex_hd", timeout=60)
    tar = subprocess.run(["tar", "cf", "-", "-C", str(p["pacote"]), "."], capture_output=True, check=True)
    r = subprocess.run(["ssh", "-i", CHAVE, DECK, f"tar xf - -C ~/{PORT_DECK}/{jogo}/tex_hd"],
                       input=tar.stdout, capture_output=True, timeout=1800)
    if r.returncode != 0:
        raise SystemExit(r.stderr.decode(errors="replace"))
    return n


def comparar(jogo: str, n: int = 4) -> str:
    """Folha lado a lado (original | cada modelo) das N maiores texturas, para escolher o modelo de um jogo novo."""
    from PIL import Image
    p = pastas(jogo)
    cmp = RAIZ / jogo / "comparar"; ent = cmp / "in"
    shutil.rmtree(cmp, ignore_errors=True); ent.mkdir(parents=True)
    fs = sorted(p["orig"].glob("*.png"), key=lambda f: -f.stat().st_size)[:n]
    for f in fs:
        shutil.copy2(f, ent / f.name)
    for m in MODELOS:
        (cmp / m).mkdir()
        subprocess.run([str(ESRGAN), "-i", str(ent), "-o", str(cmp / m), "-n", m, "-s", "4", "-f", "png"],
                       capture_output=True, cwd=ESRGAN.parent, timeout=3600)
    W = 200; cols = ["in"] + MODELOS
    folha = Image.new("RGB", ((W + 8) * len(cols), W * len(fs)), (30, 30, 30))
    for r, f in enumerate(fs):
        for c, m in enumerate(cols):
            try:
                im = Image.open(cmp / m / f.name).convert("RGB")
                im = im.crop((0, 0, im.width // 2, im.height // 2)).resize((W, W), Image.NEAREST if m == "in" else Image.LANCZOS)
                folha.paste(im, (c * (W + 8), r * W))
            except Exception:
                pass
    saida = cmp / "comparacao.png"; folha.save(saida)
    return f"{saida} (colunas: {', '.join(cols)})"


def estado() -> dict:
    out = {}
    for d in sorted(RAIZ.glob("*")) if RAIZ.exists() else []:
        if d.is_dir():
            out[d.name] = {"orig": len(list((d / "orig").glob("*.png"))), "hd": len(list((d / "hd").glob("*.png")))}
    return out


def tudo(jogo: str, escala: int, modelo: str) -> dict:
    t0 = time.time()
    rel = {"jogo": jogo, "escala": escala, "modelo": modelo}
    rel["novas"] = coletar(jogo)
    rel["aumento"] = aumentar(jogo, escala, modelo)
    rel["enviadas"] = instalar(jogo)
    rel["minutos"] = round((time.time() - t0) / 60, 1)
    rel["total"] = estado().get(jogo)
    pastas(jogo)["relatorio"].write_text(json.dumps(rel, ensure_ascii=False, indent=2), encoding="utf-8")
    return rel


def continuo(jogos: list[str], minutos: int = 20) -> None:
    """Modo fábrica: a cada N minutos coleta texturas novas de cada jogo, aumenta e instala. Erro num jogo não para os outros."""
    log = RAIZ / "continuo.log"
    while True:
        for j in jogos:
            try:
                r = tudo(j, 2, MODELO_PADRAO)
                linha = f"{time.strftime('%Y-%m-%d %H:%M')} {j}: +{r['novas']} novas, total {r['total']}"
            except Exception as e:  # Deck desligado/ocupado: tenta na próxima volta
                linha = f"{time.strftime('%Y-%m-%d %H:%M')} {j}: erro {type(e).__name__}: {str(e)[:200]}"
            with open(log, "a", encoding="utf-8") as f:
                f.write(linha + "\n")
        time.sleep(minutos * 60)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="texhd", description="Texturas HD automáticas para ports nativos de PS2")
    ap.add_argument("acao", choices=["coletar", "aumentar", "instalar", "tudo", "estado", "comparar", "continuo"])
    ap.add_argument("jogo", nargs="?")
    ap.add_argument("--escala", type=int, default=2, choices=[2, 4, 8])
    ap.add_argument("--modelo", default=MODELO_PADRAO)
    ap.add_argument("--minutos", type=int, default=20)
    a = ap.parse_args(argv)
    if a.acao == "continuo":
        continuo(a.jogo.split(",") if a.jogo else ["gow1", "gow2", "dmc3"], a.minutos)
        return 0
    if a.acao != "estado" and not a.jogo:
        ap.error("informe o jogo (ex.: gow1)")
    f = {"coletar": lambda: coletar(a.jogo), "aumentar": lambda: aumentar(a.jogo, a.escala, a.modelo),
         "instalar": lambda: instalar(a.jogo), "comparar": lambda: comparar(a.jogo), "tudo": lambda: tudo(a.jogo, a.escala, a.modelo), "estado": estado}[a.acao]
    print(json.dumps(f(), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
