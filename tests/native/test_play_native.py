from __future__ import annotations

import hashlib
import json

import pytest

from dc import api
from dc.native import catalogo, consulta, processamento_video
from dc.native.estado import EstadoProjeto
from dc.native.relatorio import gerar
from dc.paths import get_paths


@pytest.fixture
def paths(tmp_path):
    return get_paths(tmp_path).ensure()


def test_rota_native_exige_mesma_autorizacao_do_play(paths):
    codigo, corpo = api.rotear(paths, "GET", "/v1/play/native?titulo=God%20of%20War", None, None)
    assert codigo == 401 and corpo["erro"] == "não autenticado"
    codigo, corpo = api.rotear(paths, "GET", "/v1/play/native?titulo=God%20of%20War", None, "deck")
    assert codigo == 200 and {p["id"] for p in corpo["projetos"]} == {
        "gow-ps2-comunidade", "gow-ps2-comunidade--enhanced", "gow-ps2-automatico",
    }
    assert all(p["estado"] != "CERTIFICADO" and not p["pode_jogar"] for p in corpo["projetos"])
    codigo, corpo = api.rotear(paths, "GET", "/v1/play/native", None, "deck")
    assert codigo == 200 and {p["id"] for p in corpo["projetos"]} >= {"soh-oot", "gow-ps2-comunidade"}


def test_evidencias_dos_pilotos_e_comparacao_estatica(paths):
    soh = consulta.por_titulo(paths, "Zelda: Ocarina of Time")["projetos"][0]
    assert any("11 min 43 s" in e["texto"] for e in soh["etapas_comprovadas"])
    assert soh["comparacao"] and "não é benchmark" in soh["comparacao"]["texto"]
    gow = consulta.por_titulo(paths, "God of War")["projetos"]
    comunidade = next(p for p in gow if p["id"] == "gow-ps2-comunidade")
    assert any("32 min" in e["texto"] for e in comunidade["etapas_comprovadas"])
    assert any("permissão automática" in e["texto"] for e in comunidade["bloqueios"])
    assert any("902c543e" in e["texto"] and "ec9397d2" in e["texto"] for e in comunidade["bloqueios"])


def test_relatorio_usa_dados_persistentes(paths, tmp_path):
    destino = gerar(paths, tmp_path / "STATUS.md")
    texto = destino.read_text("utf-8")
    assert "11 min 43 s" in texto and "SCUS_973.99" in texto
    assert "Estado: `CERTIFICADO`" not in texto
    assert not texto.endswith("\n\n")


def test_snapshot_de_video_vira_tarefa_enhanced_sem_dizer_que_integrou(paths):
    cache = {"A01MP01.PSS": {"quadros": 804, "entrada": "640x480", "saida": "1440x1080"}}
    primeira = processamento_video.registrar(paths, cache)
    segunda = processamento_video.registrar(paths, cache)
    projeto = consulta.por_titulo(paths, "God of War")["projetos"]
    enhanced = next(item for item in projeto if item["id"] == "gow-ps2-comunidade--enhanced")

    assert primeira["tarefa"]["id"] == segunda["tarefa"]["id"]
    assert enhanced["edicao"] == "Enhanced" and enhanced["estado"] == "EM_ANALISE"
    assert any("Ainda em staging; não integrado" in item["texto"] for item in enhanced["etapas_comprovadas"])
    assert any("ainda lê PSS/PSW do disco" in item["texto"] for item in enhanced["pendencias"])


def test_cache_de_video_exige_artefato_integro_antes_da_evidencia(paths, tmp_path):
    video = tmp_path / "abertura.PSS.tv.mp4"
    video.write_bytes(b"mp4 de teste")
    cache = {
        "ABERTURA.PSS": {
            "chave": "entrada|modelo|v1|tv", "quadros": 120, "segundos": 4.0,
            "fps_processamento": 30.0, "entrada": "640x480", "saida": "1440x1080",
            "arquivo": video.name, "sha256_saida": hashlib.sha256(video.read_bytes()).hexdigest(),
        },
        "ABERTURA.PSW": {
            "chave": "entrada|modelo|v1|tv", "quadros": 120, "segundos": 4.0,
            "fps_processamento": 30.0, "entrada": "640x480", "saida": "1440x1080",
            "arquivo": video.name, "sha256_saida": hashlib.sha256(video.read_bytes()).hexdigest(),
            "reaproveitado_de": "ABERTURA.PSS",
        },
    }
    arquivo = tmp_path / "cache.json"
    arquivo.write_text(json.dumps(cache), "utf-8")

    assert processamento_video.registrar_arquivo(paths, arquivo)["entradas"] == 2
    video.write_bytes("corrupção".encode())
    with pytest.raises(ValueError, match="hash divergente"):
        processamento_video.registrar_arquivo(paths, arquivo)


def test_cache_de_video_recusa_saida_fora_do_staging(paths, tmp_path):
    arquivo = tmp_path / "cache.json"
    arquivo.write_text(json.dumps({"ABERTURA.PSS": {
        "chave": "entrada|modelo|v1|tv", "quadros": 1, "segundos": 1.0,
        "fps_processamento": 1.0, "entrada": "640x480", "saida": "1440x1080",
        "arquivo": "../fora.mp4", "sha256_saida": "0" * 64,
    }}), "utf-8")

    with pytest.raises(ValueError, match="inseguro"):
        processamento_video.registrar_arquivo(paths, arquivo)


def test_play_instala_experimental_so_com_confirmacao_e_sem_jogar(paths, monkeypatch):
    projeto = "soh-oot"
    catalogo.mudar_estado(paths, projeto, EstadoProjeto.COMPILANDO)
    catalogo.mudar_estado(paths, projeto, EstadoProjeto.EXPERIMENTAL)
    catalogo.configurar_instalacao_experimental(paths, projeto, pacote="/preparado", port_id="soh-teste", executavel="soh")
    negada = api.rotear(paths, "POST", "/v1/play/acao", {"acao": "instalar_native_experimental", "projeto": projeto}, "deck")
    assert negada[0] == 409
    visto = []
    from dc.native import instalacao_experimental
    monkeypatch.setattr(instalacao_experimental, "instalar_experimental",
                        lambda _paths, ident, *, confirmar: visto.append((ident, confirmar)) or {"game_id": "native-soh-teste"})
    aceita = api.rotear(paths, "POST", "/v1/play/acao", {"acao": "instalar_native_experimental", "projeto": projeto, "confirmar": True}, "deck")
    dados = consulta.por_titulo(paths, "Ocarina of Time")["projetos"][0]

    assert aceita[0] == 200 and visto == [(projeto, True)]
    assert dados["pode_instalar_experimental"] and not dados["pode_jogar"]
