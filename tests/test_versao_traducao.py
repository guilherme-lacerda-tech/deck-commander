"""Busca de download destaca a versão do disco que a tradução de fã pede (pedido do dono 29/11)."""
import pytest

from dc.paths import get_paths
from dc.traducao import comunidade


@pytest.fixture
def paths(tmp_path):
    return get_paths(tmp_path).ensure()


def _fila(paths, titulo, nota):
    comunidade.salvar(paths, {"g": {"titulo": titulo, "situacao": "precisa_voce", "nota": nota}})


def test_darkwatch_pede_europeia(paths):
    _fila(paths, "DARKWATCH (USA)", "existe a tradução da HNNEWGAMES, mas só para a versão EUROPEIA (SLES-53564).")
    v = comunidade.versao_pedida(paths, "Darkwatch ps2")
    assert v["serial"] == "SLES-53564" and v["regiao"] == "europa" and "europeia" in v["texto"]
    assert comunidade.combina_versao("Darkwatch (Europe) (En,Fr,De,Es,It)", v)
    assert comunidade.combina_versao("Darkwatch [Multi5 PAL]", v)
    assert not comunidade.combina_versao("Darkwatch (USA)", v)


def test_kingdom_hearts_pede_japones_sem_patch(paths):
    _fila(paths, "Kingdom Hearts Final Mix (SLPS_251.98) English Patched by Gledson999",
          "só funciona no disco JAPONÊS ORIGINAL (SLPS-25198).")
    v = comunidade.versao_pedida(paths, "Kingdom Hearts Final Mix")
    assert v["serial"] == "SLPS-25198" and v["regiao"] == "japao"
    assert comunidade.combina_versao("Kingdom Hearts - Final Mix (Japan)", v)
    assert not comunidade.combina_versao("Kingdom Hearts Final Mix (Japan) (English Patched)", v)


def test_sem_codigo_ou_outro_jogo_nao_marca(paths):
    _fila(paths, "Metal Gear Solid (RUS)", "o site só entrega o arquivo com clique no navegador")
    assert comunidade.versao_pedida(paths, "Metal Gear Solid") is None
    assert comunidade.versao_pedida(paths, "Darkwatch") is None
