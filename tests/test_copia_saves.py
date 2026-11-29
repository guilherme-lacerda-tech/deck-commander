"""Pedido 12/11/2026: saves do jogo guardados sozinhos (5 últimas versões), antes de cada sessão."""
import os

from dc import copia_saves as C
from dc.paths import get_paths


def _ambiente(tmp_path, monkeypatch):
    monkeypatch.setenv("DC_BACKUP_DIR", str(tmp_path / "bk"))
    monkeypatch.setenv("HOME", str(tmp_path)); monkeypatch.setenv("USERPROFILE", str(tmp_path))
    card = tmp_path / "memcards" / "Castlevania_1.mcd"
    card.parent.mkdir(parents=True)
    card.write_bytes(b"save 0")
    listar = lambda gid: [{"origem": str(card), "destino": "{EMU}/memcards/Castlevania_1.mcd"}]  # noqa: E731
    return get_paths(), card, listar


def _mexe(card, conteudo, t):
    card.write_bytes(conteudo); os.utime(card, (t, t))


def test_guarda_so_quando_muda_e_fica_com_as_5_ultimas(tmp_path, monkeypatch):
    paths, card, listar = _ambiente(tmp_path, monkeypatch)
    monkeypatch.setattr(C, "datetime", _Relogio(0))
    _mexe(card, b"save 0", 1000)
    assert C.guardar(paths, "sotn", listar=listar)
    assert C.guardar(paths, "sotn", listar=listar) is None  # nada mudou: não duplica
    for i in range(1, 8):
        monkeypatch.setattr(C, "datetime", _Relogio(i))
        _mexe(card, f"save {i}".encode(), 1000 + i)
        C.guardar(paths, "sotn", listar=listar)
    cs = C.copias(paths, "sotn")
    assert len(cs) == 5
    assert (cs[0] / "emulador/memcards/Castlevania_1.mcd").read_bytes() == b"save 7"


def test_voltar_devolve_e_guarda_o_atual_antes(tmp_path, monkeypatch):
    paths, card, listar = _ambiente(tmp_path, monkeypatch)
    monkeypatch.setattr(C, "datetime", _Relogio(1)); _mexe(card, b"bom", 1000); C.guardar(paths, "sotn", listar=listar)
    monkeypatch.setattr(C, "datetime", _Relogio(2)); _mexe(card, b"estragado", 2000)
    C.voltar(paths, "sotn", 1, listar=listar)
    assert card.read_bytes() == b"bom"
    assert (C.copias(paths, "sotn")[0] / "emulador/memcards/Castlevania_1.mcd").read_bytes() == b"estragado"


def test_voltar_para_a_mais_antiga_ainda_mantem_cinco_copias(tmp_path, monkeypatch):
    paths, card, listar = _ambiente(tmp_path, monkeypatch)
    for i in range(5):
        monkeypatch.setattr(C, "datetime", _Relogio(i))
        _mexe(card, f"save {i}".encode(), 1000 + i)
        C.guardar(paths, "sotn", listar=listar)
    escolhida = C.copias(paths, "sotn")[-1]
    monkeypatch.setattr(C, "datetime", _Relogio(10)); _mexe(card, b"atual", 2000)
    C.voltar(paths, "sotn", 5, listar=listar)
    assert card.read_bytes() == b"save 0"
    # Time Machine (28/11/2026): ficam as 5 mais novas (inclui o "atual" guardado antes de voltar) E a escolhida
    assert len(C.copias(paths, "sotn")) == 6
    assert escolhida in C.copias(paths, "sotn")
    assert (C.copias(paths, "sotn")[0] / "emulador/memcards/Castlevania_1.mcd").read_bytes() == b"atual"


def test_retroarch_grava_o_save_do_jogo_sem_esperar_fechar():
    from dc import retro_hacks as R
    assert 'autosave_interval = "10"' in R.cfg_retroarch("")


def test_pcsx2_ring_pushes_previous_save_one_position_back(tmp_path):
    base = "SLES-54186 (CRC)"
    for n in range(1, 11):
        (tmp_path / f"{base}.{n:02d}.p2s").write_bytes(f"save{n}".encode())
    backup = tmp_path / f"{base}.01.p2s.backup"; backup.write_bytes(b"old-save1")
    assert C.girar_historico_pcsx2(backup)
    assert (tmp_path / f"{base}.01.p2s").read_bytes() == b"save1"  # L4 novo: intocado
    assert (tmp_path / f"{base}.02.p2s").read_bytes() == b"old-save1"
    assert (tmp_path / f"{base}.03.p2s").read_bytes() == b"save2"
    assert (tmp_path / f"{base}.10.p2s").read_bytes() == b"save9"
    assert not backup.exists()


def test_monitor_pcsx2_espera_quietude_antes_de_girar(tmp_path):
    """O histórico não disputa o diretório de estados no instante em que L4 ainda está gravando."""
    base = "SLES-54186 (CRC)"
    (tmp_path / f"{base}.01.p2s").write_bytes(b"novo")
    backup = tmp_path / f"{base}.01.p2s.backup"

    class Parar:
        n = 0
        def wait(self, _every):
            self.n += 1
            if self.n == 1:
                backup.write_bytes(b"anterior")
            return self.n >= 3  # duas leituras: ainda não pode renomear

    C.monitorar_pcsx2(Parar(), tmp_path)
    assert backup.exists() and not (tmp_path / f"{base}.02.p2s").exists()

    backup.unlink()

    class PararCompleto:
        n = 0
        def wait(self, _every):
            self.n += 1
            if self.n == 1:
                backup.write_bytes(b"anterior")
            return self.n >= 6  # leituras extras evitam granularidade de timestamp do Windows no teste

    C.monitorar_pcsx2(PararCompleto(), tmp_path)
    assert not backup.exists() and (tmp_path / f"{base}.02.p2s").read_bytes() == b"anterior"


class _Relogio:
    def __init__(self, s):
        self.s = s

    def now(self, tz=None):
        from datetime import datetime
        return datetime(2026, 11, 12, 10, 0, self.s, tzinfo=tz)


def test_bot_lista_e_volta_a_copia(tmp_path, monkeypatch):
    from dc import bot, ops
    paths = get_paths(tmp_path / "dc").ensure()
    card = tmp_path / "Castlevania_1.mcd"
    listar = lambda gid: [{"origem": str(card), "destino": "{EMU}/memcards/Castlevania_1.mcd"}]  # noqa: E731
    monkeypatch.setattr(C, "_saves", listar)
    monkeypatch.setattr(C.voltar, "__defaults__", (1, listar))
    monkeypatch.setattr(ops, "game_running", lambda: False)
    x = bot.Bot(paths, "T"); x.cfg["allowed"] = [1]
    monkeypatch.setattr(x, "_map", lambda: {"psx-sotn": {"title": "Castlevania", "console": "psx", "rom": "/x"}})
    assert "nenhuma cópia" in x.handle(1, 1, "/saves copias castlevania")
    monkeypatch.setattr(C, "datetime", _Relogio(1)); _mexe(card, b"bom", 1000); C.guardar(paths, "psx-sotn", listar=listar)
    assert "1. 2026-11-12 10-00-01 UTC" in x.handle(1, 1, "/saves copias castlevania")
    monkeypatch.setattr(C, "datetime", _Relogio(2)); _mexe(card, b"ruim", 2000)
    assert "voltaram" in x.handle(1, 1, "/saves voltar castlevania 1")
    assert card.read_bytes() == b"bom"


def test_time_machine_guarda_dias_e_semanas_e_protegidas(tmp_path):
    """2.0 §14: erro percebido dias depois ainda tem cópia; protegida nunca sai; 2 semanas sem jogar não apaga as 5."""
    from datetime import datetime as D, timezone as Z
    base = tmp_path / "c"
    agora = D(2026, 11, 28, 12, tzinfo=Z.utc).timestamp()

    def pasta(dias, h=0):
        t = D.fromtimestamp(agora - dias * 86400 - h * 3600, Z.utc)
        p = base / t.strftime("%Y-%m-%d_%H-%M-%S")
        p.mkdir(parents=True)
        return p
    recentes = [pasta(0, h) for h in range(1, 13)]  # 12 nas últimas 12 h
    dias = [pasta(d) for d in (2, 3, 4)]
    semanas = [pasta(d) for d in (10, 11, 20, 70)]
    velha_protegida = pasta(200)
    (velha_protegida / "PROTEGIDA").write_text("x")
    fica = C.reter(recentes + dias + semanas + [velha_protegida], agora)
    assert set(recentes[:10]) <= fica and recentes[11] not in fica
    assert set(dias) <= fica and velha_protegida in fica
    assert semanas[0] in fica and semanas[1] not in fica  # 10 e 11 dias = mesma semana: fica uma
    assert semanas[3] not in fica  # 70 dias: além das 8 semanas


def test_duas_semanas_sem_jogar_mantem_as_cinco(tmp_path):
    from datetime import datetime as D, timezone as Z
    agora = D(2026, 11, 28, tzinfo=Z.utc).timestamp()
    ps = []
    for s in range(8):  # mesma sessão, 15 dias atrás
        p = tmp_path / D.fromtimestamp(agora - 15 * 86400 + s, Z.utc).strftime("%Y-%m-%d_%H-%M-%S")
        p.mkdir(); ps.append(p)
    assert len(C.reter(ps, agora)) == 5


def test_bot_protege_copia(tmp_path, monkeypatch):
    from dc import bot
    paths = get_paths(tmp_path / "dc").ensure()
    card = tmp_path / "Castlevania_1.mcd"
    listar = lambda gid: [{"origem": str(card), "destino": "{EMU}/memcards/Castlevania_1.mcd"}]  # noqa: E731
    x = bot.Bot(paths, "T"); x.cfg["allowed"] = [1]
    monkeypatch.setattr(x, "_map", lambda: {"psx-sotn": {"title": "Castlevania", "console": "psx", "rom": "/x"}})
    monkeypatch.setattr(C, "datetime", _Relogio(1)); _mexe(card, b"bom", 1000); C.guardar(paths, "psx-sotn", listar=listar)
    assert "protegida" in x.handle(1, 1, "/saves proteger castlevania 1")
    assert "🔒" in x.handle(1, 1, "/saves copias castlevania")
