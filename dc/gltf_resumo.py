from pathlib import Path
import os
import struct
import math
import numbers
import json

LIMIT = 32 * 1024 * 1024

def _read(f, offset, size, total):
    if offset < 0 or size < 0 or offset + size > total or size > LIMIT:
        raise ValueError("Intervalo inválido")
    f.seek(offset)
    data = f.read(size)
    if len(data) != size:
        raise ValueError("Arquivo truncado")
    return data

def _total(f):
    return os.fstat(f.fileno()).st_size

def resumir(caminho):
    with open(caminho, 'rb') as f:
        total = _total(f)
        magic = _read(f, 0, 4, total)
        binsize = None
        if magic == b'glTF':
            _, version, length = struct.unpack('<4sII', _read(f, 0, 12, total))
            if version != 2 or length != total:
                raise ValueError("GLB inválido")
            pos = 12
            raw = None
            count = 0
            while pos < total:
                n, kind = struct.unpack('<I4s', _read(f, pos, 8, total))
                pos += 8
                count += 1
                if n % 4 or pos + n > total or count > 100000:
                    raise ValueError("Chunk inválido")
                if count == 1:
                    if kind != b'JSON':
                        raise ValueError("JSON ausente")
                    raw = _read(f, pos, n, total)
                elif kind == b'BIN\0':
                    if count != 2:
                        raise ValueError("BIN fora de posição")
                    binsize = n
                elif kind == b'JSON':
                    raise ValueError("JSON duplicado")
                pos += n
            if raw is None:
                raise ValueError("JSON ausente")
            fmt = 'glb'
        else:
            raw = _read(f, 0, total, total)
            fmt = 'gltf'
    obj = json.loads(raw.decode('utf-8'))
    if not isinstance(obj, dict) or not isinstance(obj.get('asset'), dict) or obj['asset'].get('version') != '2.0':
        raise ValueError("glTF inválido")
    def arr(key):
        a = obj.get(key, [])
        if not isinstance(a, list) or len(a) > 100000 or any(not isinstance(x, dict) for x in a):
            raise ValueError("Array inválido")
        return a
    buffers = []
    used = False
    for i, b in enumerate(arr('buffers')):
        n = b.get('byteLength')
        if type(n) != int or n < 0:
            raise ValueError("byteLength inválido")
        if 'uri' in b and not isinstance(b['uri'], str):
            raise ValueError("URI inválida")
        if 'uri' not in b and fmt == 'glb':
            if i != 0 or binsize is None or not 0 <= binsize - n <= 3:
                raise ValueError("BIN incompatível")
            used = True
        buffers.append(n)
    if binsize is not None and not used:
        raise ValueError("BIN sem buffer")
    return dict(formato=fmt, malhas=len(arr('meshes')), materiais=len(arr('materials')), texturas=len(arr('textures')), buffers=buffers, bytes_buffers=sum(buffers))

def reduzir_malha_deck(mesh, alvo_faces, erro_max):
    if isinstance(alvo_faces, bool):
        raise ValueError("alvo_faces inválido")
    if isinstance(alvo_faces, float) and alvo_faces.is_integer():
        alvo_faces = int(alvo_faces)
    if not isinstance(alvo_faces, numbers.Integral):
        raise ValueError("alvo_faces inválido")
    alvo_faces = int(alvo_faces)
    if alvo_faces <= 0:
        raise ValueError("alvo_faces deve ser maior que 0")
    if isinstance(erro_max, bool) or not isinstance(erro_max, numbers.Real):
        raise ValueError("erro_max inválido")
    erro_max = float(erro_max)
    if math.isnan(erro_max):
        raise ValueError("erro_max inválido")
    if not isinstance(mesh, dict) or "vertices" not in mesh or "faces" not in mesh:
        raise ValueError("mesh inválido")
    raw_vertices = mesh["vertices"]
    raw_faces = mesh["faces"]
    if not isinstance(raw_vertices, (list, tuple)) or not isinstance(raw_faces, (list, tuple)):
        raise ValueError("mesh inválido")
    vertices = []
    for v in raw_vertices:
        if not isinstance(v, (list, tuple)) or len(v) != 3:
            raise ValueError("mesh inválido")
        x, y, z = v
        for c in (x, y, z):
            if isinstance(c, bool) or not isinstance(c, numbers.Real):
                raise ValueError("mesh inválido")
            if isinstance(c, float) and not math.isfinite(c):
                raise ValueError("mesh inválido")
        vertices.append([x, y, z])
    n = len(vertices)
    faces = []
    for f in raw_faces:
        if not isinstance(f, (list, tuple)) or len(f) != 3:
            raise ValueError("mesh inválido")
        idx = []
        for i in f:
            if isinstance(i, bool) or not isinstance(i, numbers.Integral):
                raise ValueError("mesh inválido")
            i = int(i)
            if not (0 <= i < n):
                raise ValueError("mesh inválido")
            idx.append(i)
        if len(set(idx)) != 3:
            raise ValueError("mesh inválido")
        faces.append((idx[0], idx[1], idx[2]))
    if len(faces) <= alvo_faces:
        return {'vertices': [list(v) for v in vertices], 'faces': [list(f) for f in faces]}
    total = 0
    while len(faces) > alvo_faces:
        edges = {}
        for a, b, c in faces:
            for u, v in ((a, b), (b, c), (a, c)):
                key = (u, v) if u < v else (v, u)
                edges[key] = edges.get(key, 0) + 1
        if not edges:
            break
        candidates = []
        for (u, v), inc in edges.items():
            pu = vertices[u]
            pv = vertices[v]
            dx = float(pu[0]) - float(pv[0])
            dy = float(pu[1]) - float(pv[1])
            dz = float(pu[2]) - float(pv[2])
            cost = math.sqrt(dx * dx + dy * dy + dz * dz) * 0.5
            red = inc if inc > 0 else 1
            candidates.append((cost / red, cost, u, v))
        candidates.sort()
        chosen = None
        for cand in candidates:
            if cand[1] <= erro_max:
                chosen = cand
                break
        if chosen is None:
            chosen = candidates[0]
        _, cost, u, v = chosen
        pu = vertices[u]
        pv = vertices[v]
        mid = ((pu[0] + pv[0]) / 2.0, (pu[1] + pv[1]) / 2.0, (pu[2] + pv[2]) / 2.0)
        new_vertices = list(vertices)
        new_vertices[u] = mid
        del new_vertices[v]
        new_faces = []
        seen = set()
        for a, b, c in faces:
            na = u if a == v else (a - 1 if a > v else a)
            nb = u if b == v else (b - 1 if b > v else b)
            nc = u if c == v else (c - 1 if c > v else c)
            if na == nb or nb == nc or na == nc:
                continue
            key = tuple(sorted((na, nb, nc)))
            if key in seen:
                continue
            seen.add(key)
            new_faces.append((na, nb, nc))
        if not new_faces or len(new_faces) >= len(faces):
            vertices = new_vertices
            faces = new_faces
            total += cost
            break
        vertices = new_vertices
        faces = new_faces
        total += cost
    return {
        "vertices": [list(v) for v in vertices],
        "faces": [list(f) for f in faces]
    }

def malha_subdividida(mesh, niveis=1):
    if isinstance(niveis, bool) or not isinstance(niveis, numbers.Integral):
        raise ValueError("niveis inválido")
    niveis = int(niveis)
    if niveis < 0 or niveis > 10:
        raise ValueError("niveis inválido")
    if not isinstance(mesh, dict) or 'vertices' not in mesh or 'faces' not in mesh:
        raise ValueError("mesh inválido")
    raw_vertices = mesh['vertices']
    raw_faces = mesh['faces']
    if not isinstance(raw_vertices, (list, tuple)) or not isinstance(raw_faces, (list, tuple)):
        raise ValueError("mesh inválido")
    if len(raw_vertices) < 3 or len(raw_faces) == 0:
        raise ValueError("mesh inválido")
    verts = []
    for v in raw_vertices:
        if not isinstance(v, (list, tuple)) or len(v) != 3:
            raise ValueError("mesh inválido")
        coords = []
        for c in v:
            if isinstance(c, bool) or not isinstance(c, numbers.Real):
                raise ValueError("mesh inválido")
            try:
                fc = float(c)
            except Exception:
                raise ValueError("mesh inválido")
            if not math.isfinite(fc):
                raise ValueError("mesh inválido")
            coords.append(fc)
        verts.append((coords[0], coords[1], coords[2]))
    n = len(verts)
    faces = []
    for f in raw_faces:
        if not isinstance(f, (list, tuple)) or len(f) != 3:
            raise ValueError("mesh inválido")
        idx = []
        for i in f:
            if isinstance(i, bool) or not isinstance(i, numbers.Integral):
                raise ValueError("mesh inválido")
            ii = int(i)
            if ii < 0 or ii >= n:
                raise ValueError("mesh inválido")
            idx.append(ii)
        if len(set(idx)) != 3:
            raise ValueError("mesh inválido")
        faces.append((idx[0], idx[1], idx[2]))
    if niveis > 0 and len(faces) * (4 ** niveis) > 5000000:
        raise ValueError("niveis inválido")
    for _ in range(niveis):
        edge_to_mid = {}
        new_verts = list(verts)
        def _mid(a, b, _verts=verts, _new=new_verts, _map=edge_to_mid):
            key = (a, b) if a < b else (b, a)
            if key not in _map:
                pa = _verts[a]
                pb = _verts[b]
                _map[key] = len(_new)
                _new.append(((pa[0] + pb[0]) / 2.0, (pa[1] + pb[1]) / 2.0, (pa[2] + pb[2]) / 2.0))
            return _map[key]
        new_faces = []
        for a, b, c in faces:
            ab = _mid(a, b)
            bc = _mid(b, c)
            ca = _mid(c, a)
            new_faces.append((a, ab, ca))
            new_faces.append((b, bc, ab))
            new_faces.append((c, ca, bc))
            new_faces.append((ab, bc, ca))
        verts = new_verts
        faces = new_faces
    return {'vertices': list(verts), 'faces': list(faces)}
