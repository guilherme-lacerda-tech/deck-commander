import math
import numbers

__all__ = ["reduzir"]


def reduzir(mesh, alvo_faces, erro_max):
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
        vertices.append((x, y, z))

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

    total = 0.0
    while len(faces) > alvo_faces:
        edges = {}
        for a, b, c in faces:
            for u, v in ((a, b), (b, c), (a, c)):
                key = (u, v) if u < v else (v, u)
                edges[key] = True
        if not edges:
            break

        best = None
        best_cost = None
        for u, v in edges:
            pu = vertices[u]
            pv = vertices[v]
            dx = pu[0] - pv[0]
            dy = pu[1] - pv[1]
            dz = pu[2] - pv[2]
            cost = math.sqrt(dx * dx + dy * dy + dz * dz) * 0.5
            if best_cost is None or cost < best_cost or (cost == best_cost and (u, v) < best):
                best = (u, v)
                best_cost = cost

        if best is None or total + best_cost > erro_max:
            break

        u, v = best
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

        if len(new_faces) >= len(faces):
            break
        vertices = new_vertices
        faces = new_faces
        total += best_cost

    return {
        "vertices": vertices,
        "faces": faces,
        "atingiu": len(faces) <= alvo_faces,
        "erro": float(total),
    }
