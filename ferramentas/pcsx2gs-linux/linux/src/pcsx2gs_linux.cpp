// Ponte Linux/Vulkan: adaptada de compat/Bridge.cpp do PS2Recomp-Fixer (GPL-3), sem as partes específicas do jogo deles.
#include "pcsx2gs_linux.h"
#include "pcsx2gs_host.h"
#include "Config.h"
#include "GS.h"
#include "GS/GS.h"
#include "GS/Renderers/Common/GSRenderer.h"
#include "GS/Renderers/HW/GSTextureCache.h"
#include "GS/Renderers/HW/GSTextureReplacements.h"
#include "common/WindowInfo.h"
#include <algorithm>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <vector>


#include <fstream>
#include <string>
// Correções do PCSX2 por jogo (bin/resources/GameIndex.yaml, seção gsHWFixes do serial): as mesmas que o PCSX2 aplica.
static void apply_gamedb(Pcsx2Config::GSOptions &o, const std::string &resources, const std::string &serial)
{
    if (serial.empty()) return;
    std::ifstream f(resources + "/GameIndex.yaml");
    if (!f) { std::fprintf(stderr, "[pcsx2-gs] GameIndex.yaml não encontrado\n"); return; }
    std::string line; bool in_game = false, in_fix = false; int n = 0;
    while (std::getline(f, line)) {
        if (!line.empty() && line[0] != ' ' && line[0] != '#') {
            if (in_game) break;
            in_game = line.rfind(serial + ":", 0) == 0;
            continue;
        }
        if (!in_game) continue;
        if (line.rfind("  gsHWFixes:", 0) == 0) { in_fix = true; continue; }
        if (line.size() > 2 && line[2] != ' ') in_fix = false;
        if (!in_fix) continue;
        const auto c = line.find(':'); if (c == std::string::npos) continue;
        std::string key = line.substr(0, c); key.erase(0, key.find_first_not_of(' '));
        const int v = std::atoi(line.c_str() + c + 1);
        bool ok = true;
        if (key == "autoFlush") o.UserHacks_AutoFlush = static_cast<GSHWAutoFlushLevel>(v);
        else if (key == "halfPixelOffset") o.UserHacks_HalfPixelOffset = static_cast<GSHalfPixelOffset>(v);
        else if (key == "nativeScaling") o.UserHacks_NativeScaling = static_cast<GSNativeScaling>(v);
        else if (key == "roundSprite") o.UserHacks_RoundSprite = static_cast<s8>(v);
        else if (key == "alignSprite") o.UserHacks_AlignSpriteX = v > 0;
        else if (key == "mergeSprite") o.UserHacks_MergePPSprite = v > 0;
        else if (key == "forceEvenSpritePosition") o.UserHacks_ForceEvenSpritePosition = v > 0;
        else if (key == "bilinearUpscale") o.UserHacks_BilinearHack = static_cast<GSBilinearDirtyMode>(v);
        else if (key == "nativePaletteDraw") o.UserHacks_NativePaletteDraw = v > 0;
        else if (key == "textureInsideRT") o.UserHacks_TextureInsideRt = static_cast<GSTextureInRtMode>(v);
        else if (key == "accurateAlphaTest") o.HWAccurateAlphaTest = v > 0;
        else if (key == "cpuFramebufferConversion") o.UserHacks_CPUFBConversion = v > 0;
        else if (key == "preloadFrameData") o.PreloadFrameWithGSData = v > 0;
        else if (key == "disablePartialInvalidation") o.UserHacks_DisablePartialInvalidation = v > 0;
        else if (key == "estimateTextureRegion") o.UserHacks_EstimateTextureRegion = v > 0;
        else if (key == "PCRTCOffsets") o.PCRTCOffsets = v > 0;
        else if (key == "PCRTCOverscan") o.PCRTCOverscan = v > 0;
        else if (key == "mipmap") o.HWMipmap = v > 0;
        else if (key == "cpuCLUTRender") o.UserHacks_CPUCLUTRender = v;
        else if (key == "cpuSpriteRenderBW") o.UserHacks_CPUSpriteRenderBW = v;
        else if (key == "cpuSpriteRenderLevel") o.UserHacks_CPUSpriteRenderLevel = v;
        else if (key == "gpuTargetCLUT") o.UserHacks_GPUTargetCLUTMode = static_cast<GSGPUTargetCLUTMode>(v);
        else if (key == "rewriteLargeSTCoords") o.UserHacks_RewriteLargeSTCoords = v > 0;
        else if (key == "recommendedBlendingLevel" || key == "minimumBlendingLevel") {
            if (v > static_cast<int>(o.AccurateBlendingUnit)) o.AccurateBlendingUnit = static_cast<AccBlendLevel>(v);
        } else if (key == "maximumBlendingLevel") {
            if (v < static_cast<int>(o.AccurateBlendingUnit)) o.AccurateBlendingUnit = static_cast<AccBlendLevel>(v);
        } else ok = false;
        std::fprintf(stderr, "[pcsx2-gs] GameIndex %s: %s = %d%s\n", serial.c_str(), key.c_str(), v, ok ? "" : " (ignorado)");
        n += ok;
    }
    std::fprintf(stderr, "[pcsx2-gs] GameIndex %s: %d correções aplicadas\n", serial.c_str(), n);
}

extern Pcsx2Config EmuConfig;
namespace {
alignas(16) u8 g_regs[0x2000] = {};
bool g_open = false;
WindowInfo g_window;
}

extern "C" __attribute__((visibility("default"))) int pgs_open(const PgsOpen *p)
{
    if (g_open) return 1;
    if (!p) return 0;
    g_window = {};
    if (p->wl_display && p->wl_surface) {
        g_window.type = WindowInfo::Type::Wayland;
        g_window.display_connection = p->wl_display;
        g_window.window_handle = p->wl_surface;
    } else {
        g_window.type = WindowInfo::Type::X11;
        g_window.display_connection = p->x11_display;
        g_window.window_handle = reinterpret_cast<void *>(p->x11_window);
    }
    g_window.surface_width = std::max(1u, p->width);
    g_window.surface_height = std::max(1u, p->height);
    pcsx2gs::SetRenderWindow(g_window);
    pcsx2gs::SetFolders(p->resources ? p->resources : "", p->cache ? p->cache : "");
    pcsx2gs::SetVerticalFrequency(59.94);

    Pcsx2Config::GSOptions o;
    o.Renderer = GSRendererType::VK;
    o.UpscaleMultiplier = std::max(1.0f, p->scale);
    // A imagem preenche a tela inteira (Deck 1280x800): PS2_PCSX2GS_ASPECT=fit mantém a proporção com faixas pretas.
    const char *asp = std::getenv("PS2_PCSX2GS_ASPECT");
    o.AspectRatio = (asp && std::strcmp(asp, "fit") == 0) ? (p->widescreen ? AspectRatioType::R16_9 : AspectRatioType::R4_3) : AspectRatioType::Stretch;
    { const char *sr = std::getenv("PS2_PCSX2GS_SERIAL"); apply_gamedb(o, p->resources ? p->resources : "", sr ? sr : ""); }
    if (p->texture_dir && *p->texture_dir) {
        pcsx2gs::SetTextureFolder(p->texture_dir);
        o.LoadTextureReplacements = true;
        // PS2_PCSX2GS_TEX_ASYNC=1 volta a carregar em segundo plano (padrão do PCSX2).
        { const char* a = std::getenv("PS2_PCSX2GS_TEX_ASYNC"); o.LoadTextureReplacementsAsync = a && *a == '1'; }
    }
    // Acima de 1x a última coluna dos vídeos pega lixo da memória de vídeo (risco colorido na borda direita das cutscenes):
    // corta 1 pixel nativo da direita. PS2_PCSX2GS_CORTE_DIR=0 desliga.
    if (o.UpscaleMultiplier > 1.0f) {
        const char* c = std::getenv("PS2_PCSX2GS_CORTE_DIR");
        o.Crop[2] = c && *c ? std::atoi(c) : 1;
    }
    // Depuração: PS2_PCSX2GS_DUMPDRAW=<quadro> salva cada desenho desse quadro (textura, alvo, info) em PS2_PCSX2GS_DUMPDIR.
    if (const char* dd = std::getenv("PS2_PCSX2GS_DUMPDRAW")) {
        o.DumpGSData = true; o.SaveRT = true; o.SaveTexture = true; o.SaveInfo = true;
        o.SaveFrameStart = std::atoi(dd); o.SaveFrameCount = 1; o.SaveDrawStart = 0; o.SaveDrawCount = -1;
        const char* dir = std::getenv("PS2_PCSX2GS_DUMPDIR"); o.HWDumpDirectory = dir ? dir : "/tmp/gsdraw";
    }
    // Visual de remaster (PS2_PCSX2GS_REMASTER=1): nitidez adaptativa (CAS do PCSX2), bordas suaves (FXAA) e a correção de cor
    // do filtro antigo do motor (shader de tela ps_remaster). Ajustes: PS2_PCSX2GS_CAS=<0-100>, PS2_PCSX2GS_FXAA=0/1, PS2_PCSX2GS_COR=0/1.
    if (const char* rm = std::getenv("PS2_PCSX2GS_REMASTER"); rm && *rm == '1') {
        auto num = [](const char* k, int d) { const char* v = std::getenv(k); return v && *v ? std::atoi(v) : d; };
        const int cas = num("PS2_PCSX2GS_CAS", 40);
        if (cas > 0) { o.CASMode = GSCASMode::SharpenOnly; o.CAS_Sharpness = static_cast<u8>(std::min(cas, 100)); }
        o.FXAA = num("PS2_PCSX2GS_FXAA", 1) != 0;
        if (num("PS2_PCSX2GS_COR", 1) != 0) o.TVShader = 8;
    }
    EmuConfig.GS = o;
    EmuConfig.CurrentAspectRatio = o.AspectRatio;
    const GSVSyncMode vs = p->vsync == 1u ? GSVSyncMode::FIFO : p->vsync == 2u ? GSVSyncMode::Mailbox : GSVSyncMode::Disabled;
    if (!GSopen(o, GSRendererType::VK, g_regs, vs, false)) {
        std::fprintf(stderr, "[pcsx2-gs] GSopen (Vulkan) falhou\n");
        return 0;
    }
    g_open = true;
    if (p->texture_dir && *p->texture_dir) GSTextureReplacements::DCLoadEngineIndex(p->texture_dir);
    static bool exit_reg = false;
    if (!exit_reg) {
        exit_reg = true;
        std::atexit([] { (void)g_gs_renderer.release(); (void)g_texture_cache.release(); (void)g_gs_device.release(); });
    }
    int w = 0, h = 0;
    GSgetInternalResolution(&w, &h);
    std::fprintf(stderr, "[pcsx2-gs] Vulkan, escala %.0f (%dx%d), janela %ux%u\n", o.UpscaleMultiplier, w, h,
                 g_window.surface_width, g_window.surface_height);
    return 1;
}

extern "C" __attribute__((visibility("default"))) void pgs_close(void)
{
    if (!g_open) return;
    GSclose();
    g_open = false;
}

extern "C" __attribute__((visibility("default"))) void pgs_gif(uint32_t, const uint8_t *data, uint32_t qwc)
{
    if (g_open && data && qwc) GSgifTransfer(data, qwc);
}

extern "C" __attribute__((visibility("default"))) void pgs_vsync(const uint8_t *priv8k)
{
    if (!g_open || !priv8k) return;
    std::memcpy(g_regs, priv8k, sizeof(g_regs));
    const u64 csr = *reinterpret_cast<const u64 *>(g_regs + 0x1000);
    GSvsync((csr & 0x2000u) ? 0u : 1u, true);
    // Depuração: PS2_PCSX2GS_MEMDUMP=<vsync> grava a memória de vídeo do PS2 (4 MB) em PS2_PCSX2GS_MEMDUMP_ARQ.
    static long vs = 0; static const char* md = std::getenv("PS2_PCSX2GS_MEMDUMP");
    if (md && ++vs == std::atol(md) && g_gs_renderer) {
        const char* arq = std::getenv("PS2_PCSX2GS_MEMDUMP_ARQ");
        if (std::FILE* f = std::fopen(arq ? arq : "/tmp/gsmem.bin", "wb")) { std::fwrite(g_gs_renderer->m_mem.vm8(), 1, 4u << 20, f); std::fclose(f); }
    }
}

extern "C" __attribute__((visibility("default"))) void pgs_read_fifo(uint8_t *dst, uint32_t qwc)
{
    if (g_open && dst && qwc) GSInitAndReadFIFO(dst, qwc);
}

extern "C" __attribute__((visibility("default"))) void pgs_set_scale(float scale)
{
    if (!g_open) return;
    Pcsx2Config::GSOptions o = GSConfig;
    o.UpscaleMultiplier = std::max(1.0f, scale);
    GSUpdateConfig(o);
}

extern "C" __attribute__((visibility("default"))) int pgs_snapshot(const char *path)
{
    if (!g_open || !path) return 0;
    u32 w = 0, h = 0; std::vector<u32> px;
    int iw = 0, ih = 0; GSgetInternalResolution(&iw, &ih);
    if (!GSSaveSnapshotToMemory(g_window.surface_width, g_window.surface_height, true, false, &w, &h, &px) || px.empty()) return 0;
    std::FILE *f = std::fopen(path, "wb"); if (!f) return 0;
    std::fprintf(f, "P6 %u %u 255%c", w, h, 10);
    for (u32 v : px) { const unsigned char c[3] = {static_cast<unsigned char>(v), static_cast<unsigned char>(v >> 8), static_cast<unsigned char>(v >> 16)}; std::fwrite(c, 1, 3, f); }
    std::fclose(f); return 1;
}
