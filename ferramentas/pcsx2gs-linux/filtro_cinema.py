"""Filtro 'cinema' no ps_remaster: contraste local (volume) + sombras frias/luzes quentes. Guarda present.glsl.bak-antes-cinema."""
import shutil
from pathlib import Path

p = Path.home() / "native/ext/pcsx2/bin/resources/shaders/vulkan/present.glsl"
t = p.read_text()
if "rm_clarity" not in t:
    shutil.copy2(p, p.with_name(p.name + ".bak-antes-cinema"))

    def troca(a, b):
        global t
        assert t.count(a) == 1, a
        t = t.replace(a, b)

    troca("vec3 rm_grade(vec3 c_in, vec2 uv) {", """// contraste local: realça o volume (relevo de pedra, músculo) comparando com a vizinhança
vec3 rm_clarity(vec3 c, vec2 uv, vec2 r) {
    vec2 lo = min(u_source_rect.xy, u_source_rect.zw) + 0.5 / u_source_size;
    vec2 hi = max(u_source_rect.xy, u_source_rect.zw) - 0.5 / u_source_size;
    float sum = 0.0;
    for (int k = 0; k < 8; k++) {
        float angle = float(k) * RM_PI / 4.0;
        sum += rm_luma(sample_c(clamp(uv + vec2(cos(angle), sin(angle)) * r, lo, hi)).rgb);
    }
    float d = clamp(rm_luma(c) - sum / 8.0, -0.15, 0.15);
    return c + d * 0.55;
}

vec3 rm_grade(vec3 c_in, vec2 uv) {""")
    troca("vec3 c = c_in + bloom * RM_GRADE_BLOOM;", "vec3 c = rm_clarity(c_in, uv, px * 5.0) + bloom * RM_GRADE_BLOOM;")
    troca("    // Vignette\n", """    // Gradação de cinema: sombras frias, luzes quentes
    c *= mix(vec3(0.93, 1.00, 1.09), vec3(1.07, 1.01, 0.92), smoothstep(0.05, 0.75, rm_luma(c)));

    // Vignette
""")
    troca("RM_GRADE_VIBRANCE = 0.40;", "RM_GRADE_VIBRANCE = 0.25;")
    p.write_text(t)
print("ok")
