import contextlib, io, json, math


def inspecionar(caminho, *, executar=None):
    if executar is None:
        from dc.inspecionar import main as executar
    b = io.StringIO()
    with contextlib.redirect_stdout(b):
        codigo = executar([str(caminho), '--json'])
    r = json.loads(b.getvalue())
    if type(codigo) is not int or codigo not in (0, 2, 3) or not isinstance(r, dict):
        raise ValueError('resposta inválida')
    return dict(codigo=codigo, resultado=r)


def _tangentes_local(mesh, uvs):
    vertices = mesh["vertices"]
    faces = mesh["faces"]
    if len(uvs) != len(vertices):
        raise ValueError("uvs length must match vertices length")
    n = len(vertices)
    acc = [[0.0, 0.0, 0.0] for _ in range(n)]
    mag = [0.0] * n
    w_vote = [0.0] * n
    for face in faces:
        try:
            i, j, k = face
        except Exception:
            continue
        if not (0 <= i < n and 0 <= j < n and 0 <= k < n):
            continue
        v0, v1, v2 = vertices[i], vertices[j], vertices[k]
        uv0, uv1, uv2 = uvs[i], uvs[j], uvs[k]
        e1 = (v1[0] - v0[0], v1[1] - v0[1], v1[2] - v0[2])
        e2 = (v2[0] - v0[0], v2[1] - v0[1], v2[2] - v0[2])
        du1 = uv1[0] - uv0[0]
        dv1 = uv1[1] - uv0[1]
        du2 = uv2[0] - uv0[0]
        dv2 = uv2[1] - uv0[1]
        det = du1 * dv2 - dv1 * du2
        denom = math.sqrt((du1 * du1 + dv1 * dv1) * (du2 * du2 + dv2 * dv2))
        if denom == 0.0 or abs(det) <= 1e-12 * denom:
            continue
        t = ((e1[0] * dv2 - e2[0] * dv1) / det,
             (e1[1] * dv2 - e2[1] * dv1) / det,
             (e1[2] * dv2 - e2[2] * dv1) / det)
        bvec = ((-e1[0] * du2 + e2[0] * du1) / det,
                (-e1[1] * du2 + e2[1] * du1) / det,
                (-e1[2] * du2 + e2[2] * du1) / det)
        normal = (e1[1] * e2[2] - e1[2] * e2[1],
                  e1[2] * e2[0] - e1[0] * e2[2],
                  e1[0] * e2[1] - e1[1] * e2[0])
        cx = t[1] * bvec[2] - t[2] * bvec[1]
        cy = t[2] * bvec[0] - t[0] * bvec[2]
        cz = t[0] * bvec[1] - t[1] * bvec[0]
        det_tbn = normal[0] * cx + normal[1] * cy + normal[2] * cz
        w_face = 1.0 if det_tbn > 0 else (-1.0 if det_tbn < 0 else 0.0)
        t_mag = math.sqrt(t[0] * t[0] + t[1] * t[1] + t[2] * t[2])
        for idx in (i, j, k):
            a = acc[idx]
            a[0] += t[0]
            a[1] += t[1]
            a[2] += t[2]
            mag[idx] += t_mag
            w_vote[idx] += w_face
    result = []
    for idx in range(n):
        tx, ty, tz = acc[idx]
        norm = math.sqrt(tx * tx + ty * ty + tz * tz)
        if norm == 0.0 or mag[idx] == 0.0 or norm <= 1e-12 * mag[idx]:
            result.append((0.0, 0.0, 0.0, 1))
        else:
            w = -1 if w_vote[idx] < 0 else 1
            result.append((tx / norm, ty / norm, tz / norm, w))
    return result


def inspecionar_tangentes(mesh, uvs):
    try:
        from dc.malha_tangentes import tangentes as _calc
    except Exception:
        _calc = _tangentes_local
    tangents = [tuple(t) for t in _calc(mesh, uvs)]
    total = len(tangents)
    validas = 0
    handedness_negativa = 0
    for t in tangents:
        if t[0] != 0.0 or t[1] != 0.0 or t[2] != 0.0:
            validas += 1
        if len(t) > 3 and t[3] < 0:
            handedness_negativa += 1
    return dict(
        total=total,
        validas=validas,
        degeneradas=total - validas,
        handedness_negativa=handedness_negativa,
        tangents=tangents,
    )
