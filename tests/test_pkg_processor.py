"""Pós-processamento PS3/PS4 com amostras próprias sintéticas (nenhum arquivo comercial).

As 4 funções puras (pkg_divididos, pkg_biblioteca, pkg_auditoria, pkg_executavel) são escritas pelas IAs contra
oráculos próprios. Enquanto não forem publicadas, este teste usa substitutos de referência (tests/_pkg_ref) — só
aqui, nunca no oráculo delas.
"""
import importlib
import importlib.util
import json
import os
import random
import struct
import sys
import zipfile
from pathlib import Path
from types import SimpleNamespace

import pytest

from dc import pkg_processor as pp

REF = Path(__file__).with_name("_pkg_ref")


@pytest.fixture(autouse=True)
def modulos_ia(monkeypatch):
    from dc import modulos_ia
    modulos_ia._verificar.cache_clear()
    for nome in ("pkg_divididos", "pkg_biblioteca", "pkg_auditoria", "pkg_executavel"):
        try:
            modulos_ia.carregar(f"dc.{nome}")  # só o módulo das IAs completo (todos os oráculos) vale
        except ImportError:
            spec = importlib.util.spec_from_file_location(f"dc.{nome}", REF / f"{nome}.py")
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            monkeypatch.setitem(sys.modules, f"dc.{nome}", mod)
    modulos_ia._verificar.cache_clear()
    yield
    modulos_ia._verificar.cache_clear()


def sfo(**campos) -> bytes:
    chaves, valores, ents = b"", b"", b""
    for k, v in campos.items():
        raw = (v.encode() + b"\0") if isinstance(v, str) else struct.pack("<I", v)
        fmt = 0x204 if isinstance(v, str) else 0x404
        ents += struct.pack("<HHIII", len(chaves), fmt, len(raw), len(raw), len(valores))
        chaves += k.encode() + b"\0"
        valores += raw
    kt = 20 + len(ents)
    return struct.pack("<4sIIII", b"\0PSF", 0x101, kt, kt + len(chaves), len(campos)) + ents + chaves + valores


def eboot(cifrado=False, magia=b"\x4f\x15\x3d\x1d", n=300_000) -> bytes:
    if cifrado:
        rnd = random.Random(1)
        corpo = bytes(rnd.getrandbits(8) for _ in range(n))
    else:
        corpo = (b"mov rax, rbx; call sceKernelLoad\x00" * (n // 32 + 1))[:n]
    return magia + corpo[4:]


def ps4_dump(raiz: Path, tid="CUSA99001", cat="gd", ver="01.00", titulo="Jogo Teste", com_eboot=True, cifrado=False):
    (raiz / "sce_sys").mkdir(parents=True)
    (raiz / "sce_sys" / "param.sfo").write_bytes(sfo(TITLE=titulo, TITLE_ID=tid, APP_VER=ver, CATEGORY=cat,
                                                     CONTENT_ID=f"UP0000-{tid}_00-TESTE0000000000"))
    if com_eboot:
        (raiz / "eboot.bin").write_bytes(eboot(cifrado))
    (raiz / "sce_module").mkdir()
    (raiz / "sce_module" / "libc.prx").write_bytes(b"prx" * 100)
    return raiz


def ps3_disco(raiz: Path, tid="BLES99001", titulo="Jogo PS3"):
    (raiz / "PS3_GAME" / "USRDIR").mkdir(parents=True)
    (raiz / "PS3_GAME" / "PARAM.SFO").write_bytes(sfo(TITLE=titulo, TITLE_ID=tid, APP_VER="01.00", CATEGORY="DG"))
    (raiz / "PS3_GAME" / "USRDIR" / "EBOOT.BIN").write_bytes(eboot(magia=b"SCE\x00"))
    (raiz / "PS3_DISC.SFB").write_bytes(b".SFB")
    return raiz


@pytest.fixture
def cfg(tmp_path):
    return pp.config(None, tmp_path / "Emulation" / "roms")


def test_dump_ps4_importado_validado_e_na_fila_do_port(tmp_path, cfg):
    d = ps4_dump(tmp_path / "dl" / "UP0000-CUSA99001_00")
    antes = {p: p.read_bytes() for p in d.rglob("*") if p.is_file()}
    [j] = pp.processar(d, cfg, "h1", "Jogo Teste")
    assert j["fase"] == "concluido", j
    alvo = Path(cfg["biblioteca"]["ps4"]) / "CUSA99001" / "Jogo Teste" / "01.00"
    assert (alvo / "eboot.bin").is_file() and (alvo / "sce_sys" / "param.sfo").is_file()
    assert j["validacao"]["executavel"]["formato"] == "self" and j["validacao"]["executavel"]["legivel"] == "claro"
    assert {p: p.read_bytes() for p in d.rglob("*") if p.is_file()} == antes  # torrent intacto
    mf = json.loads((Path(cfg["trabalho"]) / "manifestos" / f"{j['id']}.json").read_text("utf-8"))
    assert set(mf["arquivos"]) == {"eboot.bin", "sce_sys/param.sfo", "sce_module/libc.prx"}
    assert all(len(v["sha256"]) == 64 for v in mf["arquivos"].values())
    fila = json.loads((Path(cfg["acervo"]) / "port_fila.json").read_text("utf-8"))["itens"]
    assert fila[0]["title_id"] == "CUSA99001" and fila[0]["estado"] == "aguardando_analise_port"
    assert (Path(cfg["acervo"]) / "port_tarefas.jsonl").read_text("utf-8").count("analisar_port") == 1
    assert "importar não quer dizer" in (Path(cfg["trabalho"]) / "avisos.jsonl").read_text("utf-8")
    # o mesmo download de novo: não processa duas vezes
    [dup] = pp.processar(d, cfg, "h1", "Jogo Teste")
    assert dup.get("duplicado") is True


def test_bloodborne_usa_runtime_existente_e_pede_versao(tmp_path, cfg):
    d = ps4_dump(tmp_path / "bb", tid="CUSA00900", titulo="Bloodborne", ver="01.00")
    [j] = pp.processar(d, cfg)
    assert j["port"]["runtime"] == "bbport" and j["port"]["estado"] == "aguardando_atualizacao_01.09"
    assert j["port"]["desenvolvimento"]["estado"] == "em_preparacao"
    assert j["port"]["execucao"] == {"apto": False, "motivo": "runtime_incompativel"}
    pedidos = [json.loads(linha) for linha in (Path(cfg["acervo"]) / "port_tarefas.jsonl").read_text("utf-8").splitlines()]
    assert pedidos[0]["pedido"] == "analisar_port" and pedidos[0]["runtime"] == "bbport"
    assert pedidos[0]["bloqueio_execucao"] == "runtime_incompativel"


def test_atualizacao_sem_base_espera_e_volta_sozinha(tmp_path, cfg):
    up = ps4_dump(tmp_path / "patch", cat="gp", ver="01.09")
    [j] = pp.processar(up, cfg)
    assert j["fase"] == "falha" and j["falha"] == pp.SEM_BASE and j["quarentena"] is True
    base = ps4_dump(tmp_path / "base")
    [b] = pp.processar(base, cfg)
    assert b["fase"] == "concluido"
    jobs = {x["id"]: x for x in pp.jobs(cfg)}
    assert jobs[j["id"]]["fase"] == "concluido"  # refeito quando a base chegou
    assert (Path(cfg["acervo"]) / "ps4" / "CUSA99001" / "Jogo Teste" / "01.09-atualizacao" / "eboot.bin").is_file()
    cat = pp.catalogo(cfg)["ps4"]["CUSA99001"]
    assert cat["base"]["versao"] == "01.00" and cat["atualizacoes"][0]["versao"] == "01.09"


@pytest.mark.parametrize("caso,falha", [
    ("sem_eboot", pp.SEM_EXECUTAVEL), ("eboot_cifrado", pp.PROTEGIDO), ("parcial", pp.INCOMPLETO),
    ("desconhecido", pp.FORMATO_DESCONHECIDO)])
def test_falhas_diferenciadas_preservam_original(tmp_path, cfg, caso, falha):
    d = tmp_path / caso
    if caso == "sem_eboot":
        ps4_dump(d, com_eboot=False)
    elif caso == "eboot_cifrado":
        ps4_dump(d, cifrado=True)
    elif caso == "parcial":
        ps4_dump(d)
        (d / "sce_module" / "big.prx.!qB").write_bytes(b"x")
    else:
        d.mkdir(); (d / "leia.txt").write_text("oi")
    antes = sorted(p.name for p in d.rglob("*"))
    [j] = pp.processar(d, cfg)
    assert j["fase"] == "falha" and j["falha"] == falha, j
    assert sorted(p.name for p in d.rglob("*")) == antes
    assert not (Path(cfg["biblioteca"]["ps4"]) / "CUSA99001").exists() or not any(
        (Path(cfg["biblioteca"]["ps4"]) / "CUSA99001").rglob("eboot.bin"))
    # nada de pasta temporária sobrando
    assert not list(Path(cfg["biblioteca"]["ps4"]).rglob(".dc-importando-*")) if Path(cfg["biblioteca"]["ps4"]).exists() else True


def test_ps3_em_pasta_vai_para_titleid_jogo_versao(tmp_path, cfg):
    d = ps3_disco(tmp_path / "GoW [BLES99001]")
    [j] = pp.processar(d, cfg)
    assert j["fase"] == "concluido", j
    assert (Path(cfg["biblioteca"]["ps3"]) / "BLES99001" / "Jogo PS3" / "01.00" / "PS3_GAME" / "USRDIR" / "EBOOT.BIN").is_file()
    assert j["validacao"]["executavel"]["formato"] == "self"


def test_dump_dividido_fat32_e_unido(tmp_path, cfg):
    d = ps4_dump(tmp_path / "split")
    dados = (d / "eboot.bin").read_bytes()
    (d / "eboot.bin").unlink()
    (d / "eboot.bin.66600").write_bytes(dados[:100_000])
    (d / "eboot.bin.66601").write_bytes(dados[100_000:])
    [j] = pp.processar(d, cfg)
    assert j["fase"] == "concluido", j
    assert (Path(j["destino"]) / "eboot.bin").read_bytes() == dados
    (tmp_path / "split2").mkdir()
    (tmp_path / "split2" / "x.bin.66601").write_bytes(b"a")
    [f] = pp.processar(tmp_path / "split2", cfg)
    assert f["falha"] == pp.INCOMPLETO


def test_zip_e_extraido_com_protecao(tmp_path, cfg):
    d = ps4_dump(tmp_path / "zipme" / "Jogo")
    (tmp_path / "pacote").mkdir()
    with zipfile.ZipFile(tmp_path / "pacote" / "jogo.zip", "w") as z:
        for p in d.rglob("*"):
            if p.is_file():
                z.write(p, p.relative_to(tmp_path / "zipme").as_posix())
    [j] = pp.processar(tmp_path / "pacote", cfg)
    assert j["fase"] == "concluido", j
    ruim = tmp_path / "ruim"; ruim.mkdir()
    with zipfile.ZipFile(ruim / "mal.zip", "w") as z:
        z.writestr("../../fora.txt", "x")
    [f] = pp.processar(ruim, cfg)
    assert f["falha"] == pp.MALFORMADO and not (tmp_path / "fora.txt").exists()


def test_pkg_ps3_guardado_como_protegido(tmp_path, cfg):
    b = bytearray(256); b[:4] = b"\x7fPKG"
    struct.pack_into(">HHIIIIQQQ", b, 4, 0x8000, 1, 128, 1, 144, 28, 256, 192, 64)
    b[48:84] = b"UP9000-BCUS98232_00-GOWABDPATCH00001"
    struct.pack_into(">III", b, 128, 2, 4, 5)
    (tmp_path / "p3").mkdir(); (tmp_path / "p3" / "jogo.pkg").write_bytes(b)
    [j] = pp.processar(tmp_path / "p3", cfg)
    assert j["falha"] == pp.PROTEGIDO and (tmp_path / "p3" / "jogo.pkg").read_bytes() == bytes(b)
    pac = pp.catalogo(cfg)["ps3"]["BCUS98232"]["pacotes"][0]
    assert pac["content_id"] == "UP9000-BCUS98232_00-GOWABDPATCH00001" and pac["formato"] == "ps3_pkg"


def test_pkg_ps4_identificado_sem_decifrar(tmp_path, cfg, monkeypatch):
    from dc import ps4_pkg
    p = tmp_path / "p4"; p.mkdir()
    s = sfo(TITLE="Teste", TITLE_ID="CUSA99002", APP_VER="01.00", CATEGORY="gd")
    b = bytearray(128 + len(s)); b[:4] = b"\x7fCNT"; struct.pack_into(">I", b, 16, 2)
    b[64:100] = b"UP0000-CUSA99002_00-TESTE0000000000"; b[128:] = s
    (p / "x.pkg").write_bytes(b)
    monkeypatch.setattr(ps4_pkg, "listar", lambda c: [dict(nome="param.sfo", offset=128, tamanho=len(s), cifrada=False),
                                                     dict(nome="pfs_image", offset=0, tamanho=1, cifrada=True)])
    [j] = pp.processar(p, cfg)
    assert j["falha"] == pp.PROTEGIDO and j["deteccao"]["title_id"] == "CUSA99002" and j["deteccao"]["tipo"] == "base"


def test_seguranca_link_simbolico_e_sem_sobrescrever(tmp_path, cfg):
    d = ps4_dump(tmp_path / "a")
    try:
        os.symlink(tmp_path / "fora", d / "atalho")
    except (OSError, NotImplementedError):
        pytest.skip("sem permissão para criar link simbólico")
    [j] = pp.processar(d, cfg)
    assert j["falha"] == pp.MALFORMADO


def test_conflito_nunca_sobrescreve(tmp_path, cfg):
    alvo = Path(cfg["biblioteca"]["ps4"]) / "CUSA99001" / "Jogo Teste" / "01.00"
    alvo.mkdir(parents=True); (alvo / "meu.txt").write_text("não mexa")
    [j] = pp.processar(ps4_dump(tmp_path / "x"), cfg)
    assert j["falha"] == pp.CONFLITO and (alvo / "meu.txt").read_text() == "não mexa"
    assert not list(alvo.parent.glob(".dc-importando-*"))


def test_sem_espaco(tmp_path, cfg, monkeypatch):
    monkeypatch.setattr(pp, "_livre", lambda p: 10)
    monkeypatch.setattr(pp, "_mesmo_disco", lambda a, b: False)
    [j] = pp.processar(ps4_dump(tmp_path / "x"), cfg)
    assert j["falha"] == pp.SEM_ESPACO


def test_interrupcao_descarta_temporario_e_refaz(tmp_path, cfg):
    d = ps4_dump(tmp_path / "x")
    st = Path(cfg["biblioteca"]["ps4"]) / "CUSA99001" / "Jogo Teste" / ".dc-importando-abc-0"
    st.mkdir(parents=True); (st / "lixo").write_text("meio")
    pp._salvar_job(cfg, {"id": "abc-0", "fase": "importando", "staging": str(st), "origem": str(d)})
    assert pp.recuperar(cfg) == ["abc-0"] and not st.exists()
    [j] = pp.processar(d, cfg)
    assert j["fase"] == "concluido"


def test_retencao_padrao_nunca_apaga_e_pkg_nunca(tmp_path, cfg):
    [j] = pp.processar(ps4_dump(tmp_path / "x"), cfg, "h9")
    assert pp.avaliar_retencao(cfg, j, {"state": "stoppedUP"}) == (False, "política: manter")
    c2 = {**cfg, "retencao": "liberar_espaco"}
    assert pp.avaliar_retencao(c2, j, {"state": "uploading"}) == (False, "torrent ainda semeando")
    assert pp.avaliar_retencao(c2, j, {"state": "stoppedUP"}) == (True, "liberar_espaco")
    pkgjob = {**j, "deteccao": {**j["deteccao"], "formato": "ps4_pkg"}}
    assert pp.avaliar_retencao(c2, pkgjob, {"state": "stoppedUP"})[0] is False
    apagados = []
    qbt = SimpleNamespace(torrents=lambda: [{"hash": "h9", "state": "stoppedUP"}],
                          delete=lambda h, delete_files=False: apagados.append((h, delete_files)))
    assert pp.aplicar_retencao(cfg, qbt) == [] and apagados == []
    pp.aplicar_retencao(c2, qbt)
    assert apagados == [("h9", True)] and (Path(j["destino"]) / "eboot.bin").is_file()


def test_torrent_incompleto_pela_api(tmp_path, cfg):
    qbt = SimpleNamespace(files=lambda h: [{"name": "a", "progress": 1}, {"name": "b", "progress": 0.5}])
    [j] = pp.processar(ps4_dump(tmp_path / "x"), cfg, "h2", qbt=qbt)
    assert j["falha"] == pp.INCOMPLETO


def test_reverter_vai_para_quarentena(tmp_path, cfg):
    [j] = pp.processar(ps4_dump(tmp_path / "x"), cfg)
    q = pp.reverter(cfg, j["id"], tmp_path / "quarentena")
    assert not Path(j["destino"]).exists() and Path(q).exists()
    assert "base" not in pp.catalogo(cfg)["ps4"]["CUSA99001"]
    [de_novo] = pp.processar(tmp_path / "x", cfg)
    assert de_novo["fase"] == "concluido"


def test_auditoria_somente_leitura(tmp_path, cfg):
    acervo = tmp_path / "acervo_user"
    ps4_dump(acervo / "bom")
    ps4_dump(acervo / "cifrado", cifrado=True, tid="CUSA99003")
    ps4_dump(acervo / "sem_eboot", com_eboot=False, tid="CUSA99004")
    ps3_disco(acervo / "ps3")
    (acervo / "lixo").mkdir(); (acervo / "lixo" / "x.txt").write_text("?")
    antes = sorted((p, p.stat().st_mtime_ns) for p in acervo.rglob("*"))
    r = pp.auditar([acervo])
    assert sorted((p, p.stat().st_mtime_ns) for p in acervo.rglob("*")) == antes
    por = {l["item"].split(os.sep)[-1]: l for l in r["linhas"]}
    assert por["bom"]["reaproveitavel"] is True and por["bom"]["versao"] == "01.00"
    assert por["cifrado"]["novo_dump"] is True and por["cifrado"]["motivo"] == "executavel_cifrado"
    assert por["sem_eboot"]["motivo"] == "executavel_ausente"
    assert por["lixo"]["motivo"] == "formato_desconhecido" and por["lixo"]["novo_dump"] is False
    assert r["resumo"]["total"] == 5
    md = pp.auditoria_md(r)
    assert "| Jogo |" in md and "reaproveitáveis" in md


def test_syncer_desvia_ps4_para_o_processador(tmp_path, monkeypatch):
    from dc import pkg_processor, syncer
    d = ps4_dump(tmp_path / "dl" / "Jogo")
    assert pkg_processor.eh_ps("ps4", d) and pkg_processor.eh_ps(None, d) is False
    (tmp_path / "p").mkdir(); (tmp_path / "p" / "a.pkg").write_bytes(b"\x7fCNT" + bytes(60))
    assert pkg_processor.eh_ps(None, tmp_path / "p")


def test_sync_ponta_a_ponta_e_aviso_no_telegram(tmp_path, monkeypatch):
    from dc import pkg_comandos, syncer
    from dc.paths import get_paths
    from dc.store import Store
    paths = get_paths(tmp_path / "dc").ensure()
    roms = tmp_path / "Emulation" / "roms"
    (paths.config / "deck.json").write_text(json.dumps({"roms_root": str(roms)}))
    monkeypatch.setattr(syncer.ops, "game_running", lambda: False)
    monkeypatch.setattr(syncer, "add_to_steam", lambda *a: [])
    monkeypatch.setenv("DC_PKG_SINCRONO", "1")
    dl = ps4_dump(tmp_path / "dl" / "UP0000-CUSA99001_00")
    t = {"hash": "HH", "name": "Jogo Teste PS4", "state": "uploading", "content_path": str(dl), "category": "ps4"}
    qbt = SimpleNamespace(torrents=lambda *a, **k: [t], files=lambda h: [{"name": "x", "progress": 1}])
    out = syncer.run_sync(paths, Store(paths.db), qbt)
    assert "processando PS3/PS4" in out
    assert (roms / "ps4" / "CUSA99001" / "Jogo Teste" / "01.00" / "eboot.bin").is_file()
    assert "Jogo Teste" in pkg_comandos.responder(paths, roms, [])
    enviados = []
    bot = SimpleNamespace(cfg={"notify_chat": 7}, paths=paths, send=lambda c, m: enviados.append(m))
    pp.notificar(bot)
    assert enviados and "importado" in enviados[0]
    pp.notificar(bot)
    assert len(enviados) == 1  # cada aviso sai uma vez
    assert syncer.run_sync(paths, Store(paths.db), qbt).count("processando") == 0  # torrent não volta
    r = pkg_comandos.responder(paths, roms, ["auditar"])
    assert "reaproveitáveis" in r and (tmp_path / "Emulation" / "acervo" / "auditoria.md").is_file()


def test_ps3_importado_aparece_com_nome_do_jogo_na_biblioteca(tmp_path, cfg):
    from dc import library
    [j] = pp.processar(ps3_disco(tmp_path / "GoW [BLES99001]"), cfg)
    games, _ = library.scan([Path(cfg["biblioteca"]["ps3"]).parent])
    assert [g.title for g in games if g.console == "ps3"] == ["Jogo PS3"]


def test_modulo_das_ias_ausente_vira_adaptador_indisponivel(tmp_path, cfg, monkeypatch):
    from dc import modulos_ia
    monkeypatch.setitem(sys.modules, "dc.pkg_divididos", None)  # import falha como se não existisse
    modulos_ia._verificar.cache_clear()
    [j] = pp.processar(ps4_dump(tmp_path / "x"), cfg)
    assert j["falha"] == pp.SEM_ADAPTADOR and j["sem_modulo"] == "dc.pkg_divididos"


def test_modulo_das_ias_incompleto_nao_entra_em_producao(monkeypatch):
    import types
    from dc import modulos_ia
    falso = types.ModuleType("dc.pkg_auditoria")
    falso.veredito = lambda item: {"reaproveitavel": False, "recuperacao": "x", "novo_dump": False, "motivo": "x"}
    falso.resumo = lambda l: {}
    monkeypatch.setitem(sys.modules, "dc.pkg_auditoria", falso)
    modulos_ia._verificar.cache_clear()
    with pytest.raises(ImportError):
        modulos_ia.carregar("dc.pkg_auditoria")
    modulos_ia._verificar.cache_clear()


def test_versao_curta_de_homebrew_e_normalizada(tmp_path, cfg):
    # OpenOrbis grava APP_VER '1.00' (achado com o homebrew real do dono, 11/12)
    [j] = pp.processar(ps4_dump(tmp_path / "hb", tid="AMPL00001", ver="1.00", titulo="Ampliador"), cfg)
    assert j["fase"] == "concluido", j
    assert j["destino"].replace("\\", "/").endswith("AMPL00001/Ampliador/01.00")


def test_pkg_extra_dentro_do_disco_ps3_nao_vira_outro_jogo(tmp_path, cfg):
    d = ps3_disco(tmp_path / "GoW")
    (d / "PS3_EXTRA" / "D000").mkdir(parents=True)
    b = bytearray(256); b[:4] = b"\x7fPKG"
    struct.pack_into(">HHIIIIQQQ", b, 4, 0x8000, 1, 128, 1, 144, 28, 256, 192, 64)
    b[48:84] = b"UP9000-NPUA70098_00-EXTRA0000000000"
    struct.pack_into(">III", b, 128, 2, 4, 5)
    (d / "PS3_EXTRA" / "D000" / "DATA000.PKG").write_bytes(b)
    dets = pp.detectar(d, pp.listar(d))
    assert [x.formato for x in dets] == ["ps3_pasta"]
