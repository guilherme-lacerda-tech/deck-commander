"""Cheats pelo bot/painel: base do RetroArch, nome exato, arquivo do jogo na pasta do núcleo."""
from dc import cheats_servico as S

CHT = 'cheats = 2\ncheat0_desc = "Infinite Lives"\ncheat0_code = "00FF"\ncheat0_enable = false\n' \
      'cheat1_desc = "Level Select"\ncheat1_code = "0101"\ncheat1_enable = false\n'


def _base(tmp_path):
    b = tmp_path / "cht" / "Nintendo - Nintendo Entertainment System"
    b.mkdir(parents=True)
    (b / "Contra (USA).cht").write_text(CHT)
    (b / "Contra Force (USA).cht").write_text(CHT)
    return (tmp_path / "cht",)


def test_lista_traduz_e_aplica(tmp_path):
    bases, ra = _base(tmp_path), tmp_path / "ra"
    r = S.listar("nes", "Contra (USA)", "/r/Contra (USA).nes", bases, ra)
    assert r["ok"] and r["fonte"] == "Contra (USA).cht"
    assert [c["nome"] for c in r["cheats"]] == ["Vidas infinitas", "Escolher fase"]
    feito = S.aplicar("nes", "Contra (USA)", "/r/Contra (USA).nes", {0}, bases, ra)
    assert feito["ok"] and "Vidas infinitas" in feito["texto"]
    arq = ra / "cheats" / "Nestopia" / "Contra (USA).cht"
    assert "cheat0_enable = true" in arq.read_text() and "cheat1_enable = false" in arq.read_text()
    assert [c["ativo"] for c in S.listar("nes", "Contra (USA)", "/r/Contra (USA).nes", bases, ra)["cheats"]] == [True, False]
    S.aplicar("nes", "Contra (USA)", "/r/Contra (USA).nes", set(), bases, ra)
    assert not arq.exists()


def test_nunca_chuta_jogo_parecido_nem_console_fora(tmp_path):
    bases = _base(tmp_path)
    assert not S.listar("nes", "Contra III", "/r/Contra III.nes", bases, tmp_path)["ok"]
    assert "jogos retrô" in S.listar("ps2", "God of War", "/r/gow.iso", bases, tmp_path)["erro"]
