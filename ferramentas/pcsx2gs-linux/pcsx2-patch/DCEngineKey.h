#ifndef DCEngineKey_H
#define DCEngineKey_H

#include <vector>
#include <cstring>
#include <cstdint>
#include <algorithm>
#include "GS/GSLocalMemory.h"

namespace DCEngineKey {

inline u64 ContentKey(const u8* p, size_t n) {
    u64 h = (u64)n * 0x9E3779B97F4A7C15;
    auto mix = [&](u64 v) {
        h ^= v + 0x9E3779B97F4A7C15 + (h << 6) + (h >> 2);
        h *= 0xBF58476D1CE4E5B9;
    };
    size_t step = std::max<size_t>(8, (n / 64) & ~static_cast<size_t>(7));
    for (size_t i = 0; i + 8 <= n; i += step) {
        u64 v;
        std::memcpy(&v, p + i, 8);
        mix(v);
    }
    u64 v = 0;
    std::memcpy(&v, p + n - std::min<size_t>(n, 8), std::min<size_t>(n, 8));
    mix(v);
    return h;
}

inline u64 Mix64(u64 a, u64 b) {
    u64 z = a ^ (b + 0x9E3779B97F4A7C15 + (a << 6) + (a >> 2));
    z = (z ^ (z >> 30)) * 0xBF58476D1CE4E5B9;
    z = (z ^ (z >> 27)) * 0x94D049BB133111EB;
    return z ^ (z >> 31);
}

// Mesma chave do motor nativo (gpu.cpp recover_state_vram_tex_key): textura inteira em ordem linear, no formato original.
inline u64 BaseKey(const GSLocalMemory& mem, const GIFRegTEX0& t, u32 hh_real = 0) {
    const u32 w = 1u << t.TW, h = hh_real ? hh_real : 1u << t.TH;
    if (w > 1024 || h > 1024) return 0;
    const u32 bp = t.TBP0, bw = t.TBW;
    static thread_local std::vector<u8> buf;
    switch (t.PSM) {
        case PSMT8:
        case PSMT8H:
            buf.resize(static_cast<size_t>(w) * h);
            for (u32 y = 0; y < h; ++y)
                for (u32 x = 0; x < w; ++x)
                    buf[static_cast<size_t>(y) * w + x] = static_cast<u8>(t.PSM == PSMT8 ? mem.ReadPixel8(x, y, bp, bw) : mem.ReadPixel8H(x, y, bp, bw));
            break;
        case PSMT4:
        case PSMT4HL:
        case PSMT4HH:
            buf.assign(static_cast<size_t>(w) * h / 2, 0);
            for (u32 y = 0; y < h; ++y)
                for (u32 x = 0; x < w; ++x) {
                    const u32 v = (t.PSM == PSMT4 ? mem.ReadPixel4(x, y, bp, bw) : t.PSM == PSMT4HL ? mem.ReadPixel4HL(x, y, bp, bw) : mem.ReadPixel4HH(x, y, bp, bw)) & 15u;
                    const size_t i = static_cast<size_t>(y) * w + x;
                    buf[i >> 1] |= static_cast<u8>((i & 1) ? (v << 4) : v);
                }
            break;
        case PSMCT32:
        case PSMCT24:
            buf.resize(static_cast<size_t>(w) * h * 4);
            for (u32 y = 0; y < h; ++y)
                for (u32 x = 0; x < w; ++x) {
                    u32 v = t.PSM == PSMCT32 ? mem.ReadPixel32(x, y, bp, bw) : ((mem.ReadPixel24(x, y, bp, bw) & 0x00FFFFFFu) | 0x80000000u);
                    std::memcpy(&buf[(static_cast<size_t>(y) * w + x) * 4], &v, 4);
                }
            break;
        case PSMCT16:
        case PSMCT16S:
            buf.resize(static_cast<size_t>(w) * h * 2);
            for (u32 y = 0; y < h; ++y)
                for (u32 x = 0; x < w; ++x) {
                    const u16 v = static_cast<u16>(t.PSM == PSMCT16 ? mem.ReadPixel16(x, y, bp, bw) : mem.ReadPixel16S(x, y, bp, bw));
                    std::memcpy(&buf[(static_cast<size_t>(y) * w + x) * 2], &v, 2);
                }
            break;
        default:
            return 0;
    }
    const u64 k = ContentKey(buf.data(), buf.size());
    return k ? k : 1;
}

inline u64 ClutHash(const u32* clut, u32 cpsm, u32 count) {
    u64 h = 0xcbf29ce484222325;
    for (u32 k = 0; k < count; ++k) {
        u32 c = clut[k];
        u32 e = 0;
        if (cpsm == 0) e = c;
        else if (cpsm == 1) e = c & 0x00FFFFFF;
        else e = ((c >> 3) & 0x1F) | (((c >> 11) & 0x1F) << 5) | (((c >> 19) & 0x1F) << 10) | ((c & 0xFF000000) ? 0x8000 : 0);
        h ^= e;
        h *= 0x100000001b3;
    }
    return h;
}

inline u64 PalKey(u64 base, const u32* clut, const GIFRegTEX0& t) {
    if (base == 0 || base == 1 || clut == nullptr) return base;
    bool eight = t.PSM == PSMT8 || t.PSM == PSMT8H;
    bool four = t.PSM == PSMT4 || t.PSM == PSMT4HL || t.PSM == PSMT4HH;
    if (!eight && !four) return base;
    u64 c = Mix64(base, ClutHash(clut, t.CPSM, eight ? 256 : 16));
    return (c == 0 || c == 1) ? base : c;
}


// Conferência: FNV-1a 64 dos bytes RGBA da textura inteira, como o PNG original do pacote (alfa PS2: >=128 vira 255, senão x2).
// Falso = formato que não dá para conferir (paleta de 16 bits, cores diretas que não são 32 bits).
inline bool RgbaHash(const GSLocalMemory& mem, const GIFRegTEX0& t, const u32* clut, u64& out, u32 hh_real = 0) {
    const u32 w = 1u << t.TW, hh = hh_real ? hh_real : 1u << t.TH;
    const bool pal = t.PSM == PSMT8 || t.PSM == PSMT8H || t.PSM == PSMT4 || t.PSM == PSMT4HL || t.PSM == PSMT4HH;
    if (pal && (!clut || t.CPSM != 0)) return false;
    if (!pal && t.PSM != PSMCT32) return false;
    const u32 bp = t.TBP0, bw = t.TBW;
    u64 h = 0xcbf29ce484222325ull;
    for (u32 y = 0; y < hh; ++y)
        for (u32 x = 0; x < w; ++x) {
            u32 c;
            switch (t.PSM) {
                case PSMT8: c = clut[mem.ReadPixel8(x, y, bp, bw) & 255u]; break;
                case PSMT8H: c = clut[mem.ReadPixel8H(x, y, bp, bw) & 255u]; break;
                case PSMT4: c = clut[mem.ReadPixel4(x, y, bp, bw) & 15u]; break;
                case PSMT4HL: c = clut[mem.ReadPixel4HL(x, y, bp, bw) & 15u]; break;
                case PSMT4HH: c = clut[mem.ReadPixel4HH(x, y, bp, bw) & 15u]; break;
                default: c = mem.ReadPixel32(x, y, bp, bw); break;
            }
            const u32 a = c >> 24;
            const u8 px[4] = {static_cast<u8>(c), static_cast<u8>(c >> 8), static_cast<u8>(c >> 16), static_cast<u8>(a >= 128u ? 255u : a * 2u)};
            for (u8 b : px) { h ^= b; h *= 0x100000001b3ull; }
        }
    out = h;
    return true;
}

} // namespace DCEngineKey

#endif // DCEngineKey_H
