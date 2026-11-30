# Desenho — vídeo HD externo no port comunitário de God of War

Este é um desenho de integração, não uma implementação, build ou alteração em `~/native/gow-comunidade`.

## Pontos confirmados por leitura do runtime

Na revisão lida em 30/11, `src/gow_overrides.cpp` preserva o caminho MPEG/IPU do jogo e instala wrappers específicos da revisão `SCUS_973.99`:

- `gowMovieOverrideLoad` envolve a carga de filme em `0x00188CA0`; hoje ele só troca o **nome** solicitado por `GOW_MOVIE_OVERRIDE` e continua chamando a rotina original.
- `gowMovieStreamService` envolve `0x00188B80`, avança o scheduler para o relógio de host e chama o serviço original. O próprio comentário registra que, sem isso, vídeo e som caíam para cerca de 0,72× da velocidade real.
- `gowMovieVideoRingWrite` (`0x0018A788`) e `gowMovieNodata` (`0x0018AAA8`) normalizam o anel de vídeo cujo descritor começa em `*0x304F20`; `+0xe8/+0xec/+0xf0` são base, tamanho e ponteiro de escrita. O comentário documenta um defeito já observado: no wrap errado o vídeo congela enquanto o som continua.
- `gowIpuInit` substitui `sceIpuInit` em `0x00279600`; portanto o MPEG/IPU ainda é o caminho que produz os pixels de PSS/PSW do disco.

## Proposta incremental

1. No carregamento de `0x188CA0`, procurar um manifesto local assinado por hash do PSS/PSW original e uma variante externa correspondente. Falta, hash divergente, perfil incompatível ou decodificador indisponível devem cair imediatamente no caminho atual do disco.
2. Manter a máquina de estados, leitura e áudio original do filme; iniciar um decodificador host de MP4/H.264 somente para **vídeo**. O decodificador deve publicar quadros com PTS, nunca “um quadro por poll”.
3. No ponto que hoje entrega quadros ao IPU/anel, compor o quadro externo na apresentação do runtime. Não fingir que H.264 é fluxo MPEG para o IPU: isso exigiria emular metadados e buffers de uma forma muito mais frágil.
4. Usar o relógio de áudio original/PSS como mestre. O vídeo externo espera ou descarta quadros contra esse relógio; em atraso sustentado, desliga a variante HD e registra evidência, em vez de atrasar diálogo, input ou estado da campanha.
5. Só depois de testes diferenciais por filme permitir a variante `Enhanced`; Native continua lendo exatamente o disco e permanece instalável separadamente.

## Riscos e gates

- A saída atual do processamento é vídeo H.264 sem integração e não comprova que áudio, legenda, duração ou busca funcionem no jogo.
- Algumas legendas podem estar queimadas no PSS; outras podem depender de eventos do jogo. Cada filme precisa comparar quadro, PTS, trilha e idioma antes de substituir qualquer apresentação.
- O anel e a máquina de estados já tiveram problema de fim de buffer. Uma troca deve preservar `loaded → playing → idle`, rewind/skip, checkpoint e retorno ao menu.
- Dublagem do disco do dono não pode ser trocada nem reamostrada silenciosamente. O áudio original deve permanecer referência; faixas externas só entram com proveniência, idioma e sincronismo medidos.
- Não há código, biblioteca nova, compilação, arquivo de vídeo copiado ou alteração no port por este documento.
