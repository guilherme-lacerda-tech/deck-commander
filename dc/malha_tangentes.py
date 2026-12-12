import math


def tangentes(malha, uvs):
    if not uvs:
        raise ValueError("uvs vazio")
    vertices = malha["vertices"]
    if len(uvs) != len(vertices):
        raise ValueError("len(uvs) != len(vertices)")
    faces = malha.get("faces", []) if isinstance(malha, dict) else malha["faces"]

    n = len(vertices)
    t_acc = [[0.0, 0.0, 0.0] for _ in range(n)]
    b_acc = [[0.0, 0.0, 0.0] for _ in range(n)]
    n_acc = [[0.0, 0.0, 0.0] for _ in range(n)]

    for face in faces:
        i0, i1, i2 = face[0], face[1], face[2]
        p0 = vertices[i0]
        p1 = vertices[i1]
        p2 = vertices[i2]

        e1 = (p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2])
        e2 = (p2[0] - p0[0], p2[1] - p0[1], p2[2] - p0[2])

        cx = e1[1] * e2[2] - e1[2] * e2[1]
        cy = e1[2] * e2[0] - e1[0] * e2[2]
        cz = e1[0] * e2[1] - e1[1] * e2[0]
        for idx in (i0, i1, i2):
            n_acc[idx][0] += cx
            n_acc[idx][1] += cy
            n_acc[idx][2] += cz

        uv0 = uvs[i0]
        uv1 = uvs[i1]
        uv2 = uvs[i2]
        d1 = (uv1[0] - uv0[0], uv1[1] - uv0[1])
        d2 = (uv2[0] - uv0[0], uv2[1] - uv0[1])
        det = d1[0] * d2[1] - d2[0] * d1[1]
        if det == 0:
            continue

        tf = (
            (d2[1] * e1[0] - d1[1] * e2[0]) / det,
            (d2[1] * e1[1] - d1[1] * e2[1]) / det,
            (d2[1] * e1[2] - d1[1] * e2[2]) / det,
        )
        bf = (
            (-d2[0] * e1[0] + d1[0] * e2[0]) / det,
            (-d2[0] * e1[1] + d1[0] * e2[1]) / det,
            (-d2[0] * e1[2] + d1[0] * e2[2]) / det,
        )
        for idx in (i0, i1, i2):
            t_acc[idx][0] += tf[0]
            t_acc[idx][1] += tf[1]
            t_acc[idx][2] += tf[2]
            b_acc[idx][0] += bf[0]
            b_acc[idx][1] += bf[1]
            b_acc[idx][2] += bf[2]

    result = []
    for i in range(n):
        tx, ty, tz = t_acc[i]
        if tx == 0.0 and ty == 0.0 and tz == 0.0:
            result.append((0.0, 0.0, 0.0, 1))
            continue

        nx, ny, nz = n_acc[i]
        n_len = math.sqrt(nx * nx + ny * ny + nz * nz)
        if n_len == 0.0:
            nx, ny, nz = 0.0, 0.0, 0.0
        else:
            nx /= n_len
            ny /= n_len
            nz /= n_len

        dot_nt = nx * tx + ny * ty + nz * tz
        tpx = tx - dot_nt * nx
        tpy = ty - dot_nt * ny
        tpz = tz - dot_nt * nz
        tp_len = math.sqrt(tpx * tpx + tpy * tpy + tpz * tpz)
        if tp_len == 0.0:
            result.append((0.0, 0.0, 0.0, 1))
            continue
        tpx /= tp_len
        tpy /= tp_len
        tpz /= tp_len

        bx, by, bz = b_acc[i]
        cx = ny * tpz - nz * tpy
        cy = nz * tpx - nx * tpz
        cz = nx * tpy - ny * tpx
        dot = cx * bx + cy * by + cz * bz
        w = 1 if dot >= 0 else -1
        result.append((tpx, tpy, tpz, w))

    return result
