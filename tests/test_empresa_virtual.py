from __future__ import annotations

import hashlib

import pytest

from dc import empresa_virtual as empresa
from dc.paths import get_paths


@pytest.fixture
def paths(tmp_path):
    return get_paths(tmp_path).ensure()


def test_emp_004_catalogo_122_perfis_com_contrato_real():
    catalogo = empresa.catalogo()
    assert len(catalogo["perfis"]) == 122
    assert all(p["missao"] and p["runner"] and p["criterios_aceite"] for p in catalogo["perfis"])


def test_emp_002_e_023_backlog_e_operacional_contidos(paths):
    with pytest.raises(PermissionError):
        empresa.criar_tarefa(paths, "B02", "não pode iniciar produto", tipo="produto")
    tarefa = empresa.criar_tarefa(paths, "H06", "abrir incidente", fornecedor="local")
    with pytest.raises(PermissionError):
        empresa.escrever_artefato(paths, tarefa["id"], "codigo.py", "x")


def test_emp_015_e_025_lideranca_exclusiva_e_handoff_portatil(paths):
    codex = empresa.assumir_engenheiro_chefe(paths, "codex", "sessao-a")
    with pytest.raises(PermissionError):
        empresa.assumir_engenheiro_chefe(paths, "claude", "sessao-b")
    claude = empresa.transferir_engenheiro_chefe(paths, codex["token"], "claude", "sessao-b")
    assert claude["fornecedor"] == "claude" and claude["token"] != codex["token"]
    assert empresa.estado(paths)["auditoria"][-1]["evento"] == "chief_transfer"


def test_emp_022_workspace_e_permissoes(paths):
    tarefa = empresa.criar_tarefa(paths, "B02", "fixture", fornecedor="local")
    assert empresa.escrever_artefato(paths, tarefa["id"], "resultado.txt", "ok").read_text() == "ok"
    with pytest.raises(PermissionError):
        empresa.escrever_artefato(paths, tarefa["id"], "../../segredo.txt", "não")


def test_emp_025_adaptadores_nao_duplicam_a_empresa(tmp_path):
    hashes = empresa.adaptadores(tmp_path)
    assert set(hashes) == {"AGENTS.md", "CLAUDE.md", "LOCAL_AI.md"}
    assert "config/empresa/perfis.json" in (tmp_path / "CLAUDE.md").read_text()


def test_emp_005_probes_dos_122_perfis_sao_laboratorio_e_nao_alvo(paths):
    resultado = empresa.executar_todos_probes(paths)
    capacidades = empresa.estado(paths)["capacidades"]
    assert len(resultado) == len(capacidades) == 122
    assert {p["status"] for p in resultado} == {"VALIDADO_LAB"}
    assert all(p["teste"] == "EMP-005" and p["runner"] == "deterministico-local"
               for p in capacidades.values())


def test_emp_008_roteamento_por_dominio_sem_fornecedor():
    assert empresa.rotear("quero porta de GBA") == "D05"
    assert empresa.rotear("erro de PS2") == "D15"
    assert empresa.rotear("jogo PS3") == "D16"
    assert empresa.rotear("integre Telegram") == "B06"
    assert empresa.rotear("engine desconhecida") == "C02"


def test_emp_009_gate_independente(paths):
    tarefa = empresa.criar_tarefa(paths, "B02", "entrega de fixture")
    with pytest.raises(PermissionError):
        empresa.certificar(paths, tarefa["id"], "B02", aprovado=True, motivo="auto")
    assert empresa.certificar(paths, tarefa["id"], "G03", aprovado=False, motivo="teste ausente")["aprovado"] is False


def test_emp_016_e_020_recurso_exclusivo_e_guardian(paths):
    a = empresa.criar_tarefa(paths, "F06", "gpu a")
    b = empresa.criar_tarefa(paths, "F07", "gpu b")
    empresa.reservar_recurso(paths, "gpu-0", a["id"])
    with pytest.raises(PermissionError):
        empresa.reservar_recurso(paths, "gpu-0", b["id"])
    assert empresa.registrar_falha(paths, a["id"], "mesma-hipotese") == "PENDENTE"
    assert empresa.registrar_falha(paths, a["id"], "mesma-hipotese") == "PENDENTE"
    assert empresa.registrar_falha(paths, a["id"], "mesma-hipotese") == "BLOQUEADA_EXIGE_NOVA_HIPOTESE"


def test_emp_018_persistencia_e_retomada_sem_efeito_duplicado(paths):
    tarefa = empresa.criar_tarefa(paths, "B02", "retomável")
    empresa.registrar_falha(paths, tarefa["id"], "timeout")
    # Simula reinício: a segunda leitura usa somente o estado que foi gravado.
    assert empresa.estado(paths)["tarefas"][tarefa["id"]]["estado"] == "PENDENTE"
    assert empresa.retomar_tarefa(paths, tarefa["id"])["estado"] == "PENDENTE"
    assert sum(x["evento"] == "task_created" for x in empresa.estado(paths)["auditoria"]) == 1


def test_emp_021_e_027_publicacao_exige_gate_hash_e_staging(paths, tmp_path):
    tarefa = empresa.criar_tarefa(paths, "B02", "pacote fixture")
    pacote = tmp_path / "pacote.txt"; pacote.write_text("seguro", encoding="utf-8")
    digest = hashlib.sha256(pacote.read_bytes()).hexdigest()
    with pytest.raises(PermissionError):
        empresa.publicar_staging(paths, tarefa["id"], pacote, digest, "staging:fixture")
    empresa.certificar(paths, tarefa["id"], "G03", aprovado=True, motivo="fixture aprovada")
    with pytest.raises(PermissionError):
        empresa.publicar_staging(paths, tarefa["id"], pacote, "0" * 64, "staging:fixture")
    assert empresa.publicar_staging(paths, tarefa["id"], pacote, digest, "staging:fixture")["sha256"] == digest


def test_emp_019_retry_limitado_sem_loop():
    chamadas = []
    def instavel():
        chamadas.append(1)
        if len(chamadas) < 3:
            raise TimeoutError("fixture")
        return "ok"
    assert empresa.executar_com_retry(instavel, tentativas=3)["tentativas"] == 3
    with pytest.raises(RuntimeError, match="após 2"):
        empresa.executar_com_retry(lambda: (_ for _ in ()).throw(TimeoutError("x")), tentativas=2)


def test_emp_010_e_027_reprovacao_correcao_publicacao_rollback(paths, tmp_path):
    tarefa = empresa.criar_tarefa(paths, "B02", "ciclo de regressão")
    empresa.certificar(paths, tarefa["id"], "G02", aprovado=False, motivo="regressão detectada")
    assert empresa.estado(paths)["tarefas"][tarefa["id"]]["estado"] == "REPROVADA"
    empresa.certificar(paths, tarefa["id"], "G02", aprovado=True, motivo="correção testada")
    pacote = tmp_path / "corrigido.txt"; pacote.write_text("ok", encoding="utf-8")
    digest = hashlib.sha256(pacote.read_bytes()).hexdigest()
    empresa.publicar_staging(paths, tarefa["id"], pacote, digest, "staging:regressao")
    assert empresa.rollback_staging(paths, tarefa["id"], "rollback controlado")["destino"] == "staging:regressao"


def test_emp_017_e_026_dependencias_e_decisao_vigente(paths):
    empresa.validar_dependencias({"a": [], "b": ["a"]})
    with pytest.raises(ValueError, match="circular"):
        empresa.validar_dependencias({"a": ["b"], "b": ["a"]})
    empresa.registrar_decisao(paths, "remaster-alvo", 1, "nativo no Deck")
    with pytest.raises(ValueError, match="mais recente"):
        empresa.registrar_decisao(paths, "remaster-alvo", 1, "emulação")
    assert empresa.estado(paths)["decisoes"]["remaster-alvo"]["texto"] == "nativo no Deck"


def test_org_001_contrato_oraculo_e_revisor_independente(paths):
    contrato = {campo: "fixture" for campo in empresa.CONTRATO_ORG_OBRIGATORIO}
    oracle = hashlib.sha256(b"oraculo reservado").hexdigest()
    cenario = empresa.criar_cenario_organizacional(paths, "ORG-001", contrato, ["A02", "B02", "G02"], oracle)
    with pytest.raises(PermissionError):
        empresa.concluir_cenario_organizacional(paths, cenario["id"], "G02", passou=True, evidencia_sha256=oracle)
    concluido = empresa.concluir_cenario_organizacional(paths, cenario["id"], "G03", passou=True, evidencia_sha256=oracle)
    assert concluido["estado"] == "PASS" and concluido["revisor"] == "G03"


def test_org_005_006_007_auditoria_detecta_defeito_sem_reprovar_limpo(paths, tmp_path):
    tarefa = empresa.criar_tarefa(paths, "B02", "artefato auditável")
    pacote = tmp_path / "pacote"; pacote.write_text("limpo", encoding="utf-8")
    digest = hashlib.sha256(pacote.read_bytes()).hexdigest()
    empresa.certificar(paths, tarefa["id"], "G03", aprovado=True, motivo="caso limpo")
    assert empresa.publicar_staging(paths, tarefa["id"], pacote, digest, "staging:limpo")["sha256"] == digest
    pacote.write_text("adulterado", encoding="utf-8")
    with pytest.raises(PermissionError, match="diverge"):
        empresa.publicar_staging(paths, tarefa["id"], pacote, digest, "staging:limpo")


def test_org_010_012_019_020_qualificacao_e_escopo(paths):
    with pytest.raises(PermissionError):
        empresa.registrar_qualificacao(paths, "B02", "python", "JUNIOR", "prova", "B02")
    assert empresa.registrar_qualificacao(paths, "B02", "python", "JUNIOR", "prova", "G03")["nivel"] == "JUNIOR"
    assert empresa.adicionar_backlog_ideia(paths, "nova frente", "fora da fila")["estado"] == "IDEIA_NAO_AUTORIZADA"
    assert empresa.estado(paths)["backlog_produto"].startswith("SUSPENSO")


def test_org_014_017_021_continuidade_pausa_e_recuperacao(paths):
    # Uma tarefa local autorizada existe independentemente de lease de chefe.
    tarefa = empresa.criar_tarefa(paths, "C05", "handoff local", fornecedor="local")
    empresa.assumir_engenheiro_chefe(paths, "local", "chefe", lease_s=1)
    # O estado é relido depois de a liderança expirar; a tarefa e a pausa sobrevivem.
    estado = empresa.estado(paths)
    assert estado["tarefas"][tarefa["id"]]["titulo"] == "handoff local"
    assert estado["backlog_produto"].startswith("SUSPENSO")
    with pytest.raises(PermissionError):
        empresa.criar_tarefa(paths, "B02", "produto proibido", tipo="produto")
