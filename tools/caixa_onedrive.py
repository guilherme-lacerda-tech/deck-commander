"""Caixa de comunicação pelo OneDrive (chamada pelo supervisor a cada ciclo).

- Respostas `RESPOSTA_CHATGPT_<NN>_*.zip` na pasta: aceitas só se houver `PEDIDO_<NN>_CHATGPT.zip`
  enviado, tamanho/mtime estáveis em dois ciclos, nomes seguros, sem duplicata, manifesto SHA256
  cobrindo todo o conteúdo. Extração em staging; nada do ZIP é executado.
- Importação automática só para pacotes com specs/, tests/, tarefas.json e documentos. Qualquer outra
  coisa (patches, configs, código) fica "aguardando_analise". Ledger por SHA256 evita duplicidade.
- Escreve DECK_COMMANDER_STATUS.md na pasta (gravação .partial + rename).
Originais no OneDrive nunca são apagados nem alterados.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import stat
import subprocess
import sys
import time
import zipfile
from pathlib import Path, PurePosixPath

BASE = Path(os.environ.get("DC_RETOMADA_DIR", r"C:\dev\dc-consolida\work\retomada-local"))
REPO = Path(__file__).resolve().parents[1]
# Pasta local de intercâmbio (não sincronizada): pedidos gerados e respostas baixadas do ChatGPT
# pelo navegador ficam aqui. O OneDrive recebe só uma cópia do STATUS, se a pasta existir.
PASTA = Path(os.environ.get("DC_CAIXA_DIR", str(BASE / "intercambio")))
ONEDRIVE_STATUS = Path(r"C:\Users\guilh\OneDrive\Imagens")
RE_RESP = re.compile(r"^RESPOSTA_CHATGPT_(\d+)_[A-Za-z0-9_]+\.zip$")
LIMITE_BYTES = 200 * 1024 * 1024
TOPO_AUTO = {"specs", "tests", "tarefas.json"}
DOC_EXT = {".md", ".txt", ".json"}


def _sha(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def _ler_json(p: Path, padrao):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return padrao


def _gravar_atomico(p: Path, texto: str) -> None:
    tmp = p.with_name(p.name + ".partial")
    tmp.write_text(texto, encoding="utf-8")
    os.replace(tmp, p)


def validar_zip(caminho: Path) -> tuple[bool, str, list[str]]:
    """Checa nomes, symlinks, duplicatas e tamanho antes de extrair."""
    try:
        z = zipfile.ZipFile(caminho)
    except zipfile.BadZipFile:
        return False, "zip inválido", []
    nomes, total = [], 0
    with z:
        for i in z.infolist():
            n = i.filename
            pp = PurePosixPath(n)
            if (n.startswith(("/", "\\")) or "\\" in n or ":" in n or ".." in pp.parts
                    or stat.S_ISLNK(i.external_attr >> 16)):
                return False, f"nome inseguro: {n}", []
            if n in nomes:
                return False, f"duplicata: {n}", []
            nomes.append(n)
            total += i.file_size
            if total > LIMITE_BYTES or (i.compress_size and i.file_size / i.compress_size > 200):
                return False, "tamanho desproporcional", []
    return True, "", [n for n in nomes if not n.endswith("/")]


def conferir_manifesto(pasta: Path, nomes: list[str]) -> tuple[bool, str]:
    man = pasta / "MANIFESTO_SHA256.txt"
    if not man.exists():
        return False, "sem MANIFESTO_SHA256.txt"
    listados = {}
    for linha in man.read_text(encoding="utf-8").splitlines():
        if linha.strip():
            h, _, nome = linha.strip().partition("  ")
            listados[nome.strip().lstrip("*")] = h.lower()
    esperados = set(nomes) - {"MANIFESTO_SHA256.txt"}
    if set(listados) != esperados:
        return False, f"manifesto não cobre o conteúdo ({len(esperados ^ set(listados))} divergências)"
    for nome, h in listados.items():
        if _sha(pasta / nome) != h:
            return False, f"hash divergente: {nome}"
    return True, ""


def so_conteudo_automatico(nomes: list[str]) -> bool:
    for n in nomes:
        topo = n.split("/")[0]
        if topo in TOPO_AUTO:
            continue
        if "/" not in n and Path(n).suffix.lower() in DOC_EXT:
            continue
        return False
    return "tarefas.json" in nomes


def processar_respostas(pasta: Path, base: Path, importar, agora=time.time) -> list[dict]:
    ledger_p = base / "caixa_ledger.json"
    ledger = _ler_json(ledger_p, {"pacotes": {}, "observados": {}})
    eventos = []
    pedidos = {int(m.group(1)) for p in pasta.glob("PEDIDO_*_CHATGPT.zip")
               if (m := re.match(r"PEDIDO_(\d+)_CHATGPT\.zip$", p.name))}
    for z in sorted(pasta.glob("RESPOSTA_CHATGPT_*.zip")):
        m = RE_RESP.match(z.name)
        if not m:
            continue
        st = z.stat()
        marca = [st.st_size, st.st_mtime]
        if ledger["observados"].get(z.name) != marca or agora() - st.st_mtime < 60:
            ledger["observados"][z.name] = marca  # estável só no próximo ciclo
            continue
        sha = _sha(z)
        if sha in ledger["pacotes"]:
            continue
        num = int(m.group(1))
        reg = {"arquivo": z.name, "pedido": num, "ts": agora()}
        ja = [p for p in ledger["pacotes"].values() if p.get("pedido") == num and p["estado"] == "importado"]
        ok, motivo, nomes = validar_zip(z)
        if num not in pedidos:
            reg.update(estado="aguardando_analise", motivo=f"PEDIDO_{num:02d} não foi enviado")
        elif ja:
            reg.update(estado="aguardando_analise", motivo=f"pedido {num} já importado ({ja[0]['arquivo']})")
        elif not ok:
            reg.update(estado="rejeitado", motivo=motivo)
        else:
            staging = base / "caixa" / f"resposta{num:02d}_{sha[:8]}"
            staging.mkdir(parents=True, exist_ok=True)
            with zipfile.ZipFile(z) as zz:
                zz.extractall(staging)
            ok, motivo = conferir_manifesto(staging, nomes)
            if not ok:
                reg.update(estado="rejeitado", motivo=motivo, staging=str(staging))
            elif not so_conteudo_automatico(nomes):
                reg.update(estado="aguardando_analise", motivo="contém patches/configs/código: integração manual",
                           staging=str(staging))
            else:
                r = importar(staging)
                reg.update(estado="importado" if r == 0 else "falha_importacao", staging=str(staging),
                           motivo="" if r == 0 else f"importador retornou {r}")
        ledger["pacotes"][sha] = reg
        eventos.append(reg)
    _gravar_atomico(ledger_p, json.dumps(ledger, ensure_ascii=False, indent=1))
    return eventos


def _importar_real(staging: Path) -> int:
    r = subprocess.run([sys.executable, str(REPO / "tools" / "enfileirar_pacote.py"), str(staging)],
                       cwd=REPO, capture_output=True, text=True, errors="replace", timeout=900)
    (staging / "importacao.log").write_text(r.stdout + r.stderr, encoding="utf-8")
    if r.returncode == 0:  # novos oráculos nos slots, sem forçar
        head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=REPO, capture_output=True, text=True).stdout.strip()
        for v in _ler_json(BASE / "slots.json", {}).values():
            if Path(v).resolve() != REPO.resolve():
                subprocess.run(["git", "checkout", "-q", "--detach", head], cwd=v, capture_output=True)
    return r.returncode


def montar_status(base: Path, pasta: Path, gateway_ok: bool, worker_ok: bool, agora=time.time) -> str:
    fila = _ler_json(base / "estado" / "native" / "fila.json", [])
    metr = []
    try:
        for linha in (base / "metricas.jsonl").read_text(encoding="utf-8").splitlines():
            try:
                metr.append(json.loads(linha))
            except ValueError:
                pass
    except OSError:
        pass
    gw = _ler_json(Path(os.environ.get("LOCALAPPDATA", "")) / "no-ps4" / "estado.json", {})
    cont: dict[str, int] = {}
    for t in fila:
        cont[t["estado"]] = cont.get(t["estado"], 0) + 1
    base_etapa = lambda e: re.sub(r"-r\d+$", "", e)
    ok_base = {base_etapa(t["etapa"]) for t in fila if t["estado"] == "CONCLUIDA"}
    falhas = sorted({base_etapa(t["etapa"]) for t in fila if t["estado"] == "FALHOU"} - ok_base
                    - {base_etapa(t["etapa"]) for t in fila if t["estado"] in ("PENDENTE", "EM_EXECUCAO")})
    aprovadas = [t for t in fila if t["estado"] == "CONCLUIDA" and (t.get("orcamento") or {}).get("tipo") == "ia_codigo"]
    exec_ = [t for t in fila if t["estado"] == "EM_EXECUCAO"]
    prod: dict[str, list] = {}
    for m in metr:
        if m.get("tipo") != "ia_local":
            continue
        k = f"{m.get('equipamento')} · {m.get('modelo')}"
        v = prod.setdefault(k, [0, 0, 0.0])
        v[0] += 1
        v[1] += bool(m.get("passou"))
        v[2] += float(m.get("inferencia_s") or 0)
    det = sum(1 for m in metr if m.get("tipo") == "deterministico" and m.get("passou"))
    ledger = _ler_json(base / "caixa_ledger.json", {"pacotes": {}})
    respondidos = {p["pedido"] for p in ledger["pacotes"].values() if p.get("estado") == "importado"}
    pedidos = sorted(p.name for p in pasta.glob("PEDIDO_*_CHATGPT.zip"))
    aguardando = [p for p in pedidos if int(re.findall(r"\d+", p)[0]) not in respondidos]
    h = time.strftime("%d/%m/%Y %H:%M", time.localtime(agora()))
    L = [f"# Deck Commander — status ({h})", "",
         "## Equipamentos",
         f"- Gateway 8091: {'ok' if gateway_ok else 'FORA'} · PS4 Garlic {'vivo' if gw.get('vivo') else 'sem resposta'}"
         f" (modelo carregado: {gw.get('modelo_atual', '?')}; tok/s {gw.get('velocidade_tok_s', {})})",
         f"- Worker persistente: {'ok' if worker_ok else 'FORA'} · slots ps4, ollama, cpu",
         "- Ollama (notebook): qwen3-coder:30b para código; PS4: Qwen3.5-9B / Bonsai 27B", "",
         "## Em execução"] + [f"- {t.get('recurso_preferido')}: {t['etapa']} (tentativa {t['tentativas']})" for t in exec_] + [
         "", f"## Contagem da fila: {', '.join(f'{k} {v}' for k, v in sorted(cont.items()))}", "",
         f"## Aprovadas pelas IAs locais ({len(aprovadas)})"] + [f"- {t['etapa']}" for t in aprovadas[-15:]] + [
         "", f"## Falhas sem refação em curso ({len(falhas)})"] + [f"- {e}" for e in falhas] + [
         "", "## Produtividade acumulada (tentativas / aprovadas / horas de inferência)"] + [
         f"- {k}: {v[0]} / {v[1]} / {v[2] / 3600:.1f} h" for k, v in sorted(prod.items())] + [
         f"- Determinístico: {det} execuções aprovadas", "",
         "## Pedidos ao ChatGPT aguardando resposta"] + ([f"- {p}" for p in aguardando] or ["- nenhum"]) + [
         "", "## Pacotes recebidos"] + [f"- {p['arquivo']}: {p['estado']} {p.get('motivo', '')}".rstrip()
                                       for p in list(ledger["pacotes"].values())[-8:]] + [
         "", "Política gráfica: PS2 e anteriores modernizam; PS3/PS4 preservam e otimizam; meta 60 FPS;"
             " nada certificado sem teste físico no Deck."]
    return "\n".join(L) + "\n"


def ciclo(gateway_ok: bool, worker_ok: bool) -> list[dict]:
    PASTA.mkdir(parents=True, exist_ok=True)
    eventos = processar_respostas(PASTA, BASE, _importar_real)
    texto = montar_status(BASE, PASTA, gateway_ok, worker_ok)
    _gravar_atomico(PASTA / "DECK_COMMANDER_STATUS.md", texto)
    if ONEDRIVE_STATUS.is_dir():
        try:
            _gravar_atomico(ONEDRIVE_STATUS / "DECK_COMMANDER_STATUS.md", texto)
        except OSError:
            pass
    _gravar_atomico(BASE / "DECK_COMMANDER_STATUS.md", texto)
    return eventos


if __name__ == "__main__":
    print(json.dumps(ciclo(True, True), ensure_ascii=False))
