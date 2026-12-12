"""Atualização automática (pedido 15/11/2026: "toda atualização precisa reinstalar, não tem busca de atualização").

Uma vez por dia o serviço confere no GitHub (repositório público, sem senha) se há versão nova. Se houver, avisa no
painel e no Telegram. Ao tocar em "Atualizar" (painel) ou mandar /atualizar:
1. baixa a versão nova (arquivo do próprio GitHub) para uma pasta temporária;
2. roda os testes do Deck Commander NO PRÓPRIO DECK — se algum falhar, não troca nada;
3. guarda a versão atual em ~/deck-commander.anterior (o /voltar desfaz) e copia a nova no lugar;
4. termina a instalação (plugin do Decky, serviços, emuladores prontos) e reinicia os serviços.
Configurações, jogos, saves e traduções ficam fora da pasta do programa: nada disso é tocado.

    python3 -m dc.atualizar            -> confere e diz se há versão nova
    python3 -m dc.atualizar aplicar    -> atualiza (o mesmo que o botão do painel)
"""
from __future__ import annotations

import json
import shlex
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
import urllib.request
from pathlib import Path

REPO = "guilherme-lacerda-tech/deck-commander"
API = f"https://api.github.com/repos/{REPO}/commits/main"
TARBALL = "https://codeload.github.com/" + REPO + "/tar.gz/{sha}"
INTERVALO = 24 * 3600


def _get_json(url: str) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": "deck-commander", "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.load(r)


def _sha_git() -> str | None:
    """Consulta o commit público sem depender do limite da API HTTP do GitHub."""
    try:
        r = subprocess.run(["git", "ls-remote", f"https://github.com/{REPO}.git", "refs/heads/main"],
                           capture_output=True, text=True, timeout=30, check=False)
        sha = r.stdout.split(maxsplit=1)[0] if r.returncode == 0 and r.stdout.split() else ""
        return sha if len(sha) >= 7 else None
    except (OSError, subprocess.SubprocessError):
        return None


def pasta_programa(home: Path | None = None) -> Path:
    return (home or Path.home()) / "deck-commander"


def versao_local(home: Path | None = None) -> str:
    """Commit instalado: VERSAO.txt (instalador e implantação gravam) ou o git da pasta."""
    pasta = pasta_programa(home)
    try:
        v = (pasta / "VERSAO.txt").read_text("utf-8").split()
        if v:
            return v[0]
    except OSError:
        pass
    r = subprocess.run(["git", "-C", str(pasta), "rev-parse", "HEAD"], capture_output=True, text=True, check=False)
    return r.stdout.strip() if r.returncode == 0 else ""


def _cache(paths) -> Path:
    return paths.state / "atualizacao.json"


def estado(paths) -> dict:
    try:
        return json.loads(_cache(paths).read_text("utf-8"))
    except (OSError, ValueError):
        return {}


def verificar(paths, get_json=_get_json, home: Path | None = None, agora: float | None = None, git_sha=None) -> dict | None:
    """Há versão nova? Devolve {"sha", "data", "resumo"} ou None. Guarda o resultado (o painel mostra)."""
    agora = agora or time.time()
    try:
        c = get_json(API)
        sha = c["sha"]
        data = c["commit"]["committer"]["date"][:10]
        resumo = c["commit"]["message"].splitlines()[0][:160]
    except Exception as e:  # noqa: BLE001 — sem internet: tenta amanhã
        # Alguns provedores/rate limits bloqueiam api.github.com, mas ainda liberam o protocolo Git.
        # Sem essa alternativa o Deck pareceria não procurar atualização mesmo estando on-line.
        sha = (git_sha or _sha_git)()
        if sha:
            local = versao_local(home)
            nova = None if sha.startswith(local) or local.startswith(sha[:7]) else {
                "sha": sha, "data": "data não informada", "resumo": "Atualização disponível (consulta Git)"}
            st = estado(paths)
            st.update(conferido=agora, erro=f"API {type(e).__name__}; consulta Git usada", consulta_ok=True, local=local, nova=nova)
            _cache(paths).write_text(json.dumps(st, ensure_ascii=False), "utf-8")
            return nova
        st = estado(paths)
        st.update(conferido=agora, erro=f"{type(e).__name__}", consulta_ok=False)
        _cache(paths).write_text(json.dumps(st, ensure_ascii=False), "utf-8")
        return None
    local = versao_local(home)
    nova = None if not _a_frente(local, sha, get_json) else {"sha": sha, "data": data, "resumo": resumo}
    st = estado(paths)
    st.update(conferido=agora, erro=None, consulta_ok=True, local=local, nova=nova)
    _cache(paths).write_text(json.dumps(st, ensure_ascii=False), "utf-8")
    return nova


def _a_frente(local: str, remoto: str, get_json=_get_json) -> bool:
    """A versão do GitHub está À FRENTE da instalada? (o GitHub compara os dois commits). Falha real 16/11/2026: logo
    depois de um envio a API ainda respondia o commit anterior e o Deck oferecia "atualizar" para uma versão MAIS
    VELHA. Instalação sem registro de versão: oferece a do GitHub. Commit local que o GitHub NÃO conhece (implantado
    do PC antes de publicar, 28/11/2026): NÃO oferece — "atualizar" seria voltar para uma versão sem o que foi
    implantado; quando a versão local for publicada, a comparação volta a funcionar."""
    if not local:
        return True
    if remoto.startswith(local) or local.startswith(remoto[:7]):
        return False
    try:
        cmp = get_json(f"https://api.github.com/repos/{REPO}/compare/{local}...{remoto}")
    except Exception:  # noqa: BLE001 — commit local desconhecido do GitHub (ex.: 404) ou GitHub fora
        return False
    return cmp.get("status") == "ahead"


def avisar_se_nova(paths, get_json=_get_json, home: Path | None = None, agora: float | None = None) -> str | None:
    """Chamado pelo serviço: confere 1×/dia e devolve o aviso (uma vez por versão)."""
    agora = agora or time.time()
    st = estado(paths)
    if st.get("conferido") and agora - st["conferido"] < INTERVALO:
        return None
    nova = verificar(paths, get_json, home, agora)
    if not nova or estado(paths).get("avisado") == nova["sha"]:
        return None
    st = estado(paths)
    st["avisado"] = nova["sha"]
    _cache(paths).write_text(json.dumps(st, ensure_ascii=False), "utf-8")
    return (f"🆕 Atualização do Deck Commander disponível ({nova['data']}): {nova['resumo']}\n"
            "Para atualizar: painel do Deck Commander → Atualizar, ou mande /atualizar aqui. "
            "Jogos, saves e configurações ficam como estão; /voltar desfaz.")


def _baixar(url: str, destino: Path) -> None:
    req = urllib.request.Request(url, headers={"User-Agent": "deck-commander"})
    with urllib.request.urlopen(req, timeout=300) as r, open(destino, "wb") as f:
        shutil.copyfileobj(r, f)


def preparar(sha: str, trabalho: Path, baixar=_baixar) -> Path:
    """Baixa e extrai a versão; devolve a pasta com o programa novo."""
    arq = trabalho / "nova.tar.gz"
    baixar(TARBALL.format(sha=sha), arq)
    with tarfile.open(arq, "r:gz") as tar:
        destino = (trabalho / "x").resolve()
        for m in tar.getmembers():  # nada fora da pasta de trabalho (arquivo de fora é dado não confiável)
            alvo = (destino / m.name).resolve()
            if not alvo.is_relative_to(destino) or m.issym() or m.islnk():
                raise RuntimeError(f"arquivo estranho no pacote: {m.name}")
        tar.extractall(trabalho / "x", filter="data")  # conferido acima
    pastas = [p for p in (trabalho / "x").iterdir() if p.is_dir()]
    if len(pastas) != 1 or not (pastas[0] / "dc/__init__.py").exists() or not (pastas[0] / "setup-deck.sh").exists():
        raise RuntimeError("o pacote baixado não é o Deck Commander")
    return pastas[0]


def testar(pasta: Path, rodar=subprocess.run) -> tuple[bool, str]:
    """Testes do Deck Commander no próprio Deck. Sem executor, a atualização não troca nada."""
    py = Path.home() / ".local/share/deck-commander/venv/bin/python"
    if not py.exists():
        return False, "ambiente de testes ausente — rode o instalador uma vez para preparar atualizações seguras"
    from . import test_runner
    r = test_runner.run(pasta, py, stop_first=True, rodar=rodar)
    ultima = (r.stdout.strip().splitlines() or r.stderr.strip().splitlines() or ["executor sem resultado"])[-1]
    return r.returncode == 0, ultima


def aplicar(paths, sha: str | None = None, home: Path | None = None, baixar=_baixar, rodar=subprocess.run,
            get_json=_get_json) -> str:
    """Atualiza (ver o topo). A troca final roda fora dos serviços, porque eles serão reiniciados."""
    if sha is None:
        nova = verificar(paths, get_json, home)
        if not nova:
            if estado(paths).get("consulta_ok") is False:
                return "⚠️ Não consegui consultar atualizações agora. Confira a conexão e tente novamente."
            return "O Deck Commander já está na versão mais nova."
        sha = nova["sha"]
    atual = pasta_programa(home)
    trabalho = Path(tempfile.mkdtemp(prefix="dc-atualizar-"))
    try:
        nova_pasta = preparar(sha, trabalho, baixar)
        ok, resumo = testar(nova_pasta, rodar)
        if not ok:
            return f"❌ A versão nova não passou nos testes deste Deck ({resumo}). Nada foi trocado."
        (nova_pasta / "VERSAO.txt").write_text(f"{sha[:7]} {time.strftime('%d/%m %H:%M')}\n", "utf-8")
        anterior = atual.with_name("deck-commander.anterior")
        staging = atual.with_name("deck-commander.nova")
        trava = paths.state / "atualizar.lock"
        try:
            import fcntl
        except ImportError:  # testes no Windows; no Deck sempre existe
            fcntl = None
        trava.parent.mkdir(parents=True, exist_ok=True)
        with open(trava, "w") as tf:  # uma troca por vez (12/12: automática + manual juntas apagaram ~/deck-commander)
            if fcntl:
                fcntl.flock(tf, fcntl.LOCK_EX)
            try:
                if (atual / "VERSAO.txt").is_file() and (atual / "VERSAO.txt").read_text("utf-8").startswith(sha[:7]):
                    return "O Deck Commander já está nesta versão."
            except OSError:
                pass
            shutil.rmtree(staging, ignore_errors=True)
            shutil.copytree(nova_pasta, staging, symlinks=True)
        # O script roda depois que este processo sai. Quote todos os caminhos: embora os nomes
        # normais sejam ~/deck-commander, não deixe uma casa ou diretório com apóstrofo virar shell.
        # Mesma trava + "staging existe?": um segundo script que chegue atrasado não troca nada.
        q = shlex.quote
        script = (f"set -e; exec 9>{q(str(trava))}; flock 9; sleep 2; [ -d {q(str(staging))} ] || exit 0; "
                  f"rm -rf {q(str(anterior))}; mv {q(str(atual))} {q(str(anterior))}; "
                  f"mv {q(str(staging))} {q(str(atual))}; cd {q(str(atual))}; chmod +x ./*.sh; "
                  f"python3 -m dc.atualizar depois >> {q(str(paths.logs / 'atualizacao.log'))} 2>&1; "
                  "systemctl --user restart deck-commander-bot deck-commander-power")
        agendado = rodar(["systemd-run", "--user", "--collect", "--unit", f"dc-atualizar-{int(time.time())}", "bash", "-c", script],
                         capture_output=True, text=True, check=False)
        if agendado.returncode != 0:
            return "❌ Não consegui iniciar a atualização. A versão instalada não foi trocada."
        st = estado(paths)
        st.update(nova=None, local=sha[:7], atualizado=time.time())
        _cache(paths).write_text(json.dumps(st, ensure_ascii=False), "utf-8")
        return (f"✅ Atualizando para a versão de {time.strftime('%d/%m')} ({resumo}). Em ~1 minuto o painel e o bot "
                "voltam já na versão nova. Se algo ficar estranho: /voltar.")
    finally:
        shutil.rmtree(trabalho, ignore_errors=True)


def automatica_ligada(paths) -> bool:
    """Padrão: LIGADA (pedido do dono, 28/11/2026: o Deck do irmão recebe as melhorias sozinho). Desliga com
    ~/.config/deck-commander/atualizacao.json {"automatica": false} ou /atualizar automatico nao."""
    try:
        return bool(json.loads((paths.config / "atualizacao.json").read_text("utf-8")).get("automatica", True))
    except (OSError, ValueError, AttributeError):
        return True


def definir_automatica(paths, ligada: bool) -> None:
    paths.config.mkdir(parents=True, exist_ok=True)
    (paths.config / "atualizacao.json").write_text(json.dumps({"automatica": ligada}), "utf-8")


def automatico(paths, jogo_aberto=None, na_tomada=None, aplicar_fn=None, agora: float | None = None,
               a_frente_fn=None) -> str | None:
    """Aplica sozinho a versão nova já conhecida (avisar_se_nova): só na tomada, sem jogo aberto e no máximo uma
    tentativa a cada 6 h por versão. A troca continua passando pelos testes isolados (aplicar) — se falharem, nada
    muda. Devolve a mensagem para o Telegram, ou None se não fez nada."""
    agora = agora or time.time()
    if not automatica_ligada(paths):
        return None
    from . import viagem
    if viagem.ativa(paths, agora):  # 2.0 §16/§20: nada de atualização arriscada durante viagem
        return None
    st = estado(paths)
    # Falha real 29/11/2026: usava o "avisado" guardado desde 26/11 e INSTALOU uma versão mais velha por cima da
    # implantada. Agora: só o resultado da última consulta (até 26 h), conferido de novo com o GitHub antes de aplicar,
    # e nunca sem saber qual versão está instalada.
    nova = (st.get("nova") or {}).get("sha") if agora - st.get("conferido", 0) < 26 * 3600 else None
    local = versao_local()
    if not nova or not local or local == "desconhecida" or nova.startswith(local):
        return None
    if not (a_frente_fn or _a_frente)(local, nova):
        return None
    if st.get("auto_tentado") == nova and agora - st.get("auto_em", 0) < 6 * 3600:
        return None
    from . import ops
    if (jogo_aberto or ops.game_running)():
        return None
    if na_tomada is None:
        from .power import read_power

        def na_tomada():
            return bool(read_power().ac_online)
    if not na_tomada():
        return None
    st.update(auto_tentado=nova, auto_em=agora)
    _cache(paths).write_text(json.dumps(st, ensure_ascii=False), "utf-8")
    return "🔄 Atualização automática: " + (aplicar_fn or aplicar)(paths, nova)


def depois(log=print) -> None:
    """Roda NA VERSÃO NOVA, logo depois da troca: termina a instalação sem baixar emuladores de novo."""
    from . import library, setup
    from .paths import get_paths
    paths = get_paths().ensure()
    linhas: list[str] = []
    # O launcher é compartilhado pelos atalhos e tem que apontar para a
    # instalação definitiva. Versões antigas o deixavam preso ao staging
    # removido ao terminar a atualização, impedindo todos os jogos de abrir.
    launcher = library.write_launcher(Path.home(), Path(__file__).resolve().parents[1])
    linhas.append(f"launcher reparado: {launcher}")
    for passo in (lambda: setup.write_units(linhas), lambda: setup.preparar_primeira_vez(log=linhas),
                  lambda: setup.write_emulators_json(paths, linhas), lambda: setup.setup_plugin(linhas)):
        try:
            passo()
        except Exception as e:  # noqa: BLE001 — um passo que falha não impede os outros
            linhas.append(f"AVISO: {type(e).__name__}: {e}")
    try:  # Commander Play: lançador + atalho na Steam (abre a vitrine em tela cheia no Gaming Mode)
        from . import play
        play.instalar_atalho(paths, linhas)
    except Exception as e:  # noqa: BLE001
        linhas.append(f"AVISO: Commander Play: {e}")
    try:  # serviços que chegaram numa versão nova: liga sem esperar reinstalar (API do app, 2.0 Mobile)
        subprocess.run(["systemctl", "--user", "enable", "--now", "deck-commander-api.service"], capture_output=True, timeout=30)
        subprocess.run(["systemctl", "--user", "restart", "deck-commander-api.service"], capture_output=True, timeout=30)
    except Exception as e:  # noqa: BLE001
        linhas.append(f"AVISO: API: {e}")
    for ln in linhas:
        log(ln)


def main(argv: list[str]) -> int:
    from .paths import get_paths
    paths = get_paths().ensure()
    if argv[:1] == ["aplicar"]:
        res = aplicar(paths)
        print(res)
        try:
            from .traducao import comunidade
            comunidade.avisar(paths, res)
        except Exception:  # noqa: BLE001, S110 — o aviso é conforto; o resultado já foi impresso
            pass
    elif argv[:1] == ["depois"]:
        depois()
    elif not argv:
        nova = verificar(paths)
        print(f"Versão nova ({nova['data']}): {nova['resumo']}" if nova else
              "Não consegui consultar atualizações agora." if estado(paths).get("consulta_ok") is False else
              "Já está na versão mais nova.")
    else:
        print(__doc__)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
