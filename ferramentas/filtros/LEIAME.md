# Filtro "remaster" da imagem final (cor, contraste, brilho, vinheta)

`remaster.wgsl` = o filtro de tela do motor (`runtime/src/gs/gpu/blit.wgsl`) + a função `grade()` no fim:
brilho em volta das luzes (bloom), contraste em curva S, cor mais viva (vibrance) e vinheta leve.
Rascunho da função pela IA local (qwen2.5-coder 7B), corrigido. Ajuste fino nas constantes `GRADE_*` no fim do arquivo.

Ligar: copiar para `~/native/ps2-auto/` e rodar o port com `PS2_BLIT_SHADER=remaster.wgsl` (os atalhos dos 3 ports já usam).
Custo medido no Deck (06/12/2026, 1x): GoW1, GoW2 e DMC3 seguem 60,0 FPS com HD completo + filtro.
Se o motor mudar `blit.wgsl`, refazer: copiar o novo `blit.wgsl`, colar `grade()` e trocar os dois `return` do `fs` por `grade(..., in.uv)`.
