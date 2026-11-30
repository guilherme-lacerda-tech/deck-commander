# IA local — comparação em tarefas reais do Native Engine

Gerado por `tools/native/bench_ia_local.py` em 30/11/2026 08:33. Temperatura 0; cada tarefa é uma função com teste escondido.

| Modelo | Acertos | Tempo total | Tempo médio |
|---|---|---|---|
| qwen2.5-coder:7b | 4/8 | 49 s | 6.1 s |
| qwen3-coder:30b | 7/8 | 82 s | 10.2 s |
| qwen2.5:7b | 5/8 | 42 s | 5.3 s |

## Por tarefa

| Modelo | Tarefa | Passou | Tempo |
|---|---|---|---|
| qwen2.5-coder:7b | elf_entry | ✅ | 21.8 s |
| qwen2.5-coder:7b | iso_volume | ✅ | 3.4 s |
| qwen2.5-coder:7b | lows | ❌ | 5.9 s |
| qwen2.5-coder:7b | p99 | ❌ | 1.8 s |
| qwen2.5-coder:7b | stutters | ✅ | 2.7 s |
| qwen2.5-coder:7b | manifesto | ❌ | 5.8 s |
| qwen2.5-coder:7b | serial | ❌ | 3.3 s |
| qwen2.5-coder:7b | mips | ✅ | 4.2 s |
| qwen3-coder:30b | elf_entry | ✅ | 38.3 s |
| qwen3-coder:30b | iso_volume | ✅ | 3.4 s |
| qwen3-coder:30b | lows | ✅ | 8.1 s |
| qwen3-coder:30b | p99 | ✅ | 7.9 s |
| qwen3-coder:30b | stutters | ✅ | 3.3 s |
| qwen3-coder:30b | manifesto | ✅ | 8.6 s |
| qwen3-coder:30b | serial | ❌ | 7.9 s |
| qwen3-coder:30b | mips | ✅ | 4.5 s |
| qwen2.5:7b | elf_entry | ✅ | 16.5 s |
| qwen2.5:7b | iso_volume | ✅ | 3.2 s |
| qwen2.5:7b | lows | ✅ | 3.4 s |
| qwen2.5:7b | p99 | ❌ | 1.9 s |
| qwen2.5:7b | stutters | ✅ | 2.4 s |
| qwen2.5:7b | manifesto | ❌ | 6.4 s |
| qwen2.5:7b | serial | ❌ | 4.9 s |
| qwen2.5:7b | mips | ✅ | 3.6 s |
## Conclusão (30/11, Claude)
- O teste da tarefa `serial` foi validado com uma resposta de referência (passa): os 3 modelos erraram de verdade
  (escape de barra invertida em regex).
- **Papel de cada modelo no laboratório:** `qwen3-coder:30b` = desenvolvedor/revisor de funções (7/8, ~10 s/tarefa);
  `qwen2.5:7b` / `qwen2.5-coder:7b` = tarefas rápidas e triagem de logs (4-5/8, ~5-6 s) — sempre com teste
  automático decidindo, nunca a palavra do modelo.
