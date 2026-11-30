from __future__ import annotations

from dc import bot
from dc.paths import get_paths


def test_comando_native_le_status_sem_gerar_ou_alterar_estado(tmp_path, monkeypatch):
    status = tmp_path / "STATUS.md"
    status.write_text(
        "# Status — Native Engine\n\n## God of War — comunidade\n\n"
        "- Estado: `EM_ENGENHARIA`\n- Edição: Native\n- Bloqueios:\n  - Captura pendente.\n",
        "utf-8",
    )
    monkeypatch.setattr(bot, "_arquivo_status_native", lambda: status)
    instancia = bot.Bot(get_paths(tmp_path / "estado").ensure(), "TOK")
    instancia.cfg["allowed"] = [1]
    antes = status.read_bytes()

    resposta = instancia.handle(1, 1, "/native")

    assert "God of War" in resposta and "EM_ENGENHARIA" in resposta and "Captura pendente" in resposta
    assert status.read_bytes() == antes
