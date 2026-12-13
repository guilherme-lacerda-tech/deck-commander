"""Sessão persistente do Telegram: concorrência entre conversas, fila na mesma conversa, versão nova e autenticação
fora do serviço. Usa um cliente Telethon falso (sem rede)."""
import asyncio
import json
import os
import sys
import threading
import time
from pathlib import Path

import pytest

pytestmark = pytest.mark.skipif(os.name != "posix", reason="socket Unix do asyncio (Deck/Linux)")

from dc import telegram_fontes as TG, telegram_servico as TS  # noqa: E402
from dc.paths import get_paths  # noqa: E402


class Cliente:
    def __init__(self): self.conectado = False
    async def connect(self): self.conectado = True
    async def disconnect(self): self.conectado = False
    def is_connected(self): return self.conectado


@pytest.fixture
def servico(tmp_path, monkeypatch):
    monkeypatch.setenv("DC_ROOT", str(tmp_path))
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    paths = get_paths().ensure()
    log = []

    async def operar(cli, p, op, d):
        log.append(("ini", op, d.get("conversa"), time.monotonic()))
        if op == "pesquisar":
            async with TG._trava_conv(d["conversa"]):
                await asyncio.sleep(1.0)
        elif op == "conversa_enviar":
            async with TG._trava_conv(d["conversa"]):
                await asyncio.sleep(0.05)
        log.append(("fim", op, d.get("conversa"), time.monotonic()))
        return {"ok": True, "op": op}
    monkeypatch.setattr(TG, "_cliente", lambda p: Cliente())
    monkeypatch.setattr(TG, "_operar", operar)
    monkeypatch.setattr(TG, "_protege", lambda p: None)
    loop = asyncio.new_event_loop()
    t = threading.Thread(target=lambda: loop.run_until_complete(TS._servir(paths)), daemon=True)
    t.start()
    fim = time.monotonic() + 5
    while not TS.sock_path(paths).exists() and time.monotonic() < fim:
        time.sleep(0.05)
    yield paths, log
    TS.parar(paths, 5)
    t.join(5)


def _pedir(paths, op, d):
    return TS.pedir(paths, op, d, 10)


def test_conversa_manual_nao_espera_pesquisa_de_outro_bot_e_na_mesma_entra_na_fila(servico):
    paths, log = servico
    res = {}
    th = threading.Thread(target=lambda: res.setdefault("p", _pedir(paths, "pesquisar", {"conversa": "bot_a"})))
    th.start()
    time.sleep(0.2)
    t0 = time.monotonic()
    assert _pedir(paths, "conversa", {"conversa": "bot_a"})["ok"]          # leitura: na hora
    assert _pedir(paths, "conversa_enviar", {"conversa": "bot_b"})["ok"]   # outro bot: na hora
    assert time.monotonic() - t0 < 0.6
    assert _pedir(paths, "conversa_enviar", {"conversa": "bot_a"})["ok"]   # mesmo bot: depois da pesquisa
    th.join()
    fim_pesq = next(x[3] for x in log if x[:3] == ("fim", "pesquisar", "bot_a"))
    fim_env_a = [x[3] for x in log if x[:3] == ("fim", "conversa_enviar", "bot_a")][0]
    assert fim_env_a >= fim_pesq and res["p"]["ok"]


def test_versao_diferente_e_autenticacao_fazem_o_servico_sair(servico, monkeypatch):
    paths, _ = servico
    assert TS.pedir(paths, "enviar_codigo", {}, 5) is None  # autenticação nunca pelo serviço
    fim = time.monotonic() + 5
    while TS.sock_path(paths).exists() and time.monotonic() < fim:
        time.sleep(0.05)
    assert not TS.sock_path(paths).exists()


def test_varios_pedidos_no_reinicio_esperam_o_servico_novo(tmp_path, monkeypatch):
    """Validação real 13/12: 12 pesquisas logo após publicar caíram todas no 'reiniciar'; agora esperam juntas o
    serviço novo (subido uma vez só) em vez de cair no processo dedicado."""
    monkeypatch.setenv("DC_ROOT", str(tmp_path))
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    paths = get_paths().ensure()

    async def operar(cli, p, op, d):
        await asyncio.sleep(0.2)
        return {"ok": True, "conversa": d.get("conversa")}
    monkeypatch.setattr(TG, "_cliente", lambda p: Cliente())
    monkeypatch.setattr(TG, "_operar", operar)
    monkeypatch.setattr(TG, "_protege", lambda p: None)
    subidas = []

    def subir(p):  # no lugar do Popen: sobe o serviço numa thread
        with TS._SUBINDO:
            if not subidas:
                loop = asyncio.new_event_loop()
                threading.Thread(target=lambda: loop.run_until_complete(TS._servir(paths)), daemon=True).start()
            subidas.append(1)
        fim = time.monotonic() + 5
        while not TS._vivo(TS.sock_path(paths)) and time.monotonic() < fim:
            time.sleep(0.05)
    monkeypatch.setattr(TS, "_subir", subir)
    TS.sock_path(paths).parent.mkdir(parents=True, exist_ok=True)
    TS.sock_path(paths).touch()  # socket morto deixado por uma publicação: não pode enganar o cliente
    res = {}
    ts = [threading.Thread(target=lambda c=c: res.__setitem__(c, TS.pedir(paths, "pesquisar", {"conversa": c}, 10)))
          for c in (f"bot{i}" for i in range(12))]
    [t.start() for t in ts]
    [t.join(20) for t in ts]
    assert all(r and r["ok"] for r in res.values()) and len(res) == 12
    TS.parar(paths, 5)
