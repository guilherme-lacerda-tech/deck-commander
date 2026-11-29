"""RG505 Commander — Telegram gateway for a single Anbernic RG505.

This service is deliberately independent from Deck Commander.  It pairs one
Telegram account, accepts small legal game backups/documents, routes them to
the RG505 through ADB-over-Wi-Fi, and keeps an auditable inbox and queue.

Large disc images cannot reliably be downloaded through the public Telegram
Bot API.  They are kept as queue entries with an explicit status rather than
pretending they were installed.  Translation is likewise only marked ready
when a compatible, verified translation worker is installed; the original ROM
is never modified by this service.
"""
from __future__ import annotations

import argparse
import base64
import http.cookiejar
import json
import os
import secrets
import shutil
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import segredos  # noqa: E402  (mesma pasta)

APP = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData/Local")) / "RG505Commander"
CONFIG = APP / "config.json"
INBOX = APP / "inbox"
LOG = APP / "rg505-commander.log"
TORRENTS = APP / "torrents"
TORRENT_JOBS = APP / "torrent-jobs.json"
SYNC_SCRIPT = Path(__file__).with_name("rg505_sync.py")
DEFAULT_ENDPOINT = ""  # endereço do RG505 fica só no config local, nunca no repositório
# The removable 256 GB card is deliberately the managed-library target.  It is
# kept separate from the user's existing loose folders on that card, and from
# Android's internal storage (which should remain available for apps/saves).
DEFAULT_ROM_ROOT = "/storage/7629-D7E8/RG505-Library/ROMS"

ROUTES = {
    ".nes": "NES", ".fds": "NES", ".sfc": "SNES", ".smc": "SNES",
    ".gb": "GB", ".gbc": "GBC", ".gba": "GBA", ".md": "GENESIS",
    ".gen": "GENESIS", ".bin": "PSX", ".cue": "PSX", ".chd": "PSX",
    ".cso": "PSP", ".pbp": "PSP", ".z64": "N64",
    ".n64": "N64", ".v64": "N64", ".nds": "NDS",
}
ALLOWED = set(ROUTES) | {".zip", ".torrent"}
COMPLETE_TORRENT_STATES = {"uploading", "stalledUP", "pausedUP", "queuedUP", "forcedUP", "checkingUP"}


def load() -> dict:
    if not CONFIG.exists():
        raise SystemExit("Configure primeiro: --configure --token-b64 ...")
    bruto = json.loads(CONFIG.read_text(encoding="utf-8"))
    if segredos.para_disco(bruto) != bruto:  # arquivo antigo com segredo em texto: cifra na hora (OE-22-8)
        save(bruto)
    return segredos.para_uso(bruto)


def save(cfg: dict) -> None:
    """Grava sempre com os segredos cifrados (DPAPI do Windows); nunca em texto puro."""
    APP.mkdir(parents=True, exist_ok=True)
    temp = CONFIG.with_suffix(".tmp")
    temp.write_text(json.dumps(segredos.para_disco(cfg), indent=2), encoding="utf-8")
    temp.replace(CONFIG)


def log(message: str) -> None:
    APP.mkdir(parents=True, exist_ok=True)
    line = f"{time.strftime('%Y-%m-%d %H:%M:%S')} {message}\n"
    with LOG.open("a", encoding="utf-8") as stream:
        stream.write(line)


class Telegram:
    def __init__(self, token: str):
        self.base = f"https://api.telegram.org/bot{token}/"
        self.file_base = f"https://api.telegram.org/file/bot{token}/"

    def call(self, method: str, **data):
        body = urllib.parse.urlencode(data).encode()
        with urllib.request.urlopen(self.base + method, body, timeout=70) as response:
            result = json.loads(response.read())
        if not result.get("ok"):
            raise RuntimeError(result.get("description", "Telegram request failed"))
        return result["result"]

    def send(self, chat: int, text: str) -> None:
        self.call("sendMessage", chat_id=chat, text=text)

    def download(self, file_id: str, target: Path) -> None:
        info = self.call("getFile", file_id=file_id)
        with urllib.request.urlopen(self.file_base + info["file_path"], timeout=300) as source:
            target.write_bytes(source.read())


class QBit:
    """Minimal qBittorrent Web API client bound to localhost only."""

    def __init__(self, cfg: dict):
        qbit = cfg.get("qbit") or {}
        self.base = qbit.get("url", "http://127.0.0.1:58180/api/v2/")
        self.username = qbit.get("username", "admin")
        self.password = qbit.get("password")
        self.jar = http.cookiejar.CookieJar()
        self.opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(self.jar))

    def ready(self) -> bool:
        return bool(self.password)

    def call(self, endpoint: str, data: bytes | None = None, headers: dict | None = None) -> bytes:
        request = urllib.request.Request(self.base + endpoint, data=data, headers=headers or {})
        with self.opener.open(request, timeout=45) as response:
            return response.read()

    def login(self) -> None:
        if not self.ready():
            raise RuntimeError("o motor de torrent local ainda não está configurado")
        data = urllib.parse.urlencode({"username": self.username, "password": self.password}).encode()
        reply = self.call("auth/login", data, {"Content-Type": "application/x-www-form-urlencoded"})
        # qBittorrent 5 returns HTTP 204 with an empty body; older versions return "Ok.".
        if reply.strip() not in (b"", b"Ok."):
            raise RuntimeError("não consegui autenticar no motor de torrent local")

    def add_torrent_file(self, torrent: Path) -> None:
        boundary = "----RG505Commander" + secrets.token_hex(12)
        save_path = str(TORRENTS)
        parts = [
            f"--{boundary}\r\nContent-Disposition: form-data; name=\"savepath\"\r\n\r\n{save_path}\r\n".encode(),
            f"--{boundary}\r\nContent-Disposition: form-data; name=\"category\"\r\n\r\nrg505\r\n".encode(),
            f"--{boundary}\r\nContent-Disposition: form-data; name=\"tags\"\r\n\r\nrg505-commander\r\n".encode(),
            f"--{boundary}\r\nContent-Disposition: form-data; name=\"torrents\"; filename=\"{torrent.name}\"\r\nContent-Type: application/x-bittorrent\r\n\r\n".encode(),
            torrent.read_bytes(), b"\r\n", f"--{boundary}--\r\n".encode(),
        ]
        self.login()
        self.call("torrents/add", b"".join(parts), {"Content-Type": f"multipart/form-data; boundary={boundary}"})

    def add_magnet(self, magnet: str) -> None:
        self.login()
        data = urllib.parse.urlencode({"urls": magnet, "savepath": str(TORRENTS), "category": "rg505", "tags": "rg505-commander"}).encode()
        self.call("torrents/add", data, {"Content-Type": "application/x-www-form-urlencoded"})

    def info(self) -> list[dict]:
        self.login()
        return json.loads(self.call("torrents/info?category=rg505"))


def load_jobs() -> dict:
    if not TORRENT_JOBS.exists():
        return {"installed": {}, "seen": {}}
    return json.loads(TORRENT_JOBS.read_text(encoding="utf-8"))


def save_jobs(jobs: dict) -> None:
    APP.mkdir(parents=True, exist_ok=True)
    tmp = TORRENT_JOBS.with_suffix(".tmp")
    tmp.write_text(json.dumps(jobs, indent=2, ensure_ascii=False), encoding="utf-8")
    tmp.replace(TORRENT_JOBS)


def adb_endpoints(cfg: dict) -> list[str]:
    """Return tailnet first when configured, with LAN as a safe fallback."""
    endpoints = cfg.get("adb_endpoints") or [cfg.get("adb_endpoint", DEFAULT_ENDPOINT)]
    return list(dict.fromkeys(endpoint for endpoint in endpoints if endpoint))


def active_adb_endpoint(cfg: dict) -> str:
    """Find a connected endpoint, attempting a reconnect for persistent tailnet use."""
    endpoints = adb_endpoints(cfg)
    for endpoint in endpoints:
        probe = subprocess.run(["adb", "-s", endpoint, "get-state"], text=True,
                               capture_output=True, timeout=20, check=False)
        if probe.returncode == 0 and probe.stdout.strip() == "device":
            return endpoint
        subprocess.run(["adb", "connect", endpoint], text=True, capture_output=True,
                       timeout=20, check=False)
        probe = subprocess.run(["adb", "-s", endpoint, "get-state"], text=True,
                               capture_output=True, timeout=20, check=False)
        if probe.returncode == 0 and probe.stdout.strip() == "device":
            return endpoint
    return endpoints[0]


def adb(cfg: dict, *args: str, timeout: int = 300) -> subprocess.CompletedProcess:
    return subprocess.run(["adb", "-s", active_adb_endpoint(cfg), *args], text=True,
                          capture_output=True, timeout=timeout, check=False)


def device_ready(cfg: dict) -> bool:
    result = adb(cfg, "get-state", timeout=20)
    return result.returncode == 0 and result.stdout.strip() == "device"


def route_file(path: Path) -> str | None:
    return ROUTES.get(path.suffix.lower())


def rom_root(cfg: dict) -> str:
    return str(cfg.get("rom_root") or DEFAULT_ROM_ROOT).rstrip("/")


def install_file(cfg: dict, path: Path) -> str:
    console = route_file(path)
    if not console:
        return f"⚠️ {path.name}: formato ainda não roteável automaticamente."
    if not device_ready(cfg):
        return "⏳ RG505 offline; o arquivo ficou na fila local e será enviado quando a depuração Wi‑Fi voltar."
    remote_dir = f"{rom_root(cfg)}/{console}"
    mkdir = adb(cfg, "shell", "mkdir", "-p", remote_dir, timeout=30)
    if mkdir.returncode:
        return f"❌ Não consegui criar a pasta {console}: {mkdir.stderr.strip()}"
    remote = f"{remote_dir}/{path.name}"
    exists = adb(cfg, "shell", "test", "-e", remote, timeout=30)
    if exists.returncode == 0:
        return f"↪️ {path.name} já existe em RG505-Library/ROMS/{console}; mantive o arquivo atual sem sobrescrever."
    sent = adb(cfg, "push", str(path), remote_dir + "/", timeout=900)
    if sent.returncode:
        return f"❌ A transferência falhou: {sent.stderr.strip() or sent.stdout.strip()}"
    adb(cfg, "shell", "am", "broadcast", "-a", "android.intent.action.MEDIA_SCANNER_SCAN_FILE", "-d", "file://" + remote, timeout=30)
    return f"✅ {path.name} instalado no cartão em RG505-Library/ROMS/{console}. Abra/atualize a plataforma {console} no Daijishō."


def unpack_or_install(cfg: dict, incoming: Path) -> list[str]:
    if incoming.suffix.lower() != ".zip":
        return [install_file(cfg, incoming)]
    results: list[str] = []
    folder = incoming.with_suffix("")
    with zipfile.ZipFile(incoming) as archive:
        members = [m for m in archive.infolist() if not m.is_dir() and route_file(Path(m.filename))]
        if not members:
            return ["⚠️ O ZIP não contém ROM em formato reconhecido; nada foi instalado."]
        for member in members:
            safe = Path(member.filename).name
            destination = folder / safe
            destination.parent.mkdir(parents=True, exist_ok=True)
            with archive.open(member) as source, destination.open("wb") as target:
                shutil.copyfileobj(source, target)
            results.append(install_file(cfg, destination))
    return results


def status(cfg: dict) -> str:
    if not device_ready(cfg):
        return "🔴 RG505 offline no ADB. Torrents permanecem no PC até o console voltar."
    root = rom_root(cfg)
    free = adb(cfg, "shell", "df", "-h", root, "/storage/emulated/0", timeout=30).stdout.splitlines()
    lines = [line for line in free[1:] if line.strip()]
    endpoint = active_adb_endpoint(cfg)
    return ("🟢 RG505 conectado via " + endpoint + ".\n"
            "Biblioteca gerenciada: " + root + "\n" +
            ("\n".join(lines) if lines else "Armazenamento não informado."))


def process_completed_torrents(cfg: dict) -> list[str]:
    """Install completed, compatible torrent payloads once; never remove seeding data."""
    client = QBit(cfg)
    if not client.ready():
        return []
    jobs = load_jobs(); installed = jobs.setdefault("installed", {}); notes: list[str] = []
    try:
        torrents = client.info()
    except (OSError, urllib.error.URLError, RuntimeError) as exc:
        log(f"torrent status unavailable: {exc!r}")
        return []
    for torrent in torrents:
        digest = torrent.get("hash", "")
        if not digest or digest in installed:
            continue
        if torrent.get("state") not in COMPLETE_TORRENT_STATES and torrent.get("progress", 0) < 1:
            continue
        payload = Path(torrent.get("content_path", ""))
        candidates = [payload] if payload.is_file() else list(payload.rglob("*")) if payload.is_dir() else []
        games = [path for path in candidates if path.is_file() and route_file(path)]
        if not games:
            installed[digest] = {"status": "no-compatible-rom", "name": torrent.get("name", ""), "checked_at": int(time.time())}
            notes.append(f"⚠️ Torrent concluído sem ROM compatível: {torrent.get('name', 'sem nome')}. Mantive os dados no PC.")
            continue
        results = [install_file(cfg, game) for game in games]
        # Do not mark a completed torrent as installed while the console/card is
        # unreachable.  Its data remains seeded on the PC and is retried later.
        if all(message.startswith(("✅", "↪️")) for message in results):
            installed[digest] = {"status": "installed", "name": torrent.get("name", ""), "files": [game.name for game in games], "installed_at": int(time.time())}
            notes.append("📦 Torrent concluído e sincronizado:\n" + "\n".join(results))
        else:
            notes.append("⏳ Torrent concluído no PC; aguardando RG505/cartão para copiar:\n" + "\n".join(results))
    save_jobs(jobs)
    return notes


def launch_sync() -> str:
    """Run Deck->RG sync separately, preventing the Telegram poller from freezing."""
    if not SYNC_SCRIPT.exists():
        return "❌ O sincronizador da biblioteca não foi encontrado."
    out = APP / "deck-sync.out.log"; err = APP / "deck-sync.err.log"
    subprocess.Popen([sys.executable, str(SYNC_SCRIPT), "--apply"], creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0), stdout=out.open("a", encoding="utf-8"), stderr=err.open("a", encoding="utf-8"))
    return "🔄 Sincronização seletiva iniciada. Ela só acrescenta jogos compatíveis e nunca apaga/sobrescreve o RG505."


def community_search(query: str) -> str:
    query = query.strip()
    if not query:
        return "Uso: /comunidade nome do jogo"
    terms = urllib.parse.quote_plus(f"{query} tradução PT-BR patch comunidade")
    return "🔎 Pesquisa na comunidade (patches e compatibilidade):\nhttps://www.google.com/search?q=" + terms


def translation_status(query: str) -> str:
    if not query:
        return "Uso: /traduzir nome do jogo — eu procuro patches comunitários e só aplico patch verificável em uma cópia; a ROM original nunca é alterada."
    return ("🧩 Tradução segura para “" + query + "”:\n"
            "vou priorizar patch comunitário verificável. Conversão automática universal de ROM não é confiável, então o original fica intacto e qualquer tradução vai para uma cópia separada.\n\n" + community_search(query))


def wake_pc(cfg: dict) -> str:
    mac = (cfg.get("pc_wol_mac") or "").replace(":", "").replace("-", "").strip()
    if len(mac) != 12:
        return "❌ Wake-on-LAN ainda não está configurado neste PC."
    try:
        packet = bytes.fromhex("FF" * 6 + mac * 16)
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as udp:
            udp.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
            udp.sendto(packet, (cfg.get("pc_wol_broadcast", "255.255.255.255"), 9))
        return "⚡ Pacote de Wake-on-LAN enviado ao PC. Aguarde cerca de 20 segundos e abra o Moonlight no RG505."
    except OSError as exc:
        return f"❌ Não consegui enviar o Wake-on-LAN: {exc}"


def handle_document(api: Telegram, cfg: dict, chat: int, document: dict) -> None:
    name = Path(document.get("file_name") or "upload.bin").name
    suffix = Path(name).suffix.lower()
    if suffix not in ALLOWED:
        api.send(chat, "⚠️ Formato não reconhecido. Envie ROM/ZIP compatível ou .torrent; o original não será alterado.")
        return
    if suffix == ".torrent":
        INBOX.mkdir(parents=True, exist_ok=True)
        target = INBOX / name
        try:
            api.download(document["file_id"], target)
            QBit(cfg).add_torrent_file(target)
            api.send(chat, "📥 Torrent adicionado ao motor local. Ao terminar, o bot identifica ROMs compatíveis e copia para o cartão em RG505-Library/ROMS/<plataforma>; os dados de seed ficam preservados no PC.")
        except Exception as exc:
            log(f"torrent {name} failed: {exc!r}")
            api.send(chat, f"❌ Não consegui iniciar {name}: {exc}")
        return
    INBOX.mkdir(parents=True, exist_ok=True)
    target = INBOX / name
    api.send(chat, f"⬇️ Recebi {name}; copiando para o RG505…")
    try:
        api.download(document["file_id"], target)
        messages = unpack_or_install(cfg, target)
        api.send(chat, "\n".join(messages))
    except Exception as exc:  # user-facing bot: do not crash on bad uploads
        log(f"upload {name} failed: {exc!r}")
        api.send(chat, f"❌ Não consegui processar {name}: {exc}")


def run() -> None:
    cfg = load()
    api = Telegram(cfg["telegram_token"])
    offset = int(cfg.get("offset", 0))
    last_torrent_check = 0.0
    # Never launch a large Deck copy merely because the bot restarted.  The
    # first periodic attempt is six hours later; /sync remains immediate.
    last_auto_sync = time.time()
    log("service started")
    while True:
        try:
            now = time.time()
            if now - last_torrent_check >= 30:
                for note in process_completed_torrents(cfg):
                    if cfg.get("owner_chat"):
                        api.send(cfg["owner_chat"], note)
                last_torrent_check = now
            if now - last_auto_sync >= 6 * 3600:
                launch_sync()
                last_auto_sync = now
            updates = api.call("getUpdates", offset=offset, timeout=45, allowed_updates=json.dumps(["message"]))
            for update in updates:
                offset = update["update_id"] + 1
                cfg["offset"] = offset
                save(cfg)
                message = update.get("message") or {}
                chat = (message.get("chat") or {}).get("id")
                if not chat:
                    continue
                text = (message.get("text") or "").strip()
                owner = cfg.get("owner_chat")
                if not owner:
                    if text == f"/start {cfg['pair_code']}":
                        cfg["owner_chat"] = chat
                        save(cfg)
                        api.send(chat, "✅ RG505 Commander pareado. Envie uma ROM/ZIP e eu a instalarei no console.")
                    else:
                        api.send(chat, "🔒 Para parear, envie /start seguido do código de pareamento.")
                    continue
                if chat != owner:
                    api.send(chat, "🔒 Este bot é privado.")
                    continue
                if text in ("/start", "/help"):
                    api.send(chat, "Envie ROM/ZIP/.torrent ou um magnet.\n/status — conexão e espaço\n/biblioteca — plataformas elegíveis\n/sync — sincroniza o Steam Deck sem PS2/Switch\n/torrents — fila do motor local\n/acordar — liga o PC para Moonlight\n/traduzir jogo — tradução segura\n/comunidade jogo — busca patches e compatibilidade")
                elif text == "/status":
                    api.send(chat, status(cfg))
                elif text == "/biblioteca":
                    api.send(chat, "📚 Automático no RG505: NES, SNES, GB/GBC/GBA, Mega Drive, Master System, PS1, PSP, N64 e DS.\n⛔ Apenas manual: PS2, GameCube/Wii, 3DS, Switch e Xbox.")
                elif text == "/sync":
                    api.send(chat, launch_sync())
                elif text == "/acordar":
                    api.send(chat, wake_pc(cfg))
                elif text == "/torrents":
                    try:
                        items = QBit(cfg).info()
                        if not items:
                            api.send(chat, "📥 Não há torrents do RG505 na fila.")
                        else:
                            api.send(chat, "📥 " + "\n".join(f"{item.get('name','sem nome')}: {item.get('progress',0)*100:.0f}% ({item.get('state','?')})" for item in items[:10]))
                    except Exception as exc:
                        api.send(chat, f"❌ Motor de torrent indisponível: {exc}")
                elif text.startswith("/traduzir"):
                    api.send(chat, translation_status(text.removeprefix("/traduzir").strip()))
                elif text.startswith("/comunidade"):
                    api.send(chat, community_search(text.removeprefix("/comunidade").strip()))
                elif text.startswith("magnet:"):
                    try:
                        QBit(cfg).add_magnet(text)
                        api.send(chat, "📥 Magnet adicionado. Ao concluir, o bot roteia apenas ROMs compatíveis para o cartão do RG505 e atualiza a biblioteca.")
                    except Exception as exc:
                        log(f"magnet failed: {exc!r}")
                        api.send(chat, f"❌ Não consegui adicionar o magnet: {exc}")
                elif message.get("document"):
                    handle_document(api, cfg, chat, message["document"])
                else:
                    api.send(chat, "Use /help ou envie um arquivo compatível.")
        except KeyboardInterrupt:
            return
        except Exception as exc:
            log(f"loop error: {exc!r}")
            time.sleep(5)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--configure", action="store_true")
    parser.add_argument("--token-b64")
    parser.add_argument("--endpoint", default=DEFAULT_ENDPOINT)
    parser.add_argument("--pair-code", action="store_true")
    args = parser.parse_args()
    if args.configure:
        if not args.token_b64:
            raise SystemExit("--token-b64 é obrigatório")
        token = base64.b64decode(args.token_b64).decode("utf-8")
        save({"telegram_token": token, "adb_endpoint": args.endpoint, "adb_endpoints": [args.endpoint],
              "rom_root": DEFAULT_ROM_ROOT, "pair_code": secrets.token_urlsafe(8), "offset": 0})
        print("Configurado. Código de pareamento:", load()["pair_code"])
        return
    if args.pair_code:
        print(load()["pair_code"])
        return
    run()


if __name__ == "__main__":
    main()
