from dc.quedas import arquivo_do_setor, causa, ler

LINHA = ("2026-12-07 13:47:57 ; dur=350 ; lentos=11 ; pior=99.8 ; perdido=167 ; gpu=97 ; vu1=40 ; emu=30 ; "
         "setores=512 ; setor=1234 ; vu_novos=0 ; tex_hd=2 ; pipelines=0 ; video=-")


def test_le_linha_e_diz_causa():
    d = ler(LINHA)
    assert d["perdido"] == 167 and d["video"] == "-"
    assert causa(d) == "carga do disco, desenho (GS) no limite (97%)"


def test_acha_arquivo_pelo_setor():
    tabela = [{"nome": "PERM.WAD", "setor": 10, "tamanho": 4096}]
    assert arquivo_do_setor(111, 100, tabela) == "PERM.WAD"
    assert arquivo_do_setor(113, 100, tabela) == "setor 113"
