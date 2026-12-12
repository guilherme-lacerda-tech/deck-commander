"""PS2_GS=pcsx2: o motor deixa de repetir o trabalho do GS (cópia de textura na VRAM própria e vértices que não desenha).

Rodar no Deck: python3 aplica.py. PS2_PCSX2GS_ESPELHO=1 volta ao comportamento antigo. Guarda gs.cpp.bak-antes-enxuto.
"""
import shutil
from pathlib import Path

arq = Path.home() / "native/ps2-auto/runtime/src/gs/gs.cpp"
t = arq.read_text()
if "g_pcsx2_lean" not in t:
    shutil.copy2(arq, arq.with_name("gs.cpp.bak-antes-enxuto"))

    def troca(a: str, b: str) -> None:
        global t
        assert t.count(a) == 1, f"trecho {a!r} aparece {t.count(a)}x"
        t = t.replace(a, b)

    a = "static const bool g_pcsx2_draws = ::ps2::pcsx2be::on();\n"
    troca(a, a + '// quem desenha é o PCSX2: a cópia própria da VRAM e os vértices só gastariam a thread do GS\n'
                 'static const bool g_pcsx2_lean = g_pcsx2_draws && !std::getenv("PS2_PCSX2GS_ESPELHO");\n')
    a = "    if (gpu_on() && (g_state.trxdir & 3u) == 0) gpu::image_data(data, bytes);\n#endif\n"
    troca(a, a + "    if (g_pcsx2_lean) return;\n")
    a = "        const std::uint32_t r = static_cast<std::uint32_t>(regs >> (reg * 4)) & 0xFu;\n        if (gsseq()) [[unlikely]] write_packed_generic(r, q);\n"
    troca(a, "        const std::uint32_t r = static_cast<std::uint32_t>(regs >> (reg * 4)) & 0xFu;\n"
             "        if (g_pcsx2_lean && r != 0xEu) { if (++reg >= nreg) reg = 0; continue; } // só A+D (SIGNAL, FINISH, TRXDIR...)\n"
             "        if (gsseq()) [[unlikely]] write_packed_generic(r, q);\n")
    arq.write_text(t)
print("ok")
