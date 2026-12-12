import importlib.util
import random
import struct
import sys
from pathlib import Path

import pytest

from dc import pkg_processor as pp
from dc import vault


def _sfo(**campos):
    chaves = valores = ents = b""
    for k, v in campos.items():
        raw = v.encode() + b"\0"; ents += struct.pack("<HHIII", len(chaves), 0x204, len(raw), len(raw), len(valores))
        chaves += k.encode() + b"\0"; valores += raw
    kt = 20 + len(ents)
    return struct.pack("<4sIIII", b"\0PSF", 0x101, kt, kt + len(chaves), len(campos)) + ents + chaves + valores


def _dump(root: Path, *, encrypted=False):
    (root / "sce_sys").mkdir(parents=True)
    (root / "sce_sys" / "param.sfo").write_bytes(_sfo(TITLE="Vault Test", TITLE_ID="CUSA99111", APP_VER="01.00", CATEGORY="gd"))
    body = bytes(random.Random(1).getrandbits(8) for _ in range(300000)) if encrypted else (b"mov rax, rbx; call sceKernelLoad\0" * 10000)
    (root / "eboot.bin").write_bytes(b"\x4f\x15\x3d\x1d" + body[4:300000])
    return root


@pytest.fixture(autouse=True)
def _modulos(monkeypatch):
    from dc import modulos_ia
    ref = Path(__file__).with_name("_pkg_ref")
    modulos_ia._verificar.cache_clear()
    for nome in ("pkg_divididos", "pkg_biblioteca", "pkg_auditoria", "pkg_executavel"):
        spec = importlib.util.spec_from_file_location(f"dc.{nome}", ref / f"{nome}.py")
        mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
        monkeypatch.setitem(sys.modules, f"dc.{nome}", mod)
    yield
    modulos_ia._verificar.cache_clear()


def test_confirmacao_separa_administracao_da_validacao_e_encaminha(tmp_path):
    cfg = pp.config(None, tmp_path / "roms")
    original = _dump(tmp_path / "dump")
    antes = {p.relative_to(original): p.read_bytes() for p in original.rglob("*") if p.is_file()}
    item = vault.registrar(original, cfg)
    assert not item["administrativo"]["confirmado"] and item["tecnico"]["apto"]
    encaminhado = vault.confirmar(cfg, item["id"], "dump pessoal conferido pelo administrador")
    assert encaminhado["encaminhamento"]["estado"] == "encaminhado"
    assert (Path(cfg["acervo"]) / "port_fila.json").is_file()
    assert {p.relative_to(original): p.read_bytes() for p in original.rglob("*") if p.is_file()} == antes
    assert vault.registrar(original, cfg)["duplicado"] is True


def test_confirmacao_nao_ultrapassa_bloqueio_tecnico(tmp_path):
    cfg = pp.config(None, tmp_path / "roms")
    origem = _dump(tmp_path / "incompleto")
    (origem / "eboot.bin").unlink()  # estrutura inválida: confirmação não pode preencher o executável ausente
    item = vault.registrar(origem, cfg)
    assert not item["tecnico"]["apto"]
    bloqueado = vault.confirmar(cfg, item["id"], "dump pessoal")
    assert bloqueado["administrativo"]["confirmado"]
    assert bloqueado["encaminhamento"]["estado"] == "bloqueado_tecnico"
    assert not (Path(cfg["acervo"]) / "port_fila.json").exists()


def test_confirmacao_dos_bytes_antigos_nao_autoriza_outros(tmp_path):
    cfg = pp.config(None, tmp_path / "roms")
    original = _dump(tmp_path / "dump")
    item = vault.registrar(original, cfg)
    item = vault.confirmar(cfg, item["id"], "dump próprio")
    identidade_antiga = item["identidade"]
    (original / "novo.dat").write_bytes(b"conteudo substituido")
    item = vault.encaminhar(cfg, item["id"])
    assert not item["administrativo"]["confirmado"]
    assert item["administrativo"]["historico"][0]["identidade"] == identidade_antiga
    assert item["identidade"] != identidade_antiga
    assert item["encaminhamento"]["estado"] == "aguardando_confirmacao_administrativa"
    assert vault.listar(cfg)[0]["eventos"][-1]["tipo"] == "revalidado"


def test_arquivo_vault_corrompido_nao_e_silenciosamente_sobrescrito(tmp_path):
    cfg = pp.config(None, tmp_path / "roms")
    arquivo = Path(cfg["acervo"]) / "commander-vault.json"
    arquivo.parent.mkdir(parents=True)
    arquivo.write_text("{incompleto", encoding="utf-8")
    with pytest.raises(ValueError):
        vault.registrar(_dump(tmp_path / "dump"), cfg)
    assert arquivo.read_text(encoding="utf-8") == "{incompleto"
