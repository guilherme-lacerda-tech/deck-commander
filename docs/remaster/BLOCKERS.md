# Bloqueios — Remaster GoW1

| ID | Estado | Causa | Evidência atual | Próximo passo permitido |
|---|---|---|---|---|
| R-B01 | ABERTO | O baseline nativo não possui validação física aprovada de 60 FPS, áudio, controles e estabilidade. | Smoke remoto mediu janelas abaixo de 60 FPS; não é medição MangoHud física. | Trilha separada de desempenho; não declarar o piloto certificado. |
| R-B02 | ABERTO | Não há pipeline comprovado de importação de modelos/rig para o runtime nativo. | Ferramentas WAD existem, mas retorno SMD/OBJ→runtime não foi demonstrado. | Na Fase 3, extrair somente leitura e especificar formato antes de construir parser/importador. |
| R-B03 | ABERTO | Formato e capacidade de reinjeção de áudio isolado não estão provados. | Há extrator WAD comunitário; não há evidência de demux/mux válido para este runtime. | Validar uma amostra sem alterar o disco; se falhar, especificar demuxer/muxer. |
| R-B04 | ABERTO | Captura de referência e medição real exigem a cena reproduzível e Deck físico. | Tailscale disponível, mas ainda não há cena fixa com save/rota validada. | Criar roteiro de cena somente após o pack-piloto existir. |
| R-B05 | ABERTO | O PCSX2 já instalado no Deck depende da sessão gráfica para iniciar. | A execução SSH sem `DISPLAY` falhou no backend Qt/XCB; o Flatpak `net.pcsx2.PCSX2` e seus CSVs de desempenho existem. | Iniciar em sessão gráfica isolada, sem sobrescrever a configuração do usuário, e habilitar dump apenas para a cena de referência. |
| R-B06 | ABERTO | O Flatpak do PCSX2 encerra imediatamente quando iniciado via SSH, mesmo após receber ISO, perfil completo, Gamescope e D-Bus válidos. | 03/12: staging em `~/Emulation` tornou ISO e perfil visíveis; quatro execuções produziram `0` dumps. O perfil/configuração original manteve o mesmo SHA-256. | Iniciar a captura por uma entrada temporária da sessão Steam/Game Mode (não pelo processo SSH) e recolher os dumps do staging; remover a entrada depois. |
