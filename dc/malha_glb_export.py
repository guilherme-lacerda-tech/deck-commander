import struct
import json

def exportar(malha: dict) -> bytes:
    if not isinstance(malha, dict):
        raise ValueError("Entrada inválida")
    vertices = malha.get('vertices', [])
    faces = malha.get('faces', [])
    if not vertices or not faces:
        raise ValueError("Malha vazia")
    if len(vertices) > 100000 or len(faces) > 100000:
        raise ValueError("Excesso de vértices ou faces")
    v_list = []
    for v in vertices:
        if not isinstance(v, (list, tuple)) or len(v) != 3:
            raise ValueError("Vértice inválido")
        try:
            x, y, z = float(v[0]), float(v[1]), float(v[2])
            if not all(isinstance(c, (int, float)) and (c == c) and abs(c) < float('inf') for c in v):
                raise ValueError("Coordenada não finita")
        except (ValueError, TypeError):
            raise ValueError("Vértice inválido")
        v_list.append((x, y, z))
    f_list = []
    for f in faces:
        if not isinstance(f, (list, tuple)) or len(f) != 3:
            raise ValueError("Face inválida")
        try:
            a, b, c = int(f[0]), int(f[1]), int(f[2])
        except (ValueError, TypeError):
            raise ValueError("Índice de face inválido")
        if not all(0 <= i < len(v_list) for i in (a, b, c)):
            raise ValueError("Índice fora de bounds")
        if len(set((a, b, c))) != 3:
            raise ValueError("Face degenerada")
        f_list.append((a, b, c))
    pos_data = b''.join(struct.pack('<3f', *v) for v in v_list)
    idx_data = b''.join(struct.pack('<3I', *f) for f in f_list)
    json_dict = {
        "asset": {"version": "2.0"},
        "scene": {"nodes": [0]},
        "scenes": [{"nodes": [0]}],
        "nodes": [{"mesh": 0}],
        "meshes": [{
            "primitives": [{
                "mode": 4,
                "indices": {"bufferView": 1, "componentType": 5125, "count": len(f_list), "type": "SCALAR"},
                "attributes": {
                    "POSITION": {"bufferView": 0, "componentType": 5126, "count": len(v_list), "type": "VEC3", "min": [min(v[0] for v in v_list), min(v[1] for v in v_list), min(v[2] for v in v_list)], "max": [max(v[0] for v in v_list), max(v[1] for v in v_list), max(v[2] for v in v_list)]}
                }
            }]
        }],
        "buffers": [{"byteLength": len(pos_data) + len(idx_data)}],
        "bufferViews": [
            {"buffer": 0, "byteOffset": 0, "byteLength": len(pos_data), "target": 34962},
            {"buffer": 0, "byteOffset": len(pos_data), "byteLength": len(idx_data), "target": 34963}
        ],
        "accessors": [
            {"bufferView": 0, "componentType": 5126, "count": len(v_list), "type": "VEC3", "min": [min(v[0] for v in v_list), min(v[1] for v in v_list), min(v[2] for v in v_list)], "max": [max(v[0] for v in v_list), max(v[1] for v in v_list), max(v[2] for v in v_list)]},
            {"bufferView": 1, "componentType": 5125, "count": len(f_list) * 3, "type": "SCALAR"}
        ]
    }
    json_bytes = json.dumps(json_dict, separators=(',', ':')).encode('utf-8')
    pad_json = (4 - (len(json_bytes) % 4)) % 4
    json_bytes += b'\x20' * pad_json
    bin_data = pos_data + idx_data
    total_size = 12 + 8 + len(json_bytes) + 8 + len(bin_data)
    header = struct.pack('<4sII', b'glTF', 2, total_size)
    json_chunk = struct.pack('<I', len(json_bytes)) + b'JSON' + json_bytes
    bin_chunk = struct.pack('<I', len(bin_data)) + b'BIN\0' + bin_data
    return header + json_chunk + bin_chunk
