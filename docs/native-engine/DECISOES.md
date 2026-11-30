# Decisões — Native Engine

## D-001 — estado não é porcentagem

Adotados exatamente os estados da diretriz §9. Transições são validadas; `CERTIFICADO` só pode sair do Quality Gate completo. Os quatro projetos do dia entram em `EM_ENGENHARIA`, não como funcionais.

## D-002 — persistência sem banco novo

A fila e o catálogo usam JSON atômico por `dc/arquivo_json.py`, dentro de `state/native/`. Isso preserva a separação física, facilita recuperação após reinício e não modifica subsistemas existentes.

## D-003 — licença antes de reaproveitar

Consulta efetuada em 30/11/2026 diretamente nas fontes abaixo. A tabela descreve licença do repositório, não concede direito sobre dados proprietários ou sobre um jogo.

| Projeto | Fonte conferida | Resultado | Decisão |
|---|---|---|---|
| PS2Recomp | [LICENSE oficial](https://raw.githubusercontent.com/ran-j/PS2Recomp/main/LICENSE) | GPL-3.0 | Pode ser avaliado isoladamente; não copiar/incorporar em componente proprietário sem revisão de copyleft. |
| ps2-native-recomp | [LICENSE oficial](https://raw.githubusercontent.com/exoteric33/ps2-native-recomp/main/LICENSE) | MIT | Preservar aviso de copyright/licença em eventual reutilização. |
| god-of-war-recomp | [LICENSE oficial](https://raw.githubusercontent.com/igormcsouza/god-of-war-recomp/main/LICENSE) | GPL-3.0 | Mesma restrição de copyleft; dados do jogo ficam fora. |
| Shipwright / Ship of Harkinian | [árvore oficial](https://github.com/HarbourMasters/Shipwright) e [ASSETS-LICENSE](https://github.com/HarbourMasters/Shipwright/blob/develop/ASSETS-LICENSE.md) | sem licença geral de código verificável na raiz; assets próprios CC BY-NC 4.0 com permissão adicional limitada a projetos Ship | Não incorporar nem redistribuir código/arte sem confirmação jurídica; build local para o dono continua separado dos assets do jogo. |
| N64Recomp | [LICENSE oficial](https://raw.githubusercontent.com/N64Recomp/N64Recomp/main/LICENSE) | MIT | Aviso deve acompanhar cópias substanciais. |
| RPCS3 | [LICENSE oficial](https://raw.githubusercontent.com/RPCS3/rpcs3/master/LICENSE) | GPL-2.0 | Pesquisa/adaptador isolado; não incorporar sem compatibilidade GPL. |
| shadPS4 | [LICENSE oficial](https://raw.githubusercontent.com/shadps4-emu/shadPS4/main/LICENSE) | GPL-2.0 | Pesquisa/adaptador isolado; não incorporar sem compatibilidade GPL. |

Nenhum dos projetos foi baixado ou executado por esta entrega. Licenças de dependências transitivas continuam exigindo SBOM no Builder.

## D-004 — comparação é funcional além de FPS

O contrato exige mesma cena e métricas de fluidez, stutters, áudio, saves, controles e idioma/dublagem. Não aceitar port rápido que perca a tradução ou a dublagem fornecida pelo disco autorizado do dono.

## D-005 — Remaster compartilha fila, mas não substitui a baseline

O Commander Remaster não abre um laboratório paralelo: usa o catálogo, a fila, os leases, as evidências e o gate do Native Engine. A revisão de origem deixa de ocupar o campo de edição: cada projeto passa a ter `revisao` e uma edição entre Original, Native, Enhanced, Remastered e Ultimate. Variantes são registros separados, ligados à baseline Native. Tarefas de melhoria podem iniciar quando suas dependências técnicas forem concluídas; certificação de Enhanced, Remastered ou Ultimate exige antes uma Native certificada. O cache é por conteúdo+ferramenta+versão+perfil, e não por nome de arquivo.
