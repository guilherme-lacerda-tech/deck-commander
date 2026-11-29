"""Agente do RG505 no PC: lê as pastas pela saída do ADB (sem aparelho nos testes)."""
import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location("ag", Path(__file__).resolve().parents[1] / "tools/pc/rg505_agente.py")
ag = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ag)


def test_raizes_incluem_cartao_e_biblioteca():
    assert ag.raizes("7629-D7E8\nE407-EB92\nemulated\nself") == [
        "/sdcard/ROMS", "/storage/7629-D7E8", "/storage/7629-D7E8/RG505-Library/ROMS",
        "/storage/E407-EB92", "/storage/E407-EB92/RG505-Library/ROMS"]


def test_jogos_por_pasta_ignora_pastas_do_emulador():
    r = "/storage/7629-D7E8"
    saida = "\n".join([
        f"{r}/PSP/0346 - Daxter (USA).iso",
        f"{r}/3DS/Pokemon X (Europe).3ds",
        f"{r}/3DS/config/qt-config.ini",
        f"{r}/3DS/nand/data/x.bin",
        f"{r}/CUBE/Luigi's Mansion (USA).7z",
        f"{r}/MS/Double Dragon (World).sms",
        f"{r}/Music/song.zip",
        f"{r}/solto.iso",
    ])
    js = ag.jogos_de(saida, r)
    assert [(j["titulo"], j["console"]) for j in js] == [
        ("Daxter (USA)", "psp"), ("Pokemon X (Europe)", "3ds"), ("Luigi's Mansion (USA)", "gc"),
        ("Double Dragon (World)", "mastersystem")]


def test_espaco_do_df():
    df = ("Filesystem 1K-blocks Used Available Use% Mounted on\n"
          "/dev/fuse 100000000 40000000 60000000 40% /storage/emulated\n"
          "/dev/block/vold/public:179,1 500000000 100000000 400000000 20% /storage/7629-D7E8\n"
          "tmpfs 1000 0 1000 0% /mnt\n")
    assert ag.espaco(df) == [{"onde": "Interno", "livre_gb": 61, "total_gb": 102},
                             {"onde": "SD 7629-D7E8", "livre_gb": 410, "total_gb": 512}]


def test_escolhe_o_cartao_com_mais_espaco():
    df = ("Filesystem 1K-blocks Used Available Use% Mounted on\n"
          "/dev/fuse 100 40 60 40% /storage/emulated\n"
          "/dev/a 500000000 100000000 400000000 20% /storage/7629-D7E8\n"
          "/dev/b 2000000 1000000 1000000 50% /storage/E407-EB92\n")
    assert ag.cartao(df) == "/storage/7629-D7E8"


def test_aspas_seguras_no_shell():
    fecha = "'" + chr(92) + "''"  # ' \ ' ' : fecha a aspa, aspa escapada, reabre
    assert ag._q("God of War (BR) 'x'.iso") == "'God of War (BR) " + fecha + "x" + fecha + ".iso'"


def test_problemas_do_rg505():
    arm = [{"onde": "SD 7629-D7E8", "livre_gb": 2, "total_gb": 512}, {"onde": "SD E407-EB92", "livre_gb": 1, "total_gb": 2}]
    ps = ag.problemas(arm, "W daijishou_logging_service: java.lang.SecurityException: Permission Denial: reading")
    assert ps == ["pouco espaço no SD 7629-D7E8: 2 GB livres",
                  "Daijishō sem permissão para uma pasta: a sincronização falha e recomeça sem parar (gasta bateria)"]
    assert ag.problemas([], "") == []


def test_encoder_do_sunshine():
    assert ag.encoder_sunshine("x = 1\nencoder = nvenc\n") == "nvenc"
    assert ag.encoder_sunshine("") == "automático"


def test_endereco_pelo_anuncio_da_rede():
    saida = ("List of discovered mdns services\n"
             "adb-RG505002890510-GgFhCh\t_adb-tls-connect._tcp\t192.0.2.24:41234\n"
             "adb-outro-xyz\t_adb-tls-connect._tcp\t192.0.2.30:5555\n")
    assert ag.endereco_mdns(saida) == "192.0.2.24:41234"
    assert ag.endereco_mdns("List of discovered mdns services\n") is None
