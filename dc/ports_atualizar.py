"""Atualiza sozinho os ports nativos INSTALADOS no Deck (pedido do dono, 28/11/2026: "deixa todos os ports instalados
atualizando automático").

    python3 -m dc.ports_atualizar verificar        -> o que tem versão nova (não muda nada)
    python3 -m dc.ports_atualizar atualizar <id>   -> atualiza um (rodado em segundo plano pelo bot / manutenção)

Regras de segurança (nunca perder save nem deixar o jogo quebrado):
- só atualiza na tomada e sem jogo aberto (senão espera a próxima rodada);
- antes: cópia de profile/ e dkb.ini (saves e ajustes) + hash de cada arquivo;
- o setup novo é baixado do GitHub oficial do port (HTTPS, só o arquivo da versão publicada);
- roda o modo de linha de comando do próprio instalador do port, que refaz a instalação NA MESMA PASTA preservando
  profile/ e dkb.ini (comportamento do instalador do DKB Recomp, conferido no código dele em 28/11/2026);
- depois: os saves têm que estar idênticos; o setup anterior fica guardado (setup-anterior/) para voltar.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import time
import urllib.request
from pathlib import Path

H = Path.home()
USER_AGENT = "DeckCommander/0.11 (+https://github.com/guilherme-lacerda-tech/deck-commander)"


def _estado(paths) -> Path:
    return paths.state / "ports-atualizacao.json"


def ler_estado(paths) -> dict:
    try:
        return json.loads(_estado(paths).read_text("utf-8"))
    except (OSError, ValueError):
        return {}


def _gravar_estado(paths, pid: str, **campos) -> None:
    e = ler_estado(paths)
    e.setdefault(pid, {}).update(campos, at=time.time())
    _estado(paths).parent.mkdir(parents=True, exist_ok=True)
    _estado(paths).write_text(json.dumps(e, ensure_ascii=False, indent=1), "utf-8")


def numeros(v: str | None) -> tuple:
    """'v0.5.4' e '0.5.3+ee62822' -> (0,5,4) / (0,5,3)."""
    m = re.search(r"(\d+(?:\.\d+)*)", v or "")
    return tuple(int(x) for x in m.group(1).split(".")) if m else ()


def versao_instalada(port: dict, home: Path = H) -> str | None:
    inst = port.get("instalacao") or {}
    try:
        return json.loads((home / inst["versao_json"]).read_text("utf-8")).get(inst.get("versao_chave", "release"))
    except (OSError, ValueError, KeyError):
        return None


def pendentes(paths, cache: dict | None = None, home: Path = H) -> list[dict]:
    """Ports instalados com versão nova publicada: [{"id", "jogo", "instalada", "nova"}]."""
    from . import ports_nativos
    if cache is None:
        try:
            cache = json.loads((paths.state / "ports-releases.json").read_text("utf-8"))
        except (OSError, ValueError):
            cache = {}
    out = []
    for p in ports_nativos.catalogo(paths):
        atual = versao_instalada(p, home)
        nova = (cache.get(p["id"]) or {}).get("versao")
        if atual and nova and numeros(nova) > numeros(atual):
            out.append({"id": p["id"], "jogo": p["jogo"], "instalada": atual, "nova": nova})
    return out


def ambiente_grafico(base: dict | None = None, runtime: Path | None = None) -> dict:
    """Ambiente com a tela do Deck. O passo de shaders do Bananza precisa de um dispositivo Vulkan com saída de vídeo;
    rodando pelo systemd sem DISPLAY ele falhava com "no Vulkan device" (falha real 28/11/2026). Completa DISPLAY,
    WAYLAND_DISPLAY e XDG_RUNTIME_DIR a partir do arquivo que o gamescope deixa em /run/user/<uid>."""
    env = dict(os.environ if base is None else base)
    runtime = runtime or Path(env.get("XDG_RUNTIME_DIR") or f"/run/user/{getattr(os, 'getuid', lambda: 1000)()}")
    vars_gs = {}
    try:
        for linha in (runtime / "gamescope-environment").read_text(encoding="utf-8", errors="replace").splitlines():
            k, _, v = linha.partition("=")
            vars_gs[k.strip()] = v.strip()
    except OSError:
        pass
    env.setdefault("XDG_RUNTIME_DIR", str(runtime))
    if not env.get("DISPLAY") and vars_gs.get("DISPLAY"):
        env["DISPLAY"] = vars_gs["DISPLAY"]
    if not env.get("WAYLAND_DISPLAY") and vars_gs.get("GAMESCOPE_WAYLAND_DISPLAY"):
        env["WAYLAND_DISPLAY"] = vars_gs["GAMESCOPE_WAYLAND_DISPLAY"]
    return env


def pode_tentar_sozinho(paths, pid: str, nova: str, agora: float | None = None) -> bool:
    """Falha real 28/11/2026: depois de uma falha a manutenção tentava de novo a cada ~50 s, sem parar. Agora:
    a mesma versão que falhou só é tentada sozinha depois de 24 h, e depois de 2 falhas fica bloqueada até alguém
    pedir pelo bot (/portatualizar)."""
    agora = time.time() if agora is None else agora
    from . import viagem
    if viagem.ativa(paths, agora):  # modo viagem: port não atualiza sozinho fora de casa
        return False
    e = ler_estado(paths).get(pid, {})
    if e.get("situacao") == "atualizando" and agora - e.get("at", 0) < 4 * 3600:
        return False
    if e.get("versao_falhou") != nova:
        return True
    return e.get("falhas", 0) < 2 and agora - e.get("ultima_falha", 0) >= 24 * 3600


def _registrar_falha(paths, pid: str, nova: str, motivo: str) -> None:
    e = ler_estado(paths).get(pid, {})
    falhas = e.get("falhas", 0) + 1 if e.get("versao_falhou") == nova else 1
    _gravar_estado(paths, pid, situacao="falhou", motivo=motivo[:200], versao_falhou=nova, falhas=falhas,
                   ultima_falha=time.time())


def _hashes(pasta: Path) -> dict[str, str]:
    out = {}
    if pasta.is_dir():
        for f in sorted(pasta.rglob("*")):
            if f.is_file() and not f.is_symlink():
                with f.open("rb") as fh:
                    out[str(f.relative_to(pasta))] = hashlib.file_digest(fh, "sha256").hexdigest()
    elif pasta.is_file():
        with pasta.open("rb") as fh:
            out[pasta.name] = hashlib.file_digest(fh, "sha256").hexdigest()
    return out


def _backup(paths, port: dict, home: Path) -> tuple[Path, dict]:
    inst = port["instalacao"]
    raiz = home / inst["pasta"]
    destino = paths.state / "ports-backup" / f"{port['id']}-{time.strftime('%Y%m%d-%H%M%S')}.tgz"
    destino.parent.mkdir(parents=True, exist_ok=True)
    hashes = {}
    with tarfile.open(destino, "w:gz") as t:
        for rel in inst.get("preservar", []):
            alvo = raiz / rel
            if alvo.exists():
                t.add(alvo, arcname=rel)
                hashes[rel] = _hashes(alvo)
    for velho in sorted(destino.parent.glob(f"{port['id']}-*.tgz"))[:-3]:  # guarda só as 3 cópias mais novas
        velho.unlink(missing_ok=True)
    return destino, hashes


def _asset(port: dict, tag: str, abrir=None) -> str:
    """Nome do arquivo de setup da versão (padrão do catálogo), lido da página pública da versão."""
    req = urllib.request.Request(f"https://github.com/{port['repo']}/releases/expanded_assets/{tag}",
                                 headers={"User-Agent": USER_AGENT})
    with (abrir or urllib.request.urlopen)(req, timeout=30) as r:
        html = r.read(4 * 1024 * 1024).decode("utf-8", "replace")
    rx = re.compile(port["instalacao"]["asset"])
    for nome in re.findall(r'/releases/download/[^"/]+/([^"]+)"', html):
        if rx.fullmatch(urllib.request.unquote(nome)):
            return nome
    raise RuntimeError("a versão não tem o arquivo de setup para Linux")


def _baixar(url: str, destino: Path, abrir=None) -> None:
    tmp = destino.with_suffix(destino.suffix + ".part")
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with (abrir or urllib.request.urlopen)(req, timeout=60) as r, tmp.open("wb") as out:
        final = r.geturl() if hasattr(r, "geturl") else url
        if not final.startswith("https://"):
            raise RuntimeError("download redirecionou para conexão insegura")
        shutil.copyfileobj(r, out, 1024 * 1024)
    tmp.replace(destino)


def atualizar(paths, pid: str, home: Path = H, abrir=None, rodar=subprocess.run, jogo_aberto=None,
              na_tomada=None) -> str:
    """Atualiza um port instalado. Devolve uma frase para o Telegram. Nunca deixa os saves diferentes."""
    from . import ops, ports_nativos
    port = next((p for p in ports_nativos.catalogo(paths) if p["id"] == pid), None)
    if not port or not port.get("instalacao"):
        return "Esse port não tem atualização automática configurada."
    pend = next((x for x in pendentes(paths, home=home) if x["id"] == pid), None)
    if not pend:
        return f"{port['jogo']}: já está na versão mais nova."
    if (jogo_aberto or ops.game_running)():
        _gravar_estado(paths, pid, situacao="esperando", motivo="jogo aberto")
        return f"{port['jogo']}: atualização {pend['nova']} espera você fechar o jogo."
    if na_tomada is not None and not na_tomada():
        _gravar_estado(paths, pid, situacao="esperando", motivo="fora da tomada")
        return f"{port['jogo']}: atualização {pend['nova']} espera o Deck ir para a tomada."
    inst = port["instalacao"]
    raiz = home / inst["pasta"]
    if shutil.disk_usage(raiz).free < inst.get("espaco_gb", 6) * 2**30:
        _gravar_estado(paths, pid, situacao="falhou", motivo="sem espaço")
        return f"{port['jogo']}: sem espaço livre para atualizar (precisa de {inst.get('espaco_gb', 6)} GB)."
    _gravar_estado(paths, pid, situacao="atualizando", de=pend["instalada"], para=pend["nova"])
    backup, antes = _backup(paths, port, home)
    novo = raiz / "setup-novo"
    shutil.rmtree(novo, ignore_errors=True)
    novo.mkdir(parents=True)
    log = paths.logs / f"port-{pid}-atualizacao.log"
    log.parent.mkdir(parents=True, exist_ok=True)
    try:
        nome = _asset(port, pend["nova"], abrir)
        appimage = novo / "setup.AppImage"
        _baixar(f"https://github.com/{port['repo']}/releases/download/{pend['nova']}/{nome}", appimage, abrir)
        appimage.chmod(0o755)
        r = rodar([str(appimage), "--appimage-extract"], cwd=novo, capture_output=True, timeout=900)
        if r.returncode != 0:
            raise RuntimeError("não consegui abrir o setup novo")
        sq = novo / "squashfs-root"
        cmd = ["nice", "-n", "10", str(sq / inst.get("python", "python/bin/python3")), "-m", inst.get("modulo", "installer"),
               "--dest", str(raiz / inst["destino"]), "--no-update-check"]
        with log.open("w", encoding="utf-8") as saida:
            r = rodar(cmd, cwd=sq, stdout=saida, stderr=subprocess.STDOUT, timeout=4 * 3600,
                      env={**ambiente_grafico(), "PYTHONDONTWRITEBYTECODE": "1", "DKB_NO_UPDATE_CHECK": "1"})
        if r.returncode != 0:
            raise RuntimeError(f"o instalador do port terminou com erro {r.returncode} (registro: {log.name})")
    except Exception as e:  # noqa: BLE001 — qualquer falha: saves conferidos/restaurados e setup antigo mantido
        _restaurar_se_mudou(raiz, backup, antes)
        shutil.rmtree(novo, ignore_errors=True)
        _registrar_falha(paths, pid, pend["nova"], str(e))
        return (f"❌ {port['jogo']}: a atualização para {pend['nova']} falhou ({str(e)[:120]}). Seus saves estão "
                f"intactos e o jogo continua na versão {pend['instalada']} quando o instalador não chegou a mexer; "
                f"se ele mexeu, mande /port {pid} para ver como voltar.")
    mudou = _restaurar_se_mudou(raiz, backup, antes)
    anterior = raiz / "setup-anterior"
    shutil.rmtree(anterior, ignore_errors=True)
    if (raiz / "setup").exists():
        (raiz / "setup").rename(anterior)
    novo.rename(raiz / "setup")
    agora = versao_instalada(port, home) or pend["nova"]
    _gravar_estado(paths, pid, situacao="ok", versao=agora, backup=str(backup))
    aviso = " (um arquivo de save tinha mudado e foi restaurado da cópia)" if mudou else ""
    return f"✅ {port['jogo']} atualizado: {pend['instalada']} → {agora}. Saves conferidos{aviso}."


def _restaurar_se_mudou(raiz: Path, backup: Path, antes: dict) -> bool:
    """Confere cada pasta preservada; o que mudou volta da cópia. True se teve de restaurar."""
    mudou = False
    for rel, h in antes.items():
        if _hashes(raiz / rel) != h:
            mudou = True
            alvo = raiz / rel
            if alvo.is_dir():
                shutil.rmtree(alvo, ignore_errors=True)
            elif alvo.exists():
                alvo.unlink()
            with tarfile.open(backup) as t:
                t.extractall(raiz, members=[m for m in t.getmembers() if m.name == rel or m.name.startswith(rel + "/")],
                             filter="data")
    return mudou


def em_segundo_plano(pid: str) -> bool:
    """Dispara a atualização fora do bot (leva minutos): unidade systemd do usuário, sobrevive a reinício do bot."""
    raiz = Path(__file__).resolve().parents[1]
    r = subprocess.run(["systemd-run", "--user", "--collect", "--unit", f"dc-port-{pid}-{int(time.time())}",
                        "--property=Nice=10", "--working-directory", str(raiz),
                        sys.executable, "-m", "dc.ports_atualizar", "atualizar", pid],
                       capture_output=True, text=True)
    return r.returncode == 0


def main(argv: list[str]) -> int:
    from .paths import get_paths
    paths = get_paths().ensure()
    if argv[:1] == ["verificar"]:
        for x in pendentes(paths):
            print(f"{x['id']}: {x['instalada']} -> {x['nova']}")
        return 0
    if argv[:1] == ["atualizar"] and len(argv) > 1:
        from .power import read_power
        msg = atualizar(paths, argv[1], na_tomada=lambda: bool(read_power().ac_online))
        _gravar_estado(paths, argv[1], mensagem=msg, avisar=True)
        print(msg)
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
