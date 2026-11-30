"""Agente do RG505 (2.0 §6): roda no PC, que é quem fala com o RG505 por ADB, e manda o "batimento" ao Deck.

Batimento = ligado?, bateria, espaço de cada armazenamento e a lista de jogos por console (lida das pastas, sem
abrir nada). Vai por SSH para o Deck (python3 -m dc.universal receber), onde aparece no /dispositivos e na
biblioteca única do bot. Se o RG505 não responder, não manda nada: o Deck mostra "desligado (visto há X)".

Uso: pythonw rg505_agente.py [--uma-vez]   (a tarefa agendada "DeckCommander RG505 agente" roda a cada 10 min)
Endereços (fora do Git): %LOCALAPPDATA%/DeckCommander/rg505_agente.json = {"adb": "<ip:porta>", "deck": "deck@<ip>"}
ou as variáveis DC_RG505_ADB e DC_DECK.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

BASE = Path(os.environ.get("LOCALAPPDATA") or Path.home() / ".local/share") / "DeckCommander"
try:
    _CFG = json.loads((BASE / "rg505_agente.json").read_text(encoding="utf-8"))
except (OSError, ValueError):
    _CFG = {}
ADB = os.environ.get("DC_RG505_ADB") or _CFG.get("adb", "")
DECK = os.environ.get("DC_DECK") or _CFG.get("deck", "")
CHAVE = str(Path.home() / ".ssh/deck_commander_ed25519")
SEM_JANELA = 0x08000000 if os.name == "nt" else 0  # CREATE_NO_WINDOW: nada pisca na tela do PC
LOG = BASE / "rg505_agente.log"

PASTAS = {"PSP": "psp", "PSX": "psx", "PS2": "ps2", "GBA": "gba", "GB": "gb", "GBC": "gbc", "NES": "nes",
          "SNES": "snes", "N64": "n64", "NDS": "nds", "3DS": "3ds", "CUBE": "gc", "GC": "gc", "MS": "mastersystem",
          "MASTERSYSTEM": "mastersystem", "GENESIS": "genesis", "MD": "genesis", "SWITCH": "switch", "DC": "dreamcast",
          "DREAMCAST": "dreamcast", "ST": "saturn", "SATURN": "saturn"}
EXT = re.compile(r"\.(iso|cso|chd|pbp|cue|bin|img|gba|gb|gbc|nes|sfc|smc|z64|n64|v64|nds|3ds|cci|cia|rvz|gcm|wbfs|"
                 r"sms|md|gen|smd|nsp|xci|nsz|gdi|cdi|zip|7z)$", re.I)
_ENV = dict(os.environ, MSYS_NO_PATHCONV="1")


def adb(*args: str, timeout: int = 60) -> str:
    r = subprocess.run(["adb", "-s", ADB, *args], capture_output=True, text=True, encoding="utf-8",
                       errors="replace", timeout=timeout, creationflags=SEM_JANELA, env=_ENV)
    if r.returncode != 0:
        raise RuntimeError(r.stderr.strip() or "adb falhou")
    return r.stdout


def endereco_mdns(saida: str) -> str | None:
    """Linha do "adb mdns services" do RG505 (_adb-tls-connect) -> "ip:porta"."""
    for ln in saida.splitlines():
        if "_adb-tls-connect" in ln and "RG505" in ln.upper():
            m = re.search(r"(\d+\.\d+\.\d+\.\d+):(\d+)", ln)
            if m:
                return f"{m.group(1)}:{m.group(2)}"
    return None


def redescobrir() -> bool:
    """A depuração sem fio do Android muda de porta quando o aparelho dorme/reinicia: acha a nova pelo anúncio na
    rede (mDNS), conecta e guarda no rg505_agente.json."""
    global ADB
    try:
        r = subprocess.run(["adb", "mdns", "services"], capture_output=True, text=True, timeout=20,
                           creationflags=SEM_JANELA, env=_ENV)
    except (OSError, subprocess.TimeoutExpired):
        return False
    novo = endereco_mdns(r.stdout)
    if not novo or novo == ADB:
        return False
    subprocess.run(["adb", "connect", novo], capture_output=True, timeout=15, creationflags=SEM_JANELA, env=_ENV)
    ADB = novo
    try:
        cfg = json.loads((BASE / "rg505_agente.json").read_text(encoding="utf-8"))
        cfg["adb"] = novo
        (BASE / "rg505_agente.json").write_text(json.dumps(cfg), encoding="utf-8")
    except (OSError, ValueError):
        pass
    log(f"RG505 achado em nova porta pela rede: {novo}")
    return True


def ligado() -> bool:
    try:
        subprocess.run(["adb", "connect", ADB], capture_output=True, timeout=15, creationflags=SEM_JANELA, env=_ENV)
        if adb("get-state", timeout=15).strip() == "device":
            return True
    except (RuntimeError, subprocess.TimeoutExpired, OSError):
        pass
    if redescobrir():
        try:
            return adb("get-state", timeout=15).strip() == "device"
        except (RuntimeError, subprocess.TimeoutExpired, OSError):
            return False
    return False


def raizes(saida_ls: str) -> list[str]:
    """Pastas de jogos: /sdcard/ROMS e cada cartão em /storage (menos emulated/self)."""
    out = ["/sdcard/ROMS"]
    for nome in saida_ls.split():
        if re.fullmatch(r"[0-9A-F]{4}-[0-9A-F]{4}", nome):
            out += [f"/storage/{nome}", f"/storage/{nome}/RG505-Library/ROMS"]
    return out


def jogos_de(listagem: str, raiz: str) -> list[dict]:
    """listagem = saída de `find <raiz> -maxdepth 3 -type f` . Console = primeira pasta conhecida abaixo da raiz."""
    out = []
    for linha in listagem.splitlines():
        c = linha.strip()
        if not c.startswith(raiz + "/") or not EXT.search(c):
            continue
        partes = c[len(raiz) + 1:].split("/")
        console = PASTAS.get(partes[0].upper()) if len(partes) > 1 else None
        if not console or any(p.lower() in ("cheats", "config", "nand", "log", "sdmc", "sysdata") for p in partes):
            continue
        ext = partes[-1].rsplit(".", 1)[-1].lower()
        if console == "nes" and ext in ("sfc", "smc"):  # o dono guarda SNES na pasta NES do RG505
            console = "snes"
        titulo = re.sub(r"\.[^.]+$", "", partes[-1])
        titulo = re.sub(r"^\d{4} - ", "", titulo)  # "0346 - Daxter (USA)" -> "Daxter (USA)"
        titulo = re.sub(r"\s*\(Track \d+\)$", "", titulo)  # faixa de CD não é o nome do jogo
        out.append({"titulo": titulo, "console": console, "caminho": c})
    return out


def espaco(df: str) -> list[dict]:
    out = []
    for linha in df.splitlines()[1:]:
        p = linha.split()
        if len(p) >= 6 and (p[5] == "/storage/emulated" or re.fullmatch(r"/storage/[0-9A-F]{4}-[0-9A-F]{4}", p[5])):
            try:
                total, livre = int(p[1]) * 1024, int(p[3]) * 1024
            except ValueError:
                continue
            out.append({"onde": "Interno" if "emulated" in p[5] else f"SD {p[5].rsplit('/', 1)[-1]}", "livre_gb": round(livre / 1e9),
                        "total_gb": round(total / 1e9)})
    return out


def problemas(armazenamento: list[dict], logcat: str) -> list[str]:
    """O que o Doctor do Deck deve avisar sobre o RG505 (2.0 §13/§34). Só o que dá para ver de fora."""
    out = []
    for a in armazenamento:
        if a["onde"].startswith("SD") and a["total_gb"] >= 32 and a["livre_gb"] < 5:
            out.append(f"pouco espaço no {a['onde']}: {a['livre_gb']} GB livres")
    if "Permission Denial" in logcat and "daijishou" in logcat.lower():
        out.append("Daijishō sem permissão para uma pasta: a sincronização falha e recomeça sem parar (gasta bateria)")
    return out


def batimento() -> dict:
    bat = re.search(r"level: (\d+)", adb("shell", "dumpsys battery"))
    jogos = []
    for r in raizes(adb("shell", "ls /storage")):
        try:
            jogos += jogos_de(adb("shell", f"find '{r}' -maxdepth 3 -type f 2>/dev/null", timeout=120), r)
        except RuntimeError:
            continue
    vistos, unicos = set(), []
    for j in jogos:
        if j["caminho"] not in vistos:
            vistos.add(j["caminho"]); unicos.append(j)
    versao = adb("shell", "getprop ro.build.version.release").strip()
    arm = espaco(adb("shell", "df -k"))
    try:
        logcat = adb("shell", "logcat -d -t 3000 2>/dev/null | grep -i daijishou | grep -E 'Permission Denial|occurred error' | tail -5")
    except RuntimeError:
        logcat = ""
    return {"id": "rg505", "nome": "Anbernic RG505", "so": f"Android {versao}", "tipo": "portátil",
            "plataformas": sorted({j["console"] for j in unicos}), "emuladores": [],
            "armazenamento": arm, "problemas": problemas(arm, logcat), "bateria": int(bat.group(1)) if bat else None,
            "versao_agente": "1", "jogos": unicos, "visto": time.time()}


def enviar(b: dict) -> None:
    enviar_como(b, "rg505")


def enviar_como(b: dict, nome: str) -> None:
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as f:
        json.dump(b, f, ensure_ascii=False)
        local = f.name
    try:
        remoto = f"/tmp/dc-batimento-{nome}.json"
        base = ["-i", CHAVE, "-o", "BatchMode=yes", "-o", "ConnectTimeout=15"]
        subprocess.run(["scp", *base, local, f"{DECK}:{remoto}"], check=True, capture_output=True, timeout=60,
                       creationflags=SEM_JANELA)
        subprocess.run(["ssh", *base, DECK, f"cd ~/deck-commander && python3 -m dc.universal receber {remoto} && rm -f {remoto}"],
                       check=True, capture_output=True, timeout=60, creationflags=SEM_JANELA)
    finally:
        os.unlink(local)


PASTA_DESTINO = {"psp": "PSP", "psx": "PSX", "ps2": "PS2", "gba": "GBA", "gb": "GB", "gbc": "GBC", "nes": "NES",
                 "snes": "SNES", "n64": "N64", "nds": "NDS", "3ds": "3DS", "gc": "CUBE", "mastersystem": "MS",
                 "genesis": "GENESIS", "dreamcast": "DC"}


def _ssh(*cmd: str, timeout: int = 60) -> str:
    r = subprocess.run(["ssh", "-i", CHAVE, "-o", "BatchMode=yes", "-o", "ConnectTimeout=15", DECK, *cmd],
                       capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout,
                       creationflags=SEM_JANELA)
    if r.returncode != 0:
        raise RuntimeError((r.stderr or r.stdout).strip()[:200] or "ssh falhou")
    return r.stdout


def _q(s: str) -> str:
    return "'" + s.replace("'", "'\\''") + "'"


def cartao(df: str) -> str | None:
    """Cartão SD com mais espaço livre (/storage/XXXX-XXXX)."""
    melhor = None
    for linha in df.splitlines()[1:]:
        c = linha.split()
        if len(c) >= 6 and re.fullmatch(r"/storage/[0-9A-F]{4}-[0-9A-F]{4}", c[5]) and c[3].isdigit():
            if not melhor or int(c[3]) > melhor[1]:
                melhor = (c[5], int(c[3]))
    return melhor[0] if melhor else None


def instalar(job: dict, df: str) -> str:
    """Copia um jogo do Deck para o RG505. Devolve mensagem curta; levanta erro se falhar."""
    pasta = PASTA_DESTINO.get(job.get("console") or "")
    if not pasta:
        raise RuntimeError("console sem pasta no RG505")
    sd = cartao(df)
    if not sd:
        raise RuntimeError("cartão SD não encontrado")
    origem = job["origem"]
    tam = int(_ssh(f"du -sb {_q(origem)} | cut -f1").strip() or 0)
    livre = next((int(l.split()[3]) * 1024 for l in df.splitlines()[1:] if l.split()[-1:] == [sd]), 0)
    if tam <= 0:
        raise RuntimeError("arquivo não está mais no Deck")
    if tam + 2_000_000_000 > livre:
        raise RuntimeError(f"sem espaço no cartão do RG505 ({livre // 10**9} GB livres, precisa {tam // 10**9 + 2} GB)")
    with tempfile.TemporaryDirectory(prefix="dc-rg505-") as tmp:
        subprocess.run(["scp", "-r", "-i", CHAVE, "-o", "BatchMode=yes", f"{DECK}:{origem}", tmp], check=True,
                       capture_output=True, timeout=6 * 3600, creationflags=SEM_JANELA)
        local = Path(tmp) / Path(origem).name
        destino = f"{sd}/{pasta}"
        adb("shell", f"mkdir -p {_q(destino)}")
        adb("push", str(local), destino + "/", timeout=6 * 3600)
        if local.is_file():
            remoto = adb("shell", f"stat -c %s {_q(destino + '/' + local.name)}").strip()
            if remoto != str(local.stat().st_size):
                raise RuntimeError("o tamanho no RG505 não bate com o original")
    return f"{destino}/{local.name}"


def processar_fila() -> list[str]:
    """Pedidos do bot (/instalar ... = rg505): um por vez; cada resultado volta ao Deck, que avisa no Telegram."""
    feitos = []
    try:
        jobs = json.loads(_ssh("cd ~/deck-commander && python3 -m dc.universal pendentes rg505") or "[]")
    except (RuntimeError, ValueError) as e:
        log(f"fila: não consegui ler os pedidos ({e})")
        return feitos
    for job in jobs:
        try:
            onde = instalar(job, adb("shell", "df -k"))
            _ssh(f"cd ~/deck-commander && python3 -m dc.universal concluir rg505 {_q(job['id'])} ok {_q(onde)}")
            feitos.append(f"ok {job['titulo']}")
        except Exception as e:  # noqa: BLE001 - registra e segue para o próximo pedido
            try:
                _ssh(f"cd ~/deck-commander && python3 -m dc.universal concluir rg505 {_q(job['id'])} erro {_q(str(e)[:200])}")
            except RuntimeError:
                pass
            feitos.append(f"erro {job['titulo']}: {e}")
    return feitos


def arquivos_do_jogo(origem: str, ler_texto) -> list[str]:
    """Todos os arquivos de um jogo no RG505: .cue -> o .cue e cada FILE; .m3u -> cada disco (e as faixas dele)."""
    pasta = origem.rsplit("/", 1)[0]
    ext = origem.rsplit(".", 1)[-1].lower()
    if ext == "cue":
        faixas = re.findall(r'^\s*FILE\s+"?(.+?)"?\s+\w+\s*$', ler_texto(origem), re.M | re.I)
        return [origem] + [f"{pasta}/{f}" for f in faixas if "/" not in f and ".." not in f]
    if ext == "m3u":
        out = [origem]
        for ln in ler_texto(origem).splitlines():
            ln = ln.strip()
            if ln and not ln.startswith("#") and "/" not in ln and ".." not in ln:
                out += arquivos_do_jogo(f"{pasta}/{ln}", ler_texto)
        return list(dict.fromkeys(out))
    return [origem]


def _sha256(p: Path) -> str:
    import hashlib
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def trazer(job: dict) -> str:
    """Copia um jogo do RG505 para o Deck (pedido feito no Deck: /trazer_rg505 ou painel)."""
    arquivos = arquivos_do_jogo(job["origem"], lambda p: adb("shell", f"cat {_q(p)}"))
    nomes = [a.rsplit("/", 1)[-1] for a in arquivos]
    if len(set(nomes)) != len(nomes):
        raise RuntimeError("dois arquivos com o mesmo nome no jogo")
    with tempfile.TemporaryDirectory(prefix="dc-trazer-") as tmp:
        somas = []
        for a, n in zip(arquivos, nomes):
            esperado = adb("shell", f"stat -c %s {_q(a)}").strip()
            local = Path(tmp) / n
            adb("pull", a, str(local), timeout=6 * 3600)
            if not local.is_file() or str(local.stat().st_size) != esperado:
                raise RuntimeError(f"{n}: o tamanho copiado não bate com o do RG505")
            somas.append(f"{_sha256(local)}  {n}")
        (Path(tmp) / "SHA256SUMS").write_text("\n".join(somas) + "\n", encoding="utf-8")
        area = _ssh(f"cd ~/deck-commander && python3 -m dc.trazer_rg505 area {_q(job['id'])}").strip()
        subprocess.run(["scp", "-i", CHAVE, "-o", "BatchMode=yes", *[str(Path(tmp) / n) for n in nomes + ["SHA256SUMS"]],
                        f"{DECK}:{area}/"], check=True, capture_output=True, timeout=6 * 3600, creationflags=SEM_JANELA)
    return _ssh(f"cd ~/deck-commander && python3 -m dc.trazer_rg505 receber {_q(job['id'])}", timeout=3600).strip()


def processar_trazer() -> list[str]:
    feitos = []
    try:
        jobs = json.loads(_ssh("cd ~/deck-commander && python3 -m dc.trazer_rg505 pendentes") or "[]")
    except (RuntimeError, ValueError) as e:
        return [f"não li os pedidos ({e})"]
    for job in jobs:
        try:
            _ssh(f"cd ~/deck-commander && python3 -m dc.trazer_rg505 copiando {_q(job['id'])}")
            feitos.append(trazer(job))
        except Exception as e:  # noqa: BLE001 - registra no Deck e segue para o próximo
            try:
                _ssh(f"cd ~/deck-commander && python3 -m dc.trazer_rg505 erro {_q(job['id'])} {_q(str(e)[:200])}")
            except RuntimeError:
                pass
            feitos.append(f"erro {job['titulo']}: {e}")
    return feitos


MODELO_DNA = "qwen2.5:7b"
PROMPT_DNA = """Você classifica videogames. Responda SÓ um JSON com notas inteiras de 0 a 3 (0 = nada, 3 = muito) para:
combate, espadas, chefes, linearidade, exploracao, puzzles, historia, dificuldade, terror;
"duracao_h" = horas para terminar a campanha principal (número inteiro, estimativa);
"confianca" = "alta", "media" ou "baixa" (baixa se você não conhece bem o jogo).
Jogo: {titulo} ({console}). Gêneros: {generos}. Sinopse: {sinopse}"""


def estimar_dna(jogo: dict, perguntar=None) -> dict | None:
    """Uma chamada à IA local do PC (Ollama, só 127.0.0.1). None se a IA não respondeu um JSON válido."""
    import urllib.request
    corpo = {"model": MODELO_DNA, "stream": False, "format": "json", "options": {"temperature": 0},
             "prompt": PROMPT_DNA.format(titulo=jogo["titulo"], console=jogo.get("console") or "?",
                                         generos=", ".join(jogo.get("generos") or []) or "?",
                                         sinopse=jogo.get("sinopse") or "sem sinopse")}
    try:
        if perguntar:
            txt = perguntar(corpo)
        else:
            req = urllib.request.Request("http://127.0.0.1:11434/api/generate", json.dumps(corpo).encode(),
                                         {"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=180) as r:
                txt = json.loads(r.read())["response"]
        d = json.loads(txt)
    except (OSError, ValueError, KeyError):
        return None
    return dict(d, chave=jogo["chave"]) if isinstance(d, dict) else None


def gpu_ocupada(saida: str | None = None) -> bool:
    """PC jogando ou transmitindo (Sunshine): a IA espera. Lê o uso da NVIDIA; sem nvidia-smi, não atrapalha nada."""
    if saida is None:
        try:
            saida = subprocess.run(["nvidia-smi", "--query-gpu=utilization.gpu", "--format=csv,noheader,nounits"],
                                   capture_output=True, text=True, timeout=10, creationflags=SEM_JANELA).stdout
        except (OSError, subprocess.SubprocessError):
            return False
    usos = [int(x) for x in re.findall(r"\d+", saida or "")]
    return bool(usos) and max(usos) >= 30


def dna_ia(n: int = 8) -> str:
    """Pega no Deck os jogos sem DNA estimado, estima aqui (GPU do PC) e devolve. Nada pessoal vai para a IA."""
    if gpu_ocupada():
        return "PC ocupado (jogo ou streaming): fica para a próxima"
    try:
        pend = json.loads(_ssh(f"cd ~/deck-commander && python3 -m dc.play dna-pendentes {n}", timeout=120) or "[]")
    except (RuntimeError, ValueError) as e:
        return f"não li os pendentes ({e})"
    feitos = [r for r in (estimar_dna(j) for j in pend) if r]
    if not feitos:
        return f"{len(pend)} pendente(s), nenhum estimado"
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as f:
        json.dump(feitos, f, ensure_ascii=False)
        local = f.name
    try:
        subprocess.run(["scp", "-i", CHAVE, "-o", "BatchMode=yes", local, f"{DECK}:/tmp/dc-dna.json"], check=True,
                       capture_output=True, timeout=60, creationflags=SEM_JANELA)
        _ssh(f"cd ~/deck-commander && python3 -m dc.play dna-receber /tmp/dc-dna.json {MODELO_DNA} && rm -f /tmp/dc-dna.json")
    finally:
        os.unlink(local)
    return f"{len(feitos)} de {len(pend)} estimados"


def _ps(cmd: str) -> str:
    r = subprocess.run(["powershell", "-NoProfile", "-Command", cmd], capture_output=True, text=True, encoding="utf-8",
                       errors="replace", timeout=60, creationflags=SEM_JANELA)
    return r.stdout.strip()


def encoder_sunshine(conf: str) -> str:
    import re as _re
    m = _re.search(r"^\s*encoder\s*=\s*(\S+)", conf, _re.M)
    return m.group(1) if m else "automático"


def batimento_pc() -> dict:
    """O PC como anfitrião de streaming (2.0 Mobile §8): Sunshine de verdade (serviço e porta), placa e encoder."""
    import socket
    ativo = _ps("(Get-Service SunshineService -ErrorAction SilentlyContinue).Status") == "Running"
    porta = False
    try:
        with socket.create_connection(("127.0.0.1", 47989), timeout=3):
            porta = True
    except OSError:
        pass
    gpus = [g for g in _ps("(Get-CimInstance Win32_VideoController).Name").splitlines() if g and "Virtual" not in g]
    try:
        conf = Path(r"C:\Program Files\Sunshine\config\sunshine.conf").read_text(encoding="utf-8", errors="replace")
    except OSError:
        conf = ""
    import shutil as _sh
    livre = _sh.disk_usage("C:\\").free if os.name == "nt" else 0
    return {"id": "pc", "nome": "PC", "so": "Windows", "tipo": "anfitrião de streaming", "versao_agente": "1",
            "armazenamento": [{"onde": "C:", "livre_gb": round(livre / 1e9), "total_gb": round(_sh.disk_usage("C:\\").total / 1e9) if os.name == "nt" else 0}],
            "streaming": {"sunshine": ativo and porta, "servico": ativo, "porta_47989": porta, "gpus": gpus,
                          "encoder": encoder_sunshine(conf)},
            "problemas": ([] if ativo and porta else ["Sunshine parado: streaming do PC indisponível"]),
            "jogos": [], "visto": time.time()}


SAVES = ["/sdcard/PSP/SAVEDATA", "/sdcard/RetroArch/saves", "/sdcard/RetroArch/states",
         "/sdcard/Android/data/com.github.stenzek.duckstation/files/memcards",
         "/sdcard/Android/data/xyz.aethersx2.android/files/memcards",
         "/sdcard/Android/data/xyz.aethersx2.android/files/sstates",
         "/sdcard/Android/data/org.citra.emu/files/sdmc"]
CARTUCHO = ["/storage/7629-D7E8", "/sdcard/ROMS"]  # .sav/.srm ao lado das ROMs


def _comando_manifesto() -> str:
    """Lista "sha256  caminho" de todos os saves (root: as pastas Android/data são protegidas)."""
    partes = [f"[ -d '{p}' ] && find '{p}' -type f -exec sha256sum {{}} +" for p in SAVES]
    partes += [f"[ -d '{r}' ] && find '{r}' -maxdepth 3 -type f \\( -iname '*.sav' -o -iname '*.srm' \\) -exec sha256sum {{}} +"
               for r in CARTUCHO]
    return "su -c \"" + "; ".join(partes).replace('"', '\\"') + "\""


def saves_mudaram(atual: str, anterior: str) -> bool:
    norm = lambda t: sorted(ln.strip() for ln in t.splitlines() if ln.strip())  # noqa: E731
    return bool(norm(atual)) and norm(atual) != norm(anterior)


def conferir_pacote(tgz: Path, esperados: int) -> None:
    """Abre o pacote inteiro antes de mandar: corrompido ou faltando arquivo = erro (não vira 'cópia' que não vale)."""
    import tarfile
    try:
        with tarfile.open(tgz) as t:
            n = sum(1 for m in t if m.isfile())
    except (tarfile.TarError, OSError, EOFError) as e:
        raise RuntimeError(f"pacote de saves corrompido: {e}")
    if n < esperados:
        raise RuntimeError(f"pacote de saves incompleto: {n} de {esperados} arquivos")


def copiar_saves() -> str:
    """Se algum save mudou desde a última cópia: empacota (root), manda ao Deck e registra. Nunca escreve no RG505."""
    manifesto = adb("shell", _comando_manifesto(), timeout=300)
    marca = BASE / "rg505-saves-manifesto.txt"
    anterior = marca.read_text(encoding="utf-8") if marca.exists() else ""
    if not saves_mudaram(manifesto, anterior):
        return "saves sem mudança"
    arquivos = [ln.split("  ", 1)[1] for ln in manifesto.splitlines() if "  " in ln]
    lista = "/data/local/tmp/dc-saves-lista.txt"
    with tempfile.NamedTemporaryFile("w", delete=False, encoding="utf-8", newline="\n") as f:
        f.write("\n".join(a.lstrip("/") for a in arquivos) + "\n")
        local_lista = f.name
    try:
        adb("push", local_lista, lista)
    finally:
        os.unlink(local_lista)
    # Pacote gravado num arquivo e trazido com "adb pull": a saída do su direto pela ADB estragava o binário no
    # Windows (pacote de 29/11/2026 chegou corrompido: "invalid stored block lengths").
    pacote = "/data/local/tmp/dc-saves.tgz"
    r = subprocess.run(["adb", "-s", ADB, "shell", f"su -c 'cd / && tar czf {pacote} -T {lista} && chmod 644 {pacote}'"],
                       capture_output=True, text=True, timeout=900, creationflags=SEM_JANELA, env=_ENV)
    adb("shell", f"rm -f {lista}")
    if r.returncode != 0:
        raise RuntimeError("não consegui empacotar os saves do RG505: " + (r.stderr or r.stdout)[:150])
    with tempfile.TemporaryDirectory() as tmp:
        tgz, man = Path(tmp) / "saves.tgz", Path(tmp) / "manifesto.txt"
        adb("pull", pacote, str(tgz), timeout=600)
        adb("shell", f"su -c 'rm -f {pacote}'")
        conferir_pacote(tgz, len(arquivos))
        man.write_text(manifesto, encoding="utf-8")
        base = ["-i", CHAVE, "-o", "BatchMode=yes", "-o", "ConnectTimeout=15"]
        subprocess.run(["scp", *base, str(tgz), str(man), f"{DECK}:/tmp/"], check=True, capture_output=True, timeout=300,
                       creationflags=SEM_JANELA)
        subprocess.run(["ssh", *base, DECK, "cd ~/deck-commander && python3 -m dc.saves_rg505 receber /tmp/saves.tgz "
                        "/tmp/manifesto.txt && rm -f /tmp/saves.tgz /tmp/manifesto.txt"], check=True, capture_output=True,
                       timeout=120, creationflags=SEM_JANELA)
    marca.write_text(manifesto, encoding="utf-8")
    return f"saves copiados: {len(arquivos)} arquivo(s), conferidos"


EMU_DO_ITEM = {"psp": "org.ppsspp.ppssppgold", "ps1": "com.github.stenzek.duckstation", "ps2": "xyz.aethersx2.android",
               # cartucho (dc/saves_cartucho.py): My Boy! (GBA), Snes9x EX+ e RetroArch — nenhum pode estar aberto
               "cart": "com.fastemulator.gba com.explusalpha.Snes9xPlus com.retroarch.aarch64"}


def aplicar_saves() -> list[str]:
    """Pedidos do Deck (dc/saves_continuo.py): grava o save no RG505 com o emulador FECHADO, guardando antes o que
    existia em /sdcard/Download/dc-saves-antes/. Dono dos arquivos = dono da pasta (Android/data exige)."""
    feitos = []
    try:
        jobs = json.loads(_ssh("cd ~/deck-commander && python3 -m dc.saves_continuo pendentes") or "[]")
    except (RuntimeError, ValueError) as e:
        return [f"saves contínuos: não li os pedidos ({e})"]
    for j in jobs:
        cat = j["item"].split("/", 1)[0]
        if adb("shell", f"pidof {EMU_DO_ITEM.get(cat, 'nada')} || true").strip():
            feitos.append(f"{j['item']}: emulador aberto no RG505, fica para a próxima")
            continue
        with tempfile.TemporaryDirectory() as tmp:
            local = Path(tmp) / "save.tgz"
            subprocess.run(["scp", "-i", CHAVE, "-o", "BatchMode=yes", f"{DECK}:{j['pacote']}", str(local)], check=True,
                           capture_output=True, timeout=120, creationflags=SEM_JANELA)
            adb("push", str(local), "/data/local/tmp/dc-save.tgz")
        ts = time.strftime("%Y%m%d-%H%M%S")
        cmd = ("cd / && L=$(tar tzf /data/local/tmp/dc-save.tgz) && "
               f"for f in $L; do [ -f \"/$f\" ] && mkdir -p \"/sdcard/Download/dc-saves-antes/{ts}/$(dirname $f)\" && "
               f"cp -p \"/$f\" \"/sdcard/Download/dc-saves-antes/{ts}/$f\"; done; "
               "tar xzf /data/local/tmp/dc-save.tgz -C / && "
               # dono e permissão do app: pelo /sdcard tudo aparece como root; o caminho real é /data/media/0
               # (só em /sdcard; o cartão SD é exFAT, sem dono — falha real evitada: chown no caminho errado)
               "for f in $L; do case $f in sdcard/*) r=\"/data/media/0/${f#sdcard/}\"; d=$(dirname \"$r\"); "
               "u=$(stat -c %u:%g \"$d\"); chown \"$u\" \"$r\"; chmod 600 \"$r\"; touch \"$r\";; *) touch \"/$f\";; esac; done; "
               "rm -f /data/local/tmp/dc-save.tgz")
        r = subprocess.run(["adb", "-s", ADB, "shell", f"su -c '{cmd}'"], capture_output=True, text=True, timeout=120,
                           creationflags=SEM_JANELA, env=_ENV)
        ok = r.returncode == 0
        _ssh(f"cd ~/deck-commander && python3 -m dc.saves_continuo confirmar {_q(j['pacote'])} {'ok' if ok else 'erro'}")
        feitos.append(f"{j['item']}: {'gravado no RG505' if ok else 'falhou: ' + (r.stderr or r.stdout).strip()[:120]}")
    return feitos


def log(msg: str) -> None:
    LOG.parent.mkdir(parents=True, exist_ok=True)
    with LOG.open("a", encoding="utf-8") as f:
        f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + msg + "\n")


def main(argv: list[str]) -> int:
    if argv[:1] == ["dna"]:  # só o DNA (teste manual)
        log("DNA: " + dna_ia(int(argv[1]) if len(argv) > 1 else 8))
        return 0
    if not ADB or not DECK:
        log("faltam os endereços em rg505_agente.json (adb e deck)")
        return 2
    trava = BASE / "agente.trava"  # uma cópia de jogo grande passa de 10 min: a próxima rodada não começa junto
    try:
        if trava.exists() and time.time() - trava.stat().st_mtime < 8 * 3600:
            log("rodada anterior ainda trabalhando; pulo esta")
            return 0
        trava.write_text(str(os.getpid()))
        return _rodada()
    finally:
        if trava.exists() and trava.read_text().strip() == str(os.getpid()):
            trava.unlink()


def _rodada() -> int:
    try:  # DNA dos jogos pela IA do PC (independe do RG505)
        log("DNA: " + dna_ia())
    except Exception as e:  # noqa: BLE001
        log(f"DNA falhou: {e}")
    try:  # o PC também é aparelho do ecossistema (anfitrião de streaming), mesmo com o RG505 desligado
        enviar_como(batimento_pc(), "pc")
    except Exception as e:  # noqa: BLE001
        log(f"batimento do PC falhou: {e}")
    if not ligado():
        log("RG505 não respondeu (desligado ou fora da rede)")
        return 0
    try:
        for r in processar_fila():
            log("fila: " + r)
        for r in aplicar_saves():
            log("saves contínuos: " + r)
        for r in processar_trazer():
            log("RG505 -> Deck: " + r)
        try:
            log(copiar_saves())
        except Exception as e:  # noqa: BLE001 - cópia de save nunca derruba o resto
            log(f"saves: {e}")
        b = batimento()
        enviar(b)
        log(f"ok: {len(b['jogos'])} jogos, bateria {b['bateria']}%")
    except Exception as e:  # noqa: BLE001 - o agente nunca derruba nada: registra e tenta na próxima
        log(f"falhou: {e}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
