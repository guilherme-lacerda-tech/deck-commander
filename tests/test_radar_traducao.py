"""Radar de traduções (2.0 §18): só jogo ainda sem português volta para a busca, a cada 30 dias, sem aviso repetido."""
from dc.paths import get_paths
from dc.traducao import comunidade as C

T0 = 1_800_000_000.0


def test_volta_so_quem_segue_sem_portugues(tmp_path, monkeypatch):
    p = get_paths(tmp_path).ensure()
    C.salvar(p, {
        "x360-a": {"titulo": "Jogo X360", "situacao": "nao_existe", "sem_tradutor": True, "quando": T0},
        "ps2-b": {"titulo": "Jogo IA", "situacao": "nao_existe", "sem_tradutor": False, "quando": T0},
        "psx-c": {"titulo": "Já aplicado", "situacao": "aplicado", "quando": T0}})
    assert C.radar(p, agora=T0 + 10 * 86400) == []  # cedo demais
    assert C.radar(p, agora=T0 + 31 * 86400) == ["Jogo X360"]
    d = C.carregar(p)
    assert d["x360-a"]["situacao"] == "procurar" and d["ps2-b"]["situacao"] == "nao_existe"
    assert C.radar(p, agora=T0 + 32 * 86400) == []  # já voltou: não repete
    monkeypatch.setattr(C, "_liberar_ia", lambda *a, **k: [])
    C.marcar(p, "x360-a", "nao_existe", "nada ainda")
    assert "avisar" not in C.carregar(p)["x360-a"]  # "ainda não existe" não vira aviso repetido
    C.marcar(p, "x360-a", "aplicado", "fã X")
    assert C.carregar(p)["x360-a"]["avisar"].startswith("🇧🇷 Jogo X360: achei a tradução")
