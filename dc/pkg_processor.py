"""Pós-processamento automático de downloads autorizados de PS3/PS4 (pedido de 11/12/2026).

Fluxo: download concluído no qBittorrent -> /sync agenda -> este módulo, em segundo plano:
  completude -> detecção (adaptadores) -> espaço -> importação numa pasta temporária isolada -> validação ->
  hashes -> publicação atômica em <biblioteca>/<plataforma>/<TitleID>/<Jogo>/<Versão> -> catálogo + fila do
  Commander Port -> aviso no Telegram.

Regras que este módulo NUNCA quebra:
  * não decifra nada nem chama ferramenta de extração de PKG: PKG de PS4/PS3 tem a imagem do jogo cifrada; o
    adaptador lê só o que é aberto (cabeçalho, PARAM.SFO) e registra "conteúdo protegido" — o PKG fica guardado;
  * não altera, move nem apaga os arquivos do torrent (importa por hardlink ou cópia; o torrent segue semeando);
  * não executa nada importado; o EBOOT é só lido (cabeçalho + amostras) para saber se é acessível;
  * não sobrescreve: a publicação é um rename de pasta que falha se o destino existir;
  * não apaga a única cópia: retenção padrão "manter"; liberar espaço só com política explícita e cópia conferida;
  * interrupção: o diário (jobs/<id>.json) diz a fase; a pasta temporária é descartada e o trabalho refeito.

Os adaptadores são independentes: um adaptador novo vale para todos os jogos daquele formato.
"""
from __future__ import annotations

import argparse
import errno
import hashlib
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path

from .arquivo_json import gravar

ESQUEMA = "dc.pkg-processor.v1"


def _ia(nome: str):
    """Módulo das IAs só com todos os oráculos passando (dc.modulos_ia); senão ImportError -> adaptador indisponível."""
    from .modulos_ia import carregar
    return carregar(f"dc.{nome}")

# ---- tipos de falha (pedido, item 7) -------------------------------------------------------------------------
FORMATO_DESCONHECIDO = "formato_desconhecido"
INCOMPLETO = "arquivo_incompleto"
PROTEGIDO = "conteudo_protegido"
SEM_ESPACO = "espaco_insuficiente"
SEM_ADAPTADOR = "adaptador_indisponivel"
SEM_EXECUTAVEL = "executavel_ausente"
INTEGRIDADE = "falha_integridade"
SEM_BASE = "atualizacao_sem_base"
MALFORMADO = "pacote_malformado"
CONFLITO = "conflito_destino"

TEXTO_FALHA = {
    FORMATO_DESCONHECIDO: "formato desconhecido — nenhum adaptador reconhece estes arquivos",
    INCOMPLETO: "arquivo incompleto — o download ou uma parte do dump não terminou",
    PROTEGIDO: "conteúdo protegido — os arquivos do jogo estão cifrados; o Commander não decifra",
    SEM_ESPACO: "espaço insuficiente no disco",
    SEM_ADAPTADOR: "formato reconhecido, mas ainda sem adaptador de importação",
    SEM_EXECUTAVEL: "executável ausente ou fora do lugar",
    INTEGRIDADE: "falha de integridade — a cópia não confere com o original",
    SEM_BASE: "atualização/DLC sem o jogo base na biblioteca (tenta de novo quando o jogo chegar)",
    MALFORMADO: "pacote malformado ou inseguro (link simbólico, caminho fora da pasta, cabeçalho inválido)",
    CONFLITO: "já existe outra pasta diferente no destino — nada foi sobrescrito",
}
# O que fazer em cada falha, sem pedir novo dump às cegas (item 7: identificar o problema real).
ACAO_FALHA = {
    FORMATO_DESCONHECIDO: "Rode /pkg auditar para ver os arquivos; um adaptador novo resolve todos do mesmo formato.",
    INCOMPLETO: "Deixe o download terminar (ou envie a parte que falta) e mande /pkg tentar <id>.",
    PROTEGIDO: "O PKG ficou guardado no acervo. Para o port é preciso a pasta do jogo já extraída pelo seu processo.",
    SEM_ESPACO: "Libere espaço e mande /pkg tentar <id>.",
    SEM_ADAPTADOR: "Fica na fila: o adaptador está com as IAs.",
    SEM_EXECUTAVEL: "Confira se o dump está completo; /pkg auditar mostra o que falta.",
    INTEGRIDADE: "Baixe de novo do seu servidor (o arquivo do torrent não foi tocado).",
    SEM_BASE: "Importe o jogo base; a atualização é refeita sozinha quando ele chegar.",
    MALFORMADO: "Confira o pacote na origem; nada foi importado.",
    CONFLITO: "Veja /pkg estado; se a pasta antiga for lixo, mova-a e mande /pkg tentar <id>.",
}

SUFIXOS_INCOMPLETOS = (".!qb", ".part", ".crdownload", ".partial", ".tmp", ".aria2")
LIMITE_ARQUIVOS = 200_000
FOLGA_BYTES = 1 << 30
BLOCO = 8 << 20

# Perfis de Commander Port por Title ID (o que já existe para reaproveitar). Configurável: config/commander_port_perfis.json
PERFIS_PADRAO = {
    "ps4": {
        # Bloodborne (todas as regiões/edições conhecidas): runtime do fork bbport, já compilado no Deck.
        **{tid: {"runtime": "bbport", "jogo": "Bloodborne", "versao_exigida": "01.09"}
           for tid in ("CUSA00900", "CUSA00207", "CUSA00208", "CUSA01363", "CUSA03023", "CUSA03173")},
    },
    "ps3": {},
}


class Falha(Exception):
    def __init__(self, tipo: str, detalhe: str = ""):
        super().__init__(f"{tipo}: {detalhe}")
        self.tipo, self.detalhe = tipo, detalhe


@dataclass
class Deteccao:
    adaptador: str
    plataforma: str
    formato: str
    raiz: str                      # caminho relativo (com '/') da pasta do jogo ou do arquivo, dentro da entrada
    tipo: str | None = None        # base | atualizacao | dlc
    title_id: str | None = None
    versao: str | None = None
    titulo: str | None = None
    content_id: str | None = None
    categoria: str | None = None
    protegido: bool = False
    executavel: str | None = None  # caminho relativo do EBOOT dentro da raiz (None quando não se aplica)
    detalhes: dict = field(default_factory=dict)


# ---- configuração -------------------------------------------------------------------------------------------

def _home() -> Path:
    return Path(os.environ.get("DC_ROOT") or Path.home())


def config(paths=None, roms_root: Path | None = None) -> dict:
    """Padrões + config/pkg.json do usuário. Diretórios configuráveis (item 5)."""
    raiz = Path(roms_root) if roms_root else _home() / "Emulation" / "roms"
    cfg = {
        "biblioteca": {"ps4": str(raiz / "ps4"), "ps3": str(raiz / "ps3")},
        "acervo": str(raiz.parent / "acervo"),           # PKG/ISO guardados, fila do port, catálogo
        "trabalho": str(raiz.parent / ".dc-pkg"),          # temporários e diário (mesmo disco: rename atômico)
        "retencao": "manter",                              # manter | liberar_torrent | liberar_espaco
        "hash": "completo",                                # completo | tamanho
    }
    if paths is not None:
        f = Path(paths.config) / "pkg.json"
        if f.is_file():
            try:
                usr = json.loads(f.read_text("utf-8"))
                for k, v in usr.items():
                    if k == "biblioteca" and isinstance(v, dict):
                        cfg["biblioteca"].update({p: str(x) for p, x in v.items() if p in ("ps3", "ps4")})
                    elif k in cfg:
                        cfg[k] = v
            except (OSError, ValueError):
                pass
    if cfg["retencao"] not in ("manter", "liberar_torrent", "liberar_espaco"):
        cfg["retencao"] = "manter"
    return cfg


def perfis(cfg: dict) -> dict:
    out = json.loads(json.dumps(PERFIS_PADRAO))
    f = Path(__file__).resolve().parents[1] / "config" / "commander_port_perfis.json"
    for fonte in (f, Path(cfg["acervo"]) / "commander_port_perfis.json"):
        try:
            for plat, mapa in json.loads(fonte.read_text("utf-8")).items():
                out.setdefault(plat, {}).update(mapa)
        except (OSError, ValueError, AttributeError):
            pass
    return out


def _dir(cfg: dict, *partes: str) -> Path:
    p = Path(cfg["trabalho"]).joinpath(*partes)
    p.mkdir(parents=True, exist_ok=True)
    return p


# ---- leitura segura da entrada ------------------------------------------------------------------------------

def listar(origem: Path) -> dict[str, int]:
    """rel ('/') -> tamanho. Recusa links simbólicos e caminhos que escapem da origem (path traversal)."""
    origem = Path(origem)
    st = os.lstat(origem)
    if stat.S_ISLNK(st.st_mode):
        raise Falha(MALFORMADO, f"link simbólico: {origem.name}")
    if stat.S_ISREG(st.st_mode):
        return {origem.name: st.st_size}
    base = origem.resolve()
    out: dict[str, int] = {}
    for d, dirs, files in os.walk(origem, followlinks=False):
        for nome in dirs + files:
            p = Path(d) / nome
            s = os.lstat(p)
            if stat.S_ISLNK(s.st_mode):
                raise Falha(MALFORMADO, f"link simbólico: {p.relative_to(origem)}")
            if nome in dirs:
                continue
            if not stat.S_ISREG(s.st_mode):
                raise Falha(MALFORMADO, f"arquivo especial: {p.relative_to(origem)}")
            if base not in p.resolve().parents:
                raise Falha(MALFORMADO, f"caminho fora da pasta: {nome}")
            out[p.relative_to(origem).as_posix()] = s.st_size
            if len(out) > LIMITE_ARQUIVOS:
                raise Falha(MALFORMADO, "arquivos demais")
    return out


def _abs(origem: Path, rel: str) -> Path:
    origem = Path(origem)
    if origem.is_file():
        return origem
    if rel.startswith("/") or ".." in rel.split("/"):
        raise Falha(MALFORMADO, f"caminho inválido: {rel}")
    return origem / rel


def _ci(arquivos, alvo: str, prefixo: str = "") -> str | None:
    """Encontra 'prefixo/alvo' sem diferenciar maiúsculas (dumps de ferramentas diferentes variam o caso)."""
    want = ((prefixo + "/") if prefixo else "") + alvo
    want = want.casefold()
    for r in arquivos:
        if r.casefold() == want:
            return r
    return None


def _ler(p: Path, n: int, off: int = 0) -> bytes:
    with open(p, "rb") as f:
        f.seek(off)
        return f.read(n)


def _sfo(p: Path) -> dict:
    from .sfo_resumo import resumir
    try:
        return resumir(p)
    except (OSError, ValueError, KeyError) as e:
        raise Falha(MALFORMADO, f"PARAM.SFO inválido ({e})") from e


def _versao(v):
    """APP_VER varia por ferramenta ('1.00', '01.00'): normaliza para 00.00; outro formato fica como veio."""
    m = re.fullmatch(r"(\d{1,2})\.(\d{1,2})", (v or "").strip()) if isinstance(v, str) else None
    return f"{int(m.group(1)):02d}.{int(m.group(2)):02d}" if m else v


def _tipo(plataforma: str, categoria: str | None) -> str | None:
    tipo_conteudo = _ia('pkg_biblioteca').tipo_conteudo
    return tipo_conteudo(plataforma, categoria)


# ---- adaptadores -------------------------------------------------------------------------------------------

class Adaptador:
    nome = ""
    importa = True  # False: só identifica (formato reconhecido, conteúdo não importável pelo Commander)

    def detectar(self, origem: Path, arquivos: dict[str, int]) -> list[Deteccao]:
        raise NotImplementedError

    def importar(self, origem: Path, arquivos: dict[str, int], det: Deteccao, destino: Path) -> list[str]:
        """Põe em `destino` os arquivos da raiz do jogo (hardlink no mesmo disco; cópia entre discos)."""
        pre = det.raiz + "/" if det.raiz else ""
        feitos = []
        for rel in sorted(arquivos):
            if pre and not rel.startswith(pre):
                continue
            sub = rel[len(pre):]
            alvo = destino / sub
            alvo.parent.mkdir(parents=True, exist_ok=True)
            src = _abs(origem, rel)
            try:
                os.link(src, alvo)
            except OSError:
                shutil.copyfile(src, alvo)
            feitos.append(sub)
        return feitos


class Ps4Pasta(Adaptador):
    """Dump PS4 em pasta: <raiz>/eboot.bin + <raiz>/sce_sys/param.sfo (atualização/DLC: só o param.sfo)."""
    nome = "ps4_pasta"

    def detectar(self, origem, arquivos):
        out = []
        for rel in arquivos:
            if not rel.casefold().endswith("sce_sys/param.sfo"):
                continue
            raiz = rel[: -len("sce_sys/param.sfo")].rstrip("/")
            if raiz.casefold().endswith("sce_sys") or "/sce_sys/" in ("/" + raiz.casefold() + "/"):
                continue
            # pasta PS3 com sce_sys? não existe; mas um PS4 dentro de outro PS4 conta só a raiz mais externa
            if any(d.raiz and (raiz + "/").startswith(d.raiz + "/") for d in out):
                continue
            sfo = _sfo(_abs(origem, rel))
            eb = _ci(arquivos, "eboot.bin", raiz)
            pre = raiz + "/" if raiz else ""
            out.append(Deteccao(self.nome, "ps4", "ps4_pasta", raiz, _tipo("ps4", sfo.get("categoria")),
                                sfo.get("title_id"), _versao(sfo.get("versao")), sfo.get("titulo"),
                                (sfo.get("campos") or {}).get("CONTENT_ID"), sfo.get("categoria"),
                                executavel=eb[len(pre):] if eb else None))
        return out


class Ps3Pasta(Adaptador):
    """PS3 em pasta: disco (<raiz>/PS3_GAME/PARAM.SFO + USRDIR/EBOOT.BIN) ou HDD/atualização (<raiz>/PARAM.SFO + USRDIR)."""
    nome = "ps3_pasta"

    def detectar(self, origem, arquivos):
        out = []
        vistos = set()
        for rel in sorted(arquivos):
            if not rel.upper().endswith("PARAM.SFO") or rel.upper().endswith("SCE_SYS/PARAM.SFO"):
                continue
            pasta = rel[: -len("PARAM.SFO")].rstrip("/")
            if pasta.upper().endswith("PS3_GAME"):
                raiz, dentro = pasta[: -len("PS3_GAME")].rstrip("/"), pasta[len(pasta) - len("PS3_GAME"):]
            else:
                raiz, dentro = pasta, ""
                if not any(r.upper().startswith(((raiz + "/") if raiz else "").upper() + "USRDIR/") for r in arquivos):
                    continue  # PARAM.SFO solto (ex.: de save) não é jogo
            if raiz in vistos:
                continue
            vistos.add(raiz)
            sfo = _sfo(_abs(origem, rel))
            pre = (raiz + "/") if raiz else ""
            eb = _ci(arquivos, (dentro + "/" if dentro else "") + "USRDIR/EBOOT.BIN", raiz)
            out.append(Deteccao(self.nome, "ps3", "ps3_pasta", raiz, _tipo("ps3", sfo.get("categoria")),
                                sfo.get("title_id"), _versao(sfo.get("versao")), sfo.get("titulo"), None, sfo.get("categoria"),
                                executavel=eb[len(pre):] if eb else None, detalhes={"layout": "disco" if dentro else "hdd"}))
        return out


class Ps4Pkg(Adaptador):
    """PKG de PS4: identifica pelo cabeçalho aberto e PARAM.SFO; a imagem do jogo (PFS) é cifrada -> protegido."""
    nome = "ps4_pkg"
    importa = False

    def detectar(self, origem, arquivos):
        from .ps4_pkg_resumo import metadados
        out = []
        for rel in sorted(arquivos):
            p = _abs(origem, rel)
            if not rel.casefold().endswith(".pkg") or _ler(p, 4) != b"\x7fCNT":
                continue
            try:
                m = metadados(str(p))  # só leitura do que é aberto: cabeçalho, PARAM.SFO e ícone
                r, sfo = m["resumo"], m.get("sfo")
            except Exception as e:  # noqa: BLE001 — cabeçalho ruim vira falha classificada, nunca derruba o lote
                out.append(Deteccao(self.nome, "ps4", "ps4_pkg", rel, protegido=True, detalhes={"erro": str(e)}))
                continue
            cid = r.get("content_id")
            cat = (sfo or {}).get("categoria")
            out.append(Deteccao(self.nome, "ps4", "ps4_pkg", rel, _tipo("ps4", cat), r.get("title_id") or (cid or "")[7:16] or None,
                                _versao(r.get("versao")), (sfo or {}).get("titulo"), cid, cat, protegido=True,
                                detalhes={"entradas_cifradas": r.get("entradas_cifradas")}))
        return out


class Ps3Pkg(Adaptador):
    """PKG de PS3: cabeçalho aberto (Content ID, tamanho declarado); conteúdo cifrado -> protegido."""
    nome = "ps3_pkg"
    importa = False

    def detectar(self, origem, arquivos):
        from .ps3_pkg_v3 import listar as ler_pkg
        out = []
        for rel in sorted(arquivos):
            p = _abs(origem, rel)
            if not rel.casefold().endswith(".pkg") or _ler(p, 4) != b"\x7fPKG":
                continue
            try:
                h = ler_pkg(str(p))
            except Exception as e:  # noqa: BLE001
                out.append(Deteccao(self.nome, "ps3", "ps3_pkg", rel, protegido=True, detalhes={"erro": str(e)}))
                continue
            cid = h.get("content_id") or ""
            tipo = {"jogo": "base", "dados_ou_patch": "atualizacao"}.get(h.get("categoria"))
            out.append(Deteccao(self.nome, "ps3", "ps3_pkg", rel, tipo, cid[7:16] or None, None, None, cid or None,
                                h.get("categoria"), protegido=True,
                                detalhes={"tamanho_declarado": h.get("total_size"), "tamanho_real": arquivos[rel]}))
        return out


class Ps3Iso(Adaptador):
    """ISO de PS3: lê só as regiões abertas (PVD, PARAM.SFO); regiões marcadas como cifradas não são lidas."""
    nome = "ps3_iso"
    importa = False

    def detectar(self, origem, arquivos):
        from .ps3_disco import info
        out = []
        for rel in sorted(arquivos):
            if not rel.casefold().endswith(".iso"):
                continue
            p = _abs(origem, rel)
            try:
                i = info(str(p))
            except (OSError, ValueError):
                continue  # não é ISO de PS3 (pode ser PS2 etc.): outro fluxo cuida
            cifradas = sum(1 for r in i.get("regioes") or [] if r.get("cifrada"))
            out.append(Deteccao(self.nome, "ps3", "ps3_iso", rel, "base", i.get("title_id"), None, None, None, None,
                                protegido=cifradas > 0, detalhes={"regioes_cifradas": cifradas}))
        return out


ADAPTADORES: list[Adaptador] = [Ps4Pasta(), Ps3Pasta(), Ps4Pkg(), Ps3Pkg(), Ps3Iso()]
COMPACTADOS = (".zip", ".7z", ".rar")


# ---- preparação: dumps divididos e compactados viram uma pasta comum (pré-adaptadores) -------------------------

def preparar(origem: Path, arquivos: dict[str, int], area: Path) -> tuple[Path, dict[str, int], list[str]]:
    """Se houver partes divididas ou arquivos compactados, monta em `area` uma árvore normal (a origem não muda)."""
    agrupar = _ia('pkg_divididos').agrupar
    notas: list[str] = []
    grupos = agrupar(sorted(arquivos))
    compact = [r for r in arquivos if r.casefold().endswith(COMPACTADOS)]
    if not grupos and not compact:
        return origem, arquivos, notas
    for g in grupos:
        if not g["completo"]:
            raise Falha(INCOMPLETO, f"{g['base']}: faltam as partes {g['faltando']}")
        if g["conflito"]:
            raise Falha(MALFORMADO, f"{g['base']} existe inteiro e dividido ao mesmo tempo")
    if area.exists():
        shutil.rmtree(area)
    area.mkdir(parents=True)
    partes = {p for g in grupos for p in g["partes"]}
    normais = {r: n for r, n in arquivos.items() if r not in partes and r not in compact}
    for rel in normais:  # hardlink: 0 bytes extras no mesmo disco
        alvo = area / rel
        alvo.parent.mkdir(parents=True, exist_ok=True)
        try:
            os.link(_abs(origem, rel), alvo)
        except OSError:
            shutil.copyfile(_abs(origem, rel), alvo)
    for g in grupos:
        alvo = area / g["base"]
        alvo.parent.mkdir(parents=True, exist_ok=True)
        with open(alvo, "xb") as out:
            for parte in g["partes"]:
                with open(_abs(origem, parte), "rb") as f:
                    shutil.copyfileobj(f, out, BLOCO)
        notas.append(f"{g['base']}: {len(g['partes'])} partes unidas")
    if compact:
        from . import safe_extract
        for rel in compact:
            dest = area / (rel + ".extraido")
            try:
                safe_extract.extract_any(_abs(origem, rel), dest)
            except safe_extract.NoSpace as e:
                raise Falha(SEM_ESPACO, str(e)) from e
            except (safe_extract.UnsafeArchive, OSError, RuntimeError, ValueError) as e:
                raise Falha(MALFORMADO, f"{rel}: {e}") from e
            notas.append(f"{rel}: extraído")
    return area, listar(area), notas


def detectar(origem: Path, arquivos: dict[str, int]) -> list[Deteccao]:
    dets: list[Deteccao] = []
    for a in ADAPTADORES:
        for d in a.detectar(origem, arquivos):
            # PKG/ISO dentro de uma pasta de jogo já detectada não é outro jogo
            if any(x.formato.endswith("_pasta") and (not x.raiz or d.raiz.startswith(x.raiz + "/")) for x in dets):
                continue
            dets.append(d)
    return dets


# ---- validação (item 4) ---------------------------------------------------------------------------------------

def _amostras(p: Path, tamanho: int) -> list[bytes]:
    if tamanho < 64 << 10:
        return [_ler(p, tamanho)]
    return [_ler(p, 64 << 10, int(tamanho * f)) for f in (0.25, 0.5, 0.75)]


def executavel(plataforma: str, p: Path) -> dict:
    classificar = _ia('pkg_executavel').classificar
    n = p.stat().st_size
    if n == 0:
        return {"formato": "vazio", "legivel": "ausente", "tamanho": 0}
    r = classificar(plataforma, _ler(p, 4096), _amostras(p, n))
    return {**r, "tamanho": n}


def validar(raiz: Path, det: Deteccao, arquivos: list[str], catalogo: dict) -> dict:
    """Critérios próprios de base, atualização e DLC. Existência do EBOOT não basta: formato, local e leitura."""
    title_id_valido = _ia('pkg_biblioteca').title_id_valido
    rel = {a.casefold(): a for a in arquivos}
    inc = [a for a in arquivos if a.casefold().endswith(SUFIXOS_INCOMPLETOS)]
    if inc:
        raise Falha(INCOMPLETO, f"arquivos incompletos: {inc[:3]}")
    if not title_id_valido(det.title_id or ""):
        raise Falha(MALFORMADO, f"Title ID inválido: {det.title_id!r}")
    if not det.versao or not re.fullmatch(r"\d{2}\.\d{2}", det.versao):
        raise Falha(MALFORMADO, f"versão inválida: {det.versao!r}")
    if det.tipo not in ("base", "atualizacao", "dlc"):
        raise Falha(FORMATO_DESCONHECIDO, f"categoria {det.categoria!r} não é jogo, atualização nem DLC")
    total = sum((raiz / a).stat().st_size for a in arquivos)
    if total == 0:
        raise Falha(INCOMPLETO, "pasta vazia")
    res = {"tipo": det.tipo, "title_id": det.title_id, "versao": det.versao, "arquivos": len(arquivos), "bytes": total}
    if det.plataforma == "ps4":
        if "sce_sys/param.sfo" not in rel:
            raise Falha(SEM_EXECUTAVEL, "sce_sys/param.sfo ausente")
        exige_eboot = det.tipo == "base"
        eb = rel.get("eboot.bin")
    else:
        lay = det.detalhes.get("layout")
        sfo = "ps3_game/param.sfo" if lay == "disco" else "param.sfo"
        if sfo not in rel:
            raise Falha(SEM_EXECUTAVEL, f"{sfo.upper()} ausente")
        exige_eboot = det.tipo == "base"
        eb = rel.get("ps3_game/usrdir/eboot.bin" if lay == "disco" else "usrdir/eboot.bin")
        if det.tipo == "base" and lay == "disco" and not any(a.startswith("ps3_game/usrdir/") for a in rel):
            raise Falha(SEM_EXECUTAVEL, "PS3_GAME/USRDIR ausente")
    if exige_eboot and not eb:
        raise Falha(SEM_EXECUTAVEL, "EBOOT ausente ou fora do lugar esperado")
    if eb:
        ex = executavel(det.plataforma, raiz / eb)
        res["executavel"] = {"caminho": eb, **ex}
        if ex["legivel"] == "ausente":
            raise Falha(SEM_EXECUTAVEL, "EBOOT vazio")
        if ex["formato"] == "desconhecido":
            raise Falha(SEM_EXECUTAVEL, "EBOOT não é ELF/SELF")
        if ex["legivel"] == "cifrado" and exige_eboot:
            raise Falha(PROTEGIDO, "EBOOT cifrado: a pasta não foi extraída de forma acessível")
    if det.tipo in ("atualizacao", "dlc"):
        base = (catalogo.get(det.plataforma, {}).get(det.title_id) or {}).get("base")
        if not base:
            raise Falha(SEM_BASE, f"{det.title_id} não tem jogo base importado")
        if det.tipo == "atualizacao" and det.versao <= base.get("versao", "00.00"):
            raise Falha(INTEGRIDADE, f"atualização {det.versao} não é mais nova que a base {base.get('versao')}")
        res["base"] = base.get("destino")
    return res


def _sha(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(BLOCO), b""):
            h.update(b)
    return h.hexdigest()


def manifesto(raiz: Path, arquivos: list[str], origem_de: dict[str, Path], modo: str) -> dict[str, dict]:
    """Hash de cada arquivo importado; cópia (inode diferente) é conferida com o original."""
    out = {}
    for a in sorted(arquivos):
        p = raiz / a
        s = p.stat()
        item = {"bytes": s.st_size}
        src = origem_de.get(a)
        if src is not None:
            ss = src.stat()
            if ss.st_size != s.st_size:
                raise Falha(INTEGRIDADE, f"{a}: tamanho difere do original")
            mesmo = (ss.st_ino, ss.st_dev) == (s.st_ino, s.st_dev) and s.st_ino != 0
            item["hardlink"] = mesmo
            if modo == "completo":
                item["sha256"] = _sha(p)
                if not mesmo and _sha(src) != item["sha256"]:
                    raise Falha(INTEGRIDADE, f"{a}: hash difere do original")
        elif modo == "completo":
            item["sha256"] = _sha(p)
        out[a] = item
    return out


# ---- estado: diário, índice, catálogo, avisos -----------------------------------------------------------------

def _ler_json(p: Path, padrao):
    try:
        return json.loads(Path(p).read_text("utf-8"))
    except (OSError, ValueError):
        return padrao


def impressao(origem: Path, arquivos: dict[str, int]) -> str:
    """Identidade do download (evita processar duas vezes o mesmo conteúdo)."""
    h = hashlib.sha256()
    for rel in sorted(arquivos):
        p = _abs(origem, rel)
        h.update(f"{rel}\0{arquivos[rel]}\0{p.stat().st_mtime_ns}\n".encode())
    return h.hexdigest()


def _job_path(cfg, jid):
    return _dir(cfg, "jobs") / f"{jid}.json"


def _salvar_job(cfg, job):
    job["atualizado"] = time.time()
    gravar(_job_path(cfg, job["id"]), job)


def catalogo(cfg) -> dict:
    return _ler_json(Path(cfg["acervo"]) / "catalogo_ps.json", {"ps3": {}, "ps4": {}})


def _salvar_catalogo(cfg, cat):
    Path(cfg["acervo"]).mkdir(parents=True, exist_ok=True)
    gravar(Path(cfg["acervo"]) / "catalogo_ps.json", cat)


def _aviso(cfg, texto: str):
    with open(_dir(cfg) / "avisos.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps({"ts": time.time(), "texto": texto}, ensure_ascii=False) + "\n")


def notificar(bot) -> None:
    """Chamado pelo laço de manutenção do bot: entrega os avisos do processador uma vez cada."""
    chat = bot.cfg.get("notify_chat")
    if not chat:
        return
    from .syncer import _cfg
    cfg = config(bot.paths, Path(_cfg(bot.paths)["roms_root"]))
    f = Path(cfg["trabalho"]) / "avisos.jsonl"
    if not f.is_file() or f.stat().st_size == 0:
        return
    tmp = f.with_suffix(".entregando")
    os.replace(f, tmp)
    for linha in tmp.read_text("utf-8").splitlines():
        try:
            bot.send(chat, json.loads(linha)["texto"])
        except (ValueError, KeyError):
            pass
    tmp.unlink(missing_ok=True)


# ---- Commander Port (item 8) ---------------------------------------------------------------------------------

def registrar_port(cfg, det: Deteccao, destino: Path, val: dict) -> dict:
    """Catálogo + fila do port. Importação aprovada NÃO quer dizer port funcional: o estado diz o que falta."""
    perfil = perfis(cfg).get(det.plataforma, {}).get(det.title_id)
    ex = (val.get("executavel") or {}).get("legivel")
    if det.tipo != "base":
        estado = "associado_ao_jogo_base"
    elif perfil and perfil.get("versao_exigida") and perfil["versao_exigida"] != det.versao:
        estado = "aguardando_atualizacao_" + perfil["versao_exigida"]
    elif perfil:
        estado = "runtime_disponivel_testar"
    elif ex != "claro":
        estado = "aguardando_analise_executavel"
    else:
        estado = "aguardando_analise_port"
    item = {"id": f"{det.plataforma}-{det.title_id}-{det.tipo}-{det.versao}", "console": det.plataforma,
            "title_id": det.title_id, "titulo": det.titulo, "versao": det.versao, "tipo": det.tipo,
            "destino": str(destino), "formato": det.formato, "runtime": (perfil or {}).get("runtime"),
            "estado": estado, "registrado": time.time()}
    # O estado legado descreve a situação do runtime, não a autorização para
    # realizar engenharia. Uma importação não comprova execução nem gameplay.
    item["desenvolvimento"] = {"estado": "em_preparacao" if det.tipo == "base" else "aguardando_dependencia"}
    item["execucao"] = {"apto": False,
                        "motivo": "runtime_incompativel" if estado.startswith("aguardando_atualizacao_")
                        else "nao_validada"}
    fila_p = Path(cfg["acervo"]) / "port_fila.json"
    fila = _ler_json(fila_p, {"schema": "dc.acervo-port.v1", "itens": []})
    fila["itens"] = [i for i in fila.get("itens", []) if i.get("id") != item["id"]] + [item]
    gravar(fila_p, fila)
    if det.tipo == "base" and (not perfil or estado.startswith("aguardando_atualizacao_")):
        with open(Path(cfg["acervo"]) / "port_tarefas.jsonl", "a", encoding="utf-8") as f:
            f.write(json.dumps({"ts": time.time(), "pedido": "analisar_port", "console": det.plataforma,
                                "title_id": det.title_id, "titulo": det.titulo, "versao": det.versao,
                                "executavel": val.get("executavel"), "runtime": (perfil or {}).get("runtime"),
                                "bloqueio_execucao": item["execucao"]["motivo"]}, ensure_ascii=False) + "\n")
    return item


# ---- processamento -------------------------------------------------------------------------------------------

def _livre(p: Path) -> int:
    from .armazenamento import livre_em
    p = Path(p)
    while not p.exists():
        p = p.parent
    return livre_em(p)[0]


def _mesmo_disco(a: Path, b: Path) -> bool:
    def dev(p):
        p = Path(p)
        while not p.exists():
            p = p.parent
        return p.stat().st_dev
    return dev(a) == dev(b)


def _destino(cfg, det: Deteccao) -> Path:
    caminho = _ia('pkg_biblioteca').caminho
    extra = det.content_id or det.versao or ""
    try:
        rel = caminho(det.plataforma, det.title_id, det.titulo or "", det.versao, det.tipo, extra if det.tipo == "dlc" else "")
    except ValueError as e:
        raise Falha(MALFORMADO, f"identificação inválida para a biblioteca ({e}: {det.title_id} {det.versao} {det.tipo})") from e
    raiz = Path(cfg["biblioteca"][det.plataforma]) if det.tipo == "base" else Path(cfg["acervo"]) / det.plataforma
    alvo = (raiz / rel)
    if raiz.resolve() not in alvo.resolve().parents:
        raise Falha(MALFORMADO, "destino fora da biblioteca")
    return alvo


def _publicar(staging: Path, alvo: Path, mani: dict) -> str:
    """rename atômico; nunca sobrescreve. Mesmo conteúdo já publicado = duplicata (nada a fazer)."""
    alvo.parent.mkdir(parents=True, exist_ok=True)
    if alvo.exists():
        try:
            atual = listar(alvo)
        except Falha:
            atual = {}
        if sorted(atual) == sorted(mani) and all(atual[k] == mani[k]["bytes"] for k in mani):
            shutil.rmtree(staging)
            return "ja_publicado"
        raise Falha(CONFLITO, str(alvo))
    os.rename(staging, alvo)
    return "publicado"


def _falhar(cfg, job: dict, det: Deteccao | None, f: Falha) -> dict:
    job.update(fase="falha", falha=f.tipo, detalhe=f.detalhe, quarentena=True)
    _salvar_job(cfg, job)
    nome = (det.titulo or det.title_id or det.raiz) if det else job.get("nome")
    _aviso(cfg, f"⚠️ PKG/dump «{nome}»: {TEXTO_FALHA.get(f.tipo, f.tipo)}"
                + (f" ({f.detalhe})" if f.detalhe else "") + f"\n{ACAO_FALHA.get(f.tipo, '')}\nid: {job['id']}")
    return job


def processar(origem: Path, cfg: dict, torrent: str | None = None, nome: str = "", qbt=None, forcar: bool = False) -> list[dict]:
    """Processa um download concluído. Devolve um job por jogo detectado (ou um job de falha)."""
    origem = Path(origem)
    nome = nome or origem.name
    base_job = {"schema": ESQUEMA, "origem": str(origem), "torrent": torrent, "nome": nome, "criado": time.time()}
    try:
        if torrent and qbt is not None and hasattr(qbt, "files"):
            pend = [f.get("name") for f in qbt.files(torrent) if float(f.get("progress", 0)) < 1]
            if pend:
                raise Falha(INCOMPLETO, f"{len(pend)} arquivo(s) do torrent ainda não terminaram")
        arquivos = listar(origem)
        jid0 = impressao(origem, arquivos)[:16]
    except Falha as f:
        job = {**base_job, "id": hashlib.sha256((torrent or str(origem)).encode()).hexdigest()[:16]}
        return [_falhar(cfg, job, None, f)]
    indice = _ler_json(Path(cfg["trabalho"]) / "indice.json", {})
    if not forcar and indice.get(jid0, {}).get("fase") == "concluido":
        return [{**indice[jid0], "duplicado": True}]
    area = _dir(cfg, "preparo") / jid0
    resultados = []
    try:
        try:
            fonte, arqs, notas = preparar(origem, arquivos, area)
            dets = detectar(fonte, arqs)
            if not dets:
                raise Falha(FORMATO_DESCONHECIDO, f"{len(arqs)} arquivo(s), nenhum reconhecido")
        except Falha as f:
            return [_falhar(cfg, {**base_job, "id": jid0}, None, f)]
        except ImportError as e:  # peça das IAs ainda não publicada: espera, sem derrubar o lote
            return [_falhar(cfg, {**base_job, "id": jid0, "sem_modulo": e.name}, None,
                            Falha(SEM_ADAPTADOR, f"módulo {e.name} ainda com as IAs"))]
        for n, det in enumerate(dets):
            jid = f"{jid0}-{n}"
            job = {**base_job, "id": jid, "impressao": jid0, "deteccao": asdict(det), "notas": notas, "fase": "detectado"}
            _salvar_job(cfg, job)
            try:
                resultados.append(_processar_um(cfg, job, fonte, arqs, det))
            except Falha as f:
                resultados.append(_falhar(cfg, job, det, f))
            except ImportError as e:
                job["sem_modulo"] = e.name
                resultados.append(_falhar(cfg, job, det, Falha(SEM_ADAPTADOR, f"módulo {e.name} ainda com as IAs")))
            except OSError as e:  # disco cheio no meio da cópia, arquivo ilegível: classificado, nunca derruba o lote
                tipo = SEM_ESPACO if e.errno == errno.ENOSPC else INTEGRIDADE
                resultados.append(_falhar(cfg, job, det, Falha(tipo, f"{type(e).__name__}: {e}")))
    finally:
        shutil.rmtree(area, ignore_errors=True)
    if resultados and all(r.get("fase") == "concluido" for r in resultados):
        indice[jid0] = {"fase": "concluido", "jobs": [r["id"] for r in resultados], "nome": nome}
        gravar(Path(cfg["trabalho"]) / "indice.json", indice)
    return resultados


def _processar_um(cfg, job, fonte: Path, arqs: dict[str, int], det: Deteccao) -> dict:
    adapt = next(a for a in ADAPTADORES if a.nome == det.adaptador)
    if det.detalhes.get("erro"):
        raise Falha(MALFORMADO, det.detalhes["erro"])
    if det.protegido or not adapt.importa:
        # PKG/ISO: guarda a identificação no acervo; o arquivo original continua onde está (não é a cópia de trabalho).
        cat = catalogo(cfg)
        cat.setdefault(det.plataforma, {}).setdefault(det.title_id or "desconhecido", {}).setdefault("pacotes", [])
        reg = {"origem": job["origem"], "arquivo": det.raiz, "content_id": det.content_id, "tipo": det.tipo,
               "formato": det.formato, "torrent": job.get("torrent")}
        lst = cat[det.plataforma][det.title_id or "desconhecido"]["pacotes"]
        if reg not in lst:
            lst.append(reg)
        _salvar_catalogo(cfg, cat)
        raise Falha(PROTEGIDO, f"{det.formato}: {det.content_id or det.title_id or det.raiz}")
    pre = det.raiz + "/" if det.raiz else ""
    meus = {r[len(pre):]: n for r, n in arqs.items() if not pre or r.startswith(pre)}
    alvo = _destino(cfg, det)
    staging = alvo.parent / f".dc-importando-{job['id']}"
    hard = _mesmo_disco(fonte, alvo.parent)
    precisa = 0 if hard else sum(meus.values())
    if _livre(alvo.parent) < precisa + FOLGA_BYTES:
        raise Falha(SEM_ESPACO, f"precisa de {precisa / 1e9:.1f} GB + 1 GB de folga")
    job.update(fase="importando", staging=str(staging), destino=str(alvo))
    _salvar_job(cfg, job)
    if staging.exists():
        shutil.rmtree(staging)  # sobra de uma interrupção anterior deste mesmo job
    staging.mkdir(parents=True)
    try:
        feitos = adapt.importar(fonte, arqs, det, staging)
        val = validar(staging, det, feitos, catalogo(cfg))
        job.update(fase="validado", validacao=val)
        _salvar_job(cfg, job)
        origem_de = {a: _abs(fonte, pre + a) for a in feitos}  # origem ou árvore preparada (unida/extraída)
        mani = manifesto(staging, feitos, origem_de, cfg.get("hash", "completo"))
        gravar(_dir(cfg, "manifestos") / f"{job['id']}.json", {"destino": str(alvo), "arquivos": mani})
        job.update(fase="hashes_registrados")
        _salvar_job(cfg, job)
        situ = _publicar(staging, alvo, mani)
    except BaseException:
        shutil.rmtree(staging, ignore_errors=True)
        raise
    job.update(fase="publicado", publicacao=situ)
    _salvar_job(cfg, job)
    cat = catalogo(cfg)
    ent = cat.setdefault(det.plataforma, {}).setdefault(det.title_id, {})
    reg = {"destino": str(alvo), "versao": det.versao, "titulo": det.titulo, "job": job["id"], "content_id": det.content_id}
    if det.tipo == "base":
        ent["base"] = reg
    else:
        chave = "atualizacoes" if det.tipo == "atualizacao" else "dlc"
        ent[chave] = [x for x in ent.get(chave, []) if x.get("destino") != reg["destino"]] + [reg]
    _salvar_catalogo(cfg, cat)
    port = registrar_port(cfg, det, alvo, val)
    job.update(fase="concluido", port=port)
    _salvar_job(cfg, job)
    ex = (val.get("executavel") or {})
    _aviso(cfg, f"✅ {det.plataforma.upper()} {det.titulo or det.title_id} {det.versao} ({det.tipo}) importado em {alvo}\n"
                f"Executável: {ex.get('formato', '-')} {ex.get('legivel', '')} · {val['arquivos']} arquivos, "
                f"{val['bytes'] / 1e9:.1f} GB, hashes registrados.\nCommander Port: {port['estado'].replace('_', ' ')}"
                " (importar não quer dizer que o port já roda).")
    if det.tipo == "base":
        _refazer_sem_base(cfg, det.plataforma, det.title_id)
    return job


def _refazer_sem_base(cfg, plataforma: str, title_id: str) -> None:
    """Atualizações/DLC que esperavam este jogo base são processadas de novo (item 7)."""
    for f in sorted(_dir(cfg, "jobs").glob("*.json")):
        j = _ler_json(f, {})
        d = j.get("deteccao") or {}
        if j.get("falha") == SEM_BASE and d.get("plataforma") == plataforma and d.get("title_id") == title_id:
            tentar(cfg, j["id"])


def tentar(cfg, jid: str, qbt=None) -> list[dict]:
    j = _ler_json(_job_path(cfg, jid), None)
    if not j:
        raise KeyError(jid)
    return processar(Path(j["origem"]), cfg, j.get("torrent"), j.get("nome", ""), qbt=qbt, forcar=True)


def recuperar(cfg) -> list[str]:
    """Depois de uma interrupção: descarta pastas temporárias de jobs que não chegaram à publicação."""
    refeitos = []
    for f in sorted(_dir(cfg, "jobs").glob("*.json")):
        j = _ler_json(f, {})
        if j.get("fase") in ("importando", "validado", "hashes_registrados") and j.get("staging"):
            st = Path(j["staging"])
            if st.name.startswith(".dc-importando-"):
                shutil.rmtree(st, ignore_errors=True)
            j.update(fase="interrompido")
            _salvar_job(cfg, j)
            refeitos.append(j["id"])
    return refeitos


def jobs(cfg) -> list[dict]:
    return [_ler_json(f, {}) for f in sorted(_dir(cfg, "jobs").glob("*.json"), key=lambda p: p.stat().st_mtime)]


# ---- retenção (item 6) ----------------------------------------------------------------------------------------

def avaliar_retencao(cfg, job: dict, torrent_info: dict | None) -> tuple[bool, str]:
    """O original só sai com política explícita, importação concluída, hashes registrados, pasta final conferida e
    torrent fora de semeadura. PKG nunca: é a única cópia (o conteúdo não foi importado)."""
    pol = cfg.get("retencao", "manter")
    if pol == "manter":
        return False, "política: manter"
    if job.get("fase") != "concluido":
        return False, "importação não concluída"
    if (job.get("deteccao") or {}).get("formato", "").endswith(("_pkg", "_iso")):
        return False, "PKG/ISO é a única cópia do conteúdo"
    mf = _ler_json(Path(cfg["trabalho"]) / "manifestos" / f"{job['id']}.json", None)
    if not mf:
        return False, "sem manifesto de hashes"
    try:
        atual = listar(Path(mf["destino"]))
    except (Falha, OSError):
        return False, "pasta final ausente"
    if any(atual.get(k) != v["bytes"] for k, v in mf["arquivos"].items()):
        return False, "pasta final não confere com o manifesto"
    if not torrent_info:
        return False, "torrent não encontrado no qBittorrent"
    if torrent_info.get("state") not in ("pausedUP", "stoppedUP"):
        return False, "torrent ainda semeando"
    return True, pol


def aplicar_retencao(cfg, qbt) -> list[str]:
    feitos = []
    if cfg.get("retencao", "manter") == "manter" or qbt is None:
        return feitos
    info = {t["hash"]: t for t in qbt.torrents()}
    for j in jobs(cfg):
        h = j.get("torrent")
        if not h or j.get("retencao"):
            continue
        ok, motivo = avaliar_retencao(cfg, j, info.get(h))
        if not ok:
            continue
        # liberar_torrent: tira da lista do qBittorrent mantendo os arquivos; liberar_espaco: apaga os do torrent
        # (a pasta final é uma cópia conferida por hash ou hardlink do mesmo conteúdo).
        qbt.delete(h, delete_files=(motivo == "liberar_espaco"))
        j["retencao"] = {"acao": motivo, "ts": time.time()}
        _salvar_job(cfg, j)
        feitos.append(f"{j.get('nome')}: {motivo}")
    return feitos


# ---- rollback ------------------------------------------------------------------------------------------------

def reverter(cfg, jid: str, quarentena_root: Path) -> str:
    """Desfaz uma importação: a pasta publicada vai para a quarentena (nunca apagada) e sai do catálogo/fila."""
    from .quarantine import quarantine
    j = _ler_json(_job_path(cfg, jid), None)
    if not j or j.get("fase") != "concluido":
        raise ValueError("só importação concluída pode ser revertida")
    alvo = Path(j["destino"])
    q = quarantine(alvo, Path(quarentena_root), f"rollback do job {jid}") if alvo.exists() else None
    cat = catalogo(cfg)
    d = j["deteccao"]
    ent = cat.get(d["plataforma"], {}).get(d["title_id"], {})
    if (ent.get("base") or {}).get("job") == jid:
        ent.pop("base")
    for k in ("atualizacoes", "dlc"):
        if k in ent:
            ent[k] = [x for x in ent[k] if x.get("job") != jid]
    _salvar_catalogo(cfg, cat)
    fila_p = Path(cfg["acervo"]) / "port_fila.json"
    fila = _ler_json(fila_p, {"itens": []})
    fila["itens"] = [i for i in fila.get("itens", []) if i.get("destino") != str(alvo)]
    gravar(fila_p, fila)
    indice = _ler_json(Path(cfg["trabalho"]) / "indice.json", {})
    indice.pop(j.get("impressao"), None)
    gravar(Path(cfg["trabalho"]) / "indice.json", indice)
    j.update(fase="revertido", quarentena=str(q) if q else None)
    _salvar_job(cfg, j)
    return str(q) if q else "(pasta já não existia)"


# ---- fila em segundo plano (o /sync não pode esperar 40 GB de hash) -----------------------------------------

def agendar(cfg, origem: Path, torrent: str | None, nome: str) -> None:
    fila = _dir(cfg, "fila")
    gravar(fila / f"{hashlib.sha256((torrent or str(origem)).encode()).hexdigest()[:16]}.json",
           {"origem": str(origem), "torrent": torrent, "nome": nome, "ts": time.time()})


def iniciar_fila(roms_root: Path) -> None:
    """Dispara o processador em segundo plano (systemd-run no Deck; processo destacado nos demais)."""
    cmd = [sys.executable, "-m", "dc.pkg_processor", "fila", "--roms", str(roms_root)]
    raiz = str(Path(__file__).resolve().parents[1])
    if shutil.which("systemd-run"):
        subprocess.run(["systemd-run", "--user", "--collect", "--unit", f"dc-pkg-{int(time.time())}",
                        "--working-directory", raiz, *cmd], capture_output=True, check=False)
    else:
        subprocess.Popen(cmd, cwd=raiz, start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def processar_fila(cfg, qbt=None) -> list[dict]:
    from .native.trava_unica import TravaUnica
    out = []
    with TravaUnica(_dir(cfg) / "fila.lock") as ok:
        if not ok:
            return out  # outra instância já está processando
        recuperar(cfg)
        for j in jobs(cfg):  # adaptador que faltava foi publicado: refaz sozinho
            if j.get("falha") == SEM_ADAPTADOR and j.get("sem_modulo"):
                try:
                    __import__(j["sem_modulo"])
                except ImportError:
                    continue
                agendar(cfg, Path(j["origem"]), j.get("torrent"), j.get("nome", ""))
        for f in sorted(_dir(cfg, "fila").glob("*.json")):
            pedido = _ler_json(f, None)
            if pedido:
                out += processar(Path(pedido["origem"]), cfg, pedido.get("torrent"), pedido.get("nome", ""), qbt=qbt)
            f.unlink(missing_ok=True)
        try:
            for linha in aplicar_retencao(cfg, qbt):
                _aviso(cfg, f"🧹 Retenção: {linha}")
        except Exception as e:  # noqa: BLE001 — retenção nunca derruba a fila
            _aviso(cfg, f"⚠️ Retenção não aplicada: {e}")
    return out


def eh_ps(console: str | None, origem: Path) -> bool:
    """O /sync desvia para cá downloads de PS3/PS4 (categoria) e qualquer .pkg com cabeçalho de PKG."""
    if console in ("ps3", "ps4"):
        return True
    try:
        arqs = listar(origem)
    except (Falha, OSError):
        return False
    for rel in arqs:
        if rel.casefold().endswith(".pkg"):
            try:
                if _ler(_abs(origem, rel), 4) in (b"\x7fCNT", b"\x7fPKG"):
                    return True
            except OSError:
                pass
    return False


# ---- auditoria somente leitura (item 10) -----------------------------------------------------------------------

def _itens_auditoria(pastas: list[Path]):
    for p in pastas:
        p = Path(p)
        if p.is_file():
            yield p
            continue
        for filho in sorted(p.iterdir()):
            yield filho


def auditar(pastas: list[Path]) -> dict:
    """Matriz do acervo sem gravar nada nas pastas: o que pode ser reaproveitado sem refazer o processo no console."""
    resumo = _ia('pkg_auditoria').resumo; veredito = _ia('pkg_auditoria').veredito
    agrupar = _ia('pkg_divididos').agrupar
    linhas = []
    for item in _itens_auditoria(pastas):
        base = {"item": str(item), "jogo": item.name}
        try:
            arqs = listar(item)
        except Falha as f:
            linhas.append({**base, **veredito({"completo": True, "formato": None}), "erro": f.detalhe}); continue
        except OSError as e:
            linhas.append({**base, **veredito({"completo": False}), "erro": str(e)}); continue
        incompletos = [r for r in arqs if r.casefold().endswith(SUFIXOS_INCOMPLETOS)]
        grupos = agrupar(sorted(arqs))
        faltando = [g["base"] for g in grupos if not g["completo"]]
        try:
            dets = detectar(item, arqs)
        except Falha as f:
            dets, base["erro"] = [], f.detalhe
        compact = [r for r in arqs if r.casefold().endswith(COMPACTADOS)]
        if not dets:
            fmt = "compactado" if compact else ("dividido" if grupos else None)
            v = {"plataforma": None, "completo": not (incompletos or faltando), "integro": None, "formato": fmt,
                 "adaptador": "preparar" if fmt else None, "protegido": False, "executavel": "indeterminado"}
            linhas.append({**base, "plataforma": None, "formato": fmt, "versao": None, "adaptador": v["adaptador"],
                           "executavel": None, "integro": None, **veredito(v)})
            continue
        for d in dets:
            ex = "ausente"
            if d.executavel:
                pre = d.raiz + "/" if d.raiz else ""
                try:
                    ex = executavel(d.plataforma, _abs(item, pre + d.executavel))["legivel"]
                except (OSError, ValueError):
                    ex = "indeterminado"
            elif d.tipo in ("atualizacao", "dlc"):
                ex = "claro"  # não exigido: a validação própria de atualização/DLC cuida do resto
            integro = None
            if d.formato == "ps3_pkg" and d.detalhes.get("tamanho_declarado"):
                integro = d.detalhes["tamanho_declarado"] == d.detalhes.get("tamanho_real")
            v = {"plataforma": d.plataforma, "completo": not (incompletos or faltando), "integro": integro,
                 "formato": d.formato, "adaptador": d.adaptador, "protegido": d.protegido, "executavel": ex}
            linhas.append({**base, "jogo": d.titulo or item.name, "title_id": d.title_id, "tipo": d.tipo,
                           "plataforma": d.plataforma, "formato": d.formato, "versao": d.versao,
                           "adaptador": d.adaptador, "executavel": ex, "integro": integro, **veredito(v)})
    return {"schema": "dc.pkg-auditoria.v1", "gerado": time.strftime("%Y-%m-%d %H:%M"), "linhas": linhas,
            "resumo": resumo(linhas)}


def auditoria_md(r: dict) -> str:
    s = r["resumo"]
    out = [f"# Auditoria do acervo PS3/PS4 ({r['gerado']})", "",
           f"- itens: {s['total']} · reaproveitáveis sem refazer no console: **{s['reaproveitaveis']}** · "
           f"precisam de novo dump: {s['novo_dump']}", f"- por motivo: {s['por_motivo']}", "",
           "| Jogo | Plataforma | Formato | Versão | Adaptador | Executável | Integridade | Recuperação | Novo dump |",
           "|---|---|---|---|---|---|---|---|---|"]
    for l in r["linhas"]:
        integ = {True: "ok", False: "falhou", None: "não verificável"}[l.get("integro")]
        out.append(f"| {l['jogo']} | {l.get('plataforma') or '-'} | {l.get('formato') or '-'} | {l.get('versao') or '-'} | "
                   f"{l.get('adaptador') or '-'} | {l.get('executavel') or '-'} | {integ} | {l['recuperacao']} | "
                   f"{'sim' if l['novo_dump'] else 'não'} |")
    return "\n".join(out) + "\n"


# ---- CLI ------------------------------------------------------------------------------------------------------

def _cfg_cli(roms: str | None) -> dict:
    from .paths import get_paths
    paths = get_paths()
    if not roms:
        from .syncer import _cfg
        roms = _cfg(paths)["roms_root"]
    return config(paths, Path(roms))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m dc.pkg_processor", description=__doc__.splitlines()[0])
    ap.add_argument("--roms", help="pasta roms (padrão: a do /sync)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("processar"); a.add_argument("origem"); a.add_argument("--torrent")
    sub.add_parser("fila")
    a = sub.add_parser("tentar"); a.add_argument("id")
    a = sub.add_parser("reverter"); a.add_argument("id")
    sub.add_parser("estado")
    a = sub.add_parser("auditar"); a.add_argument("pastas", nargs="+"); a.add_argument("--json"); a.add_argument("--md")
    ns = ap.parse_args(argv)
    if ns.cmd == "auditar":  # somente leitura: não cria pasta de trabalho
        r = auditar([Path(p) for p in ns.pastas])
        if ns.json:
            Path(ns.json).write_text(json.dumps(r, ensure_ascii=False, indent=1), "utf-8")
        md = auditoria_md(r)
        if ns.md:
            Path(ns.md).write_text(md, "utf-8")
        print(md)
        return 0
    cfg = _cfg_cli(ns.roms)
    qbt = None
    try:
        from .paths import get_paths
        from .qbt import Qbt
        qbt = Qbt.from_paths(get_paths())
        qbt.version()
    except Exception:  # noqa: BLE001 — sem qBittorrent: processa sem conferir o torrent
        qbt = None
    if ns.cmd == "processar":
        r = processar(Path(ns.origem), cfg, ns.torrent, qbt=qbt)
    elif ns.cmd == "fila":
        r = processar_fila(cfg, qbt)
    elif ns.cmd == "tentar":
        r = tentar(cfg, ns.id, qbt)
    elif ns.cmd == "reverter":
        from .paths import get_paths
        print(reverter(cfg, ns.id, get_paths().quarantine)); return 0
    else:
        r = jobs(cfg)
    for j in r:
        print(j.get("id"), j.get("fase"), j.get("falha") or "", j.get("destino") or j.get("nome") or "")
    return 0


if __name__ == "__main__":
    sys.exit(main())
