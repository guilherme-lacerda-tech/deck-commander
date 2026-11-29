"""Update Guardian 2.0 (2.0 §16): versões, fixar/liberar, voltar; instalação "system" não finge que fez."""
import subprocess

from dc import emuladores as E, guardiao


def fake(saidas, chamadas):
    def run(cmd, **k):
        chamadas.append(cmd)
        chave = " ".join(cmd[:3])
        for pref, out in saidas.items():
            if " ".join(cmd).startswith(pref):
                return subprocess.CompletedProcess(cmd, 0, out, "")
        return subprocess.CompletedProcess(cmd, 0, "", "")
    return run


LISTA = ("org.ppsspp.PPSSPP\t1.20.4\tuser\tabc\n"
         "net.pcsx2.PCSX2\tv2.6.3\tsystem\tdef\n")


def test_lista_com_atualizacao_e_fixado():
    ch = []
    run = fake({"flatpak list": LISTA, "flatpak mask --user": "org.ppsspp.PPSSPP\n",
                "flatpak remote-ls --updates --user": "org.ppsspp.PPSSPP\n"}, ch)
    t = E.texto(run, estado={"PPSSPP": {"anteriores": [{"versao": "x"}]}})
    assert "• PPSSPP 1.20.4 — 🔒 fixado, atualização esperando (não instala: fixado), 1 versão(ões) anterior(es)" in t
    assert "• PCSX2 v2.6.3" in t


def test_fixar_user_e_system():
    ch = []
    run = fake({"flatpak list": LISTA}, ch)
    assert E.fixar("ppsspp", True, run).startswith("PPSSPP fixado na versão 1.20.4")
    assert ["flatpak", "mask", "--user", "org.ppsspp.PPSSPP"] in ch
    r = E.fixar("pcsx2", True, run)
    assert "senha de administrador" in r and not any(c[:2] == ["flatpak", "mask"] and "net.pcsx2.PCSX2" in c for c in ch)


def test_guardiao_guarda_versao_anterior(tmp_path):
    home = tmp_path / "h"
    cfg = home / guardiao.EMULADORES["PPSSPP"]["config"]
    (cfg / "PSP/SYSTEM").mkdir(parents=True)
    (cfg / "PSP/SYSTEM/ppsspp.ini").write_text("x")
    versoes = {"v": "c1"}

    def run(cmd, **k):
        if cmd[:3] == ["flatpak", "info", "--show-commit"]:
            return subprocess.CompletedProcess(cmd, 0 if "PPSSPP" in cmd[-1] else 1, versoes["v"] if "PPSSPP" in cmd[-1] else "", "")
        return subprocess.CompletedProcess(cmd, 0, "", "")
    g = guardiao.Guardiao(home, tmp_path / "d", run=run)
    g.rodada()
    versoes["v"] = "c2"
    g.rodada()
    assert g.estado["PPSSPP"]["versao"] == "c2" and g.estado["PPSSPP"]["anteriores"][-1]["versao"] == "c1"


def test_voltar_sem_historico_explica():
    class G:
        estado = {}
    assert "Ainda não tenho versão anterior" in E.voltar("ppsspp", G())
