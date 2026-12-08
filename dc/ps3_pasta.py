from __future__ import annotations
import json
import os
import sys
from pathlib import Path
from typing import Any, Dict, List

from dc.intake import parse_sfo


def resumir(caminho: Path) -> Dict[str, Any]:
    if not caminho.is_dir():
        raise ValueError(f"not a directory: {caminho}")

    # Determine the base directory
    if caminho.name == "PS3_GAME":
        base = caminho.parent
    else:
        base = caminho

    ps3_game = base / "PS3_GAME"

    # Check for required files
    required = ["PS3_GAME/PARAM.SFO", "PS3_GAME/USRDIR/EBOOT.BIN"]
    faltando = []
    for req in required:
        p = base / req
        if not p.exists():
            faltando.append(req)

    completo = len(faltando) == 0

    # Parse SFO
    titulo = None
    title_id = None
    versao = None
    categoria = None
    firmware_min = None

    sfo_path = base / "PS3_GAME" / "PARAM.SFO"
    if sfo_path.exists():
        try:
            sfo_data = parse_sfo(sfo_path.read_bytes())
            titulo = sfo_data.get("TITLE")
            title_id = sfo_data.get("TITLE_ID")
            versao = sfo_data.get("APP_VER")
            categoria = sfo_data.get("CATEGORY")
            firmware_min = sfo_data.get("PS3_SYSTEM_VER")
        except Exception:
            pass

    # EBOOT.BIN
    eboot = None
    eboot_path = base / "PS3_GAME" / "USRDIR" / "EBOOT.BIN"
    if eboot_path.exists():
        try:
            eboot_data = eboot_path.read_bytes()
            eboot = {
                "formato": "sce" if eboot_data.startswith(b"SCE\0") else "elf" if eboot_data.startswith(b"\x7fELF") else "desconhecido",
                "bytes": len(eboot_data)
            }
        except Exception:
            eboot = None

    # SFB check
    sfb = (base / "PS3_DISC.SFB").exists()

    # USRDIR stats
    usrdir = base / "PS3_GAME" / "USRDIR"
    usrdir_stats = {"arquivos": 0, "bytes": 0, "extensoes": {}}
    if usrdir.is_dir():
        for root, dirs, files in os.walk(usrdir):
            for f in files:
                fp = Path(root) / f
                usrdir_stats["arquivos"] += 1
                try:
                    usrdir_stats["bytes"] += fp.stat().st_size
                except Exception:
                    pass
                ext = f.rsplit('.', 1)[-1].lower() if '.' in f else ""
                usrdir_stats["extensoes"][ext] = usrdir_stats["extensoes"].get(ext, 0) + 1

    return {
        "caminho": str(caminho),
        "completo": completo,
        "faltando": faltando,
        "titulo": titulo,
        "title_id": title_id,
        "versao": versao,
        "categoria": categoria,
        "firmware_min": firmware_min,
        "eboot": eboot,
        "sfb": sfb,
        "usrdir": usrdir_stats
    }


def main(argv: List[str] | None = None) -> int:
    if argv is None:
        argv = sys.argv[1:]

    results = []
    for arg in argv:
        try:
            p = Path(arg)
            r = resumir(p)
            results.append(r)
        except Exception as e:
            results.append({"caminho": arg, "erro": str(e)})

    print(json.dumps(results, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
