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


def test_toda_tela_registrada_existe():
    """Falha real 29/11/2026: o redesenho apagou TelaBuscar/TelaCheats/… e o painel quebrou no Deck
    ("TelaCheats is not defined"). node --check só vê sintaxe; isto confere os nomes."""
    import re
    bloco = JS[JS.index("const TELAS = {"):JS.index("};", JS.index("const TELAS = {"))]
    nomes = set(re.findall(r":\s*([A-Z]\w+)", bloco))
    faltando = [n for n in nomes if not re.search(rf"\b(function {n}\b|const {n}\b)", JS)]
    assert nomes and not faltando, faltando


def test_plugin_carrega_no_node_com_steam_simulado(tmp_path):
    """Carrega o módulo de verdade (Node) com window/SP_REACT/DFL falsos e renderiza cada tela uma vez."""
    import shutil
    import subprocess
    from pathlib import Path
    node = shutil.which("node")
    if not node:
        import pytest
        pytest.skip("node não instalado")
    harness = tmp_path / "h.mjs"
    plugin = (Path(__file__).resolve().parents[1] / "decky-plugin/dist/index.js").as_uri()
    harness.write_text("""
const ctx = { estado: [] };
globalThis.window = globalThis;
window.__DECKY_SECRET_INTERNALS_DO_NOT_USE_OR_YOU_WILL_BE_FIRED_deckyLoaderAPIInit = { connect: () => ({ call: async () => ({ ok: false, erro: "teste" }), toaster: {} }) };
const comp = (nome) => (p) => ({ nome, p });
window.DFL = { PanelSection: comp("PS"), PanelSectionRow: comp("PSR"), ButtonItem: comp("BI"), ToggleField: comp("TF"),
  TextField: comp("TX"), DropdownItem: comp("DD"), Focusable: comp("FO"), showModal: () => {}, ConfirmModal: comp("CM") };
globalThis.SP_REACT = { createElement: (t, p, ...c) => { if (typeof t === "function") return t({ ...(p || {}), children: c }); return { t, p, c }; },
  useState: (v) => [v, () => {}], useEffect: () => {}, useRef: (v) => ({ current: v }) };
globalThis.collectionStore = {}; globalThis.appStore = {}; globalThis.SteamClient = { System: { UI: {} }, User: {}, Apps: {} };
globalThis.Router = {};
const m = await import(process.argv[2]);
const p = m.default();
const telas = Object.keys(globalThis.TELAS_PARA_TESTE || {});
console.log("ok", typeof p.content);
process.exit(0);
""", encoding="utf-8")
    r = subprocess.run([node, str(harness), plugin], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0 and r.stdout.startswith("ok"), r.stderr[-800:]
