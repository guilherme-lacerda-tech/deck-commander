import math
import operator


def subdividir(mesh):
    if not isinstance(mesh, dict) or 'vertices' not in mesh or 'faces' not in mesh:
        raise ValueError("Invalid mesh.")
    vertices = mesh['vertices']
    faces = mesh['faces']
    if vertices is None or faces is None or len(vertices) < 3 or not faces:
        raise ValueError("Invalid input: vertices must be >= 3 and faces must not be empty.")

    verts = []
    for v in vertices:
        try:
            if len(v) != 3:
                raise ValueError("Invalid vertex.")
            verts.append((float(v[0]), float(v[1]), float(v[2])))
        except TypeError:
            raise ValueError("Invalid vertex.")

    n = len(verts)
    norm_faces = []
    for face in faces:
        try:
            if len(face) != 3:
                raise ValueError("Invalid face.")
            idxs = []
            for idx in face:
                try:
                    ii = operator.index(idx)
                except TypeError:
                    raise ValueError("Invalid vertex index in faces.")
                if ii < 0 or ii >= n:
                    raise ValueError("Invalid vertex index in faces.")
                idxs.append(ii)
        except TypeError:
            raise ValueError("Invalid face.")
        norm_faces.append(tuple(idxs))

    neighbors = [set() for _ in range(n)]
    edge_count = {}
    edge_opposites = {}

    for a, b, c in norm_faces:
        neighbors[a].update((b, c))
        neighbors[b].update((a, c))
        neighbors[c].update((a, b))
        for u, v, opp in ((a, b, c), (b, c, a), (c, a, b)):
            e = (u, v) if u < v else (v, u)
            edge_count[e] = edge_count.get(e, 0) + 1
            edge_opposites.setdefault(e, []).append(opp)

    boundary_neighbors = {}
    for (u, v), cnt in edge_count.items():
        if cnt == 1:
            boundary_neighbors.setdefault(u, set()).add(v)
            boundary_neighbors.setdefault(v, set()).add(u)

    updated = [None] * n
    for i in range(n):
        orig = verts[i]
        if i in boundary_neighbors:
            bn = sorted(boundary_neighbors[i])
            if len(bn) == 2:
                p1 = verts[bn[0]]
                p2 = verts[bn[1]]
                updated[i] = tuple(0.75 * orig[k] + 0.125 * (p1[k] + p2[k]) for k in range(3))
            elif len(bn) == 1:
                p1 = verts[bn[0]]
                updated[i] = tuple(0.75 * orig[k] + 0.25 * p1[k] for k in range(3))
            else:
                avg = tuple(sum(verts[j][k] for j in bn) / len(bn) for k in range(3))
                updated[i] = tuple(0.75 * orig[k] + 0.25 * avg[k] for k in range(3))
        else:
            neigh = sorted(neighbors[i])
            if not neigh:
                updated[i] = orig
            else:
                nn = len(neigh)
                beta = (1.0 / nn) * (5.0 / 8.0 - (3.0 / 8.0 + 0.25 * math.cos(2.0 * math.pi / nn)) ** 2)
                s = tuple(sum(verts[j][k] for j in neigh) for k in range(3))
                coef = 1.0 - nn * beta
                updated[i] = tuple(coef * orig[k] + beta * s[k] for k in range(3))

    sorted_edges = sorted(edge_count.keys())
    edge_to_new = {}
    new_vertices = list(updated)
    for e in sorted_edges:
        u, v = e
        edge_to_new[e] = len(new_vertices)
        pu = verts[u]
        pv = verts[v]
        if edge_count[e] == 1:
            pos = tuple(0.5 * (pu[k] + pv[k]) for k in range(3))
        else:
            opps = edge_opposites.get(e, [])
            if len(opps) == 2:
                p3 = verts[opps[0]]
                p4 = verts[opps[1]]
                pos = tuple(0.375 * (pu[k] + pv[k]) + 0.125 * (p3[k] + p4[k]) for k in range(3))
            elif len(opps) > 2:
                avg = tuple(sum(verts[j][k] for j in opps) / len(opps) for k in range(3))
                pos = tuple(0.375 * (pu[k] + pv[k]) + 0.25 * avg[k] for k in range(3))
            else:
                pos = tuple(0.5 * (pu[k] + pv[k]) for k in range(3))
        new_vertices.append(pos)

    new_faces = []
    for a, b, c in norm_faces:
        e01 = edge_to_new[(a, b) if a < b else (b, a)]
        e12 = edge_to_new[(b, c) if b < c else (c, b)]
        e20 = edge_to_new[(c, a) if c < a else (a, c)]
        new_faces.append((a, e01, e20))
        new_faces.append((b, e12, e01))
        new_faces.append((c, e20, e12))
        new_faces.append((e01, e12, e20))

    return {'vertices': new_vertices, 'faces': new_faces}
