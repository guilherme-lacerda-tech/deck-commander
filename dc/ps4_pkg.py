from __future__ import annotations

import os
import struct
import sys
import json
from typing import List, Dict, Optional

# Dicionário de mapeamento de IDs para nomes conforme especificado
NOMES = {
    0x1000: "param.sfo",
    0x1200: "icon0.png",
    0x1220: "pic0.png",
    0x1240: "pic1.png",
    0x1006: "pronunciation.xml",
    0x1007: "pronunciation.sig",
    0x1001: "playgo-chunk.dat",
    0x1004: "playgo-manifest.xml",
    0x0001: "digests",
    0x0010: "entry_keys",
    0x0020: "image_key",
    0x0080: "general_digests",
    0x0100: "metas",
    0x0200: "entry_names",
    0x0400: "license.dat",
    0x0401: "license.info",
    0x1260: "changeinfo/changeinfo.xml",
}

# Mágica do cabeçalho PKG
MAGIC = 0x7F434E54
ENTRY_SIZE = 32
HEADER_SIZE = 32


def _ler_trecho(f, offset: int, n: int) -> bytes:
    """
    Lê exatamente n bytes do arquivo a partir de offset.
    Se menos que n bytes estiverem disponíveis, levanta ValueError.
    """
    f.seek(offset)
    data = f.read(n)
    if len(data) < n:
        raise ValueError(f"Expected {n} bytes, got {len(data)}")
    return data


def listar(caminho: str) -> List[Dict]:
    """
    Lê o cabeçalho e a tabela de entradas de um arquivo PKG.
    Retorna uma lista de dicionários com as informações de cada entrada.
    """
    with open(caminho, 'rb') as f:
        # Ler cabeçalho (0x20 bytes)
        header = f.read(HEADER_SIZE)
        if len(header) < HEADER_SIZE:
            raise ValueError("File too small for header")
        
        # Verificar mágica
        if struct.unpack('>I', header[0:4])[0] != MAGIC:
            raise ValueError("Invalid PKG magic")
        
        # Ler entry_count e table_offset
        entry_count = struct.unpack('>I', header[0x10:0x14])[0]
        table_offset = struct.unpack('>I', header[0x18:0x1C])[0]
        
        # Verificar tamanho do arquivo
        file_size = os.path.getsize(caminho)
        expected_table_end = table_offset + ENTRY_SIZE * entry_count
        if expected_table_end > file_size:
            raise ValueError("Table extends beyond file size")
        
        # Ler tabela de entradas
        entries = []
        for i in range(entry_count):
            offset = table_offset + i * ENTRY_SIZE
            data = _ler_trecho(f, offset, ENTRY_SIZE)
            
            # Estrutura: id(4), filename_offset(4), flags1(4), flags2(4), data_offset(4), data_size(4), padding(8)
            id_val = struct.unpack('>I', data[0:4])[0]
            filename_offset = struct.unpack('>I', data[4:8])[0]
            flags1 = struct.unpack('>I', data[8:12])[0]
            flags2 = struct.unpack('>I', data[12:16])[0]
            data_offset = struct.unpack('>I', data[16:20])[0]
            data_size = struct.unpack('>I', data[20:24])[0]
            
            # Determinar nome
            if id_val in NOMES:
                nome = NOMES[id_val]
            else:
                nome = f"entry_{id_val:04X}"
            
            # Verificar se cifrada (bit 31 de flags1)
            cifrada = bool(flags1 & 0x80000000)
            
            entries.append({
                "id": id_val,
                "nome": nome,
                "cifrada": cifrada,
                "offset": data_offset,
                "tamanho": data_size,
                "flags1": flags1,
                "flags2": flags2
            })
        
        return entries


def extrair(caminho: str, destino: str, nomes: List[str]) -> List[str]:
    """
    Extrai arquivos do PKG especificando apenas os nomes fornecidos.
    Ignora arquivos cifrados.
    """
    # Garantir que o diretório de destino existe
    os.makedirs(destino, exist_ok=True)
    
    entries = listar(caminho)
    gravados = []
    
    for entry in entries:
        nome = entry["nome"]
        if nome not in nomes:
            continue
        
        # Pular se cifrado
        if entry["cifrada"]:
            continue
        
        # Verificar se os dados estão dentro do arquivo
        if entry["offset"] + entry["tamanho"] > os.path.getsize(caminho):
            raise ValueError(f"Data for {nome} extends beyond file size")
        
        # Verificar se o arquivo de destino já existe
        dest_path = os.path.join(destino, nome)
        if os.path.exists(dest_path):
            raise FileExistsError(f"File {dest_path} already exists")
        
        # Ler e gravar os dados
        with open(caminho, 'rb') as f:
            data = _ler_trecho(f, entry["offset"], entry["tamanho"])
        
        with open(dest_path, 'wb') as out_f:
            out_f.write(data)
        
        gravados.append(nome)
    
    return gravados


def main(argv: Optional[List[str]] = None) -> int:
    """
    Executa os subcomandos 'listar' e 'extrair'.
    """
    if argv is None:
        argv = sys.argv[1:]
    
    if len(argv) < 1:
        print("Usage: ps4_pkg listar <pkg> | extrair <pkg> <destino> --nomes a b", file=sys.stderr)
        return 1
    
    subcomando = argv[0]
    
    if subcomando == "listar":
        if len(argv) < 2:
            print("Usage: ps4_pkg listar <pkg>", file=sys.stderr)
            return 1
        
        pkg_path = argv[1]
        try:
            entries = listar(pkg_path)
            # Converter para JSON serializável (garantir que chaves são strings)
            json_entries = [{"id": e["id"], "nome": e["nome"], "cifrada": e["cifrada"], 
                            "offset": e["offset"], "tamanho": e["tamanho"], 
                            "flags1": e["flags1"], "flags2": e["flags2"]} for e in entries]
            print(json.dumps(json_entries, ensure_ascii=False))
        except Exception as e:
            print(f"Error: {e}", file=sys.stderr)
            return 1
        
    elif subcomando == "extrair":
        if len(argv) < 3:
            print("Usage: ps4_pkg extrair <pkg> <destino> --nomes a b", file=sys.stderr)
            return 1
        
        pkg_path = argv[1]
        destino = argv[2]
        
        # Processar argumentos --nomes
        nomes = []
        i = 3
        while i < len(argv):
            if argv[i] == "--nomes":
                i += 1
                if i >= len(argv):
                    print("--nomes requires arguments", file=sys.stderr)
                    return 1
                while i < len(argv) and not argv[i].startswith("--"):  # --nomes a b c
                    nomes.append(argv[i])
                    i += 1
            else:
                print(f"Unknown argument: {argv[i]}", file=sys.stderr)
                return 1
        
        try:
            gravados = extrair(pkg_path, destino, nomes)
            print(json.dumps(gravados, ensure_ascii=False))
        except ValueError as e:
            print(f"Error: {e}", file=sys.stderr)
            return 1
        except FileExistsError as e:
            print(f"Error: {e}", file=sys.stderr)
            return 1
        
    else:
        print(f"Unknown subcommand: {subcomando}", file=sys.stderr)
        return 1
    
    return 0


if __name__ == "__main__":
    sys.exit(main())
