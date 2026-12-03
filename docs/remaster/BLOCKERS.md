# Bloqueios — Remaster GoW1

| ID | Estado | Causa | Evidência atual | Próximo passo permitido |
|---|---|---|---|---|
| R-B01 | ABERTO | O baseline nativo não possui validação física aprovada de 60 FPS, áudio, controles e estabilidade. | Smoke remoto mediu janelas abaixo de 60 FPS; não é medição MangoHud física. | Trilha separada de desempenho; não declarar o piloto certificado. |
| R-B02 | ABERTO | Não há pipeline comprovado de importação de modelos/rig para o runtime nativo. | Ferramentas WAD existem, mas retorno SMD/OBJ→runtime não foi demonstrado. | Na Fase 3, extrair somente leitura e especificar formato antes de construir parser/importador. |
| R-B03 | ABERTO | Formato e capacidade de reinjeção de áudio isolado não estão provados. | Há extrator WAD comunitário; não há evidência de demux/mux válido para este runtime. | Validar uma amostra sem alterar o disco; se falhar, especificar demuxer/muxer. |
| R-B04 | ABERTO | Captura de referência e medição real exigem a cena reproduzível e Deck físico. | Tailscale disponível, mas ainda não há cena fixa com save/rota validada. | Criar roteiro de cena somente após o pack-piloto existir. |
| R-B05 | RESOLVIDO | O PCSX2 exigia sessão gráfica. | 03/12: entrada Steam temporária executou `SCUS_973.99` via Game Mode com perfil isolado. | Manter a entrada removida; reutilizar somente se nova captura for necessária. |
| R-B06 | RESOLVIDO | Captura via SSH não era viável. | 03/12: Steam/Game Mode gerou 26 dumps no staging; o perfil original não foi alterado. | Usar somente o fluxo Steam isolado para futuras referências. |
