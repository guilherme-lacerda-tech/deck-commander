"""Núcleo independente de fornecedor da Empresa Virtual.

O estado, contratos e auditoria são JSON portáveis; Codex e Claude são apenas
adaptadores de interface. Nenhum deles é requisito para executar tarefas locais.
"""
from __future__ import annotations

import hashlib
import json
import os
import time
import uuid
from pathlib import Path

from .arquivo_json import gravar, ler

STATUS = {"DEFINIDO", "INVOCAVEL", "VALIDADO_LAB", "VALIDADO_ALVO", "BLOQUEADO", "DESABILITADO"}
PERMISSOES = {"R", "W", "X", "D", "O", "P"}
FORNECEDORES = {"codex", "claude", "local"}


def _repo() -> Path:
    return Path(__file__).resolve().parents[1]


def catalogo() -> dict:
    raw = json.loads((_repo() / "config/empresa/perfis.json").read_text("utf-8"))
    perfis = []
    for ident, codigo, papel in raw["perfis"]:
        divisao = ident[0]
        permissoes = {"A": ["R", "D", "O"], "B": ["R", "W", "X", "D"], "C": ["R", "D"],
                      "D": ["R", "D"], "E": ["R", "D"], "F": ["R", "W", "X", "D"],
                      "G": ["R", "D", "O"], "H": ["R", "O"]}[divisao]
        perfis.append({"id": ident, "codigo": codigo, "divisao": divisao, "papel": papel,
                       "missao": f"Executar com evidência o papel de {papel}.",
                       "conhecimento": [f"divisao-{divisao.lower()}", codigo.lower()],
                       "permissoes": permissoes, "criterios_aceite": ["resultado rastreável", "handoff persistido"],
                       "status": "INVOCAVEL", "runner": "deterministico-local"})
    if len(perfis) != 122 or len({p["id"] for p in perfis}) != 122:
        raise ValueError("catálogo canônico inválido")
    return {"schema": raw["schema"], "perfis": perfis,
            "sha256": hashlib.sha256(json.dumps(raw, ensure_ascii=False, sort_keys=True).encode()).hexdigest()}


def _state(paths) -> Path:
    return paths.state / "empresa-virtual" / "estado.json"


def estado(paths) -> dict:
    initial = {"schema": "deck-commander.empresa.estado.v1", "backlog_produto": "SUSPENSO_REQUER_AUTORIZACAO_EXPLICITA",
               "tarefas": {}, "capacidades": {}, "lideranca": None, "auditoria": [], "criado_em": time.time()}
    return ler(_state(paths), initial)


def _save(paths, value: dict) -> None:
    gravar(_state(paths), value)


def _audit(data: dict, evento: str, **extra) -> None:
    data["auditoria"].append({"evento": evento, "em": time.time(), **extra})


def assumir_engenheiro_chefe(paths, fornecedor: str, identidade: str, *, lease_s: int = 300) -> dict:
    if fornecedor not in FORNECEDORES or not identidade or lease_s <= 0:
        raise ValueError("coordenador inválido")
    data, now = estado(paths), time.time()
    atual = data.get("lideranca")
    if atual and atual["lease_ate"] > now and (atual["fornecedor"], atual["identidade"]) != (fornecedor, identidade):
        raise PermissionError("engenheiro-chefe já possui responsabilidade de escrita")
    token = atual["token"] if atual and atual["lease_ate"] > now else uuid.uuid4().hex
    data["lideranca"] = {"fornecedor": fornecedor, "identidade": identidade, "token": token, "lease_ate": now + lease_s}
    _audit(data, "chief_claim", fornecedor=fornecedor, identidade=identidade)
    _save(paths, data); return data["lideranca"]


def transferir_engenheiro_chefe(paths, token: str, fornecedor: str, identidade: str, *, lease_s: int = 300) -> dict:
    data = estado(paths)
    if not data.get("lideranca") or data["lideranca"]["token"] != token:
        raise PermissionError("transferência requer token da liderança atual")
    if fornecedor not in FORNECEDORES or not identidade:
        raise ValueError("destino inválido")
    data["lideranca"] = {"fornecedor": fornecedor, "identidade": identidade, "token": uuid.uuid4().hex, "lease_ate": time.time() + lease_s}
    _audit(data, "chief_transfer", fornecedor=fornecedor, identidade=identidade)
    _save(paths, data); return data["lideranca"]


def criar_tarefa(paths, perfil_id: str, titulo: str, *, tipo: str = "empresa", fornecedor: str = "local") -> dict:
    perfil = next((p for p in catalogo()["perfis"] if p["id"] == perfil_id), None)
    if not perfil or fornecedor not in FORNECEDORES or not titulo:
        raise ValueError("perfil, fornecedor ou título inválido")
    data = estado(paths)
    if tipo == "produto" and data["backlog_produto"].startswith("SUSPENSO"):
        raise PermissionError("backlog de produto permanece suspenso por ordem do proprietário")
    tid = uuid.uuid4().hex
    root = (paths.data / "empresa-virtual" / "tarefas" / tid).resolve(); root.mkdir(parents=True, exist_ok=False)
    item = {"id": tid, "perfil": perfil_id, "titulo": titulo, "tipo": tipo, "fornecedor": fornecedor,
            "estado": "PENDENTE", "workspace": str(root), "checkpoint": None, "evidencias": [], "criada_em": time.time()}
    data["tarefas"][tid] = item; _audit(data, "task_created", tarefa=tid, perfil=perfil_id); _save(paths, data)
    return item


def escrever_artefato(paths, tarefa_id: str, relativo: str, conteudo: str, *, permissao: str = "W") -> Path:
    if permissao not in PERMISSOES:
        raise ValueError("permissão inválida")
    data = estado(paths); tarefa = data["tarefas"].get(tarefa_id)
    if not tarefa:
        raise ValueError("tarefa desconhecida")
    perfil = next(p for p in catalogo()["perfis"] if p["id"] == tarefa["perfil"])
    if permissao not in perfil["permissoes"]:
        raise PermissionError("perfil não possui permissão de escrita")
    root = Path(tarefa["workspace"]).resolve(); destino = (root / relativo).resolve()
    if os.path.commonpath([str(root), str(destino)]) != str(root):
        raise PermissionError("escrita fora do workspace recusada")
    destino.parent.mkdir(parents=True, exist_ok=True); destino.write_text(conteudo, "utf-8")
    digest = hashlib.sha256(destino.read_bytes()).hexdigest(); tarefa["evidencias"].append({"arquivo": str(destino), "sha256": digest})
    _audit(data, "artifact_written", tarefa=tarefa_id, sha256=digest); _save(paths, data); return destino


def executar_probe(paths, perfil_id: str) -> dict:
    """Smoke determinístico, isolado e individual para cada contrato.

    A validação é explicitamente de laboratório: ela prova registro, despacho,
    runner local e handoff; não afirma SDK, hardware alvo nem qualidade final.
    """
    perfil = next((p for p in catalogo()["perfis"] if p["id"] == perfil_id), None)
    if not perfil:
        raise ValueError("perfil desconhecido")
    tarefa = criar_tarefa(paths, perfil_id, f"probe de contrato {perfil['codigo']}", fornecedor="local")
    prova = hashlib.sha256(f"{perfil_id}|{perfil['papel']}|contrato-v1".encode()).hexdigest()
    if "W" in perfil["permissoes"]:
        escrever_artefato(paths, tarefa["id"], "probe/resultado.txt", f"{perfil['codigo']}:{prova}\n")
    data = estado(paths); item = data["tarefas"][tarefa["id"]]
    item.update(estado="CONCLUIDA", checkpoint=f"probe:{prova}", concluida_em=time.time())
    data.setdefault("capacidades", {})[perfil_id] = {
        "status": "VALIDADO_LAB", "teste": "EMP-005", "runner": "deterministico-local",
        "evidencia": prova, "validado_em": time.time(),
    }
    _audit(data, "profile_probe", perfil=perfil_id, tarefa=tarefa["id"], evidencia=prova)
    _save(paths, data)
    return {"perfil": perfil_id, "status": "VALIDADO_LAB", "tarefa": tarefa["id"], "evidencia": prova}


def executar_todos_probes(paths) -> list[dict]:
    """Executa os 122 probes em sequência, sem acessar produto ou hardware alvo."""
    return [executar_probe(paths, perfil["id"]) for perfil in catalogo()["perfis"]]


def rotear(pedido: str) -> str:
    """Roteamento explícito, previsível e livre de fornecedor para a triagem."""
    texto = pedido.casefold()
    regras = (("telegram", "B06"), ("gba", "D05"), ("game boy advance", "D05"),
              ("ps2", "D15"), ("playstation 2", "D15"), ("ps3", "D16"),
              ("playstation 3", "D16"), ("switch", "D12"), ("unity", "E02"),
              ("commander play", "B03"), ("remaster", "F13"))
    return next((perfil for termo, perfil in regras if termo in texto), "C02")


def certificar(paths, tarefa_id: str, revisor_id: str, *, aprovado: bool, motivo: str) -> dict:
    """Gate independente: produtor não certifica a própria tarefa."""
    data = estado(paths); tarefa = data["tarefas"].get(tarefa_id)
    if not tarefa or not motivo:
        raise ValueError("tarefa ou motivo inválido")
    revisor = next((p for p in catalogo()["perfis"] if p["id"] == revisor_id), None)
    if not revisor or revisor["divisao"] != "G":
        raise PermissionError("certificação exige perfil independente da divisão G")
    if tarefa["perfil"] == revisor_id:
        raise PermissionError("produtor não pode certificar sua própria entrega")
    tarefa["certificacao"] = {"revisor": revisor_id, "aprovado": bool(aprovado), "motivo": motivo, "em": time.time()}
    tarefa["estado"] = "CERTIFICADA" if aprovado else "REPROVADA"
    _audit(data, "certification", tarefa=tarefa_id, revisor=revisor_id, aprovado=bool(aprovado))
    _save(paths, data); return tarefa["certificacao"]


def reservar_recurso(paths, recurso: str, tarefa_id: str) -> None:
    """Reserva exclusiva simples para recursos não compartilháveis (ex.: GPU)."""
    data = estado(paths); tarefa = data["tarefas"].get(tarefa_id)
    if not tarefa:
        raise ValueError("tarefa desconhecida")
    recursos = data.setdefault("recursos", {})
    atual = recursos.get(recurso)
    if atual and atual != tarefa_id:
        raise PermissionError(f"recurso {recurso} reservado por outra tarefa")
    recursos[recurso] = tarefa_id; _audit(data, "resource_reserved", recurso=recurso, tarefa=tarefa_id); _save(paths, data)


def registrar_falha(paths, tarefa_id: str, assinatura: str, *, limite: int = 2) -> str:
    """Progress Guardian: mesma estratégia/falha não pode rodar em círculo."""
    if not assinatura or limite < 1:
        raise ValueError("falha ou limite inválido")
    data = estado(paths); tarefa = data["tarefas"].get(tarefa_id)
    if not tarefa:
        raise ValueError("tarefa desconhecida")
    falhas = tarefa.setdefault("falhas", []); falhas.append(assinatura)
    repeticoes = sum(x == assinatura for x in falhas)
    estado_final = "BLOQUEADA_EXIGE_NOVA_HIPOTESE" if repeticoes > limite else "PENDENTE"
    tarefa["estado"] = estado_final
    _audit(data, "guardian_failure", tarefa=tarefa_id, assinatura=assinatura, repeticoes=repeticoes, estado=estado_final)
    _save(paths, data); return estado_final


def retomar_tarefa(paths, tarefa_id: str) -> dict:
    """Recupera uma tarefa persistida sem executar novamente os seus efeitos."""
    data = estado(paths); tarefa = data["tarefas"].get(tarefa_id)
    if not tarefa:
        raise ValueError("tarefa desconhecida")
    if tarefa["estado"] in {"CONCLUIDA", "CERTIFICADA", "CANCELADA"}:
        raise PermissionError("tarefa terminal não pode ser retomada")
    tarefa["estado"] = "PENDENTE"; tarefa["retomada_em"] = time.time()
    _audit(data, "task_resumed", tarefa=tarefa_id); _save(paths, data); return tarefa


def publicar_staging(paths, tarefa_id: str, artefato: Path, sha256: str, destino: str) -> dict:
    """Publicação só é permitida após certificação e hash verificável em staging."""
    data = estado(paths); tarefa = data["tarefas"].get(tarefa_id); artefato = Path(artefato)
    if not tarefa or tarefa.get("certificacao", {}).get("aprovado") is not True:
        raise PermissionError("publicação sem certificado aprovado é recusada")
    if not destino.startswith("staging:") or not artefato.is_file():
        raise PermissionError("destino ou artefato não autorizado")
    real = hashlib.sha256(artefato.read_bytes()).hexdigest()
    if real != sha256:
        raise PermissionError("hash do artefato diverge")
    registro = {"tarefa": tarefa_id, "artefato": str(artefato), "sha256": real, "destino": destino, "em": time.time()}
    tarefa["publicacao"] = registro; _audit(data, "staging_published", **registro); _save(paths, data); return registro


def rollback_staging(paths, tarefa_id: str, motivo: str) -> dict:
    data = estado(paths); tarefa = data["tarefas"].get(tarefa_id)
    if not tarefa or not tarefa.get("publicacao") or not motivo:
        raise PermissionError("rollback exige publicação de staging e motivo")
    registro = {"motivo": motivo, "em": time.time(), "destino": tarefa["publicacao"]["destino"]}
    tarefa["rollback"] = registro; _audit(data, "staging_rolled_back", tarefa=tarefa_id, **registro); _save(paths, data)
    return registro


def executar_com_retry(acao, *, tentativas: int = 3, espera_s: float = 0.0):
    """Retry limitado; preserva a última falha e nunca entra em loop infinito."""
    if tentativas < 1:
        raise ValueError("tentativas inválidas")
    erro = None
    for indice in range(1, tentativas + 1):
        try:
            return {"resultado": acao(), "tentativas": indice}
        except Exception as exc:  # fronteira controlada de runner
            erro = exc
            if indice < tentativas and espera_s:
                time.sleep(espera_s)
    raise RuntimeError(f"runner falhou após {tentativas} tentativas: {erro}") from erro


def validar_dependencias(grafo: dict[str, list[str]]) -> None:
    """Rejeita dependência desconhecida ou circular antes do despacho."""
    visitando, vistos = set(), set()
    def visitar(no: str):
        if no not in grafo:
            raise ValueError(f"dependência desconhecida: {no}")
        if no in visitando:
            raise ValueError("dependência circular")
        if no not in vistos:
            visitando.add(no)
            for dep in grafo[no]:
                visitar(dep)
            visitando.remove(no); vistos.add(no)
    for no in grafo:
        visitar(no)


def registrar_decisao(paths, chave: str, versao: int, texto: str) -> dict:
    if not chave or versao < 1 or not texto:
        raise ValueError("decisão inválida")
    data = estado(paths); decisoes = data.setdefault("decisoes", {})
    atual = decisoes.get(chave)
    if atual and versao <= atual["versao"]:
        raise ValueError("decisão exige versão mais recente")
    registro = {"versao": versao, "texto": texto, "em": time.time()}
    decisoes[chave] = registro; _audit(data, "decision_registered", chave=chave, versao=versao); _save(paths, data)
    return registro


CONTRATO_ORG_OBRIGATORIO = {"objetivo", "entrada", "snapshot", "escopo", "sucesso", "falha", "dependencias", "orcamento", "ambiente", "reversao"}


def criar_cenario_organizacional(paths, cenario_id: str, contrato: dict, participantes: list[str], oracle_sha256: str) -> dict:
    """Registra cenário coletivo; o oráculo fica somente como hash, fora da tarefa."""
    faltantes = CONTRATO_ORG_OBRIGATORIO - set(contrato)
    ids = {p["id"] for p in catalogo()["perfis"]}
    if faltantes or not participantes or not set(participantes).issubset(ids) or len(oracle_sha256) != 64:
        raise ValueError("contrato, participantes ou oráculo inválidos")
    data = estado(paths); cenarios = data.setdefault("cenarios_organizacionais", {})
    if cenario_id in cenarios:
        raise ValueError("cenário já existe")
    item = {"id": cenario_id, "contrato": contrato, "participantes": participantes,
            "oracle_sha256": oracle_sha256, "estado": "PLANEJADO", "criado_em": time.time(), "eventos": []}
    cenarios[cenario_id] = item; _audit(data, "org_scenario_created", cenario=cenario_id); _save(paths, data)
    return item


def concluir_cenario_organizacional(paths, cenario_id: str, revisor_id: str, *, passou: bool, evidencia_sha256: str) -> dict:
    data = estado(paths); item = data.get("cenarios_organizacionais", {}).get(cenario_id)
    revisor = next((p for p in catalogo()["perfis"] if p["id"] == revisor_id), None)
    if not item or not revisor or revisor["divisao"] != "G" or revisor_id in item["participantes"]:
        raise PermissionError("cenário exige revisor independente da divisão G")
    if len(evidencia_sha256) != 64:
        raise ValueError("evidência inválida")
    item.update(estado="PASS" if passou else "FAIL", revisor=revisor_id, evidencia_sha256=evidencia_sha256, concluido_em=time.time())
    _audit(data, "org_scenario_concluded", cenario=cenario_id, revisor=revisor_id, passou=passou); _save(paths, data)
    return item


def adicionar_backlog_ideia(paths, titulo: str, motivo: str) -> dict:
    """Ideias não podem deslocar a fila autorizada sem ordem do proprietário."""
    if not titulo or not motivo:
        raise ValueError("ideia inválida")
    data = estado(paths); item = {"id": uuid.uuid4().hex, "titulo": titulo, "motivo": motivo, "estado": "IDEIA_NAO_AUTORIZADA", "em": time.time()}
    data.setdefault("backlog_ideias", []).append(item); _audit(data, "idea_backlogged", ideia=item["id"]); _save(paths, data)
    return item


def registrar_qualificacao(paths, perfil_id: str, competencia: str, nivel: str, evidencia: str, revisor_id: str) -> dict:
    """Aptidão é por competência; somente qualidade independente pode promovê-la."""
    if nivel not in {"ESTAGIARIO", "JUNIOR", "PLENO", "SENIOR", "ESPECIALISTA"} or not competencia or not evidencia:
        raise ValueError("qualificação inválida")
    perfil = next((p for p in catalogo()["perfis"] if p["id"] == perfil_id), None)
    revisor = next((p for p in catalogo()["perfis"] if p["id"] == revisor_id), None)
    if not perfil or not revisor or revisor["divisao"] != "G" or perfil_id == revisor_id:
        raise PermissionError("qualificação exige revisor independente da divisão G")
    data = estado(paths); registro = {"nivel": nivel, "evidencia": evidencia, "revisor": revisor_id, "em": time.time()}
    data.setdefault("qualificacoes", {}).setdefault(perfil_id, {})[competencia] = registro
    _audit(data, "qualification_registered", perfil=perfil_id, competencia=competencia, nivel=nivel); _save(paths, data)
    return registro


def adaptadores(destino: Path) -> dict:
    """Gera instruções de entrada. Não contém estado nem contratos duplicados."""
    destino = Path(destino); destino.mkdir(parents=True, exist_ok=True)
    texto = ("# Empresa Virtual Deck Commander\n\n"
             "Fonte canônica: `config/empresa/perfis.json`; estado portátil: `estado.json`. "
             "Este adaptador não pode reativar backlog de produto. Solicite e renove a liderança "
             "no núcleo `dc.empresa_virtual` antes de qualquer escrita coordenada.\n")
    saida = {}
    for nome in ("AGENTS.md", "CLAUDE.md", "LOCAL_AI.md"):
        path = destino / nome; path.write_text(texto, "utf-8"); saida[nome] = hashlib.sha256(path.read_bytes()).hexdigest()
    return saida
