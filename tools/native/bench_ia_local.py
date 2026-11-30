"""Native Engine — compara os modelos de IA local (Ollama) em tarefas REAIS do laboratório (diretriz §3: "não assuma
que um modelo maior é sempre melhor; compare precisão, velocidade, memória e taxa de correções aprovadas").

    python tools/native/bench_ia_local.py [modelo ...]     -> docs/native-engine/IA_LOCAL_BENCH.md

Cada tarefa pede UMA função Python; um teste escondido decide se passou. O código gerado roda num processo separado
(`python -I`, pasta temporária, 20 s de limite) — nunca dentro deste processo.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

URL = "http://127.0.0.1:11434/api/generate"
MODELOS = ["qwen2.5-coder:7b", "qwen3-coder:30b", "qwen2.5:7b"]
SAIDA = Path(__file__).resolve().parents[2] / "docs/native-engine/IA_LOCAL_BENCH.md"

TAREFAS = [
    ("elf_entry", "def elf_entry(data: bytes) -> int: return the entry point of a 32-bit little-endian ELF file "
     "(e_entry, 4 bytes at offset 24). Raise ValueError if data does not start with b'\\x7fELF'.",
     "import struct\nh=b'\\x7fELF'+bytes(20)+struct.pack('<I',0x100008)+bytes(30)\nassert elf_entry(h)==0x100008\n"
     "try:\n elf_entry(b'MZ'+bytes(60)); raise SystemExit(1)\nexcept ValueError: pass"),
    ("iso_volume", "def iso_volume_bytes(pvd: bytes) -> int: given the 2048-byte ISO 9660 primary volume descriptor, "
     "return volume space size in bytes = little-endian uint32 at offset 80 times the little-endian uint16 logical "
     "block size at offset 128.",
     "import struct\np=bytearray(2048);p[80:84]=struct.pack('<I',1000);p[128:130]=struct.pack('<H',2048)\n"
     "assert iso_volume_bytes(bytes(p))==2048000"),
    ("lows", "def one_percent_low(frametimes_ms: list[float]) -> float: return the '1% low' FPS: take the slowest 1% of "
     "frames (at least one frame, i.e. the largest frametimes), average their frametime, return 1000 divided by it.",
     "ft=[16.0]*99+[50.0]\nassert abs(one_percent_low(ft)-20.0)<1e-6\nassert abs(one_percent_low([10.0])-100.0)<1e-6"),
    ("p99", "def p99(values: list[float]) -> float: 99th percentile with linear interpolation between closest ranks "
     "(same as numpy.percentile default 'linear').",
     "v=list(range(1,101))\nassert abs(p99(v)-99.01)<1e-6\nassert p99([5.0])==5.0"),
    ("stutters", "def count_stutters(frametimes_ms: list[float], budget_ms: float = 16.67) -> int: count frames whose "
     "frametime is more than twice the budget.",
     "assert count_stutters([16,16,40,33.3,33.4,100])==3\nassert count_stutters([])==0"),
    ("manifesto", "def check_manifest(text: str, files: dict[str, bytes]) -> list[str]: text has lines "
     "'<sha256 hex>  <path>'; ignore other lines; return sorted list of paths whose sha256 of files[path] differs or "
     "that are missing from files.",
     "import hashlib\nh=hashlib.sha256(b'a').hexdigest()\nt=f'commit x\\n{h}  ./a\\n{h}  ./b\\n'\n"
     "assert check_manifest(t,{'./a':b'a','./b':b'b'})==['./b']\nassert check_manifest(t,{'./a':b'a'})==['./b']"),
    ("serial", "def ps2_serial(system_cnf: str) -> str: from a PS2 SYSTEM.CNF text containing a line like "
     "'BOOT2 = cdrom0:\\\\SCUS_973.99;1' return the serial formatted 'SCUS-97399'.",
     "assert ps2_serial('BOOT2 = cdrom0:\\\\SCUS_973.99;1\\r\\nVER = 1.00')=='SCUS-97399'\n"
     "assert ps2_serial('BOOT2=cdrom0:\\\\SLES_541.86;1')=='SLES-54186'"),
    ("mips", "def mips_jal_target(pc: int, word: int) -> int: for a MIPS JAL instruction word (opcode 3 in the top 6 "
     "bits), return the jump target ((pc + 4) & 0xF0000000) | ((word & 0x03FFFFFF) << 2). Raise ValueError if the "
     "opcode is not 3.",
     "assert mips_jal_target(0x00100000,0x0C040002)==0x00100008\n"
     "try:\n mips_jal_target(0,0x08000000); raise SystemExit(1)\nexcept ValueError: pass"),
]


def gerar(modelo: str, pedido: str) -> tuple[str, float]:
    p = ("Write ONLY the Python function (with any imports it needs inside or above it). No explanation, no tests, "
         "no markdown.\n" + pedido)
    t = time.time()
    req = urllib.request.Request(URL, data=json.dumps({"model": modelo, "prompt": p, "stream": False,
                                                       "options": {"temperature": 0, "num_ctx": 4096}}).encode(),
                                 headers={"Content-Type": "application/json"})
    r = json.loads(urllib.request.urlopen(req, timeout=900).read())["response"]
    r = re.sub(r"<think>.*?</think>", "", r, flags=re.S)
    r = re.sub(r"^```[a-z]*\n|```\s*$", "", r.strip(), flags=re.M)
    return r, time.time() - t


def passou(codigo: str, teste: str) -> bool:
    with tempfile.TemporaryDirectory(prefix="dc-bench-") as d:
        f = Path(d) / "t.py"
        f.write_text(codigo + "\n\n" + teste + "\n", "utf-8")
        try:
            return subprocess.run([sys.executable, "-I", str(f)], cwd=d, capture_output=True, timeout=20).returncode == 0
        except subprocess.TimeoutExpired:
            return False


def main(argv: list[str]) -> int:
    modelos = argv or MODELOS
    linhas = ["# IA local — comparação em tarefas reais do Native Engine", "",
              f"Gerado por `tools/native/bench_ia_local.py` em {time.strftime('%d/%m/%Y %H:%M')}. Temperatura 0; "
              "cada tarefa é uma função com teste escondido.", "",
              "| Modelo | Acertos | Tempo total | Tempo médio |", "|---|---|---|---|"]
    detalhe = []
    for m in modelos:
        ok, tt = 0, 0.0
        for nome, pedido, teste in TAREFAS:
            try:
                cod, s = gerar(m, pedido)
                r = passou(cod, teste)
            except Exception as e:  # noqa: BLE001
                cod, s, r = f"# erro: {e}", 0.0, False
            ok += r
            tt += s
            detalhe.append(f"| {m} | {nome} | {'✅' if r else '❌'} | {s:.1f} s |")
            print(m, nome, "ok" if r else "falhou", f"{s:.1f}s", flush=True)
        linhas.append(f"| {m} | {ok}/{len(TAREFAS)} | {tt:.0f} s | {tt / len(TAREFAS):.1f} s |")
    linhas += ["", "## Por tarefa", "", "| Modelo | Tarefa | Passou | Tempo |", "|---|---|---|---|", *detalhe, ""]
    SAIDA.write_text("\n".join(linhas), "utf-8")
    print("escrito", SAIDA)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
