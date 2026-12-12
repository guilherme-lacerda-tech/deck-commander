from pathlib import Path

import pytest

from dc import api, commander_web
from dc.paths import get_paths


def test_arquivo_web_fica_confinado_no_frontend():
    assert api.arquivo_web("/web/") == (api.WEB_DIR / "index.html").resolve()
    assert api.arquivo_web("/web/app.js").name == "app.js"
    assert api.arquivo_web("/web/../api.py") is None
    assert api.arquivo_web("/web/%2e%2e/api.py") is None


def test_formulario_web_aceita_exatamente_seis_digitos():
    js = (api.WEB_DIR / "app.js").read_text("utf-8")
    assert "/^\\d{6}$/" in js
    assert "/^\\\\d{6}$/" not in js


def test_pasta_nunca_escapa_da_fonte(tmp_path):
    raiz = tmp_path / "autorizada"
    raiz.mkdir()
    assert commander_web._within(raiz, "jogos/../jogos") == (raiz / "jogos").resolve()
    with pytest.raises(ValueError, match="fora"):
        commander_web._within(raiz, "../segredo")


def test_rota_web_exige_o_mesmo_token_da_api(tmp_path):
    paths = get_paths(tmp_path / "dc").ensure()
    assert api.rotear(paths, "GET", "/v1/web/fontes", None, None)[0] == 401
    token = api.parear(paths, api.novo_codigo(paths, "navegador"))[1]
    assert api.autenticar(paths, f"Bearer {token}") == "navegador"
