"""Testa candidatos somente no WSL/bubblewrap, sem montar HOME ou discos."""
from __future__ import annotations
import re
import subprocess
from pathlib import Path

def executar(repo: Path, teste: str, timeout: int) -> subprocess.CompletedProcess:
    if not re.fullmatch(r"tests/test_[a-zA-Z0-9_]+\.py", teste):
        raise ValueError("oráculo deve ser um teste local explícito")
    repo = Path(repo).resolve(strict=True)
    dc = repo / "dc"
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
 --dir /work --dir /work/tests --ro-bind "$1" /work/dc \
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
                             linux(dc), linux(test)], input=script.encode("utf-8"),
                            capture_output=True, timeout=timeout, check=False)
    return subprocess.CompletedProcess(result.args, result.returncode,
        result.stdout.decode("utf-8", "replace"), result.stderr.decode("utf-8", "replace"))
