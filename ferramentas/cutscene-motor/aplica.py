"""Liga as cutscenes HD no motor e na libpcsx2gs (no Deck, em ~/native).

Uso: python3 aplica.py <pasta deste arquivo>. Pode rodar de novo; guarda <arquivo>.bak-cutscene antes de mudar.
"""
import shutil
import sys
from pathlib import Path

aqui = Path(sys.argv[1])
home = Path.home() / "native"
motor, lib, pcsx2 = home / "ps2-auto", home / "ext/pcsx2gs/linux", home / "ext/pcsx2"


def grava(arq: Path, novo: str) -> None:
    guarda = arq.with_name(arq.name + ".bak-cutscene")
    if not guarda.exists():
        shutil.copy2(arq, guarda)
    arq.write_text(novo)


def troca(arq: Path, ancora: str, antes: str = "", depois: str = "") -> None:
    """Insere `antes`/`depois` em volta da âncora (que tem de aparecer uma vez)."""
    t = arq.read_text()
    if (antes + ancora + depois) in t:
        return
    assert t.count(ancora) == 1, f"{arq}: trecho {ancora!r} aparece {t.count(ancora)}x"
    grava(arq, t.replace(ancora, antes + ancora + depois))


shutil.copy(aqui / "cutscene_hd.cpp", motor / "runtime/src/cutscene_hd.cpp")
troca(motor / "CMakeLists.txt", "        runtime/src/ipu/ipu.cpp\n", depois="        runtime/src/cutscene_hd.cpp\n")

disco = motor / "runtime/src/disc.cpp"
troca(disco, "namespace ps2::disc {\n", antes="namespace ps2::cutscene { void disc_read(std::uint32_t, std::uint32_t); }\n")
troca(disco, "bool read(std::uint32_t sector, std::uint32_t count, void *out) {\n    if (!g_reader) return false;\n",
      depois="    ::ps2::cutscene::disc_read(sector, count);\n")

ipu = motor / "runtime/src/ipu/ipu.cpp"
t = ipu.read_text()
if "cutscene::csc" not in t:
    j = t.index("            commit();\n", t.index("    case kCsc:")) + len("            commit();\n")
    t = t[:j] + "            ::ps2::cutscene::csc(1);\n" + t[j:]
    k = t.index("namespace ps2::ipu {")
    grava(ipu, t[:k] + "namespace ps2::cutscene { void csc(std::uint32_t); }\n" + t[k:])

gsd = motor / "runtime/src/gs/gsdump.cpp"
if "p_video" not in gsd.read_text():
    troca(gsd, "    static int (*p_snap)(const char *) = nullptr;\n",
          depois="    static void (*p_video)(const std::uint8_t *, std::uint32_t, std::uint32_t) = nullptr;\n")
    troca(gsd, '        p_snap = reinterpret_cast<decltype(p_snap)>(dlsym(h, "pgs_snapshot"));\n',
          depois='        p_video = reinterpret_cast<decltype(p_video)>(dlsym(h, "pgs_video"));\n')
    troca(gsd, "        p_vsync(s_priv);\n",
          antes="        if (p_video) p_video(::ps2::cutscene::frame(), 1280, 960); // cutscene HD (nullptr = imagem do jogo)\n")
    t = gsd.read_text()
    k = t.index("\nnamespace ") + 1
    grava(gsd, t[:k] + "namespace ps2::cutscene { const std::uint8_t *frame(); }\n" + t[k:])

gsr = pcsx2 / "pcsx2/GS/Renderers/Common/GSRenderer.cpp"
if "DCSetVideoFrame" not in gsr.read_text():
    troca(gsr, "void GSRenderer::VSync(u32 field, bool registers_written, bool idle_frame)\n", antes="""\
// Cutscene HD do motor: enquanto houver quadro, ele é apresentado no lugar da imagem do jogo.
static GSTexture* s_dc_video = nullptr;
static bool s_dc_video_on = false;
void DCSetVideoFrame(const void* rgba, int w, int h)
{
	s_dc_video_on = false;
	if (!rgba || !g_gs_device)
		return;
	if (!s_dc_video)
		s_dc_video = g_gs_device->CreateTexture(w, h, 1, GSTexture::Format::Color);
	s_dc_video_on = s_dc_video && s_dc_video->Update(GSVector4i(0, 0, w, h), rgba, w * 4);
}

""")
    t = gsr.read_text()
    antes = "\t\tGSTexture* current = g_gs_device->GetCurrent();\n\t\tif (current && !blank_frame)"
    assert t.count(antes) == 1, "GSRenderer.cpp: apresentação não encontrada"
    grava(gsr, t.replace(antes, antes.replace("current = ", "current = s_dc_video_on ? s_dc_video : ")))

wrap = lib / "src/pcsx2gs_linux.cpp"
if "pgs_video" not in wrap.read_text():
    troca(wrap, 'extern "C" __attribute__((visibility("default"))) void pgs_vsync', antes="""\
void DCSetVideoFrame(const void* rgba, int w, int h); // GSRenderer.cpp (aplica.py)
extern "C" __attribute__((visibility("default"))) void pgs_video(const uint8_t *rgba, uint32_t w, uint32_t h)
{
    if (g_open) DCSetVideoFrame(rgba, static_cast<int>(w), static_cast<int>(h));
}

""")
print("ok")

# a foto (SaveSnapshotToMemory) tem de ver o mesmo que a tela
t = gsr.read_text()
ancora = "GSTexture* const current = g_gs_device->GetCurrent();"
if ancora in t:
    assert t.count(ancora) == 1, "GSRenderer.cpp: foto não encontrada"
    grava(gsr, t.replace(ancora, "GSTexture* const current = s_dc_video_on ? s_dc_video : g_gs_device->GetCurrent();"))
print("ok foto")
