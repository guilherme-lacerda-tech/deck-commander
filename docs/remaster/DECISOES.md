# Decisões — Remaster GoW1

## R-001 — Base de desempenho não é entrega

**Data:** 03/12/2026
**Decisão:** o build nativo medido anteriormente, abaixo de 60 FPS, permanece
`EXPERIMENTAL/REPROVADO` para certificação. Ele não será apresentado como
entrega, nem receberá o rótulo "pronto".

**Motivo:** o requisito de 60 FPS sustentados no Steam Deck não tem evidência
aprovada. A missão de remaster não altera o executável e não pode esconder essa
pendência.

## R-002 — Processamento fora do Deck; validação no Deck

O Acer Nitro V15 processará ativos localmente com ferramentas gratuitas. O
Steam Deck executará somente o port/pack e as medições físicas. Isso evita usar
os 16 GB compartilhados do Deck para inferência e preserva performance do alvo.

## R-003 — Pack PCSX2 como contrato inicial

Os nomes/hash e a disposição PCSX2 são preservados porque o port candidato os
aceita. Qualquer formato novo exigirá justificativa, adaptador, rollback e
medição antes de substituir esse contrato.

## R-004 — Pipeline próprio, modelos verificáveis

O pipeline será Python local, não um projeto GUI opaco. Real-ESRGAN é o modelo
base; pesos de licença/proveniência incerta (4x-UltraSharp, 4xHDCube e coleções
NMKD sem identificação individual) não entram no piloto.
