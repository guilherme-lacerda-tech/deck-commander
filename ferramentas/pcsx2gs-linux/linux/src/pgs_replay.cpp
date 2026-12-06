// Tocador de teste: lê o fluxo raw gravado pelo motor (PS2_GS_DUMP) e manda para a libpcsx2gs numa janela X11.
//   pgs_replay <dump.gsraw> <escala> [vsync_inicio_medida] [vsync_fim]
#include "pcsx2gs_linux.h"
#include <X11/Xlib.h>
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fcntl.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <unistd.h>
int main(int argc, char **argv)
{
    if (argc < 3) { std::fprintf(stderr, "uso: pgs_replay dump.gsraw escala [inicio] [fim]\n"); return 1; }
    const float scale = std::atof(argv[2]);
    const long ini = argc > 3 ? std::atol(argv[3]) : 0, fim = argc > 4 ? std::atol(argv[4]) : -1;
    int fd = open(argv[1], O_RDONLY); struct stat st; fstat(fd, &st);
    const uint8_t *m = static_cast<const uint8_t *>(mmap(nullptr, st.st_size, PROT_READ, MAP_PRIVATE, fd, 0));
    Display *d = XOpenDisplay(nullptr);
    if (!d) { std::fprintf(stderr, "sem DISPLAY\n"); return 1; }
    Window w = XCreateSimpleWindow(d, DefaultRootWindow(d), 0, 0, 1280, 800, 0, 0, 0);
    XStoreName(d, w, "pgs_replay"); XMapWindow(d, w); XFlush(d);
    PgsOpen o{}; o.x11_display = d; o.x11_window = w; o.width = 1280; o.height = 800; o.scale = scale;
    const char *res = std::getenv("PGS_RES"); o.resources = res ? res : "/home/deck/native/ext/pcsx2/bin/resources";
    o.cache = "/home/deck/native/ext/pcsx2gs/cache"; o.vsync = 0; o.widescreen = 0;
    o.texture_dir = std::getenv("PGS_TEX");
    if (!pgs_open(&o)) return 2;
    alignas(16) static uint8_t priv[8192] = {};
    size_t p = 0; long vs = 0; auto t0 = std::chrono::steady_clock::now(); auto tm = t0; long vm = 0;
    while (p < static_cast<size_t>(st.st_size)) {
        const uint8_t id = m[p++];
        if (id == 0) { const uint8_t path = m[p]; uint32_t sz; std::memcpy(&sz, m + p + 1, 4); p += 5;
            static uint8_t *buf = nullptr; static size_t cap = 0;
            if (sz > cap) { std::free(buf); cap = sz * 2; buf = static_cast<uint8_t *>(std::aligned_alloc(64, (cap + 63) & ~size_t(63))); }
            std::memcpy(buf, m + p, sz); pgs_gif(path, buf, sz / 16); p += sz; }
        else if (id == 1) { p += 1; pgs_vsync(priv); ++vs;
            if (vs == ini) { tm = std::chrono::steady_clock::now(); vm = 0; }
            if (vs > ini) ++vm;
            static const char *snap = std::getenv("PGS_SNAP"); static const long step = std::getenv("PGS_SNAP_STEP") ? std::atol(std::getenv("PGS_SNAP_STEP")) : 100; if (snap && vs % step == 0 && vs >= ini) { char fn[256]; std::snprintf(fn, sizeof fn, "%s_%ld.ppm", snap, vs); pgs_snapshot(fn); }
            if (vs % 300 == 0) { auto n = std::chrono::steady_clock::now();
                std::fprintf(stderr, "vsync %ld: %.2f ms/vsync\n", vs, std::chrono::duration<double, std::milli>(n - t0).count() / 300.0); t0 = n; }
            if (fim > 0 && vs >= fim) break; }
        else if (id == 2) { p += 4; }
        else if (id == 3) { std::memcpy(priv, m + p, 8192); p += 8192; }
        else { std::fprintf(stderr, "pacote desconhecido %u em %zu\n", id, p - 1); break; }
    }
    const double s = std::chrono::duration<double>(std::chrono::steady_clock::now() - tm).count();
    std::fprintf(stderr, "MEDIDA escala %.0f: vsyncs %ld..%ld = %.1f FPS medio\n", scale, ini, vs, vm / s);
    pgs_close();
    return 0;
}
