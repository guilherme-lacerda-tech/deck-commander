"""Subdivisão de malhas do GoW1 (Deck Commander, modelagem): mais triângulos e silhueta arredondada, no formato do jogo.

Entra um bloco VIF original (o que o REF da malha manda para o VU1) e sai um bloco novo com cada triângulo dividido em 4
(Phong tessellation: o ponto do meio da aresta é puxado para os planos tangentes das pontas, então as curvas ficam redondas).
O motor troca o bloco pelo hash (PS2_MESH_SWAP).

Formato do lote (medido nos 21 blocos do Kratos e conferido nos 170 mil lotes do disco, ver ferramentas/modelagem/LEIAME.md):
  STCYCL 0x0104 | UNPACK V2-16 uv | V3-8 normal | V4-16 posição | V4-8 cor  (4 quadwords por vértice, a partir de base+G)
  STCYCL 0x0101 | UNPACK V4-32 metadados (G quadwords em base: um por grupo de vértices com o mesmo par de ossos)
  NOPs | MSCAL 0/3/6 (buffer 0x000/0x155/0x2ab); o último lote do bloco recebe o MSCAL de fora, então o bloco novo precisa
  terminar no mesmo buffer: número de lotes ≡ original (mod 3).
Posição: x, y, z int16 no espaço do modelo (pose de referência); w = 0x8000 (não fecha triângulo) | peso do osso (15 bits).
Os 2 primeiros vértices de cada lote não fecham triângulo. Metadado do grupo: byte 0 = vértices, byte 1 = 0x80 no último,
byte 5 = 0x40 no primeiro do lote, bytes 12-13 = ossos, o resto igual em todo o objeto.
byte 4 = passo (4 qw por vértice; 0x10 só no primeiro de um par); byte 5 0x20/0x10 = par de grupos intercalados.
Limite do lote: G + 4n <= 244 (a partir de base+246 ficam as matrizes do VU1; a saída é escrita sobre a entrada).
Base da subdivisão (phong_mid/subdivide): rascunho da IA local qwen2.5-coder, corrigido.
"""
import argparse
import math
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bloco_vif as bv  # noqa: E402

BASES = (0x000, 0x155, 0x2AB)
MSCAL = {0x000: 0, 0x155: 3, 0x2AB: 6}
MAX_VERT = 57   # o maior lote do Kratos original (57 vértices, 16 grupos)
MAX_CUSTO = 244  # G + 4n do maior lote original: a entrada; a saída do VU1 usa o resto do buffer de 0x155


def normalize(v):
    length = math.sqrt(v[0] ** 2 + v[1] ** 2 + v[2] ** 2)
    if length < 1e-9:
        return (0.0, 0.0, 1.0)
    return (v[0] / length, v[1] / length, v[2] / length)


def project_to_plane(q, p, n):
    d = (q[0] - p[0]) * n[0] + (q[1] - p[1]) * n[1] + (q[2] - p[2]) * n[2]
    return (q[0] - d * n[0], q[1] - d * n[1], q[2] - d * n[2])


def pos_key(p):
    return (round(p[0]), round(p[1]), round(p[2]))


def phong_mid(a, b, smooth, alpha):
    m = tuple((a['p'][i] + b['p'][i]) / 2 for i in range(3))
    na = smooth.get(pos_key(a['p']), normalize(a['n']))
    nb = smooth.get(pos_key(b['p']), normalize(b['n']))
    pa = project_to_plane(m, a['p'], na)
    pb = project_to_plane(m, b['p'], nb)
    p = tuple((1 - alpha) * m[i] + alpha * (pa[i] + pb[i]) / 2 for i in range(3))
    n = normalize(tuple(normalize(a['n'])[i] + normalize(b['n'])[i] for i in range(3)))
    uv = ((a['uv'][0] + b['uv'][0]) / 2, (a['uv'][1] + b['uv'][1]) / 2)
    c = tuple(round((a['c'][i] + b['c'][i]) / 2) for i in range(4))
    if a['g'] == b['g']:
        wt, g = (a['wt'] + b['wt']) / 2, a['g']
    else:
        wt, g = a['wt'], a['g']
    return {'p': p, 'n': n, 'uv': uv, 'c': c, 'wt': wt, 'g': g, 'par': None}


def vkey(v):
    return (pos_key(v['p']), tuple(round(x * 1000) for x in v['n']), tuple(round(x) for x in v['uv']), v['g'])


def subdivide(tris, levels=1, alpha=0.6):
    for _ in range(levels):
        smooth = {}
        for t in tris:
            for v in t[:3]:
                k = pos_key(v['p'])
                s = smooth.get(k, (0.0, 0.0, 0.0))
                nn = normalize(v['n'])
                smooth[k] = (s[0] + nn[0], s[1] + nn[1], s[2] + nn[2])
        smooth = {k: normalize(v) for k, v in smooth.items()}
        cache = {}

        def mid(a, b):
            # ordem fixa das pontas: o mesmo meio de aresta sai igual nos dois triângulos (e nos dois blocos vizinhos)
            a, b = sorted((a, b), key=lambda v: (pos_key(v['p']), v['g'], v['wt'], vkey(v)))
            k = (vkey(a), vkey(b))
            if k not in cache:
                cache[k] = phong_mid(a, b, smooth, alpha)
            return cache[k]

        out = []
        for v0, v1, v2, par in tris:
            m01, m12, m20 = mid(v0, v1), mid(v1, v2), mid(v2, v0)
            out += [(v0, m01, m20, par), (m01, v1, m12, par), (m20, m12, v2, par), (m01, m12, m20, par)]
        tris = out
    return tris


def ler_lotes(items):
    """Divide o bloco em lotes; cada lote: dict com unpacks por tipo, metadados e o índice do primeiro item."""
    lotes, atual = [], None
    for it in items:
        if it['kind'] == 'code' and it['code'] == 0x01000104:
            atual = {'u': {}, 'meta': None}
            lotes.append(atual)
        elif it['kind'] == 'unpack' and atual is not None:
            u = bv.unpack_info(it['code'])
            tipo = (u['comps'], u['width'])
            if tipo == (4, 32):
                atual['meta'] = it['data']
                atual['base'] = u['addr']
            else:
                atual['u'][tipo] = it['data']
    return lotes


def grupos_por_vertice(meta, moldes):
    """Par de ossos de cada vértice do lote. Grupo comum: vértices seguidos. Par (marca 0x10 no byte 5 do primeiro): os
    vértices dos dois grupos vêm INTERCALADOS (A, B, A, B...), porque o VU1 anda de dois em dois vértices em cada um.
    O molde guardado perde as marcas de par (o bloco novo só usa grupos comuns)."""
    blks = [bytes(meta[q * 16:q * 16 + 16]) for q in range(len(meta) // 16)]
    grupos, q = [], 0
    while q < len(blks):
        par = 2 if blks[q][5] & 0x10 else 1
        atual = blks[q:q + par]
        gs = []
        for blk in atual:
            g = (blk[12], blk[13])
            molde = bytearray(blk)
            molde[4], molde[5] = molde[4] & 0x0F, 0
            moldes.setdefault(g, bytes(molde))
            gs.append(g)
        if par == 2:
            if len(atual) != 2 or atual[0][0] != atual[1][0]:
                raise ValueError('par de grupos incompleto no metadado')
        grupos += gs * atual[0][0]
        q += par
    return grupos


def triangulos_do_bloco(block):
    """Lista de (v0, v1, v2, paridade) na ordem do desenho, e o molde do metadado de cada grupo."""
    tris = []
    moldes = {}
    lotes = ler_lotes(bv.decode(block))
    for lote in lotes:
        u = lote['u']
        if set(u) != {(2, 16), (3, 8), (4, 16), (4, 8)} or lote['meta'] is None:
            raise ValueError('lote de formato diferente do Kratos: %s' % sorted(u))
        n = len(u[(4, 16)]) // 8
        meta = lote['meta']
        grupos = grupos_por_vertice(meta, moldes)
        verts = []
        for i in range(n):
            x, y, z, w = struct.unpack_from('<hhhH', u[(4, 16)], i * 8)
            nx, ny, nz = struct.unpack_from('<bbb', u[(3, 8)], i * 3)
            uu, vv = struct.unpack_from('<hh', u[(2, 16)], i * 4)
            c = tuple(u[(4, 8)][i * 4:i * 4 + 4])
            verts.append({'p': (x, y, z), 'n': (nx / 127.0, ny / 127.0, nz / 127.0), 'uv': (uu, vv), 'c': c,
                          'wt': w & 0x7FFF, 'skip': bool(w & 0x8000), 'g': grupos[i]})
        for i in range(2, n):
            if not verts[i]['skip']:
                tris.append((verts[i - 2], verts[i - 1], verts[i], i & 1))
    return tris, moldes, len(lotes)


def tiras(tris):
    """Junta triângulos em tiras (menos vértices). Na tira, o triângulo que fecha no índice i tem a ordem (s[i-2], s[i-1], s[i])
    se i é par e (s[i-1], s[i-2], s[i]) se ímpar. Devolve listas de vértices; cada triângulo aparece uma vez, mesma face."""
    def chave(v):
        return (v['p'], v['n'], v['uv'], v['c'], v['wt'], v['g'])

    verts, orient, arestas = {}, [], {}
    for i, (v0, v1, v2, par) in enumerate(tris):
        if par:
            v0, v1 = v1, v0
        ks = tuple(chave(v) for v in (v0, v1, v2))
        for k, v in zip(ks, (v0, v1, v2)):
            verts.setdefault(k, v)
        orient.append(ks)
        for r in range(3):
            arestas.setdefault((ks[r], ks[(r + 1) % 3]), []).append((i, ks[(r + 2) % 3]))
    feito = [False] * len(tris)
    saida = []
    for i, ks in enumerate(orient):
        if feito[i]:
            continue
        melhor = None
        for r in range(3):
            tira, usados = [ks[r], ks[(r + 1) % 3], ks[(r + 2) % 3]], {i}
            while True:
                aresta = (tira[-2], tira[-1]) if len(tira) % 2 == 0 else (tira[-1], tira[-2])
                prox = next(((j, x) for j, x in arestas.get(aresta, ()) if not feito[j] and j not in usados), None)
                if prox is None:
                    break
                usados.add(prox[0])
                tira.append(prox[1])
            if melhor is None or len(tira) > len(melhor[0]):
                melhor = (tira, usados)
        for j in melhor[1]:
            feito[j] = True
        saida.append([verts[k] for k in melhor[0]])
    return saida


def custo(vs):
    """Quadwords de entrada no VU1: G grupos + 4 por vértice."""
    g = sum(1 for i, v in enumerate(vs) if i == 0 or v['g'] != vs[i - 1]['g'])
    return g + 4 * len(vs)


def lotear(tris):
    """Distribui as tiras em lotes de até MAX_VERT vértices. Os 2 primeiros vértices de cada tira não fecham triângulo;
    um vértice de enchimento acerta a paridade (início de tira em índice par). Tira cortada recomeça no lote seguinte."""
    def cabe(vs):
        return len(vs) <= MAX_VERT and custo(vs) <= MAX_CUSTO

    lotes, atual = [], []
    for tira in tiras(tris):
        i = 0  # primeiro triângulo ainda não emitido é (i, i+1, i+2)
        while i + 2 < len(tira):
            inicio = [dict(tira[i], skip=True), dict(tira[i + 1], skip=True), dict(tira[i + 2], skip=False)]
            if (len(atual) & 1) != (i & 1):  # o índice no lote precisa ter a mesma paridade do índice na tira
                inicio.insert(0, dict(tira[i], skip=True))
            if atual and not cabe(atual + inicio):
                lotes.append(atual)
                atual = []
                continue
            atual += inicio
            i += 1
            while i + 2 < len(tira) and cabe(atual + [dict(tira[i + 2], skip=False)]):
                atual.append(dict(tira[i + 2], skip=False))
                i += 1
            if i + 2 < len(tira):
                lotes.append(atual)
                atual = []
    if atual:
        lotes.append(atual)
    return lotes


def montar_bloco(tris, moldes, n_lotes_orig):
    """Monta o bloco novo: tiras em lotes, só com grupos comuns, mantendo a face de cada triângulo."""
    lotes = lotear(tris)
    # o último lote tem que cair no mesmo buffer do original: divide o maior lote em dois até a conta (mod 3) bater
    while len(lotes) % 3 != n_lotes_orig % 3:
        k = max(range(len(lotes)), key=lambda i: len(lotes[i]))
        lv = lotes[k]
        if len(lv) < 6:
            raise ValueError('não deu para acertar o número de lotes')
        m = (len(lv) // 2) & ~1  # corte em índice par mantém a paridade
        lotes[k:k + 1] = [lv[:m], [dict(v, skip=True) for v in lv[m - 2:m]] + lv[m:]]
    items = []
    for k, lv in enumerate(lotes):
        base = BASES[k % 3]
        # grupos: vértices seguidos com o mesmo par de ossos
        grupos = []
        for v in lv:
            if grupos and grupos[-1][0] == v['g'] and grupos[-1][1] < 255:
                grupos[-1][1] += 1
            else:
                grupos.append([v['g'], 1])
        G = len(grupos)
        if G + 4 * len(lv) > MAX_CUSTO:
            raise ValueError('lote não cabe no buffer do VU1')
        meta = bytearray()
        for gi, (g, cnt) in enumerate(grupos):
            blk = bytearray(moldes[g])
            blk[0] = cnt
            blk[1] = 0x80 if gi == G - 1 else 0
            blk[5] = 0x40 if gi == 0 else 0
            meta += blk
        n = len(lv)
        uv = b''.join(struct.pack('<hh', *(max(-32768, min(32767, round(c))) for c in v['uv'])) for v in lv)
        nr = b''.join(struct.pack('<bbb', *(max(-128, min(127, round(c * 127))) for c in v['n'])) for v in lv)  # sem renormalizar: os originais voltam iguais
        ps = b''.join(struct.pack('<hhhH', *(max(-32768, min(32767, round(c))) for c in v['p']),
                                  (0x8000 if v['skip'] else 0) | (max(0, min(0x7FFF, round(v['wt']))))) for v in lv)
        cr = b''.join(bytes(v['c']) for v in lv)

        def unpack(comps, width, addr, data, unsigned=False):
            pad = (-len(data)) % 4
            return {'kind': 'unpack', 'code': bv.make_unpack_code(comps, width, n if width != 32 else G, addr, unsigned, True),
                    'data': data, 'pad': b'\0' * pad}
        items.append({'kind': 'code', 'code': 0x01000104, 'data': b''})
        items.append(unpack(2, 16, base + G + 0, uv))
        items.append(unpack(3, 8, base + G + 1, nr))
        items.append(unpack(4, 16, base + G + 3, ps))
        items.append(unpack(4, 8, base + G + 2, cr, unsigned=True))
        items.append({'kind': 'code', 'code': 0x01000101, 'data': b''})
        items.append({'kind': 'unpack', 'code': bv.make_unpack_code(4, 32, G, base, False, True), 'data': bytes(meta), 'pad': b''})
        if k != len(lotes) - 1:
            items.append({'kind': 'code', 'code': 0x14000000 | MSCAL[base], 'data': b''})
    out = bytearray(bv.encode(items))
    while len(out) % 16:
        out += b'\0\0\0\0'  # NOP
    return bytes(out)


def main():
    ap = argparse.ArgumentParser(description='Subdivide blocos de malha do GoW1 (formato do Kratos) e grava o índice da troca.')
    ap.add_argument('entrada', help='pasta com <hash>.bin originais')
    ap.add_argument('saida', help='pasta de saída (index.tsv + .bin)')
    ap.add_argument('--hashes', required=True, help='arquivo com um hash por linha')
    ap.add_argument('--niveis', type=int, default=1, help='quantas vezes dividir (1 = 4x triângulos)')
    ap.add_argument('--alfa', type=float, default=0.6, help='quanto arredonda (0 = plano, 1 = máximo)')
    a = ap.parse_args()
    os.makedirs(a.saida, exist_ok=True)
    idx = open(os.path.join(a.saida, 'index.tsv'), 'w')
    idx.write('# hash\tarquivo\n')
    tot_o = tot_n = 0
    for h in open(a.hashes).read().split():
        b = open(os.path.join(a.entrada, h + '.bin'), 'rb').read()
        tris, moldes, n_lotes = triangulos_do_bloco(b)
        if not tris:  # bloco sem triângulo desenhável: fica o original
            continue
        novos = subdivide(tris, a.niveis, a.alfa)
        nb = montar_bloco(novos, moldes, n_lotes)
        open(os.path.join(a.saida, h + '.bin'), 'wb').write(nb)
        idx.write(f'{h}\t{h}.bin\n')
        tot_o += len(tris)
        tot_n += len(novos)
    idx.close()
    print(f'triângulos: {tot_o} -> {tot_n}')


if __name__ == '__main__':
    main()
