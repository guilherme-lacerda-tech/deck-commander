"""Visual 2.0 do painel do Decky (pedido do dono 28/11/2026: "tirar a cara de IA, aquela aba tá bem feia")."""
import re
from pathlib import Path

JS = (Path(__file__).resolve().parents[1] / "decky-plugin/dist/index.js").read_text(encoding="utf-8")
EMOJI = re.compile("[\U0001F000-\U0001FAFF☀-➿]")


def _bloco(nome):
    a = JS.index(f"function {nome}(")
    return JS[a:JS.index("\nfunction ", a + 10)]


def test_tela_inicial_sem_emoji():
    assert not EMOJI.search(_bloco("TelaInicio"))


def test_botoes_textos_e_titulos_passam_pelo_filtro_de_emoji():
    for helper in ("const Sec =", "const Txt =", "const Bt ="):
        assert "semEmoji(" in JS[JS.index(helper):JS.index(helper) + 400], helper


def test_icone_do_plugin_e_svg_e_voltar_sem_seta_emoji():
    assert "icon: h(IconePlugin, null)" in JS and '"🎮"' not in JS
    assert '"← Voltar"' not in JS


def test_menu_agrupado_em_secoes():
    t = _bloco("TelaInicio")
    for grupo in ('"Jogar"', '"Biblioteca"', '"Ecossistema"', 'Sec("Sistema"', 'Sec("Agora"'):
        assert grupo in t


def test_icones_desenhados_e_foco_do_controle():
    """Visual 29/11: ícones SVG com o mesmo traço (não emoji) e foco do controle como placa clara do Steam."""
    assert "const ICONES = {" in JS and "strokeWidth: 1.6" in JS
    assert ".dc-tile.gpfocus" in JS and "font-variant-numeric:tabular-nums" in JS
    assert '"Voltar ao início"' not in JS  # cabeçalho compacto com seta no lugar do botão grande
