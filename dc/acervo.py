from __future__ import annotations
from pathlib import Path
import json
import os
import time
from typing import List, Dict, Any

import dc.receitas_formato as rf


PARCIAIS = (".!qb", ".part", ".crdownload", ".tmp", ".partial")


def varrer(caminhos: List[Path | str], estado_path: Path, *, agora: float | None = None, estavel_s: float = 300, max_arquivos: int = 200) -> list[dict]:
    if agora is None:
        agora = time.time()
    
    try:
        with open(estado_path, 'r', encoding='utf-8') as f:
            estado = json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        estado = {}
    
    resultado = []
    
    for c in caminhos:
        c = Path(c)
        item = {"caminho": str(c), "estado": "ausente"}
        
        if not c.exists():
            resultado.append(item)
            continue
            
        item["estado"] = "transferindo"
        item["bytes"] = 0
        item["arquivos"] = []
        
        arquivos = []
        if c.is_file():
            arquivos = [c]
        else:
            for root, dirs, files in os.walk(c):
                for f in sorted(files):
                    arquivos.append(Path(root) / f)
                    if len(arquivos) >= max_arquivos:
                        break
                if len(arquivos) >= max_arquivos:
                    break
        
        tamanho_total = 0
        qtd_arquivos = 0
        assinatura = 0
        tem_parcial = False
        
        for arquivo in arquivos:
            if any(arquivo.name.lower().endswith(p) for p in PARCIAIS):
                tem_parcial = True
                continue
                
            try:
                stat = os.stat(arquivo)
                tamanho = stat.st_size
                tamanho_total += tamanho
                qtd_arquivos += 1
                assinatura += tamanho
                nome_rel = str(arquivo.relative_to(c)).replace(os.sep, "/")
                
                formatos = []
                try:
                    formatos = [r["id"] for r in rf.identificar(arquivo)]
                except Exception:
                    pass
                
                item["arquivos"].append({
                    "nome": nome_rel,
                    "bytes": tamanho,
                    "formatos": formatos
                })
            except (OSError, PermissionError):
                continue
        
        assinatura += qtd_arquivos
        
        caminho_str = str(c)
        if caminho_str in estado:
            antiga_assinatura = estado[caminho_str]["assinatura"]
            desde = estado[caminho_str]["desde"]
            
            if assinatura != antiga_assinatura:
                estado[caminho_str] = {"assinatura": assinatura, "desde": agora}
            else:
                if (agora - desde) >= estavel_s and not tem_parcial:
                    item["estado"] = "pronto"
                else:
                    item["estado"] = "transferindo"
        else:
            estado[caminho_str] = {"assinatura": assinatura, "desde": agora}
        
        item["bytes"] = tamanho_total
        
        resultado.append(item)
    
    with open(estado_path, 'w', encoding='utf-8') as f:
        json.dump(estado, f, ensure_ascii=False, indent=2)
    
    return resultado


def main(argv=None) -> int:
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("caminhos", nargs="+")
    parser.add_argument("--estado", default="work/retomada-local/acervo_estado.json")
    parser.add_argument("--estavel-s", type=float, default=300.0)
    
    args = parser.parse_args(argv)
    
    estado_path = Path(args.estado)
    estado_path.parent.mkdir(parents=True, exist_ok=True)
    
    resultado = varrer(
        args.caminhos,
        estado_path,
        agora=None,
        estavel_s=args.estavel_s
    )
    
    print(json.dumps(resultado, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
