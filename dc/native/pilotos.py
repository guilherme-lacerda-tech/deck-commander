"""Fatos confirmados dos pilotos, transcritos dos relatórios do laboratório.

Não há execução nesta camada: ela só inicializa o registro persistente com as
evidências já produzidas no WSL. Leituras posteriores são idempotentes.
"""
from __future__ import annotations

from . import evidencias, processamento_video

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
    ("gow-ps2-comunidade", "compatibilidade_hash_executavel", "bloqueio", "O SCUS_973.99 do disco dublado tem SHA-256 902c543e…; o port comunitário só declara suporte a ec9397d2…. A dublagem alterou o executável e a recompilação segue em teste, sem compatibilidade confirmada.",
     {"relatorio": "docs/native-engine/PILOTO_GOW.md", "elf": "SCUS_973.99", "sha256_disco_prefixo": "902c543e", "sha256_port_suportado_prefixo": "ec9397d2", "resultado": "pendente"}),
    ("gow-ps2-comunidade", "iso_dublado_alinhado", "comprovado", "O ISO dublado foi alinhado em cópia de trabalho; o original permanece intocado.",
     {"relatorio": "docs/native-engine/PILOTO_GOW.md", "dublagem": "a confirmar em execução", "original": "intocado"}),
    ("gow-ps2-comunidade", "captura_vu1_iop", "bloqueio", "Captura de microprogramas VU1 e módulos IRX bloqueada pela permissão automática; sem ela o VU1 é interpretado (~10 FPS).",
     {"relatorio": "docs/native-engine/PILOTO_GOW.md"}),
    ("gow-ps2-automatico", "comparacao_deck_pendente", "pendente", "Port automático e comparação na mesma cena aguardam autorização para o experimento e teste físico no Deck.",
     {"relatorio": "docs/native-engine/PILOTO_GOW.md"}),
    ("gow-ps2-vnnc1", "compatibilidade_texto", "comprovado", "O .text do SCUS_973.99 dublado coincide com o perfil do gow-native-pc v0.6.1; a diferença de hashes integrais está nos dados do disco.",
     {"relatorio": "docs/native-engine/GOW_CANDIDATO_VNNC1_2026-12-02.md", "text_sha1": "8c6e61a95e84e88b01a0cea25b3824cf6b2cbe00", "versao": "v0.6.1"}),
    ("gow-ps2-vnnc1", "build_linux_wsl", "bloqueio", "O preflight passou, mas o launcher Linux não configura sem Qt6 >= 6.5 no WSL. Não foram instaladas dependências nem gerado jogo.",
     {"relatorio": "docs/native-engine/GOW_CANDIDATO_VNNC1_2026-12-02.md", "bloqueio": "Qt6 ausente"}),
)

# Snapshot lido do cache real em D:\DeckCommander\native\remaster\gow1\saida-tv
# em 30/11. Os valores vêm do processador e não equivalem a integração ou validação no Deck.
CACHE_CINEMATICAS_GOW = {
    "A01MP01.PSS": {"chave": "4e933f11b72ae37a5882cee0dff99047b49faf0488fd82b185d096f4dc7c162e|realesr-general-x4v3.pth|v1|tv", "quadros": 804, "segundos": 125.9, "fps_processamento": 6.39, "entrada": "640x480", "saida": "1440x1080", "sha256_saida": "c58fab5fcd31fdf2bcd530e9cb61b737bc8b24691170efc542728983af0f0561"},
    "A01MP01.PSW": {"chave": "4e933f11b72ae37a5882cee0dff99047b49faf0488fd82b185d096f4dc7c162e|realesr-general-x4v3.pth|v1|tv", "quadros": 804, "segundos": 124.0, "fps_processamento": 6.49, "entrada": "640x480", "saida": "1440x1080", "sha256_saida": "c58fab5fcd31fdf2bcd530e9cb61b737bc8b24691170efc542728983af0f0561"},
    "A01MP02.PSS": {"chave": "63de8ff0c894fcb4085da1e0c0ce6d30d06b860c83fe22f7e85f49a2797ecb21|realesr-general-x4v3.pth|v1|tv", "quadros": 998, "segundos": 154.0, "fps_processamento": 6.48, "entrada": "640x480", "saida": "1440x1080", "sha256_saida": "acd4ffeb1b7fed5962b656a56b32f1944835a50b8049a9cd2ad3e6e41d1720b7"},
}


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
    processamento_video.registrar(paths, CACHE_CINEMATICAS_GOW)
    return incluidos
