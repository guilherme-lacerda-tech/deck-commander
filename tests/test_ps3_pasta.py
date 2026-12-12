"""Oráculo: dc/ps3_pasta.py — resumo de pasta de jogo PS3 (disco JB/pasta), só leitura. Não editar."""
import struct

from dc import ps3_pasta


def _sfo(pares):
    """pares: list[(chave, valor str|int)] -> bytes PSF v1.1 (utf8 = 0x0204, int32 = 0x0404)."""
    chaves = b""
    dados = b""
    idx = b""
    for k, v in pares:
        if isinstance(v, int):
            b, fmt = struct.pack("<I", v), 0x0404
        else:
            b = v.encode() + b"\0"
            fmt = 0x0204
        idx += struct.pack("<HHIII", len(chaves), fmt, len(b), len(b), len(dados))
        chaves += k.encode() + b"\0"
        dados += b
    k_off = 20 + len(idx)
    while k_off % 4:
        chaves += b"\0"
        k_off = 20 + len(idx)
        break
    d_off = 20 + len(idx) + len(chaves)
    return struct.pack("<4sIIII", b"\0PSF", 0x101, 20 + len(idx), d_off, len(pares)) + idx + chaves + dados


def _jogo(raiz, eboot=b"SCE\0" + bytes(60)):
    g = raiz / "PS3_GAME"
    (g / "USRDIR").mkdir(parents=True)
    (g / "PARAM.SFO").write_bytes(_sfo([("TITLE", "Metal Gear Solid 4"), ("TITLE_ID", "BLES00246"),
                                        ("APP_VER", "01.00"), ("CATEGORY", "DG"), ("PS3_SYSTEM_VER", "02.3000"),
                                        ("RESOLUTION", 63)]))
    (g / "USRDIR" / "EBOOT.BIN").write_bytes(eboot)
    (raiz / "PS3_DISC.SFB").write_bytes(b".SFB" + bytes(28))
    return raiz


def test_resumo_de_pasta_completa(tmp_path):
    r = ps3_pasta.resumir(_jogo(tmp_path / "BLES00246"))
    assert r["completo"] is True
    assert r["title_id"] == "BLES00246" and r["titulo"] == "Metal Gear Solid 4"
    assert r["categoria"] == "DG" and r["versao"] == "01.00" and r["firmware_min"] == "02.3000"
    assert r["eboot"]["formato"] == "sce" and r["eboot"]["bytes"] == 64
    assert r["sfb"] is True and r["faltando"] == []


def test_eboot_elf_sem_cifragem(tmp_path):
    r = ps3_pasta.resumir(_jogo(tmp_path / "J", eboot=b"\x7fELF" + bytes(60)))
    assert r["eboot"]["formato"] == "elf"


def test_pasta_incompleta_lista_o_que_falta(tmp_path):
    raiz = tmp_path / "BCES00510"
    (raiz / "PS3_GAME" / "USRDIR").mkdir(parents=True)
    r = ps3_pasta.resumir(raiz)
    assert r["completo"] is False
    assert set(r["faltando"]) == {"PS3_GAME/PARAM.SFO", "PS3_GAME/USRDIR/EBOOT.BIN"}
    assert r["title_id"] is None


def test_aceita_pasta_que_ja_e_ps3_game(tmp_path):
    raiz = _jogo(tmp_path / "X")
    r = ps3_pasta.resumir(raiz / "PS3_GAME")
    assert r["title_id"] == "BLES00246"


def test_conta_arquivos_sem_ler_conteudo(tmp_path, monkeypatch):
    raiz = _jogo(tmp_path / "Y")
    (raiz / "PS3_GAME" / "USRDIR" / "dados.psarc").write_bytes(b"PSAR" + bytes(100))
    r = ps3_pasta.resumir(raiz)
    assert r["usrdir"]["arquivos"] == 2 and r["usrdir"]["bytes"] == 64 + 104
    assert r["usrdir"]["extensoes"]["psarc"] == 1


def test_nao_e_pasta(tmp_path):
    import pytest
    with pytest.raises(ValueError):
        ps3_pasta.resumir(tmp_path / "nao-existe")


def test_cli(tmp_path, capsys):
    import json
    assert ps3_pasta.main([str(_jogo(tmp_path / "Z"))]) == 0
    assert json.loads(capsys.readouterr().out)[0]["title_id"] == "BLES00246"
