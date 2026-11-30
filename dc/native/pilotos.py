"""Fatos confirmados dos pilotos, transcritos dos relatórios do laboratório.

Não há execução nesta camada: ela só inicializa o registro persistente com as
evidências já produzidas no WSL. Leituras posteriores são idempotentes.
"""
from __future__ import annotations

from . import evidencias

FONTE = "pilotos-2026-11-30"
REGISTROS = (
    ("soh-oot", "build_soh_wsl", "comprovado", "Build do Ship of Harkinian 9.3.1 no WSL: 11 min 43 s, 12 threads.",
     {"relatorio": "docs/native-engine/PILOTO_SOH.md", "duracao": "11min43s", "threads": 12}),
    ("soh-oot", "comparacao_estatica", "comprovado", "Comparação estática com a AppImage oficial: compiladores, alvo de CPU, AVX2, tamanho e bibliotecas registrados; não é benchmark.",
     {"relatorio": "docs/native-engine/PILOTO_SOH.md", "oficial": "AppImage 9.3.1 Dewey Bravo",
      "build_commander": "GCC 15.2, x86-64-v3", "resultado_de_desempenho": "pendente de medição no Deck"}),
    ("soh-oot", "validacao_deck_pendente", "pendente", "Início, controles, áudio, save e FPS/frametime na mesma cena aguardam teste físico no Deck.",
     {"relatorio": "docs/native-engine/PILOTO_SOH.md"}),
    ("gow-ps2-comunidade", "build_gow_comunidade", "comprovado", "Runtime e recompilação comunitária de 6.414 funções concluídos em 32 min, sem erros.",
     {"relatorio": "docs/native-engine/PILOTO_GOW.md", "duracao": "32min", "erros": 0, "funcoes": 6414}),
    ("gow-ps2-comunidade", "identidade_edicao", "comprovado", "ELF do disco autorizado: SCUS_973.99, SHA-1 6ab75f15c753ea37fd6053690f82eba93f49ba2c.",
     {"relatorio": "docs/native-engine/PILOTO_GOW.md", "elf": "SCUS_973.99", "sha1": "6ab75f15c753ea37fd6053690f82eba93f49ba2c"}),
    ("gow-ps2-comunidade", "iso_dublado_alinhado", "comprovado", "O ISO dublado foi alinhado em cópia de trabalho; o original permanece intocado.",
     {"relatorio": "docs/native-engine/PILOTO_GOW.md", "dublagem": "a confirmar em execução", "original": "intocado"}),
    ("gow-ps2-comunidade", "captura_vu1_iop", "bloqueio", "Captura de microprogramas VU1 e módulos IRX bloqueada pela permissão automática; sem ela o VU1 é interpretado (~10 FPS).",
     {"relatorio": "docs/native-engine/PILOTO_GOW.md"}),
    ("gow-ps2-automatico", "comparacao_deck_pendente", "pendente", "Port automático e comparação na mesma cena aguardam autorização para o experimento e teste físico no Deck.",
     {"relatorio": "docs/native-engine/PILOTO_GOW.md"}),
)


def registrar(paths) -> int:
    """Materializa uma única vez os fatos documentados, sem duplicá-los."""
    incluidos = 0
    for projeto, tipo, situacao, saida, metadados in REGISTROS:
        existentes = evidencias.listar(paths, projeto)
        if any(e.get("tipo") == tipo and e.get("metadados", {}).get("fonte") == FONTE for e in existentes):
            continue
        evidencias.registrar(paths, projeto, tipo, "registro documental; não executado por este módulo", saida,
                             metadados={"fonte": FONTE, "situacao": situacao, **metadados})
        incluidos += 1
    return incluidos
