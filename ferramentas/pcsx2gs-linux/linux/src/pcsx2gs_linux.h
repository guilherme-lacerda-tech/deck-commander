// GS de placa do PCSX2 (GPL-3) como biblioteca do ps2-native-recomp no Linux/Vulkan. Interface C mínima.
// Todas as chamadas da mesma thread (a thread do GS do motor).
#pragma once
#include <stdint.h>
#ifdef __cplusplus
extern "C" {
#endif
typedef struct PgsOpen {
    void *x11_display;        // Display* (Xlib) ou NULL com wl_display
    unsigned long x11_window; // Window (Xlib)
    void *wl_display;         // wl_display* (Wayland) ou NULL
    void *wl_surface;         // wl_surface*
    uint32_t width, height;   // tamanho da janela
    float scale;              // 1 = nativo, 2 = 2x...
    const char *resources;    // pasta com shaders/ do PCSX2 (bin/resources)
    const char *cache;        // cache de shaders
    const char *texture_dir;  // pasta com replacements/ (texturas HD no formato do PCSX2) ou NULL
    uint32_t vsync;           // 0 = sem espera, 1 = FIFO, 2 = mailbox
    uint32_t widescreen;      // 1 = 16:9, 0 = 4:3
} PgsOpen;
int pgs_open(const PgsOpen *p);
void pgs_close(void);
void pgs_gif(uint32_t path, const uint8_t *data, uint32_t qwc); // pacotes GIF inteiros (qwords)
void pgs_vsync(const uint8_t *priv8k);                           // registradores privilegiados (8 KB, layout do PS2)
void pgs_read_fifo(uint8_t *dst, uint32_t qwc);
void pgs_set_scale(float scale);
int pgs_snapshot(const char *ppm_path); // foto do quadro na resolução interna (PPM)
#ifdef __cplusplus
}
#endif
