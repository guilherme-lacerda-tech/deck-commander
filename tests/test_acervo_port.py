"""Esteira acervo -> fila do Commander Port com arquivos próprios de teste (sem jogo comercial)."""
import json
import os
import sys
import types

import pytest

from dc import acervo_port, content


@pytest.fixture
def acervo_ps_minimo(monkeypatch):
    """Substituto mínimo de dc.acervo_ps (o real é escrito pelas IAs e validado pelas âncoras)."""
    m = types.ModuleType("dc.acervo_ps")

    def formato(cs):
        if any(c.lower().endswith("eboot.bin") for c in cs) and any(c.lower().endswith("sce_sys/param.sfo") for c in cs):
            return {"console": "ps4", "formato": "ps4_pasta", "raiz": ""}
        if any(c.lower().endswith(".pkg") for c in cs):
            return {"console": "ps4", "formato": "ps4_pkg", "raiz": sorted(c for c in cs if c.endswith(".pkg"))[0]}
        return None

    m.formato = formato
    m.estado_port = lambda f, ok: "integridade_falhou" if not ok else {
        "ps4_pasta": "aguardando_analise_port", "ps4_pkg": "aguardando_componentes"}.get(f, "aguardando_analise")
    m.conferir = lambda e, a: {"ok": e == a, "faltando": sorted(set(e) - set(a)),
                               "divergentes": sorted(k for k in set(e) & set(a) if e[k] != a[k]),
                               "extras": sorted(set(a) - set(e))}
    monkeypatch.setitem(sys.modules, "dc.acervo_ps", m)
    import dc
    monkeypatch.setattr(dc, "acervo_ps", m, raising=False)


def _dump_teste(raiz):
    d = raiz / "dl" / "Jogo Teste [CUSA99999]"
    (d / "sce_sys").mkdir(parents=True)
    (d / "eboot.bin").write_bytes(b"\x7fELF" + os.urandom(2048))
    (d / "sce_sys" / "param.sfo").write_bytes(b"\x00PSF" + os.urandom(256))
    (d / "sce_module").mkdir()
    (d / "sce_module" / "libc.prx").write_bytes(os.urandom(512))
    return d


def test_dump_ps4_vai_para_biblioteca_e_fila_do_port(tmp_path, acervo_ps_minimo):
    d = _dump_teste(tmp_path)
    roms = tmp_path / "Emulation" / "roms"
    it = content.ingest(d, "ps4", roms, tmp_path / "q", tmp_path / "w")
    assert it.status == "added" and it.destino.endswith("Jogo Teste [CUSA99999]")
    reg = acervo_port.registrar(d, it.destino and __import__("pathlib").Path(it.destino), "ps4", roms, d.name)
    assert reg["estado"] == "aguardando_analise_port" and reg["integridade"]["ok"] and reg["arquivos"] == 3
    fila = json.loads(acervo_port.fila_path(roms).read_text(encoding="utf-8"))
    assert [x["nome"] for x in fila] == [d.name]
    acervo_port.registrar(d, __import__("pathlib").Path(it.destino), "ps4", roms, d.name)  # de novo: não duplica
    assert len(json.loads(acervo_port.fila_path(roms).read_text(encoding="utf-8"))) == 1


def test_pkg_fica_no_acervo_esperando_componentes_e_copia_corrompida_e_detectada(tmp_path, acervo_ps_minimo):
    from pathlib import Path
    dl = tmp_path / "dl" / "Meu PKG"
    dl.mkdir(parents=True)
    (dl / "EP0000-CUSA99999_00-TESTE.pkg").write_bytes(b"\x7fCNT" + os.urandom(4096))
    roms = tmp_path / "Emulation" / "roms"
    it = content.ingest(dl, "ps4", roms, tmp_path / "q", tmp_path / "w")
    assert it.status == "added" and it.files == [] and Path(it.destino).parent == roms.parent / "acervo" / "ps4"
    assert acervo_port.registrar(dl, Path(it.destino), "ps4", roms)["estado"] == "aguardando_componentes"
    alvo = Path(it.destino) / "EP0000-CUSA99999_00-TESTE.pkg"
    alvo.unlink()  # o acervo usa hardlink: troca o arquivo em vez de escrever no mesmo inode do download
    alvo.write_bytes(b"cortado")  # cópia danificada
    reg = acervo_port.registrar(dl, Path(it.destino), "ps4", roms)
    assert reg["estado"] == "integridade_falhou" and reg["integridade"]["divergentes"]
