"""M12/M15 — instalação idempotente por módulo (`setup-deck.sh --modules M0,M4 | --all [--dev]`).

Tudo no $HOME (nada em /usr): unidades systemd --user, venv, qbittorrent-nox estático em ~/.local/bin,
cores do RetroArch, overrides de Flatpak. `--production` (padrão) não instala ferramentas de dev.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import stat
import subprocess
import urllib.request
import zipfile
from pathlib import Path

from . import contracts, emulators
from .paths import Paths

H = Path.home()
REPO = Path(__file__).resolve().parents[1]
UNITS = H / ".config/systemd/user"
QBT_BIN = H / ".local/bin/qbittorrent-nox"
QBT_URL = "https://github.com/userdocs/qbittorrent-nox-static/releases/latest/download/x86_64-qbittorrent-nox"
QBT_PROFILE = H / ".local/share/deck-commander/qbittorrent"
PY = "/usr/bin/python3"
DCS = H / ".local/share/deck-commander"
OLLAMA_DIR = DCS / "ollama"
OLLAMA_BIN = OLLAMA_DIR / "bin/ollama"
OLLAMA_MODELS = DCS / "ollama-models"
OLLAMA_URLS = ["https://github.com/ollama/ollama/releases/latest/download/ollama-linux-amd64.tgz",
               "https://github.com/ollama/ollama/releases/latest/download/ollama-linux-amd64.tar.zst"]
OLLAMA_MODEL = "translategemma:4b"
MEOWTH_VENV = DCS / "meowth-venv"
NSZ_VENV = DCS / "nsz-venv"
TEST_VENV = DCS / "venv"

UNIT_FILES = {
    "deck-commander-ollama.service": f"""[Unit]
Description=Deck Commander — IA local de tradução (Ollama, só 127.0.0.1)
ConditionPathExists={OLLAMA_BIN}
[Service]
ExecStart={OLLAMA_BIN} serve
Environment=OLLAMA_HOST=127.0.0.1:11434
Environment=OLLAMA_MODELS={OLLAMA_MODELS}
Environment=OLLAMA_KEEP_ALIVE=5m
Nice=15
Restart=always
RestartSec=30
[Install]
WantedBy=default.target
""",
    "deck-commander-qbittorrent.service": f"""[Unit]
Description=Deck Commander — qBittorrent (WebUI só em 127.0.0.1:8790)
ConditionPathExists={QBT_BIN}
[Service]
ExecStart={QBT_BIN} --profile={QBT_PROFILE} --confirm-legal-notice
Restart=always
RestartSec=30
[Install]
WantedBy=default.target
""",
    "deck-commander-bot.service": f"""[Unit]
Description=Deck Commander — bot do Telegram
After=network-online.target deck-commander-qbittorrent.service
ConditionPathExists=%h/.config/deck-commander/secrets/telegram
[Service]
WorkingDirectory={REPO}
ExecStart={PY} -c "from dc.bot import main; main()"
Restart=always
RestartSec=30
[Install]
WantedBy=default.target
""",
    "deck-commander-power.service": f"""[Unit]
Description=Deck Commander — monitor de energia e fila
[Service]
WorkingDirectory={REPO}
ExecStart={PY} -m dc.services power
Restart=always
RestartSec=30
[Install]
WantedBy=default.target
""",
    "deck-commander-api.service": f"""[Unit]
Description=Deck Commander — API v1 para o app do celular e outros aparelhos (só Tailscale e 127.0.0.1)
After=network-online.target tailscaled.service
[Service]
WorkingDirectory={REPO}
ExecStart={PY} -m dc.api
Restart=always
RestartSec=30
[Install]
WantedBy=default.target
""",
    "deck-commander-dashboard.service": f"""[Unit]
Description=Deck Commander — painel local http://127.0.0.1:8765 (desligado por padrão)
[Service]
WorkingDirectory={REPO}
ExecStart={PY} -m dc.services dashboard
[Install]
WantedBy=default.target
""",
}
for _name, _what, _cal, _boot in (("tests", "testes automáticos", "weekly", "15min"),
                                  ("updates", "verificação de updates (não atualiza nada)", "weekly", "20min"),
                                  ("backup", "backup de configs e saves", "daily", "30min")):
    UNIT_FILES[f"deck-commander-{_name}.service"] = f"""[Unit]
Description=Deck Commander — {_what}
[Service]
Type=oneshot
WorkingDirectory={REPO}
ExecStart={PY} -m dc.services {_name}
"""
    UNIT_FILES[f"deck-commander-{_name}.timer"] = f"""[Unit]
Description=Deck Commander — {_what} (agendado)
[Timer]
OnBootSec={_boot}
OnCalendar={_cal}
Persistent=true
[Install]
WantedBy=timers.target
"""

MODULE_UNITS = {  # o que cada módulo liga
    "M0": ["deck-commander-backup.timer"],
    "M4": ["deck-commander-qbittorrent.service", "deck-commander-power.service", "deck-commander-bot.service",
           "deck-commander-api.service"],
    "M10": ["deck-commander-tests.timer"],
    "M11": ["deck-commander-updates.timer"],
    "A1": ["deck-commander-ollama.service"],
}
ALL_MODULES = ["M-1", "M0", "M18+M19", "M27", "M1", "M2", "M3", "M4", "M5", "M6", "M7", "M20", "M21",
               "M10", "M11", "M12", "M15", "M16", "M17"]


def _sc(*a) -> str:
    r = subprocess.run(["systemctl", "--user", *a], capture_output=True, text=True)
    return (r.stdout + r.stderr).strip()


def download(url: str, dest: Path, sha256: str | None = None) -> None:
    """Baixa para `dest`. Com `sha256`, confere antes de pôr no lugar (diferente = apaga e falha)."""
    import hashlib
    tmp = dest.with_name(dest.name + ".part")
    req = urllib.request.Request(url, headers={"User-Agent": "deck-commander"})
    h = hashlib.sha256()
    with urllib.request.urlopen(req, timeout=120) as r, open(tmp, "wb") as f:
        while bloco := r.read(1 << 20):
            h.update(bloco)
            f.write(bloco)
    if sha256 and h.hexdigest() != sha256.lower():
        tmp.unlink(missing_ok=True)
        raise OSError(f"{Path(url).name} não confere com o sha256 publicado — não instalei")
    os.replace(tmp, dest)


_GH = re.compile(r"https://github\.com/([^/]+/[^/]+)/releases/(?:latest/download|download/([^/]+))/([^/]+)$")


def sha256_publicado(url: str, get_json=None) -> str | None:
    """sha256 que o GitHub publica para o arquivo de um release (campo "digest" da API). Revisão de lançamento
    11/11/2026: Ollama, Xenia e qBittorrent eram instalados sem conferir nada."""
    m = _GH.match(url)
    if not m:
        return None
    repo, tag, nome = m.groups()
    api = f"https://api.github.com/repos/{repo}/releases/" + (f"tags/{tag}" if tag else "latest")
    if get_json is None:
        def get_json(u):
            req = urllib.request.Request(u, headers={"User-Agent": "deck-commander",
                                                     "Accept": "application/vnd.github+json"})
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.load(r)
    for a in get_json(api).get("assets", []):
        if a.get("name") == nome and str(a.get("digest") or "").startswith("sha256:"):
            return a["digest"].split(":", 1)[1]
    return None


def download_conferido(url: str, dest: Path, get_json=None) -> None:
    """Só instala o que o GitHub publicou com sha256 — sem assinatura publicada, recusa."""
    sha = sha256_publicado(url, get_json)
    if not sha:
        raise OSError(f"{Path(url).name}: o GitHub não publicou o sha256 — por segurança não instalei")
    download(url, dest, sha)


def _venv_pip(venv: Path, package: str, log: list[str]) -> None:
    if not (venv / "bin/pip").exists():
        subprocess.run([PY, "-m", "venv", str(venv)], check=True)
    r = subprocess.run([str(venv / "bin/pip"), "install", "-q", "--upgrade", package], capture_output=True, text=True)
    log.append(f"{package}: {'instalado em ' + str(venv) if r.returncode == 0 else 'FALHOU ' + r.stderr.strip()[-200:]}")


def instalar_executor_de_testes(log: list[str]) -> None:
    """Prepara a trava que só permite atualizar depois de testar no próprio Deck."""
    _venv_pip(TEST_VENV, "pytest", log)


def install_ai(log: list[str]) -> None:
    """A1/A2: Ollama no próprio Deck (tudo no $HOME) + modelo de tradução + Meowth (extrator GBA)."""
    if not OLLAMA_BIN.exists():
        OLLAMA_DIR.mkdir(parents=True, exist_ok=True)
        for url in OLLAMA_URLS:
            arc = DCS / Path(url).name
            try:
                download_conferido(url, arc)
                flag = "--zstd" if url.endswith(".zst") else "-z"
                subprocess.run(["tar", flag, "-xf", str(arc), "-C", str(OLLAMA_DIR)], check=True)
                arc.unlink(missing_ok=True)
                break
            except (OSError, subprocess.SubprocessError) as e:
                arc.unlink(missing_ok=True)
                log.append(f"Ollama: {Path(url).name} falhou ({e})")
        log.append("Ollama instalado em " + str(OLLAMA_DIR) if OLLAMA_BIN.exists() else "PENDENTE: Ollama não instalou")
    if OLLAMA_BIN.exists():
        OLLAMA_MODELS.mkdir(parents=True, exist_ok=True)
        _sc("daemon-reload"); _sc("enable", "--now", "deck-commander-ollama.service")
        env = {**os.environ, "OLLAMA_HOST": "127.0.0.1:11434", "OLLAMA_MODELS": str(OLLAMA_MODELS)}
        import time
        for _ in range(30):  # espera o serviço subir
            if subprocess.run([str(OLLAMA_BIN), "list"], env=env, capture_output=True).returncode == 0:
                break
            time.sleep(1)
        r = subprocess.run([str(OLLAMA_BIN), "pull", OLLAMA_MODEL], env=env, capture_output=True, text=True)
        log.append(f"modelo {OLLAMA_MODEL}: " + ("pronto" if r.returncode == 0 else "FALHOU " + r.stderr.strip()[-200:]))
    _venv_pip(MEOWTH_VENV, "meowth", log)


XENIA_URL = ("https://github.com/xenia-canary/xenia-canary-releases/releases/download/02d2cb5/"
             "xenia_canary_linux.tar_.xz")
XENIA_DIR = H / ".local/share/deck-commander/emus/xenia-canary"


def install_xenia(log: list[str]) -> None:
    """Xbox 360: Xenia Canary (build Linux oficial do projeto, versão fixa). Não há flatpak dele."""
    exe = XENIA_DIR / "xenia_canary"
    if exe.exists():
        log.append("Xenia Canary (Xbox 360): já instalado")
        return
    XENIA_DIR.mkdir(parents=True, exist_ok=True)
    arc = XENIA_DIR / "xenia.tar.xz"
    try:
        download_conferido(XENIA_URL, arc)
        subprocess.run(["tar", "-xJf", str(arc), "-C", str(XENIA_DIR)], check=True)
        arc.unlink()
        found = next((f for f in XENIA_DIR.rglob("xenia_canary") if f.is_file()), None)
        if found and found != exe:
            found.rename(exe)
        exe.chmod(0o755)
        log.append("Xenia Canary (Xbox 360): instalado")
    except (OSError, subprocess.CalledProcessError) as e:
        log.append(f"Xenia Canary: falhou ({e})")


def install_nsz(log: list[str]) -> None:
    _venv_pip(NSZ_VENV, "nsz", log)


def install_qbittorrent(log: list[str]) -> None:
    if not QBT_BIN.exists():
        QBT_BIN.parent.mkdir(parents=True, exist_ok=True)
        download_conferido(QBT_URL, QBT_BIN)
        QBT_BIN.chmod(QBT_BIN.stat().st_mode | stat.S_IXUSR)
        log.append(f"baixado qbittorrent-nox -> {QBT_BIN}")
    ver = subprocess.run([str(QBT_BIN), "--version"], capture_output=True, text=True).stdout.strip()
    log.append(f"qbittorrent-nox: {ver}")
    conf = QBT_PROFILE / "qBittorrent/config/qBittorrent.conf"
    if not conf.exists():
        conf.parent.mkdir(parents=True, exist_ok=True)
        dl = H / "Emulation/downloads"; dl.mkdir(parents=True, exist_ok=True)
        conf.write_text(
            "[LegalNotice]\nAccepted=true\n\n"
            f"[BitTorrent]\nSession\\DefaultSavePath={dl}\nSession\\TempPathEnabled=false\n\n"
            "[Preferences]\nWebUI\\Address=127.0.0.1\nWebUI\\Port=8790\nWebUI\\LocalHostAuth=false\n"
            "WebUI\\HostHeaderValidation=true\nWebUI\\CSRFProtection=true\nGeneral\\Locale=pt_BR\n", "utf-8")
        log.append("qBittorrent configurado: WebUI só local (127.0.0.1:8790)")


def install_cores(log: list[str]) -> None:
    emulators.RA_CORES.mkdir(parents=True, exist_ok=True)
    for core in emulators.RA_CORE_FILES:
        dst = emulators.RA_CORES / core
        if dst.exists():
            continue
        z = dst.with_suffix(".zip")
        download(emulators.RA_CORE_URL.format(core=core), z)
        with zipfile.ZipFile(z) as f:
            f.extract(core, emulators.RA_CORES)
        z.unlink()
        log.append(f"core RetroArch instalado: {core}")
    install_doom_data(log)


def install_doom_data(log: list[str]) -> None:
    """Instala os dados livres do PrBoom na pasta de sistema configurada do RetroArch."""
    cfg = emulators.CfgDoc.load(emulators.RA_DIR / "retroarch.cfg")
    configured = cfg.get("system_directory")
    system = Path(configured).expanduser() if configured and configured != "default" else emulators.RA_DIR / "system"
    if not system.is_absolute():
        system = emulators.RA_DIR / system
    dst = system / "prboom.wad"
    if dst.exists():
        return
    dst.parent.mkdir(parents=True, exist_ok=True)
    download("https://buildbot.libretro.com/assets/cores/DOOM/prboom.wad", dst,
             "b4dd3642932193cc42bca0ee98bf30004888ca4850d69e85023b8baacfba1d1d")
    log.append("dados do PrBoom instalados no diretório de sistema do RetroArch")


def install_flatpaks(log: list[str]) -> None:
    """Instala (modo usuário, Flathub oficial) os emuladores Flatpak que faltarem."""
    have = subprocess.run(["flatpak", "list", "--app", "--columns=application"], capture_output=True, text=True).stdout.split()
    found = emulators.detect(check_flatpak=False)
    extra = [a for c, a in emulators.FLATPAK_IF_MISSING.items() if c not in found]
    # console que já tem emulador fora do Flatpak (ex.: AppImage do EmuDeck) não ganha um segundo, vazio
    dispensaveis = emulators.flatpaks_dispensaveis(fora=set(found))
    missing = [a for a in emulators.FLATPAK_IDS + extra if a not in have and a not in dispensaveis]
    if not missing:
        return
    subprocess.run(["flatpak", "remote-add", "--user", "--if-not-exists", "flathub",
                    "https://dl.flathub.org/repo/flathub.flatpakrepo"], capture_output=True)
    r = subprocess.run(["flatpak", "install", "--user", "-y", "--noninteractive", "flathub", *missing],
                       capture_output=True, text=True)
    log.append(f"emuladores instalados (Flathub): {', '.join(missing)}" if r.returncode == 0
               else f"AVISO: falha ao instalar {missing}: {r.stderr.strip()[-200:]}")


def flatpak_overrides(log: list[str]) -> None:
    # só os Flatpaks instalados: com EmuDeck o PCSX2/RPCS3/Cemu/Azahar são AppImage e a permissão
    # ficava largada para um app que não existe (simulação EmuDeck, 16/11/2026)
    have = set(subprocess.run(["flatpak", "list", "--app", "--columns=application"],
                              capture_output=True, text=True).stdout.split())
    for app in (a for a in emulators.FLATPAK_IDS if a in have):
        for fs in (str(H / "Emulation"), "/run/media/deck"):
            subprocess.run(["flatpak", "override", "--user", f"--filesystem={fs}", app], capture_output=True)
    log.append("Flatpaks dos emuladores com acesso a ~/Emulation e ao cartão SD")


def write_units(log: list[str]) -> None:
    UNITS.mkdir(parents=True, exist_ok=True)
    for name, body in UNIT_FILES.items():
        p = UNITS / name
        if not p.exists() or p.read_text("utf-8") != body:
            p.write_text(body, "utf-8"); log.append(f"unidade {name}")
    _sc("daemon-reload")


PLUGIN_SRC = REPO / "decky-plugin"
PLUGIN_ZIP = H / "Downloads/deck-commander-plugin.zip"


def find_installed_plugin() -> Path | None:
    for pj in (H / "homebrew/plugins").glob("*/plugin.json"):
        try:
            if json.loads(pj.read_text("utf-8")).get("name") == "Deck Commander":
                return pj.parent
        except (OSError, ValueError):
            pass
    return None


def setup_plugin(log: list[str]) -> None:
    """Gera o .zip para instalar pelo Decky e, se já instalado, atualiza os arquivos no lugar."""
    PLUGIN_ZIP.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(PLUGIN_ZIP, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(PLUGIN_SRC.rglob("*")):
            if f.is_file() and "__pycache__" not in f.parts:
                z.write(f, Path("deck-commander") / f.relative_to(PLUGIN_SRC))
    inst = find_installed_plugin()
    if inst is None:
        if os.environ.get("DC_INSTALADOR") == "1":  # o instalador de arquivo único instala o plugin no passo seguinte
            return
        log.append(f"PLUGIN: instale pelo Decky -> Configurações -> Desenvolvedor -> Instalar plugin de ZIP -> {PLUGIN_ZIP}")
        return
    changed = []
    # O ZIP sempre leva o plugin inteiro. Uma instalação parcial ou uma versão antiga também deve
    # ser reparada por inteiro (incluindo manifestos e assets novos), não só pelos três arquivos
    # que existiam na primeira versão do plugin.
    for src in sorted(PLUGIN_SRC.rglob("*")):
        if not src.is_file() or "__pycache__" in src.parts:
            continue
        rel = src.relative_to(PLUGIN_SRC)
        dst = inst / rel
        igual = dst.exists() and dst.read_bytes() == src.read_bytes()
        # O Decky normaliza o JSON do manifesto e o protege como arquivo dele. Comparar os bytes
        # faria uma atualização funcional já instalada parecer quebrada só pela formatação do JSON.
        # Mudanças reais no manifesto continuam exigindo a instalação do ZIP pelo próprio Decky.
        if rel.name == "plugin.json" and dst.exists() and not igual:
            try:
                igual = json.loads(dst.read_text("utf-8")) == json.loads(src.read_text("utf-8"))
            except (OSError, ValueError):
                pass
        if not igual:
            # Instalações interrompidas podem ter o manifest e o main.py, mas não a subpasta dist/.
            # Criá-la aqui torna a atualização reparadora, em vez de falhar no primeiro arquivo aninhado.
            dst.parent.mkdir(parents=True, exist_ok=True)
            try:
                shutil.copyfile(src, dst); changed.append(str(rel))
            except PermissionError:
                log.append(f"PLUGIN: sem permissão para atualizar {dst} — rode o Instalar-Deck-Commander.sh de novo (ele pede a senha e devolve a pasta ao seu usuário) ou reinstale pelo ZIP {PLUGIN_ZIP}")
                return
    if not changed:
        log.append("plugin já instalado, em dia")
        return
    log.append(f"plugin atualizado ({', '.join(changed)}); " + (
        "recarregado agora, sem reiniciar" if reload_plugin() else "vale no próximo reinício"))


def reload_plugin(name: str = "Deck Commander") -> bool:
    """Pede ao Decky para recarregar o plugin (frontend e backend) — mesma coisa que reiniciar, sem reiniciar.
    Usa o canal do próprio Decky dentro do Steam; se o Steam/Decky não estiver aberto, devolve False."""
    import sys
    expr = f'window.DeckyBackend.call("loader/reload_plugin", {json.dumps(name)}).then(() => "recarregado")'
    try:
        r = subprocess.run([sys.executable, str(REPO / "tools/cef_eval.py"), expr], capture_output=True,
                           text=True, timeout=30)
    except (OSError, subprocess.SubprocessError):
        return False
    return "recarregado" in r.stdout


def write_plugins_lock(paths: Paths, log: list[str]) -> None:
    from .health import installed_plugins
    lock = paths.config / "plugins.lock"
    if not lock.exists():
        lock.write_text(json.dumps(installed_plugins(), indent=1, ensure_ascii=False), "utf-8")
        log.append(f"plugins.lock gerado com as versões atuais ({lock})")


_SDL = {"Up": "DPadUp", "Right": "DPadRight", "Down": "DPadDown", "Left": "DPadLeft", "L1": "LeftShoulder",
        "L2": "+LeftTrigger", "R1": "RightShoulder", "R2": "+RightTrigger", "L3": "LeftStick", "R3": "RightStick",
        "LUp": "-LeftY", "LRight": "+LeftX", "LDown": "+LeftY", "LLeft": "-LeftX", "RUp": "-RightY",
        "RRight": "+RightX", "RDown": "+RightY", "RLeft": "-RightX", "Select": "Back", "Start": "Start",
        "Analog": "Guide", "LargeMotor": "LargeMotor", "SmallMotor": "SmallMotor"}
# controle do Deck (SDL-0) igual ao que o PCSX2/DuckStation gravam ao configurar à mão (conferido no Deck 15/11/2026)
PAD_PCSX2 = "[Pad1]\nType = DualShock2\n" + "".join(f"{k} = SDL-0/{v}\n" for k, v in {
    **_SDL, "Triangle": "FaceNorth", "Circle": "FaceEast", "Cross": "FaceSouth", "Square": "FaceWest"}.items())
PAD_DUCKSTATION = "[Pad1]\nType = AnalogController\n" + "".join(f"{k} = SDL-0/{v}\n" for k, v in {
    **_SDL, "Triangle": "Y", "Circle": "B", "Cross": "A", "Square": "X"}.items())


def _emulador_presente(nome: str, home: Path) -> bool:
    """Só prepara a configuração do emulador que está instalado (sem criar pasta de programa que não existe)."""
    if nome == "PCSX2":
        return emulators._flatpak_installed("net.pcsx2.PCSX2")
    return any(c["origem"] in ("appimage", "flatpak") for c in emulators.candidatos("psx", home))


def preparar_primeira_vez(home: Path = H, log: list[str] | None = None, presente=None) -> list[str]:
    """Falha real 15/11/2026: o PCSX2 abriu pedindo BIOS e jogos ("primeira vez"). Emulador sem configuração ganha uma
    mínima: BIOS em Emulation/bios (a do cartão SD se for lá que estão), pasta de jogos, controle do Deck e sem o
    assistente inicial. Arquivo que já existe NUNCA é tocado (é do usuário ou de outro programa, como o EmuDeck)."""
    import glob as _glob
    feitos = []
    bios = home / "Emulation/bios"
    for sd in sorted(_glob.glob("/run/media/*/*/Emulation/bios")):
        if not any(bios.glob("*")) and any(Path(sd).glob("*")):
            bios = Path(sd)
    alvos = {
        "PCSX2": (home / ".var/app/net.pcsx2.PCSX2/config/PCSX2/inis/PCSX2.ini",
                  f"[UI]\nSetupWizardIncomplete = false\n\n[Folders]\nBios = {bios}\n\n"
                  f"[GameList]\nRecursivePaths = {home / 'Emulation/roms/ps2'}\n\n" + PAD_PCSX2),
        "DuckStation": (home / ".local/share/duckstation/settings.ini",
                        f"[Main]\nSetupWizardIncomplete = false\n\n[BIOS]\nSearchDirectory = {bios}\n\n"
                        f"[GameList]\nRecursivePaths = {home / 'Emulation/roms/psx'}\n\n" + PAD_DUCKSTATION),
    }
    presente = presente or _emulador_presente
    for nome, (arq, texto) in alvos.items():
        if arq.exists() or not presente(nome, home):
            continue
        arq.parent.mkdir(parents=True, exist_ok=True)
        arq.write_text(texto, "utf-8")
        feitos.append(nome)
    if log is not None and feitos:
        log.append(f"emuladores prontos para o primeiro uso (BIOS em {bios}): {', '.join(feitos)}")
    return feitos


def write_emulators_json(paths: Paths, log: list[str]) -> None:
    """Grava os emuladores encontrados; mantém o que o usuário já configurou e ainda existe."""
    p = paths.config / "emulators.json"
    try:
        cur = json.loads(p.read_text("utf-8")) if p.exists() else {}
    except (OSError, ValueError):
        cur = {}
        log.append("AVISO: configuração de emuladores inválida; recriada com os emuladores encontrados")
    if not isinstance(cur, dict):
        cur = {}
        log.append("AVISO: configuração de emuladores inválida; recriada com os emuladores encontrados")
    found = emulators.detect()
    for console, cmd in found.items():
        atual = cur.get(console)
        valido = isinstance(atual, list) and bool(atual) and isinstance(atual[0], str) and Path(atual[0]).exists()
        if not valido:
            cur[console] = cmd
            log.append(f"emulador de {console}: {cmd[0] if cmd[0] != emulators.FLATPAK else cmd[2]}")
    for console in emulators.SEARCH:
        if console not in cur:
            log.append(f"AVISO: emulador de {console} não encontrado (jogos desse console não abrem)")
    p.write_text(json.dumps(cur, indent=1, ensure_ascii=False), "utf-8")


def write_backup_toml(paths: Paths) -> None:
    p = paths.config / "backup.toml"
    if not p.exists():
        shutil.copy(REPO / "config/backup.example.toml", p)


def setup(paths: Paths, modules: list[str], dev: bool = False, downloads: bool = True) -> list[str]:
    log: list[str] = []
    paths.ensure()
    cs = contracts.load(REPO / "modules")
    probs = contracts.validate_contracts(cs)
    if probs:
        raise RuntimeError("contratos inválidos: " + "; ".join(probs))
    wanted = set(modules)
    for m in list(wanted):  # dependências obrigatórias entram junto
        frontier = [m]
        while frontier:
            x = frontier.pop()
            for d in cs.get(x, {}).get("depends_on", []):
                if d not in wanted:
                    wanted.add(d); frontier.append(d); log.append(f"{m} depende de {d}: incluído")
    write_units(log)
    write_backup_toml(paths)
    if "M1" in wanted:
        write_plugins_lock(paths, log)
    if "M3" in wanted:
        if downloads:
            install_flatpaks(log)
            install_cores(log)
        elif not all((emulators.RA_CORES / c).exists() for c in emulators.RA_CORE_FILES):
            log.append("PENDENTE: cores do RetroArch (rode ./setup-deck.sh --all para baixar)")
        flatpak_overrides(log)
        from .biblioteca import outro_gerenciador
        outro = outro_gerenciador()
        if outro:  # falha real 15/11/2026: a instalação ajustava a configuração dos emuladores do EmuDeck
            log.append(f"{outro} neste Deck: a configuração dos emuladores dele não foi alterada")
        else:
            for l in emulators.configure(apply=True):
                log.append("config " + l)
            from . import controls, syncer
            for l in controls.switch_layout(syncer._cfg(paths).get("switch_buttons", "labels")):
                log.append("controle " + l)
            for l in controls.dolphin_defaults():
                log.append("controle " + l)
            for l in controls.melonds_defaults():
                log.append("controle " + l)
            for l in controls.vibracao():
                log.append("controle " + l)
    if "M2" in wanted or "M3" in wanted:  # depois de instalar: só prepara/registra o emulador que existe
        preparar_primeira_vez(log=log)
        write_emulators_json(paths, log)
    if "M2" in wanted:
        setup_plugin(log)
    if "M4" in wanted:
        if downloads:
            install_qbittorrent(log)
        elif not QBT_BIN.exists():
            log.append("PENDENTE: qbittorrent-nox (rode ./setup-deck.sh --all para baixar)")
    if "M10" in wanted:
        if downloads:
            instalar_executor_de_testes(log)
        elif not (TEST_VENV / "bin/python").exists():
            log.append("PENDENTE: ambiente de testes (rode ./setup-deck.sh --all para preparar atualizações seguras)")
    if wanted & {"A1", "A2"}:
        from .traducao import ia
        log.append(f"configuração da tradução: {ia.write_default_cfg(paths)}")
        if downloads:
            install_ai(log)
        elif not OLLAMA_BIN.exists():
            log.append("PENDENTE: Ollama/Meowth (rode ./setup-deck.sh --modules A1,A2,A3)")
    if "A3" in wanted:
        if downloads:
            install_nsz(log)
            install_xenia(log)
        elif not (NSZ_VENV / "bin/nsz").exists():
            log.append("PENDENTE: nsz (rode ./setup-deck.sh --modules A3)")
    if dev and "M10" not in wanted:
        instalar_executor_de_testes(log)
        log.append("--dev: venv com pytest")
    for m in sorted(wanted):
        for u in MODULE_UNITS.get(m, []):
            if u == "deck-commander-bot.service" and not (paths.secrets / "telegram").exists():
                _sc("enable", u); log.append(f"{u}: habilitado, inicia quando houver token (dc secret telegram)")
                continue
            if u == "deck-commander-qbittorrent.service" and not QBT_BIN.exists():
                _sc("enable", u); log.append(f"{u}: habilitado, inicia quando o qbittorrent-nox existir"); continue
            out = _sc("enable", "--now", u)
            log.append(f"ligado {u}" + (f" ({out})" if "Failed" in out else ""))
    (paths.state / "installed-modules.json").write_text(json.dumps(sorted(wanted)), "utf-8")
    (paths.state / "VERSION").write_text((REPO / "VERSION").read_text().strip(), "utf-8")
    return log


def uninstall_module(paths: Paths, module: str, purge: bool = False) -> list[str]:
    cs = contracts.load(REPO / "modules")
    deps = contracts.dependents(cs, module)
    inst = set(json.loads((paths.state / "installed-modules.json").read_text())) if (paths.state / "installed-modules.json").exists() else set()
    active = [d for d in deps if d in inst]
    log = [f"AVISO: {', '.join(active)} dependem de {module}"] if active else []
    for u in MODULE_UNITS.get(module, []):
        _sc("disable", "--now", u); log.append(f"desligado {u} (dados preservados)")
    if module == "M4" and purge:
        for f in ("bot.log", "sync-state.json"):
            (paths.logs / f).unlink(missing_ok=True)
        (paths.config / "telegram.json").unlink(missing_ok=True)
        log.append("histórico do bot apagado (--purge)")
    inst.discard(module)
    (paths.state / "installed-modules.json").write_text(json.dumps(sorted(inst)), "utf-8")
    return log
