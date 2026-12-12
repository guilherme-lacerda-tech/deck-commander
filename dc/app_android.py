"""Distribuição do app Android (Commander Mobile) pelo próprio Deck.

O APK compilado e assinado no PC é publicado em <state>/app/ com um manifesto (versão + SHA-256). Daí:
- Commander Web e o próprio app oferecem o download em /app/commander.apk (só na rede Tailscale/127.0.0.1,
  onde a API escuta);
- o app consulta /app/android.json para saber se há versão nova (atualização pelo próprio app, sem Play Store);
- o bot do Telegram envia o APK uma vez por versão.
Nada aqui decide versão: o manifesto vem do build (versionCode do Gradle).
"""
from __future__ import annotations

import hashlib
import json
import shutil
import time
import urllib.request
import uuid
from pathlib import Path

NOME = "commander.apk"


def pasta(paths) -> Path:
    return Path(paths.state) / "app"


def info(paths) -> dict | None:
    f = pasta(paths) / "android.json"
    try:
        d = json.loads(f.read_text("utf-8"))
    except (OSError, ValueError):
        return None
    if not (pasta(paths) / NOME).is_file():
        return None
    return {k: d.get(k) for k in ("versionCode", "versionName", "sha256", "bytes", "ts", "notas")} | {"url": "/app/" + NOME}


def apk(paths) -> Path | None:
    f = pasta(paths) / NOME
    return f if f.is_file() and info(paths) else None


def _sha(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def publicar(paths, origem: Path, version_code: int, version_name: str, notas: str = "") -> dict:
    """Copia o APK (troca atômica) e grava o manifesto. Recusa versão menor ou igual à publicada."""
    atual = info(paths)
    if atual and int(atual["versionCode"] or 0) >= int(version_code):
        raise ValueError(f"versão {version_code} não é maior que a publicada ({atual['versionCode']})")
    d = pasta(paths)
    d.mkdir(parents=True, exist_ok=True)
    tmp = d / (NOME + ".novo")
    shutil.copyfile(origem, tmp)
    sha = _sha(tmp)
    if sha != _sha(origem):
        tmp.unlink()
        raise OSError("cópia do APK divergiu")
    if (d / NOME).is_file():
        shutil.copyfile(d / NOME, d / "commander.anterior.apk")  # rollback manual
    tmp.replace(d / NOME)
    m = {"versionCode": int(version_code), "versionName": version_name, "sha256": sha, "bytes": (d / NOME).stat().st_size,
         "ts": time.time(), "notas": notas, "telegram_enviado": False}
    (d / "android.json").write_text(json.dumps(m, ensure_ascii=False, indent=1), "utf-8")
    with (Path(paths.state) / "fabrica_avisos.jsonl").open("a", encoding="utf-8") as f:
        f.write(json.dumps({"ts": time.time(), "tipo": "app_android",
                            "texto": f"📱 App Android {version_name} disponível (Commander Web → Configurações, ou pelo próprio app)",
                            "urgente": False}, ensure_ascii=False) + "\n")
    return info(paths)


def _multipart(campos: dict, arquivo: tuple[str, str, bytes]) -> tuple[bytes, str]:
    b = uuid.uuid4().hex
    partes = []
    for k, v in campos.items():
        partes.append(f'--{b}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode())
    nome_campo, nome, dados = arquivo
    partes.append(f'--{b}\r\nContent-Disposition: form-data; name="{nome_campo}"; filename="{nome}"\r\n'
                  f'Content-Type: application/vnd.android.package-archive\r\n\r\n'.encode() + dados + b"\r\n")
    partes.append(f"--{b}--\r\n".encode())
    return b"".join(partes), b


def notificar(bot) -> bool:
    """Envia o APK novo ao chat do dono uma vez por versão (limite do Telegram: 50 MB)."""
    chat = bot.cfg.get("notify_chat")
    d = pasta(bot.paths)
    f = d / "android.json"
    try:
        m = json.loads(f.read_text("utf-8"))
    except (OSError, ValueError):
        return False
    if not chat or m.get("telegram_enviado") or not (d / NOME).is_file() or m.get("bytes", 0) > 49 * 1024**2:
        return False
    corpo, b = _multipart({"chat_id": chat, "caption": f"📱 Deck Commander {m['versionName']} — instale por cima do "
                           f"anterior (mesma assinatura, configurações mantidas). SHA-256 {m['sha256'][:16]}…"},
                          ("document", f"deck-commander-{m['versionName']}.apk", (d / NOME).read_bytes()))
    r = urllib.request.Request(f"https://api.telegram.org/bot{bot.token}/sendDocument", data=corpo,
                               headers={"Content-Type": f"multipart/form-data; boundary={b}"})
    try:
        with urllib.request.urlopen(r, timeout=120) as x:
            ok = json.loads(x.read()).get("ok")
    except Exception:  # noqa: BLE001 — tenta de novo no próximo ciclo
        return False
    if ok:
        m["telegram_enviado"] = True
        f.write_text(json.dumps(m, ensure_ascii=False, indent=1), "utf-8")
    return bool(ok)


def main(argv=None) -> int:
    import argparse
    from .paths import get_paths
    ap = argparse.ArgumentParser(prog="dc.app_android")
    ap.add_argument("apk", type=Path)
    ap.add_argument("--code", type=int, required=True)
    ap.add_argument("--name", required=True)
    ap.add_argument("--notas", default="")
    a = ap.parse_args(argv)
    print(json.dumps(publicar(get_paths().ensure(), a.apk, a.code, a.name, a.notas), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
