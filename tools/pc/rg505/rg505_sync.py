"""Non-destructive Deck Commander -> RG505 library synchronizer.

Copies only platforms whose performance profile is suitable for the RG505.
It deliberately never deletes or overwrites a file.  Every candidate is
recorded in a local manifest so bot uploads and Deck-originated files remain
auditable.
"""
from __future__ import annotations

import argparse
import json
import os
import posixpath
import shlex
import subprocess
import sys
import time
from pathlib import Path

APP = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData/Local")) / "RG505Commander"
CONFIG = APP / "config.json"
MANIFEST = APP / "library-manifest.json"
LOCK = APP / "deck-sync.lock"
DECK_TARGET = Path.home() / ".deck-commander" / "deck.txt"
DECK_KEY = Path.home() / ".ssh" / "deck_commander_ed25519"
DEFAULT_ROM_ROOT = "/storage/7629-D7E8/RG505-Library/ROMS"

# Safe automatic target: these systems are a good match for T618/Mali-G52.
PLATFORMS = {
    "nes": "NES", "snes": "SNES", "gb": "GB", "gbc": "GBC", "gba": "GBA",
    "genesis": "GENESIS", "mastersystem": "MASTERSYSTEM", "psx": "PSX",
    "psp": "PSP", "n64": "N64", "nds": "NDS", "dreamcast": "DREAMCAST",
}
# Not synced automatically: capability is unreliable or the platform is absent.
EXCLUDED = {"ps2", "gamecube", "gc", "wii", "3ds", "switch", "switch2", "x360", "xbox"}
SYNC_EXTENSIONS = {
    ".nes", ".fds", ".sfc", ".smc", ".gb", ".gbc", ".gba", ".md", ".gen",
    ".sms", ".bin", ".cue", ".chd", ".pbp", ".iso", ".cso", ".z64", ".n64",
    ".v64", ".nds", ".m3u",
}


def config() -> dict:
    return json.loads(CONFIG.read_text(encoding="utf-8"))


def rom_root(cfg: dict) -> str:
    return str(cfg.get("rom_root") or DEFAULT_ROM_ROOT).rstrip("/")


def active_adb_endpoint(cfg: dict) -> str:
    """Prefer a tailnet endpoint, retaining LAN only as a local fallback."""
    endpoints = cfg.get("adb_endpoints") or [cfg["adb_endpoint"]]
    for endpoint in dict.fromkeys(endpoint for endpoint in endpoints if endpoint):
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


def run(args: list[str], *, text: bool = True, **kwargs):
    return subprocess.run(args, text=text, capture_output=text, check=False, **kwargs)


def deck() -> tuple[str, Path]:
    return DECK_TARGET.read_text(encoding="utf-8").splitlines()[0].strip(), DECK_KEY


def remote_script(script: str) -> str:
    import base64
    return "echo " + base64.b64encode(script.encode()).decode() + " | base64 -d | bash"


def inventory() -> list[dict]:
    target, key = deck()
    consoles = " ".join(shlex.quote(console) for console in PLATFORMS)
    script = f'''set -eu
python3 - <<'PY'
import json, os
from pathlib import Path
consoles={list(PLATFORMS)!r}
roots=[Path.home()/"Emulation/roms"]
media=Path("/run/media/deck")
if media.exists(): roots += [p/"Emulation/roms" for p in media.iterdir()]
out=[]
for root in roots:
  if not root.is_dir(): continue
  for console in consoles:
    base=root/console
    if not base.is_dir(): continue
    for path in base.rglob("*"):
      if path.is_file() and path.suffix.lower() in {SYNC_EXTENSIONS!r}:
        stat=path.stat()
        out.append({{"console":console,"root":str(root),"relative":str(path.relative_to(base)),"source":str(path),"size":stat.st_size,"mtime_ns":stat.st_mtime_ns}})
print(json.dumps(out, ensure_ascii=False))
PY'''
    result = run(["ssh", "-i", str(key), "-o", "BatchMode=yes", "-o", "ConnectTimeout=15", target, remote_script(script)])
    if result.returncode:
        raise RuntimeError(result.stderr.strip() or "Não consegui ler a biblioteca do Deck")
    return json.loads(result.stdout)


def android_files(endpoint: str, root: str) -> dict[str, int]:
    result = run(["adb", "-s", endpoint, "shell", "find " + shlex.quote(root) + " -type f -printf '%s\\t%p\\n'"])
    if result.returncode:
        raise RuntimeError(result.stderr.strip() or "RG505 indisponível")
    files: dict[str, int] = {}
    for line in result.stdout.splitlines():
        try:
            size, path = line.split("\t", 1)
            files[path] = int(size)
        except ValueError:
            continue
    return files


def load_manifest() -> dict:
    if not MANIFEST.exists(): return {"files": {}}
    return json.loads(MANIFEST.read_text(encoding="utf-8"))


def save_manifest(manifest: dict) -> None:
    APP.mkdir(parents=True, exist_ok=True)
    temp = MANIFEST.with_suffix(".tmp")
    temp.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    temp.replace(MANIFEST)


def pull_from_deck(target: str, key: Path, source: str, local: Path) -> None:
    local.parent.mkdir(parents=True, exist_ok=True)
    remote = "cat -- " + shlex.quote(source)
    with local.open("wb") as stream:
        process = subprocess.Popen(["ssh", "-i", str(key), "-o", "BatchMode=yes", "-o", "ConnectTimeout=15", target, remote], stdout=stream, stderr=subprocess.PIPE)
        _, stderr = process.communicate()
    if process.returncode:
        local.unlink(missing_ok=True)
        raise RuntimeError(stderr.decode(errors="replace").strip() or f"Falha ao copiar {source}")


def sync(apply: bool, repair_partial: bool = False) -> int:
    cfg = config(); endpoint = active_adb_endpoint(cfg); root = rom_root(cfg)
    files = inventory(); existing = android_files(endpoint, root)
    target, key = deck(); manifest = load_manifest(); manifest.setdefault("files", {})
    todo=[]; partial=[]
    for entry in files:
        console = entry["console"]
        remote = caminho_remoto(root, PLATFORMS[console], entry["relative"])
        entry["remote"] = remote
        if remote not in existing:
            todo.append(entry)
        elif existing[remote] != entry["size"]:
            partial.append(entry)
    if repair_partial:
        todo.extend(partial)
    total=sum(item["size"] for item in todo)
    print(f"Deck: {len(files)} arquivo(s) elegíveis; RG505: {len(existing)} arquivo(s); faltam/reparar {len(todo)} ({total / 1024**3:.2f} GiB).")
    if partial and not repair_partial:
        print(f"ATENÇÃO: {len(partial)} arquivo(s) de mesmo nome com tamanho divergente foram preservados. Use --repair-partial apenas para retomar cópia interrompida.")
        for item in partial:
            print(f"REPARAR {item['console']}: {item['relative']} ({item['size'] / 1024**2:.1f} MiB)")
    for item in todo:
        print(f"{'COPIAR' if apply else 'PLANO '} {item['console']}: {item['relative']} ({item['size'] / 1024**2:.1f} MiB)")
        if not apply: continue
        staging = APP / "staging" / item["console"] / item["relative"]
        pull_from_deck(target, key, item["source"], staging)
        # Android paths are POSIX paths; pathlib on this Windows host would emit backslashes.
        remote_parent = posixpath.dirname(item["remote"])
        mkdir = run(["adb", "-s", endpoint, "shell", "mkdir -p " + shlex.quote(remote_parent)])
        if mkdir.returncode: raise RuntimeError(mkdir.stderr.strip())
        pushed = run(["adb", "-s", endpoint, "push", str(staging), item["remote"]], text=True, timeout=1800)
        if pushed.returncode: raise RuntimeError(pushed.stderr.strip() or pushed.stdout.strip())
        run(["adb", "-s", endpoint, "shell", "am broadcast -a android.intent.action.MEDIA_SCANNER_SCAN_FILE -d " + shlex.quote("file://" + item["remote"])])
        manifest["files"][item["remote"]] = {"origin": "deck", "source": item["source"], "size": item["size"], "synced_at": int(time.time())}
        save_manifest(manifest)
        staging.unlink(missing_ok=True)
    # A previous interrupted transfer can still have finished at the ADB layer.
    # Reconcile metadata only after an apply run; never changes device files.
    if apply:
        exact = android_files(endpoint, root)
        now = int(time.time())
        for item in files:
            remote = caminho_remoto(root, PLATFORMS[item["console"]], item["relative"])
            if exact.get(remote) == item["size"]:
                manifest["files"][remote] = {"origin": "deck", "source": item["source"], "size": item["size"], "synced_at": now}
        save_manifest(manifest)
    return 0


def caminho_remoto(root: str, plataforma: str, relativo: str) -> str:
    """Pasta com nome de arquivo de jogo (ex.: "Jogo.ISO/jogo.iso") não é recriada no RG505: o Daijishō trata
    ".ISO" como jogo e entrava em laço na sincronização (falha real 28/11/2026). Essas pastas são achatadas."""
    partes = [x for x in relativo.replace("\\", "/").split("/") if x]
    pastas = [x for x in partes[:-1] if not x.lower().endswith(tuple(SYNC_EXTENSIONS))]
    return "/".join([root, plataforma] + pastas + partes[-1:])


if __name__ == "__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true", help="copy missing files; default is read-only plan")
    parser.add_argument("--repair-partial", action="store_true", help="recopy only same-name files whose size proves a prior transfer was incomplete")
    args = parser.parse_args()
    APP.mkdir(parents=True, exist_ok=True)
    if LOCK.exists():
        try:
            prior_pid = int(LOCK.read_text(encoding="utf-8").strip())
            os.kill(prior_pid, 0)
            raise SystemExit("Outra sincronização Deck → RG505 já está em execução.")
        except (ProcessLookupError, OSError):
            LOCK.unlink(missing_ok=True)
        except ValueError:
            LOCK.unlink(missing_ok=True)
    LOCK.write_text(str(os.getpid()), encoding="utf-8")
    try:
        sys.exit(sync(args.apply, args.repair_partial))
    finally:
        LOCK.unlink(missing_ok=True)
