"""Testa candidatos somente no WSL/bubblewrap, sem montar HOME ou discos."""
from __future__ import annotations
import re
import subprocess
from pathlib import Path

def executar(repo: Path, teste: str, timeout: int, pacote: str = "dc") -> subprocess.CompletedProcess:
    if not re.fullmatch(r"tests/test_[a-zA-Z0-9_]+\.py", teste):
        raise ValueError("oráculo deve ser um teste local explícito")
    if not re.fullmatch(r"[a-z_][a-z0-9_]{0,30}", pacote):
        raise ValueError("pacote inválido")
    repo = Path(repo).resolve(strict=True)
    dc = repo / pacote  # dc (Deck Commander) ou tools (GL Games): montado só-leitura em /work/<pacote>
    test = repo / teste
    if dc.is_symlink() or test.is_symlink() or not dc.is_dir() or not test.is_file():
        raise ValueError("arquivos do oráculo ausentes ou links")
    # Apenas entradas explicitamente selecionadas são montadas; nem /mnt nem
    # diretórios pessoais são visíveis ao código do candidato.
    script = r'''set -euo pipefail
site=/home/guilh/dc-audit-venv/lib/python3.14/site-packages
[ -d "$site/pytest" ] && [ -d "$site/_pytest" ]
/usr/bin/timeout --kill-after=5 120 bwrap --die-with-parent --unshare-all --cap-drop ALL --new-session \
 --ro-bind /usr /usr --symlink usr/bin /bin --symlink usr/lib /lib \
 --symlink usr/lib64 /lib64 --proc /proc --dev /dev --size 134217728 --tmpfs /tmp \
 --dir /work --dir /work/tests --ro-bind "$1" "/work/$3" \
 --ro-bind "$2" /work/tests/test_oraculo.py --ro-bind "$site" /deps \
 --clearenv --setenv PATH /usr/bin --setenv HOME /tmp --setenv TMPDIR /tmp \
 --setenv PYTHONPATH /work:/deps --setenv PYTEST_DISABLE_PLUGIN_AUTOLOAD 1 --setenv DC_SANDBOX_PROBE 1 \
 --chdir /work -- /usr/bin/prlimit --as=1073741824 --cpu=90 --nproc=64 --nofile=128 --fsize=67108864 --core=0 -- /usr/bin/python3 -m pytest -q -p no:cacheprovider /work/tests/test_oraculo.py 2>&1 | /usr/bin/head -c 1048576
'''
    def linux(path: Path) -> str:
        value = path.as_posix()
        if not re.fullmatch(r"[A-Za-z]:/[^\r\n]*", value):
            raise ValueError("caminho Windows inválido")
        return "/mnt/" + value[0].lower() + value[2:]
    result = subprocess.run(["wsl.exe", "-d", "Ubuntu", "--", "bash", "-s", "--",
                             linux(dc), linux(test), pacote], input=script.encode("utf-8"),
                            capture_output=True, timeout=timeout, check=False)
    return subprocess.CompletedProcess(result.args, result.returncode,
        result.stdout.decode("utf-8", "replace"), result.stderr.decode("utf-8", "replace"))


# ---------------------------------------------------------------- portão de regressão (12/12, pedido do dono)
# A IA local reescreveu dc/intake.py passando no próprio oráculo e apagou o intake universal. Agora nenhum
# candidato entra sem: (1) não remover símbolos públicos existentes e (2) a suíte inteira não ganhar falhas novas.
_SUITE = r'''set -uo pipefail
site=/home/guilh/dc-audit-venv/lib/python3.14/site-packages
[ -d "$site/pytest" ] || exit 97
/usr/bin/timeout --kill-after=10 1500 bwrap --die-with-parent --unshare-all --cap-drop ALL --new-session \
 --ro-bind /usr /usr --symlink usr/bin /bin --symlink usr/lib /lib \
 --symlink usr/lib64 /lib64 --proc /proc --dev /dev --size 8589934592 --tmpfs /tmp \
 --ro-bind "$1" /work --ro-bind "$site" /deps \
 --clearenv --setenv PATH /usr/bin --setenv HOME /tmp --setenv TMPDIR /tmp \
 --setenv PYTHONPATH /work:/deps --setenv PYTEST_DISABLE_PLUGIN_AUTOLOAD 1 \
 --setenv PYTHONDONTWRITEBYTECODE 1 \
 --chdir /work -- /usr/bin/prlimit --as=4294967296 --cpu=1400 --nproc=256 --nofile=1024 --fsize=8589934592 --core=0 -- \
 /usr/bin/python3 -m pytest -q -p no:cacheprovider -rfE --continue-on-collection-errors tests 2>&1 | /usr/bin/tail -c 400000
'''


def suite(repo: Path, timeout: int = 1700) -> dict:
    """Roda tests/ inteiro isolado (repositório só-leitura, sem HOME, sem rede). Devolve falhas por id."""
    repo = Path(repo).resolve(strict=True)
    value = repo.as_posix()
    if not re.fullmatch(r"[A-Za-z]:/[^\r\n]*", value):
        raise ValueError("caminho Windows inválido")
    r = subprocess.run(["wsl.exe", "-d", "Ubuntu", "--", "bash", "-s", "--", "/mnt/" + value[0].lower() + value[2:]],
                       input=_SUITE.encode(), capture_output=True, timeout=timeout, check=False)
    out = r.stdout.decode("utf-8", "replace")
    falhas = sorted(set(re.findall(r"^(?:FAILED|ERROR) (\S+)", out, re.M)))
    resumo = re.findall(r"^=*\s*(.*\b(?:passed|failed|error)\b.*?)\s*=*$", out, re.M)
    return {"completo": bool(resumo), "resumo": resumo[-1] if resumo else out[-600:], "falhas": falhas}


def simbolos_removidos(antes: bytes | None, depois: bytes, nome: str) -> list[str]:
    """Funções, classes e constantes de módulo que existiam e sumiram (só .py)."""
    if antes is None or not nome.endswith(".py"):
        return []
    import ast
    def nomes(b: bytes) -> set[str]:
        try:
            arv = ast.parse(b.decode("utf-8", "replace"))
        except SyntaxError:
            return set()
        s = set()
        for n in arv.body:
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                s.add(n.name)
            elif isinstance(n, ast.Assign):
                s |= {t.id for t in n.targets if isinstance(t, ast.Name)}
        return s
    depois_n = nomes(depois)
    if not depois_n and depois.strip():
        return ["<não compila>"]
    return sorted(n for n in nomes(antes) - depois_n if not n.startswith("__"))
