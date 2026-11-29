"""Continuar o jogo em outro aparelho (2.0 Mobile §19 / pedido 29/11): três caminhos e o conflito."""
import io
import json
import tarfile

import pytest

from dc import saves_continuo as C
from dc.paths import get_paths


def tgz_rg(tmp_path, arquivos: dict[str, bytes]):
    p = tmp_path / "rg.tgz"
    with tarfile.open(p, "w:gz") as t:
        for nome, dados in arquivos.items():
            info = tarfile.TarInfo(nome)
            info.size = len(dados)
            t.addfile(info, io.BytesIO(dados))
    return p


@pytest.fixture
def amb(tmp_path, monkeypatch):
    monkeypatch.setenv("DC_BACKUP_DIR", str(tmp_path / "bk"))
    deck = {k: tmp_path / "deck" / k for k in ("psp", "ps1", "ps2")}
    for d in deck.values():
        d.mkdir(parents=True)
    return get_paths(tmp_path / "dc").ensure(), deck


def rodar(paths, deck, tgz):
    return C.sincronizar(paths, tgz, deck=deck, jogo_aberto=lambda: False)


def test_decidir():
    assert C.decidir("a", "a", None) == "igual"
    assert C.decidir("b", "a", "a") == "deck_para_rg"
    assert C.decidir("a", "b", "a") == "rg_para_deck"
    assert C.decidir("b", "c", "a") == "conflito"
    assert C.decidir("b", "c", None) == "conflito"  # primeira vez e já diferentes: não escolhe sozinho
    assert C.decidir("a", None, None) == "deck_para_rg" and C.decidir(None, "a", None) == "rg_para_deck"


def test_rg505_mais_novo_vem_para_o_deck_e_guarda_o_anterior(amb, tmp_path):
    paths, deck = amb
    (deck["ps1"] / "MGS (USA)_1.mcd").write_bytes(b"v1")
    t1 = tgz_rg(tmp_path, {"sdcard/Android/data/com.github.stenzek.duckstation/files/memcards/MGS (USA)_1.mcd": b"v1"})
    assert rodar(paths, deck, t1) == []  # iguais: só aprende a base
    t2 = tgz_rg(tmp_path, {"sdcard/Android/data/com.github.stenzek.duckstation/files/memcards/MGS (USA)_1.mcd": b"v2-jogou-no-rg"})
    msgs = rodar(paths, deck, t2)
    assert "RG505 mais novo" in msgs[0] and (deck["ps1"] / "MGS (USA)_1.mcd").read_bytes() == b"v2-jogou-no-rg"
    assert [f.read_bytes() for f in (tmp_path / "bk" / "saves-continuo").rglob("*.mcd") if f.is_file()] == [b"v1"]


def test_deck_mais_novo_vira_pedido_para_o_rg505(amb, tmp_path):
    paths, deck = amb
    (deck["psp"] / "ULUS10391").mkdir()
    (deck["psp"] / "ULUS10391" / "DATA.BIN").write_bytes(b"deck-novo")
    t = tgz_rg(tmp_path, {})
    assert "Deck mais novo" in rodar(paths, deck, t)[0]
    fila = json.loads((paths.data / "dispositivos" / "rg505-saves-fila.json").read_text())
    assert fila[0]["item"] == "psp/ULUS10391"
    with tarfile.open(fila[0]["pacote"]) as tt:
        assert tt.getnames() == ["sdcard/PSP/SAVEDATA/ULUS10391/DATA.BIN"]
    assert rodar(paths, deck, t) == []  # pedido pendente: não pede de novo
    C.confirmar_rg(paths, fila[0]["pacote"], True)
    assert C.decidir(C._hash_arquivos({"ULUS10391/DATA.BIN": b"deck-novo"}), None,
                     json.loads((paths.state / "saves-continuo.json").read_text())["psp/ULUS10391"]["base"]) == "deck_para_rg"


def test_cartao_ps2_diferente_nos_dois_vira_conflito_e_nada_e_sobrescrito(amb, tmp_path):
    paths, deck = amb
    (deck["ps2"] / "Mcd001.ps2").write_bytes(b"deck-dmc3")
    t = tgz_rg(tmp_path, {"sdcard/Android/data/xyz.aethersx2.android/files/memcards/Mcd001.ps2": b"rg-outros"})
    msgs = rodar(paths, deck, t)
    assert "mudou no Deck E no RG505" in msgs[0] and "/saves usar ps2/Mcd001.ps2 deck" in msgs[0]
    assert (deck["ps2"] / "Mcd001.ps2").read_bytes() == b"deck-dmc3"
    assert not (paths.data / "dispositivos" / "rg505-saves-fila.json").exists()
    assert rodar(paths, deck, t) == []  # o mesmo conflito não é avisado de novo


def test_nao_escreve_com_jogo_aberto(amb, tmp_path):
    paths, deck = amb
    t = tgz_rg(tmp_path, {"sdcard/PSP/SAVEDATA/X/DATA.BIN": b"rg"})
    assert C.sincronizar(paths, t, deck=deck, jogo_aberto=lambda: True) == []
    assert not (deck["psp"] / "X").exists()
