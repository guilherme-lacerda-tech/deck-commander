from dc import bot_consoles, consoles_estado as ce


def _dump(raiz, nome):
    d = raiz / "ps4" / nome
    (d / "sce_sys").mkdir(parents=True)
    (d / "eboot.bin").write_bytes(b"x")
    (d / "sce_sys" / "param.sfo").write_bytes(b"x")


def test_estado_e_qualidade(tmp_path):
    exp, roms = tmp_path / "exp", tmp_path / "roms"
    (exp / "estado").mkdir(parents=True)
    (exp / "estado" / "ps4_bb_build").touch()
    _dump(roms, "Bloodborne [CUSA03173]")
    (roms / "ps4" / "lixo").mkdir()
    e = ce.estado(roms, exp)
    assert e["ps4_build"] == "pronto" and e["jogos_ps4"] == [{"titulo": "Bloodborne", "id": "CUSA03173"}]
    r = bot_consoles.responder("ps4", ["qualidade", "minimo"], e)
    ce.aplicar(r["acao"], exp)
    assert ce.estado(roms, exp)["ps4_nivel"] == "minimo"


def test_build_falhou_mostra_erro(tmp_path):
    exp = tmp_path / "exp"
    exp.mkdir()
    (exp / "preparar.log").write_text("=== x início\nfoo.cpp:1: fatal error: xbyak.h: No such file\n"
                                      "FALHA ps4_bb_build (ver log)\n", encoding="utf-8")
    e = ce.estado(tmp_path / "roms", exp)
    assert e["ps4_build"] == "falhou" and "xbyak" in e["ps4_erro"]
    assert "falhou" in bot_consoles.responder("ps4", [], e)["texto"]
