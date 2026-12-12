"""Oráculo: dc/native/ia_tarefa.py (funções puras do executor de IA local). Não editar para passar."""
import io
import json

from dc.native import ia_tarefa as it


def test_extrai_bloco_python_e_remove_think():
    txt = "<think>pensando ```python\nerrado()\n```</think>Aqui:\n```python\ndef f():\n    return 1\n```\nfim"
    assert it.extrair_codigo(txt) == "def f():\n    return 1\n"


def test_extrai_bloco_sem_linguagem_e_texto_puro():
    assert it.extrair_codigo("```\nx = 1\n```") == "x = 1\n"
    assert it.extrair_codigo("  x = 2  \n") == "x = 2\n"


def test_prompt_tem_secoes_e_respeita_limite():
    ctx = {"dc/a.py": "A" * 50000, "dc/b.py": "print('b')"}
    p = it.montar_prompt("ESPEC", ctx, "def test_x(): pass", "AssertionError: 1 != 2", limite=8000)
    assert "ESPEC" in p and "def test_x(): pass" in p and "AssertionError: 1 != 2" in p
    assert "dc/a.py" in p and "dc/b.py" in p and "print('b')" in p
    assert len(p) <= 8000


def test_prompt_sem_erro_anterior_nao_tem_secao_de_erro():
    p = it.montar_prompt("ESPEC", {}, "ORACULO", None)
    assert "ERRO DA TENTATIVA ANTERIOR" not in p
    assert "ERRO DA TENTATIVA ANTERIOR" in it.montar_prompt("ESPEC", {}, "ORACULO", "boom")


class _Resp(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def test_chamar_usa_gateway_com_cabecalhos_e_le_backend():
    visto = {}

    def urlopen(req, timeout=None):
        visto["url"], visto["timeout"] = req.full_url, timeout
        visto["h"] = {k.lower(): v for k, v in req.header_items()}
        visto["corpo"] = json.loads(req.data)
        return _Resp(json.dumps({"choices": [{"message": {"content": "```python\nok = 1\n```"}}],
                                 "usage": {"completion_tokens": 7}, "x_no": {"backend": "ps4:Qwen3.5-9B"}}).encode())

    r = it.chamar("ps4-9b", "PROMPT", urlopen=urlopen, timeout=33)
    assert visto["url"] == "http://127.0.0.1:8091/v1/chat/completions" and visto["timeout"] == 33
    assert visto["h"]["x-projeto"] == "dc" and visto["h"]["x-papel"] == "codigo"
    assert visto["corpo"]["model"] == "ps4-9b" and visto["corpo"]["messages"][-1]["content"] == "PROMPT"
    assert r["texto"].startswith("```python") and r["backend"] == "ps4:Qwen3.5-9B" and r["tokens_saida"] == 7
    assert r["segundos"] >= 0


def test_chamar_sem_backend_informado():
    def urlopen(req, timeout=None):
        return _Resp(json.dumps({"choices": [{"message": {"content": "x"}}]}).encode())
    r = it.chamar("ollama:qwen2.5-coder:7b", "P", urlopen=urlopen)
    assert r["backend"] == "desconhecido" and r["tokens_saida"] == 0


def test_extrair_ignora_trecho_hipotetico_e_pega_modulo_completo():
    from dc.native import ia_tarefa
    texto = ("Ideia:\n```python\n# hipotetico\nfor x in y:\n    if x:\n```\n"
             "Codigo final:\n```python\nimport os\n\ndef f():\n    return 1\n```\n")
    assert ia_tarefa.extrair_codigo(texto) == "import os\n\ndef f():\n    return 1\n"


def test_extrair_codigo_com_fence_em_string():
    from dc.native import ia_tarefa
    texto = '```python\nS = """\n```\nx\n```\n"""\n\ndef g():\n    return S\n```\n'
    out = ia_tarefa.extrair_codigo(texto)
    compile(out, "t", "exec")
    assert "def g" in out


def test_extrair_bloco_sem_fechamento_resposta_cortada():
    from dc.native import ia_tarefa
    texto = "Aqui esta:\n```python\nimport os\n\ndef f():\n    return 1\n"
    assert ia_tarefa.extrair_codigo(texto) == "import os\n\ndef f():\n    return 1\n"


def test_prompt_erro_longo_mantem_fim_e_codigo_anterior():
    erro = "x" * 50000 + "\nE   assert 2 == 1"
    p = it.montar_prompt("ESPEC", {"dc/c.py": "C" * 30000}, "ORACULO", erro, limite=24000,
                         codigo_anterior="def f():\n    return 2\n")
    assert len(p) <= 24000
    assert "E   assert 2 == 1" in p and "def f():" in p and "CÓDIGO DA TENTATIVA ANTERIOR" in p
    assert "dc/c.py" in p and "UM único bloco" in p
