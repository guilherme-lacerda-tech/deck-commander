"""Estimate asset inventory from published clear directory metadata, never GPU FPS."""
from pathlib import PurePosixPath

EXT = {'texturas': {'.dds', '.png', '.tga', '.ktx', '.ktx2', '.gtf', '.gnf', '.tex'},
       'audio': {'.wav', '.vag', '.xvag', '.wem', '.at9', '.ogg', '.mp3', '.bnk'},
       'video': {'.bik', '.bk2', '.mp4', '.m2v', '.pam', '.pss'},
       'malhas': {'.obj', '.glb', '.gltf', '.mesh', '.mdl'}}


def resumir(entradas):
    grupos = {k: {'entradas': 0, 'bytes': 0} for k in (*EXT, 'desconhecido', 'cifrado')}
    n = 0
    for e in entradas:
        n += 1
        if n > 1_000_000:
            raise ValueError('inventário grande')
        size = e['tamanho']
        name = e.get('nome', '')
        suffix = PurePosixPath(name).suffix.lower()
        k = 'cifrado' if e.get('cifrada', False) else next((k for k, ext in EXT.items() if suffix in ext), 'desconhecido')
        grupos[k]['entradas'] += 1
        grupos[k]['bytes'] += size
    return dict(grupos=grupos, total_entradas=n, total_bytes=sum(v['bytes'] for v in grupos.values()),
                metodo='tamanhos declarados; não mede VRAM, banda, decompressão ou FPS', certificado=False)


def inventario_gltf(caminho: str) -> dict:
    """
    Estimate glTF/GLB asset inventory from file metadata.
    Delegates to gltf_resumo.resumir when applicable.
    """
    from pathlib import Path
    p = Path(caminho)
    if not p.is_file():
        raise ValueError("Arquivo não encontrado")

    suffix = p.suffix.lower()
    if suffix not in ('.gltf', '.glb'):
        raise ValueError("Suporte apenas .gltf e .glb")

    # Try to use the existing gltf_resumo module if available
    try:
        from dc.gltf_resumo import resumir as _resumir_gltf
        result = _resumir_gltf(caminho)
        if 'total_bytes_buffers' not in result:
            if 'bytes_buffers' in result:
                result['total_bytes_buffers'] = result['bytes_buffers']
            else:
                if isinstance(result.get('buffers'), list) and all(isinstance(b, (int, float)) for b in result['buffers']):
                    result['total_bytes_buffers'] = sum(result['buffers'])
                else:
                    result['total_bytes_buffers'] = 0
        return result
    except ImportError:
        pass

    # Fallback implementation if the module is not available or fails
    import json
    import struct

    if suffix == '.gltf':
        with open(p, 'r', encoding='utf-8') as f:
            data = json.load(f)
    elif suffix == '.glb':
        with open(p, 'rb') as f:
            magic = f.read(4)
            if magic != b'glTF':
                raise ValueError("Magic number inválido")

            version = struct.unpack('<I', f.read(4))[0]
            if version != 2:
                raise ValueError("Versão inválida")

            length = struct.unpack('<I', f.read(4))[0]

            json_data = None
            while f.tell() < length:
                chunk_len = struct.unpack('<I', f.read(4))[0]
                chunk_type = struct.unpack('<I', f.read(4))[0]

                if chunk_type == 0x6a736f6e:  # JSON
                    json_data = f.read(chunk_len)
                else:
                    f.seek(chunk_len, 1)

            if json_data is None:
                raise ValueError("Chunk JSON não encontrado")

            data = json.loads(json_data)

    # Extract inventory
    meshes = len(data.get('meshes', []))
    materials = len(data.get('materials', []))
    textures = len(data.get('textures', []))

    # Calculate total bytes for buffers
    total_bytes_buffers = 0
    buffer_lengths = []
    for buf in data.get('buffers', []):
        if 'byteLength' in buf:
            total_bytes_buffers += buf['byteLength']
            buffer_lengths.append(buf['byteLength'])

    return {
        'formato': suffix[1:],
        'malhas': meshes,
        'materiais': materials,
        'texturas': textures,
        'buffers': buffer_lengths,
        'total_bytes_buffers': total_bytes_buffers
    }


def inventario_unityfs(caminho: str) -> dict:
    """
    Estimate UnityFS asset inventory by delegating to dc.unityfs_blocos.resumir.
    """
    from dc.unityfs_blocos import resumir as resumir_unityfs

    info = resumir_unityfs(caminho)
    compressao = info.get("compressao", 0)

    if compressao != 0:
        return {
            "suportado": False,
            "versao": info.get("versao", 0),
            "compressao": compressao,
            "total_descomprimido": 0,
            "num_blocos": 0,
            "num_arquivos": 0,
            "arquivos": [],
        }

    blocos = info.get("blocos") or []
    arquivos_raw = info.get("arquivos") or []

    total_descomprimido = sum(b["tamanho"] for b in blocos)
    num_blocos = len(blocos)
    num_arquivos = len(arquivos_raw)
    arquivos = [
        {"caminho": a["nome"], "tamanho": a["tamanho"]} for a in arquivos_raw
    ]

    return {
        "suportado": info.get("suportado", True),
        "versao": info.get("versao", 0),
        "compressao": 0,
        "total_descomprimido": total_descomprimido,
        "num_blocos": num_blocos,
        "num_arquivos": num_arquivos,
        "arquivos": arquivos,
    }
