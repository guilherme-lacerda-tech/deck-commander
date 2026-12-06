// Ponte Linux/Vulkan: adaptada de compat/Bridge.cpp do PS2Recomp-Fixer (GPL-3), sem as partes específicas do jogo deles.
#include "pcsx2gs_linux.h"
#include "pcsx2gs_host.h"
#include "Config.h"
#include "GS.h"
#include "GS/GS.h"
#include "GS/Renderers/Common/GSRenderer.h"
#include "GS/Renderers/HW/GSTextureCache.h"
#include "common/WindowInfo.h"
#include <algorithm>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <vector>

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
    o.AspectRatio = p->widescreen ? AspectRatioType::R16_9 : AspectRatioType::R4_3;
    if (p->texture_dir && *p->texture_dir) {
        pcsx2gs::SetTextureFolder(p->texture_dir);
        o.LoadTextureReplacements = true;
    }
    EmuConfig.GS = o;
    EmuConfig.CurrentAspectRatio = o.AspectRatio;
    const GSVSyncMode vs = p->vsync == 1u ? GSVSyncMode::FIFO : p->vsync == 2u ? GSVSyncMode::Mailbox : GSVSyncMode::Disabled;
    if (!GSopen(o, GSRendererType::VK, g_regs, vs, false)) {
        std::fprintf(stderr, "[pcsx2-gs] GSopen (Vulkan) falhou\n");
        return 0;
    }
    g_open = true;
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
    if (!GSSaveSnapshotToMemory(iw, ih, false, true, &w, &h, &px) || px.empty()) return 0;
    std::FILE *f = std::fopen(path, "wb"); if (!f) return 0;
    std::fprintf(f, "P6 %u %u 255%c", w, h, 10);
    for (u32 v : px) { const unsigned char c[3] = {static_cast<unsigned char>(v), static_cast<unsigned char>(v >> 8), static_cast<unsigned char>(v >> 16)}; std::fwrite(c, 1, 3, f); }
    std::fclose(f); return 1;
}
