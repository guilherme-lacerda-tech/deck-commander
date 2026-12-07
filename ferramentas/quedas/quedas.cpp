// Registro de quedas de quadro, leve e sempre ligado: PS2_QUEDAS=<arquivo> acrescenta uma linha por trecho que travou.
// Quem lê: dc/quedas.py (traduz o setor do disco para o nome da fase).
#include <cstdint>
#if !defined(__linux__)
namespace ps2::quedas {
void disco(std::uint32_t, std::uint32_t) {}
void vu_compilado(std::uint32_t) {}
void video(const char *) {}
void vsync(std::uint32_t, std::uint32_t) {}
}
#else
#include <atomic>
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <ctime>
#include <filesystem>
#include <mutex>
#include <string>
#include <vector>

namespace ps2::quedas {
namespace {
constexpr double kQuadro = 1000.0 / 59.94, kLento = 17.5, kPerdaMinima = 25.0;
constexpr int kCalmo = 15, kAquecimento = 600; // quadros
const char *const kThreads[3] = {"ps2 gpu", "ps2 vu1", "ps2 emulation"};

std::atomic<std::uint64_t> g_setores{0};
std::atomic<std::uint32_t> g_setor{0}, g_vu{0};
std::mutex g_video_m;
std::string g_video = "-";

struct Amostra {
    double t = 0; // ms
    std::uint64_t cpu[3]{}, setores = 0;
    std::uint32_t vu = 0, hd = 0, pipelines = 0;
};

const char *arquivo() {
    static const char *a = [] { const char *e = std::getenv("PS2_QUEDAS"); return e && *e ? e : nullptr; }();
    return a;
}

// nanossegundos de processador de cada thread (primeiro número de schedstat)
void le_cpu(std::uint64_t (&cpu)[3]) {
    // há mais de uma thread com o mesmo nome (uma "ps2 gpu" fica parada): soma todas, procuradas uma vez no aquecimento
    static std::vector<std::string> caminho[3];
    static unsigned chamada = 0;
    if (++chamada == kAquecimento) {
        std::error_code ec;
        for (std::filesystem::directory_iterator it("/proc/self/task", ec), fim; !ec && it != fim; it.increment(ec)) {
            char nome[32] = {};
            if (std::FILE *f = std::fopen((it->path() / "comm").c_str(), "r")) {
                if (std::fgets(nome, sizeof nome, f)) nome[std::strcspn(nome, "\n")] = 0;
                std::fclose(f);
            }
            for (int i = 0; i < 3; ++i)
                if (!std::strcmp(nome, kThreads[i])) caminho[i].push_back((it->path() / "schedstat").string());
        }
    }
    for (int i = 0; i < 3; ++i) {
        cpu[i] = 0;
        for (const std::string &c : caminho[i])
            if (std::FILE *f = std::fopen(c.c_str(), "r")) {
                unsigned long long ns = 0;
                if (std::fscanf(f, "%llu", &ns) == 1) cpu[i] += ns;
                std::fclose(f);
            }
    }
}
} // namespace

void disco(std::uint32_t setor, std::uint32_t quantos) {
    g_setor = setor;
    g_setores += quantos;
}
void vu_compilado(std::uint32_t programas) { g_vu += programas; }
void video(const char *nome) {
    std::lock_guard lock(g_video_m);
    const char *barra = std::strrchr(nome, '/');
    g_video = barra ? barra + 1 : nome;
}

void vsync(std::uint32_t hd, std::uint32_t pipelines) {
    if (!arquivo()) return;
    static Amostra antes, inicio, fim;
    static int quadros = 0, lentos = 0, calmos = 0, no_trecho = 0, no_fim = 0;
    static double pior = 0;
    Amostra agora;
    agora.t = std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now().time_since_epoch()).count();
    le_cpu(agora.cpu);
    agora.setores = g_setores;
    agora.vu = g_vu;
    agora.hd = hd;
    agora.pipelines = pipelines;
    const double dt = agora.t - antes.t;
    if (++quadros > kAquecimento) {
        const bool lento = dt > kLento;
        if (lento && !lentos) { inicio = antes; no_trecho = 0; pior = 0; }
        if (lento || lentos) ++no_trecho;
        if (lento) {
            ++lentos;
            calmos = 0;
            fim = agora;
            no_fim = no_trecho;
            if (dt > pior) pior = dt;
        } else if (lentos && ++calmos >= kCalmo) {
            const double dur = fim.t - inicio.t, perdido = dur - no_fim * kQuadro;
            if (perdido >= kPerdaMinima) {
                if (std::FILE *f = std::fopen(arquivo(), "a")) {
                    char quando[32];
                    const std::time_t s = std::time(nullptr);
                    std::strftime(quando, sizeof quando, "%Y-%m-%d %H:%M:%S", std::localtime(&s));
                    auto uso = [&](int i) { return dur > 0 ? double(fim.cpu[i] - inicio.cpu[i]) / (dur * 1e4) : 0.0; };
                    std::string v;
                    { std::lock_guard lock(g_video_m); v = g_video; }
                    std::fprintf(f, "%s ; dur=%.0f ; lentos=%d ; pior=%.1f ; perdido=%.0f ; gpu=%.0f ; vu1=%.0f ; emu=%.0f ; "
                                    "setores=%llu ; setor=%u ; vu_novos=%u ; tex_hd=%u ; pipelines=%u ; video=%s\n",
                                 quando, dur, lentos, pior, perdido, uso(0), uso(1), uso(2),
                                 static_cast<unsigned long long>(fim.setores - inicio.setores), g_setor.load(),
                                 fim.vu - inicio.vu, fim.hd - inicio.hd, fim.pipelines - inicio.pipelines, v.c_str());
                    std::fclose(f);
                }
            }
            lentos = calmos = 0;
        }
    }
    antes = agora;
}
} // namespace ps2::quedas
#endif
