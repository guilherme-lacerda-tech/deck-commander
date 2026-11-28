"""Atualização automática dos ports instalados (pedido do dono, 28/11/2026). Saves nunca podem mudar."""
import io
import json
import subprocess
import time

import pytest

from dc import ports_atualizar as PA
from dc import ports_nativos
from dc.paths import get_paths


class Resp(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def geturl(self):
        return "https://objects.githubusercontent.com/x"


@pytest.fixture
def deck(tmp_path, monkeypatch):
    home = tmp_path / "home"
    raiz = home / "Games/DKB-Recomp"
    (raiz / "game/profile/save").mkdir(parents=True)
    (raiz / "game/profile/save/slot1.bin").write_bytes(b"meu progresso")
    (raiz / "game/dkb.ini").write_text("lang = pt-BR\n")
    (raiz / "game/dkb-install.json").write_text(json.dumps({"release": "0.5.3+ee62822"}))
    (raiz / "setup").mkdir()
    (raiz / "setup/velho.txt").write_text("setup 0.5.3")
    paths = get_paths(tmp_path / "dc").ensure()
    (paths.state / "ports-releases.json").write_text(json.dumps({"dkb": {"versao": "v0.5.4"}}))
    return paths, home, raiz


def abrir(req, timeout):
    if "expanded_assets" in req.full_url:
        return Resp(b'<a href="/x/releases/download/v0.5.4/DKB-Setup-0.5.4+364bffc-x86_64.AppImage">')
    assert req.full_url.endswith("/releases/download/v0.5.4/DKB-Setup-0.5.4+364bffc-x86_64.AppImage")
    return Resp(b"appimage")


def instalador(raiz, mexe_no_save=False, falha=False):
    def rodar(cmd, cwd=None, **kw):
        if "--appimage-extract" in cmd:
            (cwd / "squashfs-root").mkdir()
            return subprocess.CompletedProcess(cmd, 0)
        assert cmd[cmd.index("--dest") + 1] == str(raiz / "game") and "--no-update-check" in cmd
        if falha:
            return subprocess.CompletedProcess(cmd, 1)
        (raiz / "game/dkb-install.json").write_text(json.dumps({"release": "0.5.4+364bffc"}))
        if mexe_no_save:
            (raiz / "game/profile/save/slot1.bin").write_bytes(b"estragado")
        return subprocess.CompletedProcess(cmd, 0)
    return rodar


def test_catalogo_tem_o_bananza_com_atualizacao():
    p = next(x for x in ports_nativos.catalogo(get_paths("/x")) if x["id"] == "dkb")
    assert p["instalacao"]["preservar"] == ["game/profile", "game/dkb.ini"]


def test_pendente_compara_versoes(deck):
    paths, home, _ = deck
    assert PA.pendentes(paths, home=home) == [{"id": "dkb", "jogo": "Donkey Kong Bananza", "instalada": "0.5.3+ee62822",
                                               "nova": "v0.5.4"}]
    assert PA.numeros("v0.5.10") > PA.numeros("0.5.9+abc")


def test_atualiza_preserva_saves_e_guarda_setup_anterior(deck):
    paths, home, raiz = deck
    msg = PA.atualizar(paths, "dkb", home=home, abrir=abrir, rodar=instalador(raiz), jogo_aberto=lambda: False)
    assert msg.startswith("✅") and "0.5.3+ee62822 → 0.5.4+364bffc" in msg
    assert (raiz / "game/profile/save/slot1.bin").read_bytes() == b"meu progresso"
    assert (raiz / "setup-anterior/velho.txt").exists() and (raiz / "setup/setup.AppImage").exists()
    assert PA.pendentes(paths, home=home) == []


def test_instalador_que_mexe_no_save_e_desfeito(deck):
    paths, home, raiz = deck
    msg = PA.atualizar(paths, "dkb", home=home, abrir=abrir, rodar=instalador(raiz, mexe_no_save=True),
                       jogo_aberto=lambda: False)
    assert "restaurado da cópia" in msg
    assert (raiz / "game/profile/save/slot1.bin").read_bytes() == b"meu progresso"


def test_falha_mantem_setup_e_saves(deck):
    paths, home, raiz = deck
    msg = PA.atualizar(paths, "dkb", home=home, abrir=abrir, rodar=instalador(raiz, falha=True),
                       jogo_aberto=lambda: False)
    assert msg.startswith("❌") and "saves estão intactos" in msg
    assert (raiz / "setup/velho.txt").exists() and not (raiz / "setup-novo").exists()
    assert (raiz / "game/profile/save/slot1.bin").read_bytes() == b"meu progresso"
    assert PA.ler_estado(paths)["dkb"]["situacao"] == "falhou"


def test_espera_jogo_fechar_e_tomada(deck):
    paths, home, raiz = deck
    assert "fechar o jogo" in PA.atualizar(paths, "dkb", home=home, abrir=abrir, rodar=instalador(raiz),
                                           jogo_aberto=lambda: True)
    assert "tomada" in PA.atualizar(paths, "dkb", home=home, abrir=abrir, rodar=instalador(raiz),
                                    jogo_aberto=lambda: False, na_tomada=lambda: False)
    assert json.loads((raiz / "game/dkb-install.json").read_text())["release"] == "0.5.3+ee62822"


def test_falha_nao_vira_laco_de_tentativas(deck):
    """Falha real 28/11/2026: após falhar, a manutenção retentava a cada ~50 s (5 backups em 3 minutos)."""
    paths, home, raiz = deck
    PA.atualizar(paths, "dkb", home=home, abrir=abrir, rodar=instalador(raiz, falha=True), jogo_aberto=lambda: False)
    assert not PA.pode_tentar_sozinho(paths, "dkb", "v0.5.4")  # mesma versão: espera 24 h
    e = PA.ler_estado(paths)["dkb"]
    assert PA.pode_tentar_sozinho(paths, "dkb", "v0.5.4", agora=e["ultima_falha"] + 25 * 3600)
    PA.atualizar(paths, "dkb", home=home, abrir=abrir, rodar=instalador(raiz, falha=True), jogo_aberto=lambda: False)
    assert PA.ler_estado(paths)["dkb"]["falhas"] == 2
    assert not PA.pode_tentar_sozinho(paths, "dkb", "v0.5.4", agora=time.time() + 30 * 86400)  # bloqueada
    assert PA.pode_tentar_sozinho(paths, "dkb", "v0.5.5")  # versão nova: tenta de novo


def test_instalador_recebe_a_tela_do_deck(tmp_path):
    """Falha real 28/11/2026: dkb_shaders saiu com "no Vulkan device" porque rodava sem DISPLAY pelo systemd."""
    (tmp_path / "gamescope-environment").write_text("DISPLAY=:0" + chr(10) + "GAMESCOPE_WAYLAND_DISPLAY=gamescope-0" + chr(10))
    env = PA.ambiente_grafico({"HOME": "/home/deck"}, runtime=tmp_path)
    assert env["DISPLAY"] == ":0" and env["WAYLAND_DISPLAY"] == "gamescope-0" and env["XDG_RUNTIME_DIR"] == str(tmp_path)
    assert PA.ambiente_grafico({"DISPLAY": ":1"}, runtime=tmp_path)["DISPLAY"] == ":1"  # não sobrescreve
    assert "DISPLAY" not in PA.ambiente_grafico({}, runtime=tmp_path / "nada")  # sem gamescope: segue sem tela


def test_copias_de_seguranca_nao_acumulam(deck):
    """Falha real 28/11/2026: 19 cópias acumuladas pelo laço de tentativas."""
    paths, home, raiz = deck
    pasta = paths.state / "ports-backup"
    pasta.mkdir(parents=True, exist_ok=True)
    for i in range(6):
        (pasta / f"dkb-20260101-00000{i}.tgz").write_bytes(b"x")
    PA.atualizar(paths, "dkb", home=home, abrir=abrir, rodar=instalador(raiz), jogo_aberto=lambda: False)
    assert len(list(pasta.glob("dkb-*.tgz"))) == 3
