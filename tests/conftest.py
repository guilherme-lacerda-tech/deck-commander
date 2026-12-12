import os
import pytest


@pytest.fixture(autouse=True)
def _no_retry_wait(monkeypatch):
    """Nos testes, nova tentativa da IA é imediata (no Deck espera alguns segundos)."""
    from dc.traducao import ia
    monkeypatch.setattr(ia, "RETRY_WAIT", 0)
    monkeypatch.setattr(ia, "_ollama_up", lambda spec: True)  # sem rede nos testes


@pytest.fixture(autouse=True)
def _sem_wikidata(monkeypatch):
    """'PS2' sozinho dispara a lista de mais bem avaliados (Wikidata): teste nunca depende de internet."""
    from dc import descobrir
    monkeypatch.setattr(descobrir, "_baixar", lambda consulta, abrir=None, timeout=60: [])


# fixture "b" (bot de tradução) usada também por test_motores e test_parar_tarefa
from tests.test_traducao_bot import b  # noqa: E402,F401


@pytest.fixture(autouse=True)
def _sem_github_nos_ports(monkeypatch):
    """Lista de ports nativos consulta o GitHub: nos testes, nunca."""
    from dc import ports_nativos

    def sem_rede(*a, **k):
        raise OSError("sem rede nos testes")
    monkeypatch.setattr(ports_nativos.urllib.request, "urlopen", sem_rede)


@pytest.fixture(autouse=True)
def _espaco_de_teste_independente_do_disco(monkeypatch):
    """A conta de espaço (dc/armazenamento) não pode depender do disco de quem roda os testes: no isolamento do
    Deck sobravam 7,8 GB e um teste de pacote grande falhava (28/11/2026). Testes de espaço sobrescrevem isto."""
    from dc import armazenamento
    monkeypatch.setattr(armazenamento, "livre_em", lambda p: (10**15, 2 * 10**15))


@pytest.fixture(autouse=True)
def _backup_e_quarentena_por_teste(monkeypatch, tmp_path):
    """Falha real 29/11/2026 no Deck: o executor isolado fixa DC_BACKUP_DIR para TODOS os testes, então um teste que
    guardava algo na quarentena (conversor) fazia outro (remoção) contar 2 entradas. Cada teste ganha a sua pasta."""
    if os.environ.get("DC_BACKUP_DIR"):
        monkeypatch.setenv("DC_BACKUP_DIR", str(tmp_path / "_backups_do_teste"))


def _oraculos_pendentes() -> set[str]:
    return _lista("oraculos_pendentes.txt")


def _lista(nome: str) -> set[str]:
    from pathlib import Path
    p = Path(__file__).with_name(nome)
    if not p.is_file():
        return set()
    return {l.strip() for l in p.read_text(encoding="utf-8").splitlines() if l.strip() and not l.startswith("#")}


def pytest_ignore_collect(collection_path, config):
    """No teste de atualização do Deck, oráculos de trabalho ainda não concluído pelas IAs não contam (ver a lista)."""
    if os.environ.get("DC_TEST_SANDBOX") == "1" and (collection_path.name in _oraculos_pendentes()
                                                    or collection_path.name.startswith(("test_plan_", "test_deleg_"))):
        return True  # test_plan_*/test_deleg_* (tools.empresa_tarefas): oráculos do executor das IAs (criados antes da implementação); rodam no PC
    if os.name != "nt" and collection_path.name in _lista("so_windows.txt"):
        return True
    return None
