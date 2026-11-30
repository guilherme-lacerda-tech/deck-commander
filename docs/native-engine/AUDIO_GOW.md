# Áudio do God of War — VAG/VPK para WAV

Data de corte: 30/11/2026. O módulo `dc.native.audio_gow` lê VAG/VPK e só cria WAV quando recebe um destino explícito; não altera disco, PAK, VAG, VPK ou runtime.

## Formatos implementados

- **VAGp**: cabeçalho Sony de 48 bytes, big-endian, com tamanho em `0x0c` e taxa em `0x10`; corpo PS-ADPCM mono. A referência de formato descreve o cabeçalho e seus campos em [psx.wiki](https://psx.wiki/formats/vag/).
- **VPK de God of War**: `VPK ` em `0x00`; o parser de referência do [vgmstream](https://github.com/vgmstream/vgmstream/blob/master/src/meta/vpk.c) identifica `channel_size` LE `0x04`, início `0x08`, interleave dobrado `0x0c`, taxa `0x10`, canais `0x14` e loop em `0x7fc`. O fluxo é PS-ADPCM intercalado, não um VPK da Valve.
- **PS-ADPCM**: blocos de 16 bytes, 28 amostras por bloco e os cinco preditores Sony usuais. [A implementação de referência do vgmstream](https://github.com/vgmstream/vgmstream/blob/master/src/coding/psx_decoder.c) foi usada para conferir ordem de nibble, filtros e flags; não foi incorporado código dela.

## Catálogo prudente

`.VPK` é catalogado como música pois a ferramenta pública de God of War descreve o formato como “RAW ADPCM music”. `VA1`–`VA4` e nomes `Pnn…` são fala quando o próprio nome sustenta isso; `.VAG` pequeno vira “efeito provável (tamanho)”, e todo o restante fica “não classificado”. Logo, a classificação não afirma que áudio ambíguo seja fala, música ou efeito.

Os testes em `tests/native/test_audio_gow.py` constroem cabeçalhos, blocos e dados de canais sintéticos no teste. Não usam arquivo do dono.
