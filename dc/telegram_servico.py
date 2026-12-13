"""Sessão do Telegram persistente (13/12): um processo só segura a sessão MTProto e atende todos (API, bot, painel).

Por quê (medido no Deck): cada operação abria um processo novo e uma conexão nova, com 1,2 a 1,9 s de custo fixo; a
janela de conversa consulta a cada 4 s por aparelho, e uma pesquisa de 20-30 s bloqueava a conversa (a sessão é um
arquivo SQLite: dois processos davam "database is locked"). Com um cliente só:
  - operações em conversas diferentes rodam ao mesmo tempo (asyncio): a conversa manual não espera a pesquisa;
  - na MESMA conversa, quem envia (pesquisa, toque, envio manual) entra em fila (telegram_fontes._trava_conv), para as
    respostas do bot não se misturarem; leitura não espera ninguém;
  - sem custo de conexão por operação; reconecta sozinho; limite do Telegram (FloodWait) volta como aviso com espera.

As operações são as mesmas de dc.telegram_fontes (mesmas regras: só conversas cadastradas). Autenticação (código,
senha, revogar) continua só no processo dedicado: o serviço recusa e sai para liberar a sessão.

Socket Unix em <state>/telegram.sock (0600, só o usuário). Sobe sob demanda (dc.bibliotecas.telegram), sai sozinho
depois de 15 min sem uso, e quando o código muda (atualização): o próximo pedido sobe a versão nova.
"""
from __future__ import annotations

import asyncio
import json
import os
import sys
import threading
import time
from pathlib import Path

OCIOSO_S = 15 * 60
ARQUIVOS_VERSAO = ("telegram_fontes.py", "telegram_servico.py", "telegram_catalogo.py", "telegram_inventario.py",
                   "catalogo_downloads.py")


def sock_path(paths) -> Path:
    return Path(paths.state) / "telegram.sock"


def trava_path(paths) -> Path:
    return Path(paths.state) / "telegram-sessao.lock"


def versao() -> str:
    base = Path(__file__).resolve().parent
    partes = []
    for n in ARQUIVOS_VERSAO:
        try:
            st = (base / n).stat()
            partes.append(f"{n}:{st.st_size}:{int(st.st_mtime)}")
        except OSError:
            partes.append(n + ":-")
    return "|".join(partes)


async def _servir(paths) -> None:
    from . import telegram_fontes as TG
    cli = TG._cliente(paths)
    await cli.connect()
    minha = versao()
    estado = {"ultimo": time.monotonic(), "sair": False, "ativos": 0}

    async def atender(reader, writer):
        estado["ativos"] += 1
        try:
            linha = await asyncio.wait_for(reader.readline(), 10)
            req = json.loads(linha or b"{}")
            op, d = str(req.get("op") or ""), req.get("dados") or {}
            estado["ultimo"] = time.monotonic()
            if op == "_sair" or req.get("versao") != minha:
                resp = {"ok": False, "reiniciar": True, "erro": "serviço do Telegram reiniciando"}
                estado["sair"] = True
            elif op in TG.ADMIN:
                resp = {"ok": False, "reiniciar": True, "erro": "autenticação roda no processo dedicado"}
                estado["sair"] = True
            else:
                if not cli.is_connected():
                    await cli.connect()
                try:
                    resp = await asyncio.wait_for(TG._operar(cli, paths, op, d), float(req.get("timeout") or 90))
                except asyncio.TimeoutError:
                    resp = {"ok": False, "erro": "o Telegram não respondeu a tempo"}
                except Exception as e:  # noqa: BLE001 - um pedido com erro não derruba o serviço
                    resp = {"ok": False, "erro": f"{type(e).__name__}: {e}"[:300]}
            writer.write(json.dumps(resp, ensure_ascii=False).encode() + b"\n")
            await writer.drain()
        except (ValueError, ConnectionError, asyncio.TimeoutError):
            pass
        finally:
            estado["ativos"] -= 1
            estado["ultimo"] = time.monotonic()
            writer.close()

    sp = sock_path(paths)
    sp.unlink(missing_ok=True)
    server = await asyncio.start_unix_server(atender, path=str(sp))
    os.chmod(sp, 0o600)
    try:
        while True:
            await asyncio.sleep(1)
            ocioso = time.monotonic() - estado["ultimo"] > OCIOSO_S
            if (estado["sair"] or ocioso) and estado["ativos"] == 0:
                break
    finally:
        server.close()
        sp.unlink(missing_ok=True)
        await cli.disconnect()
        TG._protege(paths)


def main() -> int:
    from .lock import LockTimeout, OperationLock
    from .paths import get_paths
    paths = get_paths().ensure()
    try:
        with OperationLock(trava_path(paths), "tg-servico", "telegram", timeout=20):
            asyncio.run(_servir(paths))
    except LockTimeout:
        return 0  # outro processo está com a sessão; o cliente tenta de novo
    return 0


# ---------------------------------------------------------------------------------------------- cliente
def pedir(paths, op: str, dados: dict | None, timeout: float) -> dict | None:
    """Pede ao serviço (sobe se preciso). None = serviço indisponível: quem chamou usa o processo dedicado."""
    import socket
    sp = sock_path(paths)

    def conversar() -> dict:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
            s.settimeout(timeout + 15)
            s.connect(str(sp))
            s.sendall(json.dumps({"op": op, "dados": dados or {}, "timeout": timeout, "versao": versao()},
                                 ensure_ascii=False).encode() + b"\n")
            buf = b""
            while not buf.endswith(b"\n"):
                parte = s.recv(1 << 16)
                if not parte:
                    break
                buf += parte
        return json.loads(buf or b"{}")

    # Prazo único: no reinício (versão nova) vários pedidos chegam juntos; todos esperam o mesmo serviço novo
    # subir, e só uma thread por processo o dispara (antes: 2 tentativas e queda para o processo dedicado,
    # que ficava preso na trava do serviço novo; 11 de 13 fontes estouraram 60 s na validação de 13/12).
    fim = time.monotonic() + 25
    while True:
        try:
            r = conversar()
        except (FileNotFoundError, ConnectionRefusedError):
            if time.monotonic() > fim:
                return None
            _subir(paths)
            continue
        except (OSError, ValueError):
            return None
        if r.get("reiniciar"):  # versão nova do código ou pedido administrativo: o serviço está saindo
            if op in _admin() or time.monotonic() > fim:
                return None
            ate = time.monotonic() + 10
            while time.monotonic() < ate and sp.exists():
                time.sleep(0.2)
            continue
        return r


_SUBINDO = threading.Lock()
_SUBIU_EM = [0.0]


def _vivo(sp) -> bool:
    """O socket atende? (o arquivo sozinho não prova: se o serviço morre junto com a API, numa publicação, o arquivo
    fica para trás e ninguém subia outro; validação real 13/12 16:10)."""
    import socket
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
            s.settimeout(1)
            s.connect(str(sp))
        return True
    except OSError:
        return False


def _subir(paths) -> None:
    """Sobe o serviço (uma vez por processo a cada 15 s) e espera ele atender."""
    import subprocess
    sp = sock_path(paths)
    with _SUBINDO:
        if not _vivo(sp) and time.monotonic() - _SUBIU_EM[0] > 15:
            from .bibliotecas import VENV_PY
            subprocess.Popen([str(VENV_PY), "-m", "dc.telegram_servico"], cwd=str(Path(__file__).resolve().parents[1]),
                             stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                             start_new_session=True)
            _SUBIU_EM[0] = time.monotonic()
    ate = time.monotonic() + 12
    while time.monotonic() < ate and not _vivo(sp):
        time.sleep(0.3)


def _admin() -> set:
    return {"configurar", "enviar_codigo", "confirmar", "senha", "revogar"}


def parar(paths, espera_s: float = 15) -> None:
    """Pede para o serviço sair (antes de autenticar): a sessão fica livre para o processo dedicado."""
    import socket
    sp = sock_path(paths)
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
            s.settimeout(5)
            s.connect(str(sp))
            s.sendall(b'{"op": "_sair"}\n')
            s.recv(1024)
    except (OSError, ValueError):
        return
    fim = time.monotonic() + espera_s
    while time.monotonic() < fim and sp.exists():
        time.sleep(0.2)


if __name__ == "__main__":
    raise SystemExit(main())
