"""Adaptadores de arquivo por equipamento, usados pelo agente do PC (tools/pc/agente_arquivos.py).

Um "ponto" é um equipamento + como falar com ele. Três tipos, só com o que já existe na casa:
  - local: o próprio PC (pastas de "fontes" do agente);
  - ssh:   Steam Deck, PC auxiliar (worker-aux), servidor Debian — Tailscale/LAN + chave SSH, sem instalar nada lá;
  - adb:   RG505 e smartphone Android — depuração sem fio pelo Tailscale (`adb connect <ip>:5555`). Só o
           armazenamento compartilhado (/sdcard) é acessível ao usuário shell: a regra de permissões do Android vale.
Todo equipamento remoto só expõe as "raizes" configuradas; nada fora delas é listado ou gravado.
A origem nunca é alterada. Destino recebe `.dc-parcial` e só é renomeado depois do SHA-256 igual dos dois lados.
"""
from __future__ import annotations

import hashlib
import os
import posixpath
import shutil
import subprocess
from pathlib import Path

BLOCO = 32 * 1024 * 1024


def _sh(s: str) -> str:
    return "'" + s.replace("'", "'\\''") + "'"


def dentro_posix(raiz: str, rel: str) -> str:
    if not isinstance(rel, str) or len(rel) > 1024 or "\x00" in rel:
        raise ValueError("caminho inválido")
    alvo = posixpath.normpath(posixpath.join(raiz, rel.replace("\\", "/").lstrip("/")))
    if alvo != raiz.rstrip("/") and not alvo.startswith(raiz.rstrip("/") + "/"):
        raise ValueError("caminho fora da pasta autorizada")
    return alvo


class Local:
    tipo = "local"

    def __init__(self, nome="PC"):
        self.nome = nome

    def online(self) -> bool:
        return True

    def tam(self, p: str) -> int:
        try:
            return os.path.getsize(p)
        except OSError:
            return 0

    def existe_arquivo(self, p: str) -> bool:
        return os.path.isfile(p)

    def ler(self, p: str, off: int, n: int) -> bytes:
        with open(p, "rb") as f:
            f.seek(off)
            return f.read(n)

    def anexar(self, p: str, dados: bytes) -> None:
        with open(p, "ab") as f:
            f.write(dados)

    def sha(self, p: str) -> str:
        h = hashlib.sha256()
        with open(p, "rb") as f:
            for b in iter(lambda: f.read(BLOCO), b""):
                h.update(b)
        return h.hexdigest()

    def preparar_pasta(self, d: str) -> None:
        os.makedirs(d, exist_ok=True)

    def remover(self, p: str) -> None:
        if p.endswith(".dc-parcial") and os.path.isfile(p):
            os.remove(p)

    def trocar(self, parcial: str, final: str) -> None:
        if os.path.exists(final):
            os.replace(final, final + ".dc-anterior")
        os.replace(parcial, final)

    def expandir(self, p: str) -> list[tuple[str, str, int]]:
        base = Path(p).parent
        if Path(p).is_file():
            return [(p, Path(p).name, os.path.getsize(p))]
        return [(str(x), x.relative_to(base).as_posix(), x.stat().st_size)
                for x in Path(p).rglob("*") if x.is_file() and not x.is_symlink()]

    def livre(self, p: str) -> int:
        return shutil.disk_usage(p).free


class _Remoto:
    """Base de ssh/adb: tudo por comandos POSIX simples (GNU no Linux, toybox no Android)."""

    def __init__(self, nome: str, raizes: dict[str, str]):
        self.nome, self.raizes = nome, {k: v.rstrip("/") or "/" for k, v in (raizes or {}).items()}

    def _run(self, cmd: str, entrada: bytes | None = None, timeout: float = 120) -> subprocess.CompletedProcess:
        raise NotImplementedError

    def _ok(self, cmd: str, entrada=None, timeout=120) -> bytes:
        r = self._run(cmd, entrada, timeout)
        if r.returncode != 0:
            raise OSError(f"{self.nome}: " + (r.stderr or b"").decode("utf-8", "replace")[-300:].strip())
        return r.stdout

    def online(self) -> bool:
        try:
            return self._run("echo ok", timeout=20).stdout.strip() == b"ok"
        except (OSError, subprocess.TimeoutExpired):
            return False

    def tam(self, p: str) -> int:
        out = self._run(f"stat -c %s {_sh(p)} 2>/dev/null || echo 0", timeout=60).stdout.decode().split()
        return int(out[-1]) if out and out[-1].isdigit() else 0

    def existe_arquivo(self, p: str) -> bool:
        return self._run(f"test -f {_sh(p)} && echo s", timeout=60).stdout.strip() == b"s"

    def ler(self, p: str, off: int, n: int) -> bytes:
        return self._ok(f"tail -c +{off + 1} {_sh(p)} | head -c {n}", timeout=900)

    def anexar(self, p: str, dados: bytes) -> None:
        self._ok(f"cat >> {_sh(p)}", entrada=dados, timeout=900)

    def sha(self, p: str) -> str:
        out = self._ok(f"sha256sum {_sh(p)}", timeout=7200).decode().split()
        return out[0] if out else ""

    def preparar_pasta(self, d: str) -> None:
        self._ok(f"mkdir -p {_sh(d)}", timeout=60)

    def remover(self, p: str) -> None:
        if p.endswith(".dc-parcial"):
            self._run(f"rm -f {_sh(p)}", timeout=60)

    def trocar(self, parcial: str, final: str) -> None:
        self._ok(f"if [ -e {_sh(final)} ]; then mv {_sh(final)} {_sh(final + '.dc-anterior')}; fi; mv {_sh(parcial)} {_sh(final)}",
                 timeout=120)

    def expandir(self, p: str) -> list[tuple[str, str, int]]:
        base = posixpath.dirname(p.rstrip("/"))
        out = self._ok(f"if [ -f {_sh(p)} ]; then stat -c '%s\t%n' {_sh(p)}; else find {_sh(p)} -type f "
                       f"-exec stat -c '%s\t%n' {{}} +; fi", timeout=600).decode("utf-8", "replace")
        itens = []
        for ln in out.splitlines():
            tam, _, nome = ln.partition("\t")
            if tam.isdigit() and nome:
                itens.append((nome, posixpath.relpath(nome, base), int(tam)))
        return itens

    def livre(self, p: str) -> int:
        out = self._run(f"df -k {_sh(p)} | tail -1", timeout=30).stdout.decode().split()
        try:
            return int(out[3]) * 1024
        except (IndexError, ValueError):
            return 0

    def listar(self, raiz: str, rel: str) -> dict:
        base = self.raizes.get(raiz)
        if base is None:
            raise ValueError("pasta não autorizada neste equipamento")
        alvo = dentro_posix(base, rel or "")
        out = self._ok(f"cd {_sh(alvo)} && for f in * .[!.]*; do [ -e \"$f\" ] && [ ! -L \"$f\" ] && "
                       f"stat -c '%F\t%s\t%Y\t%n' \"$f\"; done; true", timeout=60).decode("utf-8", "replace")
        itens = []
        for ln in out.splitlines():
            p = ln.split("\t", 3)
            if len(p) != 4:
                continue
            pasta = p[0].startswith("directory")
            itens.append({"nome": p[3], "caminho": posixpath.relpath(posixpath.join(alvo, p[3]), base), "pasta": pasta,
                          "bytes": None if pasta else int(p[1] or 0), "modificado": float(p[2] or 0)})
        itens.sort(key=lambda x: (not x["pasta"], x["nome"].casefold()))
        rel_out = "" if alvo == base else posixpath.relpath(alvo, base)
        return {"caminho": rel_out, "itens": itens[:1000], "livre_bytes": self.livre(alvo)}


class SSH(_Remoto):
    tipo = "ssh"

    def __init__(self, nome, alvo: str, raizes, chave: str | None = None):
        super().__init__(nome, raizes)
        self.alvo, self.chave = alvo, chave

    def _run(self, cmd, entrada=None, timeout=120):
        base = ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=12", "-o", "ServerAliveInterval=20"]
        if self.chave:
            base += ["-i", os.path.expanduser(self.chave)]
        return subprocess.run(base + [self.alvo, cmd], input=entrada, capture_output=True, timeout=timeout)


class ADB(_Remoto):
    tipo = "adb"

    def __init__(self, nome, alvo: str, raizes):
        super().__init__(nome, raizes)
        self.alvo = alvo  # ip:5555 (Tailscale) ou serial USB

    def _adb(self) -> str:
        sdk = Path("C:/dev/android-sdk/platform-tools/adb.exe")
        return str(sdk) if sdk.is_file() else "adb"

    def _run(self, cmd, entrada=None, timeout=120):
        if ":" in self.alvo:
            subprocess.run([self._adb(), "connect", self.alvo], capture_output=True, timeout=20)
        modo = "exec-in" if entrada is not None else "exec-out"
        return subprocess.run([self._adb(), "-s", self.alvo, modo, cmd], input=entrada, capture_output=True, timeout=timeout)


def construir(id_: str, d: dict):
    tipo = d.get("tipo")
    if tipo == "ssh":
        return SSH(d.get("nome", id_), d["alvo"], d.get("raizes", {}), d.get("chave"))
    if tipo == "adb":
        return ADB(d.get("nome", id_), d["alvo"], d.get("raizes", {}))
    raise ValueError(f"tipo de equipamento desconhecido: {tipo}")


# Equipamentos da casa (endereços reais ficam em ~/.deck-commander/agente_arquivos.json -> "dispositivos").
# Sem endereço conhecido = aparece como "aguardando configuração" e não bloqueia nada.
PADRAO_DISPOSITIVOS = {
    "worker-aux": {"nome": "PC auxiliar", "tipo": "ssh", "alvo": "worker-aux", "raizes": {"home": "/home/guilherme"}},
    "debian": {"nome": "Servidor Debian", "tipo": "ssh", "alvo": "", "raizes": {"dados": "/srv"}},
    "rg505": {"nome": "RG505", "tipo": "adb", "alvo": "", "raizes": {"armazenamento": "/sdcard"}},
    "celular": {"nome": "Smartphone", "tipo": "adb", "alvo": "", "raizes": {"armazenamento": "/sdcard"}},
}
