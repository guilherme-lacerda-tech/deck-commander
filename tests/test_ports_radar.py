"""Radar de ports (2.0 §19): 1 consulta por dia, primeira rodada só aprende, avisa só o que é novo."""
import io
import json

from dc import ports_radar as R
from dc.paths import get_paths

T0 = 1_800_000_000.0


class Resp(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def abrir_com(repos):
    chamadas = []

    def abrir(req, timeout):
        chamadas.append(req.full_url)
        return Resp(json.dumps({"items": [{"full_name": r, "name": r.split("/")[1], "description": "Native PC port of a game", "stargazers_count": 900,
                                           "pushed_at": "2026-11-01T00:00:00Z"} for r in repos]}).encode())
    abrir.chamadas = chamadas
    return abrir


def test_aprende_na_primeira_e_avisa_so_novo(tmp_path):
    p = get_paths(tmp_path).ensure()
    a = abrir_com(["Lucas-blip-png/dkb-pc-recomp", "x/zelda-recomp"])
    assert R.rodar(p, a, T0) == []  # primeira: só aprende
    assert R.rodar(p, a, T0 + 3600) == [] and len(a.chamadas) == len(R.TOPICOS)  # mesmo dia: nem consulta de novo
    b = abrir_com(["Lucas-blip-png/dkb-pc-recomp", "x/zelda-recomp", "y/mario-port"])
    avisos = R.rodar(p, b, T0 + 86400)
    assert len(avisos) == 1 and "y/mario-port" in avisos[0] and "NÃO verificado" in avisos[0]
    t = R.texto(p)
    assert "x/zelda-recomp" in t and "dkb-pc-recomp" not in t  # o que está no catálogo não aparece
