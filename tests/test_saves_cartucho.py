"""Saves de cartucho entre Deck e RG505 (pedido do dono 29/11): mesmas regras do saves_continuo, sem aparelho."""
import io
import json
import tarfile
from pathlib import Path

import pytest

from dc import saves_cartucho as SC
from dc.paths import get_paths

RG = "storage/7629-D7E8/GBA/Pokemon Emerald (USA).sav"
IT = "cart/pokemon emerald usa"


@pytest.fixture
def paths(tmp_path, monkeypatch):
    monkeypatch.setenv("DC_BACKUP_DIR", str(tmp_path / "bk"))
    return get_paths(tmp_path / "home").ensure()


@pytest.fixture
def retro(tmp_path):
    (tmp_path / "retro/mGBA").mkdir(parents=True)
    return tmp_path / "retro"


def tgz(tmp_path, files: dict) -> Path:
    p = tmp_path / "rg.tgz"
    with tarfile.open(p, "w:gz") as t:
        for nome, dados in files.items():
            i = tarfile.TarInfo(nome)
            i.size = len(dados)
            t.addfile(i, io.BytesIO(dados))
    return p


def ligar(paths):
    (paths.config / "saves-cartucho.json").write_text(json.dumps({"ligado": True}))


def deck(retro, dados, nome="Pokemon Emerald (USA).srm"):
    (retro / "mGBA" / nome).write_bytes(dados)
    return retro / "mGBA" / nome


def test_nome_normalizado(tmp_path, retro):
    f = deck(retro, b"A" * 8192)
    assert SC.lado_deck(retro) == {IT: (f, b"A" * 8192)}
    assert SC.lado_rg505(tgz(tmp_path, {RG: b"A" * 8192})) == {IT: (RG, b"A" * 8192)}
    assert SC._norm("Castlevania (USA) (Track 1)") == "castlevania usa"


def test_desligado_so_simula(paths, tmp_path, retro):
    f = deck(retro, b"A" * 8192)
    assert SC.sincronizar(paths, tgz(tmp_path, {RG: b"B" * 8192}), retro, jogo_aberto=lambda: False) == []
    assert f.read_bytes() == b"A" * 8192


def test_iguais_marca_base(paths, tmp_path, retro):
    deck(retro, b"A" * 8192)
    assert [p["acao"] for p in SC.plano(paths, tgz(tmp_path, {RG: b"A" * 8192}), retro)] == ["igual"]


def test_primeira_vez_diferentes_e_conflito(paths, tmp_path, retro):
    ligar(paths)
    f = deck(retro, b"A" * 8192)
    t = tgz(tmp_path, {RG: b"B" * 8192})
    assert [p["acao"] for p in SC.plano(paths, t, retro)] == ["conflito"]
    msgs = SC.sincronizar(paths, t, retro, jogo_aberto=lambda: False)
    assert f.read_bytes() == b"A" * 8192 and "Não sobrescrevi nada" in msgs[0]


def _base_igual(paths, tmp_path, retro):
    ligar(paths)
    f = deck(retro, b"A" * 8192)
    SC.sincronizar(paths, tgz(tmp_path, {RG: b"A" * 8192}), retro, jogo_aberto=lambda: False)
    return f


def test_tamanho_diferente_nunca_copia(paths, tmp_path, retro):
    f = _base_igual(paths, tmp_path, retro)
    f.write_bytes(b"B" * 16384)  # só o Deck mudou, mas o tamanho não bate com o do RG505
    p = SC.plano(paths, tgz(tmp_path, {RG: b"A" * 8192}), retro)
    assert p[0]["acao"] == "conflito" and "tamanhos diferentes" in p[0]["motivo"]


def test_rg_para_deck_escreve_e_guarda_copia(paths, tmp_path, retro):
    f = _base_igual(paths, tmp_path, retro)
    SC.sincronizar(paths, tgz(tmp_path, {RG: b"C" * 8192}), retro, jogo_aberto=lambda: False)
    assert f.read_bytes() == b"C" * 8192
    assert any((tmp_path / "bk").rglob("Pokemon Emerald (USA).srm"))  # a versão anterior ficou guardada


def test_jogo_aberto_nao_escreve(paths, tmp_path, retro):
    f = _base_igual(paths, tmp_path, retro)
    SC.sincronizar(paths, tgz(tmp_path, {RG: b"C" * 8192}), retro, jogo_aberto=lambda: True)
    assert f.read_bytes() == b"A" * 8192


def test_deck_mais_novo_vira_pedido_para_o_rg505(paths, tmp_path, retro):
    f = _base_igual(paths, tmp_path, retro)
    f.write_bytes(b"D" * 8192)
    SC.sincronizar(paths, tgz(tmp_path, {RG: b"A" * 8192}), retro, jogo_aberto=lambda: False)
    fila = json.loads((paths.data / "dispositivos/rg505-saves-fila.json").read_text())
    assert fila[-1]["item"] == IT and fila[-1]["estado"] == "pendente"
    with tarfile.open(fila[-1]["pacote"]) as t:
        assert t.getnames() == [RG]  # grava por cima do .sav do My Boy!, com a mesma extensão


def test_save_so_no_deck_vai_ao_lado_da_rom(paths, tmp_path, retro, monkeypatch):
    deck(retro, b"A" * 8192, "Golden Sun (USA).srm")
    monkeypatch.setattr(SC, "_caminhos_biblioteca", lambda _p: {
        "cart/golden sun usa": {"console": "gba", "rg505": "/storage/7629-D7E8/GBA/Golden Sun (USA).gba"}})
    p = SC.plano(paths, tgz(tmp_path, {"storage/7629-D7E8/GBA/outro.txt": b"x"}), retro)
    assert p == [{"item": "cart/golden sun usa", "acao": "deck_para_rg", "hash_deck": p[0]["hash_deck"],
                  "hash_rg": None, "destino": "storage/7629-D7E8/GBA/Golden Sun (USA).sav"}]


def test_sem_par_nao_faz_nada(paths, tmp_path, retro, monkeypatch):
    deck(retro, b"A" * 8192, "Golden Sun (USA).srm")
    monkeypatch.setattr(SC, "_caminhos_biblioteca", lambda _p: {})
    assert SC.plano(paths, tgz(tmp_path, {}), retro)[0]["acao"] == "sem_par"
