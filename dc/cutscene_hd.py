"""Cutscenes em HD do GoW1: amplia os .PSS do disco do dono para MP4 1280x960 (retomável). Ver docs/remaster/specs/CUTSCENES_HD.md.

    python -m dc.cutscene_hd <iso> <saida> [--so NOME.PSS ...] [--max-quadros N] [--listar]
"""
import subprocess
import sys
import json
import shutil
from pathlib import Path

from dc.native.recursos_gow import entradas, _iso_arquivo

def videos(iso: Path):
    todos = [e for e in entradas(iso) if e["nome"].endswith(".PSS")]
    vistos = set()
    resultado = []
    with open(iso, "rb") as f:
        pak = _iso_arquivo(f, "PART1.PAK")[0]
    for e in sorted(todos, key=lambda x: x["setor"]):
        if e["setor"] not in vistos:
            vistos.add(e["setor"])
            lba = pak // 2048 + e["setor"]
            resultado.append({
                "nome": e["nome"],
                "tamanho": e["tamanho"],
                "setor": e["setor"],
                "lba": lba
            })
    return resultado

def ampliar(iso, saida: Path, ffmpeg: str, esrgan: str, modelo="4xLSDIRCompactC3", bloco=300, so=None, max_quadros=None):
    saida.mkdir(parents=True, exist_ok=True)
    trabalho_base = saida / "_trabalho"
    trabalho_base.mkdir(exist_ok=True)
    
    manifest_file = saida / "manifesto.json"
    try:
        with open(manifest_file, "r") as f:
            manifest = json.load(f)
    except FileNotFoundError:
        manifest = {}
    
    lista_videos = videos(iso)
    if so:
        lista_videos = [v for v in lista_videos if v["nome"] in so]
    
    for video in lista_videos:
        nome_base = Path(video["nome"]).stem + "_" + str(video["lba"])
        mp4_saida = saida / (nome_base + ".mp4")
        if mp4_saida.exists():
            continue
        
        trabalho = trabalho_base / nome_base
        trabalho.mkdir(exist_ok=True)
        
        # 1) Copiar o PSS para trabalho/v.pss
        with open(iso, "rb") as f_iso:
            f_iso.seek(video["lba"] * 2048)
            with open(trabalho / "v.pss", "wb") as f_saida:
                f_saida.write(f_iso.read(video["tamanho"]))
        
        # 2) Decodificar o PSS para PNGs
        decodificado_ok = trabalho / "decodificado.ok"
        if not decodificado_ok.exists():
            cmd = [ffmpeg, "-y", "-i", str(trabalho / "v.pss"), "-an", "-fps_mode", "passthrough"]
            if max_quadros:
                cmd.extend(["-frames:v", str(max_quadros)])
            (trabalho / "orig").mkdir(exist_ok=True)
            cmd.append(str(trabalho / "orig" / "%06d.png"))
            subprocess.run(cmd, check=True, capture_output=True)
            decodificado_ok.touch()
        
        # 3) Processar blocos com ESRGAN
        pngs = sorted((trabalho / "orig").glob("*.png"))
        n_quadros = len(pngs)
        if not n_quadros:
            raise RuntimeError(f"nenhum quadro em {video['nome']}")
        
        for i in range(0, n_quadros, bloco):
            seg_file = trabalho / f"seg_{i//bloco:04d}.mp4"
            if seg_file.exists():
                continue
            
            primeiro = i
            ultimo = min(i + bloco, n_quadros)
            
            # Copiar quadros para ent/
            ent = trabalho / "ent"
            sai = trabalho / "sai"
            ent.mkdir(exist_ok=True)
            sai.mkdir(exist_ok=True)
            
            for j in range(primeiro, ultimo):
                shutil.copy(pngs[j], ent / f"{j:06d}.png")
            
            # Rodar ESRGAN
            cmd = [esrgan, "-i", str(ent), "-o", str(sai), "-n", modelo, "-s", "4", "-m", str(Path(esrgan).parent / "models"), "-f", "png"]
            subprocess.run(cmd, check=True, capture_output=True)
            
            # Codificar com ffmpeg
            cmd = [
                ffmpeg, "-y", "-framerate", "30000/1001",
                "-start_number", str(primeiro),
                "-i", str(sai / "%06d.png"),
                "-vf", "scale=1280:960:flags=lanczos",
                "-c:v", "libx264", "-preset", "slow", "-crf", "18", "-pix_fmt", "yuv420p",
                str(trabalho / "tmp.mp4")
            ]
            subprocess.run(cmd, check=True, capture_output=True)
            
            seg_file = trabalho / f"seg_{i//bloco:04d}.mp4"
            Path(trabalho / "tmp.mp4").rename(seg_file)
            
            shutil.rmtree(ent)
            shutil.rmtree(sai)
        
        # 4) Juntar segmentos
        concat_file = trabalho / "concat.txt"
        with open(concat_file, "w") as f:
            for seg in sorted(trabalho.glob("seg_*.mp4")):
                f.write(f"file '{seg.name}'\n")
        
        tmp_saida = saida / (nome_base + ".tmp.mp4")
        cmd = [ffmpeg, "-y", "-f", "concat", "-safe", "0", "-i", str(concat_file), "-c", "copy", str(tmp_saida)]
        subprocess.run(cmd, check=True, capture_output=True)
        
        manifest[nome_base] = {
            "nome": video["nome"],
            "lba": video["lba"],
            "setores": (video["tamanho"] + 2047) // 2048,
            "quadros": n_quadros
        }
        provisorio = manifest_file.with_suffix(".tmp")
        provisorio.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        provisorio.replace(manifest_file)
        tmp_saida.replace(mp4_saida)
        shutil.rmtree(trabalho)
        print("pronto", nome_base, n_quadros, flush=True)

def main(argv):
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("iso", type=Path)
    parser.add_argument("saida", type=Path)
    parser.add_argument("--ffmpeg")
    parser.add_argument("--esrgan", default="D:/DeckCommander/ferramentas/realesrgan-win/realesrgan-ncnn-vulkan.exe")
    parser.add_argument("--so", nargs="*")
    parser.add_argument("--max-quadros", type=int)
    parser.add_argument("--listar", action="store_true")
    
    args = parser.parse_args(argv)
    
    if args.listar:
        for v in videos(args.iso):
            print(v["nome"], v["lba"], v["tamanho"])
        return 0
    
    if not args.ffmpeg:
        import imageio_ffmpeg
        args.ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    ampliar(
        args.iso,
        args.saida,
        args.ffmpeg,
        args.esrgan,
        so=args.so,
        max_quadros=args.max_quadros
    )
    
    return 0

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
