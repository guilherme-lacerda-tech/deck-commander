"""Oráculo (I04): o Garlic recusa conexões por alguns segundos ao trocar de modelo.

Queda curta (< tolerancia_queda_s) não pode desviar o pedido para o Ollama nem marcar o PS4 como morto;
queda longa continua indo para o Ollama. Não editar este arquivo para fazer o patch passar.
"""
import threading
import time

from tests.test_no_ps4 import _pedir, ambiente  # noqa: F401  (fixture reaproveitada)


def _desligar_por(garlic, segundos):
    garlic.ligado = False
    t = threading.Timer(segundos, lambda: setattr(garlic, "ligado", True))
    t.start()
    return t


def _esperar_vivo(no, limite=5):
    fim = time.monotonic() + limite
    while not no.vivo and time.monotonic() < fim:
        time.sleep(0.05)
    assert no.vivo


def test_queda_curta_na_inferencia_espera_e_responde_pelo_ps4(ambiente):
    no, garlic, gw = ambiente["no"], ambiente["garlic"], ambiente["gw"]
    no.cfg["tolerancia_queda_s"] = 3
    _esperar_vivo(no)
    _desligar_por(garlic, 0.8)
    r = _pedir(gw, "ps4-9b", "oi")
    assert r["x_no"]["backend"].startswith("ps4:")
    assert ambiente["ollama"].ordem == []


def test_batimento_nao_declara_morte_em_queda_curta(ambiente):
    no, garlic = ambiente["no"], ambiente["garlic"]
    no.cfg["tolerancia_queda_s"] = 3
    _esperar_vivo(no)
    _desligar_por(garlic, 0.8)
    fim = time.monotonic() + 1.2
    while time.monotonic() < fim:
        assert no.vivo, "batimento declarou o PS4 morto numa queda menor que a tolerância"
        time.sleep(0.05)


def test_queda_longa_continua_indo_para_o_ollama(ambiente):
    no, garlic, gw = ambiente["no"], ambiente["garlic"], ambiente["gw"]
    no.cfg["tolerancia_queda_s"] = 0.5
    _esperar_vivo(no)
    garlic.ligado = False
    try:
        inicio = time.monotonic()
        r = _pedir(gw, "ps4-9b", "oi")
        assert r["x_no"]["backend"].startswith("ollama:")
        assert time.monotonic() - inicio < 5
    finally:
        garlic.ligado = True


def test_tolerancia_padrao_existe_e_e_positiva():
    from dc import no_ps4
    assert float(no_ps4.carregar_config().get("tolerancia_queda_s", 0)) > 0


def test_think_dentro_do_codigo_e_preservado():
    from dc import no_ps4
    fn = [v for k, v in vars(no_ps4).items() if callable(v) and getattr(v, "__code__", None)
          and "<think>" in str(v.__code__.co_consts)]
    assert fn, "função que remove <think> não encontrada"
    r = fn[0]("<think>raciocinio</think>```python\nre.sub(r'<think>.*?</think>', '', t)\n```")
    assert r.startswith("```python") and "<think>.*?</think>" in r
