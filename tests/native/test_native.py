from __future__ import annotations

import json

import pytest

from dc.arquivo_json import gravar
from dc.native import __main__ as native_cli
from dc.native import cache, catalogo, evidencias, fila, qualidade, recursos
from dc.native.comparacao import Medicao, comparar
from dc.native.edicoes import Edicao
from dc.native.estado import EstadoProjeto, pode_transicionar
from dc.paths import get_paths


@pytest.fixture
def paths(tmp_path):
    return get_paths(tmp_path).ensure()


def test_estados_e_cadastro_inicial(paths):
    projetos = catalogo.listar(paths)
    assert set(projetos) == {"soh-oot", "gow-ps2-comunidade", "gow-ps2-vnnc1", "gow-ps2-automatico", "dmc-ps2-automatico"}
    assert {p["estado"] for p in projetos.values()} == {EstadoProjeto.EM_ENGENHARIA}
    assert pode_transicionar(EstadoProjeto.EM_ENGENHARIA, EstadoProjeto.COMPILANDO)
    assert not pode_transicionar(EstadoProjeto.EM_ENGENHARIA, EstadoProjeto.CERTIFICADO)


def test_fila_idempotente_lease_heartbeat_retry_e_controles(paths):
    primeira = fila.pedir(paths, "gow-ps2-automatico", "PS2", "recompilar", prioridade=5, max_tentativas=2)
    assert fila.pedir(paths, "gow-ps2-automatico", "PS2", "recompilar") ["id"] == primeira["id"]
    reservada = fila.reservar(paths, "worker-a", lease_segundos=10, agora=100)
    assert reservada["estado"] == fila.EM_EXECUCAO
    assert fila.heartbeat(paths, primeira["id"], "worker-a", checkpoint="função 42", agora=105)["checkpoint"] == "função 42"
    assert fila.sem_progresso(paths, limite_segundos=4, agora=110)[0]["id"] == primeira["id"]
    assert fila.falhar(paths, primeira["id"], "worker-a", "erro transitório")["estado"] == fila.PENDENTE
    reservada = fila.reservar(paths, "worker-b", agora=120)
    assert fila.falhar(paths, reservada["id"], "worker-b", "erro final")["estado"] == fila.FALHOU
    segunda = fila.pedir(paths, "dmc-ps2-automatico", "PS2", "analisar")
    fila.pausar(paths, segunda["id"])
    assert fila.retomar(paths, segunda["id"])["estado"] == fila.PENDENTE
    assert fila.cancelar(paths, segunda["id"])["estado"] == fila.CANCELADA


def test_fila_idempotente_completa_comando_que_faltava(paths):
    primeira = fila.pedir(paths, "soh-oot", "NTSC 1.2", "build")
    repetida = fila.pedir(paths, "soh-oot", "NTSC 1.2", "build", comando=["cmake", "--build", "build"])
    assert repetida["id"] == primeira["id"]
    assert fila.listar(paths)[0]["comando"] == ["cmake", "--build", "build"]


def test_fila_carrega_contrato_de_execucao_e_completa_pedido_existente(paths):
    primeira = fila.pedir(paths, "gow-ps2-automatico", "Deck", "poc cena")
    repetida = fila.pedir(
        paths, "gow-ps2-automatico", "Deck", "poc cena",
        entradas=["captura original"], saidas=["comparacao.png"],
        criterios_aceite=["cena real"], orcamento={"gpu_min_mib": 2048},
        recurso_preferido="gpu",
    )
    assert repetida["id"] == primeira["id"]
    assert repetida["entradas"] == ["captura original"]
    assert repetida["saidas"] == ["comparacao.png"]
    assert repetida["criterios_aceite"] == ["cena real"]
    assert repetida["orcamento"] == {"gpu_min_mib": 2048}
    assert repetida["recurso_preferido"] == "gpu"


def test_edicao_remaster_mantem_baseline_e_exige_native_certificada(paths):
    baseline = catalogo.obter(paths, "soh-oot")
    assert baseline["edicao"] == Edicao.NATIVE and baseline["revisao"] == "NTSC 1.2"
    variante = catalogo.criar_edicao(paths, "soh-oot", Edicao.REMASTERED)
    assert variante["baseline_nativa"] == baseline["id"] and variante["id"] != baseline["id"]
    for estado in (EstadoProjeto.EM_ANALISE, EstadoProjeto.VIABILIDADE_EM_ESTUDO, EstadoProjeto.EM_ENGENHARIA,
                   EstadoProjeto.COMPILANDO, EstadoProjeto.EXPERIMENTAL, EstadoProjeto.EM_VALIDACAO):
        catalogo.mudar_estado(paths, variante["id"], estado)
    with pytest.raises(ValueError, match="Native Edition certificada"):
        catalogo.mudar_estado(paths, variante["id"], EstadoProjeto.CERTIFICADO, permitido_certificar=True)


def test_cadastro_anterior_migra_revisao_sem_perder_baseline(paths):
    gravar(paths.state / catalogo.ARQUIVO, {
        "legado": {"id": "legado", "titulo": "Jogo", "edicao": "PS2", "origem": "comunidade",
                   "metodo": "recompilação", "estado": "EM_ENGENHARIA"},
    })
    projeto = catalogo.obter(paths, "legado")
    assert projeto["revisao"] == "PS2"
    assert projeto["edicao"] == Edicao.NATIVE
    assert projeto["baseline_nativa"] == "legado"


def test_fila_respeita_dependencias_do_mesmo_grafo(paths):
    base = fila.pedir(paths, "soh-oot", "NTSC 1.2", "extrair recursos")
    remaster = fila.pedir(paths, "soh-oot--remastered", "NTSC 1.2", "texturas", dependencias=[base["id"]])
    assert fila.reservar(paths, "worker", agora=1)["id"] == base["id"]
    fila.concluir(paths, base["id"], "worker")
    assert fila.reservar(paths, "worker", agora=2)["id"] == remaster["id"]


def test_cache_remaster_depende_do_conteudo_e_parametros(paths):
    primeira = cache.chave(b"textura", "upscaler", "1.0", "deck")
    assert primeira == cache.chave(b"textura", "upscaler", "1.0", "deck")
    assert primeira != cache.chave(b"textura alterada", "upscaler", "1.0", "deck")
    assert primeira != cache.chave(b"textura", "outro-upscaler", "1.0", "deck")
    assert primeira != cache.chave(b"textura", "upscaler", "1.1", "deck")
    assert primeira != cache.chave(b"textura", "upscaler", "1.0", "pc")
    cache.guardar(paths, primeira, {"artefato": "textura.ktx2"})
    assert cache.obter(paths, primeira) == {"artefato": "textura.ktx2"}


def test_cli_pedir_mantem_nome_do_subcomando_com_argv(paths, monkeypatch, capsys):
    monkeypatch.setattr(native_cli, "get_paths", lambda: paths)
    assert native_cli.main(["pedir", "soh-oot", "NTSC", "build", "--comando", "cmake", "--build", "out"]) == 0
    assert fila.listar(paths)[0]["comando"] == ["cmake", "--build", "out"]
    assert '"estado": "PENDENTE"' in capsys.readouterr().out


def test_cli_expoe_metricas_locais(paths, monkeypatch, capsys):
    monkeypatch.setattr(native_cli, "get_paths", lambda: paths)
    assert native_cli.main(["metricas-locais"]) == 0
    assert '"tarefas": 0' in capsys.readouterr().out


def test_lease_expirado_volta_para_pendente(paths):
    tarefa = fila.pedir(paths, "soh-oot", "NTSC 1.2", "build")
    fila.reservar(paths, "worker", lease_segundos=5, agora=100)
    assert fila.recuperar_leases(paths, agora=106) == [tarefa["id"]]
    assert fila.listar(paths)[0]["estado"] == fila.PENDENTE


def test_evidencia_tem_hash_e_json_atomico(paths):
    registro = evidencias.registrar(paths, "soh-oot", "build_reproduzivel", "cmake --build", "ok", data=1)
    assert len(registro["sha256"]) == 64
    arquivo = evidencias.arquivo(paths, "soh-oot")
    assert json.loads(arquivo.read_text("utf-8"))[0]["comando"] == "cmake --build"


def test_quality_gate_nao_certifica_sem_todas_evidencias(paths):
    with pytest.raises(ValueError, match="faltam"):
        qualidade.certificar(paths, "soh-oot")
    for estado in (EstadoProjeto.COMPILANDO, EstadoProjeto.EXPERIMENTAL, EstadoProjeto.EM_OTIMIZACAO,
                   EstadoProjeto.EM_VALIDACAO):
        catalogo.mudar_estado(paths, "soh-oot", estado)
    for tipo in qualidade.OBRIGATORIAS:
        evidencias.registrar(paths, "soh-oot", tipo, "teste", "resultado")
    assert qualidade.certificar(paths, "soh-oot")["estado"] == EstadoProjeto.CERTIFICADO


def test_comparacao_exige_mesma_cena_e_cobre_preservacao():
    base = {"cena": "combate ponte", "fps_medio": 60, "fps_1pct_low": 55, "fps_01pct_low": 50,
            "frametime_p99_ms": 18, "stutters": 1, "audio": True, "saves": True, "controles": True,
            "traducao_dublagem_preservada": True}
    resultado = comparar(Medicao(**base), Medicao(**{**base, "fps_medio": 58}))
    assert resultado["diferencas"]["fps_medio"] == 2
    with pytest.raises(ValueError, match="mesma cena"):
        comparar(Medicao(**base), Medicao(**{**base, "cena": "menu"}))


def test_recursos_opt_in_e_gpu_ocupada(paths):
    leitura = {"cpu_logicos": 12, "ram_livre": 8 * 1024**3, "disco_livre": 100 * 1024**3,
               "gpu": {"utilizacao": 3, "memoria_livre_mib": 5000, "temperatura_c": 60}}
    assert not recursos.decidir(paths, leitura)["pode_rodar"]
    recursos.configurar(paths, True, max_workers=4)
    assert recursos.decidir(paths, leitura) == {"pode_rodar": True, "workers": 4, "motivo": "recursos dentro do orçamento"}
    assert "ocupada" in recursos.decidir(paths, {**leitura, "gpu": {**leitura["gpu"], "utilizacao": 30}})["motivo"]
