// Cutscenes em HD: quando o jogo lê o começo de um vídeo do disco, mostra o MP4 ampliado (dc/cutscene_hd.py) em sincronia
// com os quadros que o jogo converte no IPU. PS2_CUTSCENE_HD=<pasta com NOME_<lba>.mp4>; PS2_CUTSCENE_FFMPEG=<comando>.
#include <cstdint>
#if !defined(__linux__) // só no Deck/Linux (popen)
namespace ps2::cutscene {
void disc_read(std::uint32_t, std::uint32_t) {}
void csc(std::uint32_t) {}
const std::uint8_t *frame() { return nullptr; }
}
#else
#include <atomic>
#include <condition_variable>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <deque>
#include <filesystem>
#include <map>
#include <memory>
#include <mutex>
#include <string>
#include <thread>
#include <vector>

namespace ps2::quedas { __attribute__((weak)) void video(const char *); } // registro de quedas, se ligado

namespace ps2::cutscene {
namespace {
constexpr std::size_t kBytes = 1280u * 960u * 4u;
constexpr std::uint32_t kMacroblocks = 1200; // 640x480
// o GoW1 deixa cenas pré-carregadas (2 quadros) durante a luta: só vale como vídeo tocando a partir daqui
constexpr std::uint32_t kPlaying = 6;

struct Frame { std::uint32_t number; std::vector<std::uint8_t> rgba; };
struct Decoder {
    std::mutex m;
    std::condition_variable cv;
    std::deque<Frame> queue;
    std::atomic<bool> stop{false};
};
struct State {
    std::mutex m;
    std::map<std::uint32_t, std::string> files;
    std::shared_ptr<Decoder> dec;
    Frame shown{0, {}};
    std::uint32_t macroblocks = 0, last = 0, idle = 0;
    std::atomic<bool> active{false};
};

State *state() { // nunca destruído: a thread do jogo ainda pode chamar durante a saída
    static State *s = [] {
        const char *dir = std::getenv("PS2_CUTSCENE_HD");
        if (!dir || !*dir) return static_cast<State *>(nullptr);
        State *n = new State;
        std::error_code ec;
        for (std::filesystem::directory_iterator it(dir, ec), end; !ec && it != end; it.increment(ec)) {
            if (it->path().extension() != ".mp4") continue;
            const std::string stem = it->path().stem().string();
            const auto u = stem.find_last_of('_');
            if (u == std::string::npos || stem.find_first_not_of("0123456789", u + 1) != std::string::npos || u + 1 == stem.size()) continue;
            n->files[static_cast<std::uint32_t>(std::strtoul(stem.c_str() + u + 1, nullptr, 10))] = it->path().string();
        }
        std::fprintf(stderr, "[cutscene-hd] %zu videos em %s\n", n->files.size(), dir);
        return n;
    }();
    return s;
}

void decode(std::shared_ptr<Decoder> d, std::string path) {
    const char *ff = std::getenv("PS2_CUTSCENE_FFMPEG");
    // no distrobox do Deck não há ffmpeg: usa o do SteamOS com o carregador dele
    const char *host = std::filesystem::exists("/run/host/usr/bin/ffmpeg")
        ? "/run/host/usr/lib/ld-linux-x86-64.so.2 --library-path /run/host/usr/lib /run/host/usr/bin/ffmpeg" : "ffmpeg";
    const std::string cmd = std::string(ff && *ff ? ff : host) + " -v error -nostdin -i '" + path + "' -f rawvideo -pix_fmt rgba -";
    std::FILE *pipe = popen(cmd.c_str(), "r");
    if (!pipe) return;
    for (std::uint32_t n = 0; !d->stop; ++n) {
        Frame f{n, std::vector<std::uint8_t>(kBytes)};
        if (std::fread(f.rgba.data(), 1, kBytes, pipe) != kBytes) break;
        std::unique_lock lock(d->m);
        d->cv.wait(lock, [&] { return d->queue.size() < 4 || d->stop; });
        if (!d->stop) d->queue.push_back(std::move(f));
    }
    pclose(pipe);
}

void finish(State &s) { // com s.m preso
    if (!s.dec) return;
    { std::lock_guard lock(s.dec->m); s.dec->stop = true; }
    s.dec->cv.notify_all();
    s.dec.reset();
    s.active = false;
    std::fprintf(stderr, "[cutscene-hd] fim (%u quadros do jogo)\n", s.macroblocks / kMacroblocks);
}
} // namespace

void disc_read(std::uint32_t sector, std::uint32_t count) {
    State *s = state();
    if (!s) return;
    const auto it = s->files.lower_bound(sector);
    if (it == s->files.end() || it->first >= sector + count) return;
    std::lock_guard lock(s->m);
    finish(*s);
    s->macroblocks = s->last = s->idle = 0;
    s->shown.rgba.clear();
    s->dec = std::make_shared<Decoder>();
    s->active = true;
    std::thread(decode, s->dec, it->second).detach();
    if (ps2::quedas::video) ps2::quedas::video(it->second.c_str());
    std::fprintf(stderr, "[cutscene-hd] inicio %s\n", it->second.c_str());
}

void csc(std::uint32_t macroblocks) {
    State *s = state();
    if (!s || !s->active) return;
    std::lock_guard lock(s->m);
    s->macroblocks += macroblocks;
}

const std::uint8_t *frame() {
    State *s = state();
    if (!s || !s->active) return nullptr;
    std::lock_guard lock(s->m);
    // carregando ou pré-carregado: mostra o jogo e espera, sem prazo (a cena pode tocar minutos depois)
    if (!s->dec || s->macroblocks < kMacroblocks * kPlaying) return nullptr;
    s->idle = s->macroblocks == s->last ? s->idle + 1 : 0;
    s->last = s->macroblocks;
    if (s->idle > 900) finish(*s);             // 15 s sem quadro novo: vídeo acabou ou foi pulado
    if (s->idle > 30) return nullptr;          // pausa (o jogo carrega no meio do começo): mostra o jogo e espera
    const std::uint32_t want = s->macroblocks / kMacroblocks - 1;
    {
        std::lock_guard q(s->dec->m);
        while (!s->dec->queue.empty() && (s->shown.rgba.empty() || s->shown.number < want)) {
            s->shown = std::move(s->dec->queue.front());
            s->dec->queue.pop_front();
        }
    }
    s->dec->cv.notify_all();
    return s->shown.rgba.empty() ? nullptr : s->shown.rgba.data();
}
} // namespace ps2::cutscene
#endif
