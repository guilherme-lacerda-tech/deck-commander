"""Modo viagem (2.0 §20)."""
from dc import atualizar, universal as U, viagem as V
from dc.paths import get_paths

T0 = 1_800_000_000.0
BOM = {"espaco_gb": 300, "backup_dias": 1, "nuvem": "sincronizado há 1 h", "problemas_deck": []}


def _p(tmp_path):
    p = get_paths(tmp_path).ensure()
    U.gravar_batimento(p, {"id": "deck", "visto": T0, "jogos": [
        {"titulo": "Okami", "console": "ps2", "caminho": "/r/o.iso"},
        {"titulo": "2XKO", "console": "pc", "caminho": "pc://2xko"}]})
    return p


def test_lista_final_e_jogo_do_pc_precisa_de_internet(tmp_path):
    p = _p(tmp_path)
    t = V.preparar(p, 5, "okami, 2xko, zelda", agora=T0, checar=BOM)
    assert "✅ Okami (PS2): roda no próprio Deck, sem internet" in t
    assert "🌐 2XKO: jogo do PC — sem internet não abre" in t
    assert "⚠️ zelda: não está instalado no Deck" in t and "Veja os pontos acima" in t
    assert V.ativa(p, T0 + 4 * 86400) and not V.ativa(p, T0 + 6 * 86400)


def test_tudo_certo(tmp_path):
    p = _p(tmp_path)
    assert V.preparar(p, 2, "okami", agora=T0, checar=BOM).endswith("✅ Pronto para viajar.")


def test_viagem_segura_atualizacao_automatica(tmp_path, monkeypatch):
    p = _p(tmp_path)
    V.preparar(p, 3, "okami", checar=BOM)
    monkeypatch.setattr(atualizar, "estado", lambda paths: {"avisado": "abc1234 nova"})
    monkeypatch.setattr(atualizar, "versao_local", lambda: "0000000")
    chamado = []
    r = atualizar.automatico(p, jogo_aberto=lambda: False, na_tomada=lambda: True, aplicar_fn=lambda *a: chamado.append(1) or "ok")
    assert r is None and not chamado
