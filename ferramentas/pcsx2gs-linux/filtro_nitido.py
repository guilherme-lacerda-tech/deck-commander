"""Filtro 'original, só que nítido' (meta do dono): mantém brilho e cores do jogo, só contraste local.

Roda depois de filtro_cinema.py no Deck: python3 filtro_nitido.py. Vale na próxima abertura do jogo.
O filtro anterior escurecia 14-18% nas cenas do GoW1 (curva de contraste + vinheta).
Guarda present.glsl.bak-antes-nitido.
"""
import re
import shutil
from pathlib import Path

VALORES = {"CONTRAST": "0.0", "VIBRANCE": "0.0", "BLOOM": "0.10", "VIGNETTE": "0.0"}

p = Path.home() / "native/ext/pcsx2/bin/resources/shaders/vulkan/present.glsl"
t = p.read_text()
novo = t
for nome, valor in VALORES.items():
    novo, n = re.subn(rf"(const float RM_GRADE_{nome} = )[0-9.]+;", rf"\g<1>{valor};", novo)
    assert n == 1, nome
# sombras frias / luzes quentes mudavam as cores originais
novo = re.sub(r"\n    // Gradação de cinema[^\n]*\n    c \*= mix[^\n]*\n", "", novo)
assert "Gradação de cinema" not in novo
# a nitidez escurecia os detalhes nas sombras: só escurece onde já há luz
if "d < 0.0" not in novo:
    alvo = "    return c + d * 0.55;"
    assert novo.count(alvo) == 1, alvo
    novo = novo.replace(alvo, "    if (d < 0.0) d *= smoothstep(0.08, 0.45, rm_luma(c));\n" + alvo)
if novo != t:
    guarda = p.with_name(p.name + ".bak-antes-nitido")
    if not guarda.exists():
        shutil.copy2(p, guarda)
    p.write_text(novo)
print("ok")
