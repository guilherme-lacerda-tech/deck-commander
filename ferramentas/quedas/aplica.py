"""Liga o registro de quedas (quedas.cpp) no motor, na libpcsx2gs e no atalho do GoW1 (no Deck).

Uso: python3 aplica.py <pasta deste arquivo>. Pode rodar de novo; guarda <arquivo>.bak-quedas. Rodar depois do
cutscene-motor/aplica.py.
"""
import shutil
import sys
from pathlib import Path

aqui = Path(sys.argv[1])
home = Path.home() / "native"
motor, lib, pcsx2 = home / "ps2-auto", home / "ext/pcsx2gs/linux", home / "ext/pcsx2/pcsx2/GS"


def grava(arq: Path, novo: str) -> None:
    guarda = arq.with_name(arq.name + ".bak-quedas")
    if not guarda.exists():
        shutil.copy2(arq, guarda)
    arq.write_text(novo)


def troca(arq: Path, marca: str, ancora: str, novo: str) -> None:
    """Troca a âncora (que tem de aparecer uma vez) por `novo`, se `marca` ainda não está no arquivo."""
    t = arq.read_text()
    if marca in t:
        return
    assert t.count(ancora) == 1, f"{arq}: trecho {ancora!r} aparece {t.count(ancora)}x"
    grava(arq, t.replace(ancora, novo))


shutil.copy(aqui / "quedas.cpp", motor / "runtime/src/quedas.cpp")
a = "        runtime/src/cutscene_hd.cpp\n"
troca(motor / "CMakeLists.txt", "runtime/src/quedas.cpp", a, a + "        runtime/src/quedas.cpp\n")

disco = motor / "runtime/src/disc.cpp"
a = "    ::ps2::cutscene::disc_read(sector, count);\n"
troca(disco, "quedas::disco(sector", a, a + "    ::ps2::quedas::disco(sector, count);\n")
a = "namespace ps2::disc {\n"
troca(disco, "namespace ps2::quedas", a, "namespace ps2::quedas { void disco(std::uint32_t, std::uint32_t); }\n" + a)

vu = motor / "runtime/src/vu_live.cpp"
t = vu.read_text()
if "quedas::vu_compilado" not in t:
    i = t.index("new vector programs compiled in")
    i = t.rindex("\n", 0, i) + 1
    t = t[:i] + "            ::ps2::quedas::vu_compilado(static_cast<std::uint32_t>(batch.size()));\n" + t[i:]
    k = t.index("\n", t.index("namespace lb = ::ps2::live;")) + 1  # antes disso há um bloco só de outra plataforma
    grava(vu, t[:k] + "namespace ps2::quedas { void vu_compilado(std::uint32_t); }\n" + t[k:])

gsd = motor / "runtime/src/gs/gsdump.cpp"
a = "    static int (*p_snap)(const char *) = nullptr;\n"
troca(gsd, "(*p_counters)", a, a + "    static void (*p_counters)(std::uint32_t *, std::uint32_t *) = nullptr;\n")
a = '        p_snap = reinterpret_cast<decltype(p_snap)>(dlsym(h, "pgs_snapshot"));\n'
troca(gsd, '"pgs_counters"', a, a + '        p_counters = reinterpret_cast<decltype(p_counters)>(dlsym(h, "pgs_counters"));\n')
a = "        p_vsync(s_priv);\n"
troca(gsd, "quedas::vsync(", a, a + """        {
            std::uint32_t hd = 0, pipelines = 0;
            if (p_counters) p_counters(&hd, &pipelines);
            ::ps2::quedas::vsync(hd, pipelines);
        }
""")
t = gsd.read_text()
if "namespace ps2::quedas" not in t:
    k = t.index("\nnamespace ") + 1
    grava(gsd, t[:k] + "namespace ps2::quedas { void vsync(std::uint32_t, std::uint32_t); }\n" + t[k:])

wrap = lib / "src/pcsx2gs_linux.cpp"
a = 'extern "C" __attribute__((visibility("default"))) void pgs_vsync'
troca(wrap, "pgs_counters", a, """uint32_t g_dc_hd_total = 0, g_dc_pipelines = 0; // contados em GSTextureReplacements.cpp e GSDeviceVK.cpp
extern "C" __attribute__((visibility("default"))) void pgs_counters(uint32_t* hd, uint32_t* pipelines)
{
    *hd = g_dc_hd_total;
    *pipelines = g_dc_pipelines;
}

""" + a)

tex = pcsx2 / "Renderers/HW/GSTextureReplacements.cpp"
a = "\tif ((++s_dc_hits % 25) == 1)\n"
troca(tex, "g_dc_hd_total++", a, "\tg_dc_hd_total++;\n" + a)
a = "void GSTextureReplacements::DCLoadEngineIndex"
troca(tex, "extern u32 g_dc_hd_total", a, "extern u32 g_dc_hd_total;\n" + a)

vk = pcsx2 / "Renderers/Vulkan/GSDeviceVK.cpp"
a = "VkPipeline GSDeviceVK::CreateTFXPipeline(const PipelineSelector& p)\n{\n"
troca(vk, "g_dc_pipelines++", a, "extern u32 g_dc_pipelines;\n" + a + "\tg_dc_pipelines++;\n")

atalho = Path.home() / "Applications/gow1_nativo_2x.sh"
(Path.home() / "native-logs/quedas").mkdir(parents=True, exist_ok=True)
a = "PS2_GS=pcsx2 "
t = atalho.read_text()
if "PS2_QUEDAS=" not in t:
    assert t.count(a) == 1, "atalho: PS2_GS=pcsx2 não encontrado"
    grava(atalho, t.replace(a, a + "PS2_QUEDAS=$HOME/native-logs/quedas/gow1.log "))
print("ok")
