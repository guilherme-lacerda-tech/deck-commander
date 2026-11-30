"""Commander Remaster — cinemáticas pré-renderizadas (diretriz §9), processadas com antecedência no Acer.

Para cada vídeo (.PSS/.PSW do PS2, MPEG-2 640x480): decodifica com ffmpeg -> super-resolução 4x na GPU
(Real-ESRGAN realesr-general-x4v3, BSD-3) -> redimensiona para o perfil -> codifica H.264. Resultado em STAGING
(o port ainda não lê vídeo externo: fica preparado, não aplicado). Mesma duração, quadros e proporção do original.

    <venv>/python tools/native/remaster_videos.py <pasta-dos-videos> <pasta-de-saida> [--perfil tv|deck] [--limite N]

Cache por conteúdo (diretriz §13): chave = sha256(vídeo) + modelo + versão do script + perfil; vídeo já feito com a
mesma chave é pulado. Evidência: comparacao/<video>.png (original ampliado simples × remaster, mesmo quadro).
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import time
from pathlib import Path

import cv2
import imageio_ffmpeg
import numpy as np
import torch
from spandrel import ModelLoader

VERSAO = "1"
MODELO = Path("D:/DeckCommander/native/remaster/modelos/realesr-general-x4v3.pth")
PERFIS = {"tv": (1440, 1080), "deck": (1067, 800)}
FF = imageio_ffmpeg.get_ffmpeg_exe()


def sha(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def info(p: Path) -> tuple[int, int, str]:
    r = subprocess.run([FF, "-hide_banner", "-i", str(p)], capture_output=True, text=True)
    import re
    m = re.search(r"Video: .*?(\d{3,4})x(\d{3,4}).*?([\d.]+) fps", r.stderr)
    return int(m.group(1)), int(m.group(2)), m.group(3)


def processar(modelo, video: Path, saida: Path, perfil: str, comp: Path) -> dict:
    w, h, fps = info(video)
    W, H = PERFIS[perfil]
    dec = subprocess.Popen([FF, "-v", "error", "-i", str(video), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                           stdout=subprocess.PIPE)
    tmp = saida.with_suffix(".parcial.mp4")
    enc = subprocess.Popen([FF, "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", fps,
                            "-i", "-", "-c:v", "libx264", "-preset", "slow", "-crf", "16", "-pix_fmt", "yuv420p",
                            str(tmp)], stdin=subprocess.PIPE)
    n, t0, quadro_comp = 0, time.time(), None
    with torch.inference_mode():
        while True:
            raw = dec.stdout.read(w * h * 3)
            if len(raw) < w * h * 3:
                break
            img = np.frombuffer(raw, np.uint8).reshape(h, w, 3)
            x = torch.from_numpy(img).cuda().permute(2, 0, 1).unsqueeze(0).half() / 255.0
            y = modelo(x).clamp(0, 1)
            y = torch.nn.functional.interpolate(y, size=(H, W), mode="bicubic", antialias=True).clamp(0, 1)
            out = (y[0].permute(1, 2, 0) * 255).round().byte().cpu().numpy()
            enc.stdin.write(out.tobytes())
            if n == 90:  # 3 s depois do início: quadro de comparação
                base = cv2.resize(img, (W, H), interpolation=cv2.INTER_CUBIC)
                quadro_comp = np.concatenate([base, out], axis=1)
            n += 1
    enc.stdin.close()
    enc.wait()
    dec.wait()
    if enc.returncode != 0 or n == 0:
        tmp.unlink(missing_ok=True)
        raise RuntimeError(f"falhou: {video.name}")
    tmp.replace(saida)
    if quadro_comp is not None:
        comp.mkdir(parents=True, exist_ok=True)
        cv2.imwrite(str(comp / (video.stem + video.suffix[1:] + ".png")), cv2.cvtColor(quadro_comp, cv2.COLOR_RGB2BGR))
    dt = time.time() - t0
    return {"quadros": n, "segundos": round(dt, 1), "fps_processamento": round(n / dt, 2), "entrada": f"{w}x{h}",
            "saida": f"{W}x{H}"}


def main(argv: list[str]) -> int:
    src, dst = Path(argv[0]), Path(argv[1])
    perfil = argv[argv.index("--perfil") + 1] if "--perfil" in argv else "tv"
    limite = int(argv[argv.index("--limite") + 1]) if "--limite" in argv else 0
    dst.mkdir(parents=True, exist_ok=True)
    cache_f = dst / "cache.json"
    cache = json.loads(cache_f.read_text("utf-8")) if cache_f.exists() else {}
    modelo = ModelLoader().load_from_file(str(MODELO)).model.cuda().half().eval()
    feitos = 0
    for v in sorted(list(src.glob("*.PSS")) + list(src.glob("*.PSW"))):
        chave = f"{sha(v)}|{MODELO.name}|v{VERSAO}|{perfil}"
        saida = dst / f"{v.stem}.{v.suffix[1:]}.{perfil}.mp4"
        if cache.get(v.name, {}).get("chave") == chave and saida.exists():
            continue
        # cache por CONTEÚDO (30/11: o .PSW e o .PSS de mesmo nome são o mesmo arquivo; processava tudo 2 vezes)
        igual = next((k for k, e in cache.items() if e.get("chave") == chave and (dst / e.get("arquivo", "")).is_file()),
                     None)
        if igual:
            cache[v.name] = {**cache[igual], "reaproveitado_de": igual}
            cache_f.write_text(json.dumps(cache, indent=1), "utf-8")
            print(v.name, "reaproveitado de", igual, flush=True)
            continue
        r = processar(modelo, v, saida, perfil, dst / "comparacao")
        cache[v.name] = {"chave": chave, **r, "sha256_saida": sha(saida), "arquivo": saida.name}
        cache_f.write_text(json.dumps(cache, indent=1), "utf-8")
        print(v.name, r, flush=True)
        feitos += 1
        if limite and feitos >= limite:
            break
    print("fim:", feitos, "vídeo(s) nesta rodada;", len(cache), "no cache")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
