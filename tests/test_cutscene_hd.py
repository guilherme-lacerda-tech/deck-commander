from dc import cutscene_hd as c


def test_videos_sem_repetir_e_com_lba(tmp_path, monkeypatch):
    iso = tmp_path / "d.iso"
    iso.write_bytes(b"x")
    toc = [{"nome": "B.PSS", "tamanho": 10, "setor": 7}, {"nome": "A.PSS", "tamanho": 10, "setor": 2},
           {"nome": "B.PSS", "tamanho": 10, "setor": 7}, {"nome": "S.VPK", "tamanho": 10, "setor": 9}]
    monkeypatch.setattr(c, "entradas", lambda _: toc)
    monkeypatch.setattr(c, "_iso_arquivo", lambda f, nome: (100 * 2048, 0))
    assert [(v["nome"], v["lba"]) for v in c.videos(iso)] == [("A.PSS", 102), ("B.PSS", 107)]
