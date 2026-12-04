# Commander Remaster — checkpoint de staging em 02/12/2026

## Escopo conferido

O cache em `D:/DeckCommander/native/remaster/gow1/saida-tv/cache.json` foi
auditado em modo somente leitura pelo validador do Native Engine.

- 106 referências de cinemática;
- 55 arquivos MP4 distintos;
- aproximadamente 1,9 GB de artefatos;
- cada arquivo existente, seguro em relação à raiz de staging e com SHA-256
  igual ao declarado no cache.

O cache usa reaproveitamento quando PSS e PSW representam o mesmo conteúdo;
as referências reaproveitadas foram conferidas contra a chave, arquivo e hash
da origem.

## Estado

`STAGING_VALIDADO`, não integrado ao runtime. A variante continua `Enhanced`
em análise: o runtime nativo ainda lê PSS/PSW do disco, e nenhuma cinemática
HD foi instalada no Steam Deck.

## Guardas adicionadas

`dc.native.processamento_video.registrar_arquivo` agora só transforma um
`cache.json` em evidência persistente se cada MP4 informado existir, ficar
dentro do staging, tiver nome seguro, metadados básicos consistentes e hash
correspondente. Isso não executa conversão, não altera vídeos e não altera o
port.

## Próximo passo independente

Derivar a variante Deck (1066×800; H.264 exige dimensões pares) da mestre TV por transcodificação, sem
rodar super-resolução novamente. A integração de reprodução externa continua
bloqueada até haver contrato do runtime, teste diferencial de vídeo/áudio e
baseline Native validada no Deck.
