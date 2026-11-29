"""Commander Multiplayer (2.0 §30): só promete rede com o mesmo arquivo e console com netplay."""
from dc import multiplayer as M

MEUS = [{"titulo": "Super Mario World (USA)", "console": "snes", "hash": "aa"},
        {"titulo": "Contra (USA)", "console": "nes", "hash": "bb"},
        {"titulo": "Tekken 3 (USA)", "console": "psx", "hash": "cc"}]
PAR = [{"titulo": "Super Mario World [USA]", "console": "snes", "hash": "aa"},
       {"titulo": "Contra (USA)", "console": "nes", "hash": "zz"},
       {"titulo": "Tekken 3 (USA)", "console": "psx", "hash": "cc"}]


def test_em_comum_e_ordem():
    cs = M.em_comum(MEUS, PAR)
    assert [(x["titulo"], x["netplay"], x["mesmo_arquivo"]) for x in cs] == [
        ("Super Mario World (USA)", True, True), ("Contra (USA)", True, False), ("Tekken 3 (USA)", False, True)]


def test_preparar_tudo_certo_e_com_falta():
    ok = M.preparar(None, "super mario world", True, PAR, "100.1.2.3", MEUS)
    assert ok.endswith("Pronto: /netplay super mario world convida ele.")
    falta = M.preparar(None, "contra", True, PAR, "100.1.2.3", MEUS)
    assert "Arquivos diferentes" in falta and falta.endswith("tente de novo.")
    assert "não está nos dois" in M.preparar(None, "zelda", True, PAR, "100.1.2.3", MEUS)
    assert "ainda não está ligado" in M.preparar(None, "contra", None, [], None, MEUS)
