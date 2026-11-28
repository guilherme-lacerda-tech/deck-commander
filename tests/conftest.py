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
