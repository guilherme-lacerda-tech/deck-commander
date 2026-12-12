// Uso (Linux): g++ -std=c++20 -pthread quedas.cpp teste_quedas.cpp -o t && ./t /tmp/arquivo-novo
#include <cassert>
#include <chrono>
#include <cstdint>
#include <cstdlib>
#include <fstream>
#include <iostream>
#include <string>
#include <thread>
namespace ps2::quedas { void disco(std::uint32_t, std::uint32_t); void vu_compilado(std::uint32_t); void video(const char *); void vsync(std::uint32_t, std::uint32_t); }
using namespace ps2::quedas;

int main(int, char **argv) {
    setenv("PS2_QUEDAS", argv[1], 1);
    auto quadro = [](int ms, std::uint32_t hd = 0) {
        static auto prazo = std::chrono::steady_clock::now();
        prazo += std::chrono::microseconds(ms == 16 ? 16683 : ms * 1000);
        std::this_thread::sleep_until(prazo);
        vsync(hd, 0);
    };
    auto linhas = [&] { std::ifstream f(argv[1]); std::string l; int n = 0; while (std::getline(f, l)) { std::cout << l << "\n"; ++n; } return n; };
    for (int i = 0; i < 700; ++i) quadro(16);            // aquecimento e jogo liso
    assert(linhas() == 0);
    quadro(18);                                          // tremida isolada: não registra
    for (int i = 0; i < 70; ++i) quadro(16);
    assert(linhas() == 0);
    disco(1234, 8); video("/x/A_1.mp4");
    for (int i = 0; i < 10; ++i) quadro(25, 3);          // travada de verdade
    vu_compilado(2);
    quadro(100, 5);
    for (int i = 0; i < 70; ++i) quadro(16, 5);
    assert(linhas() == 1);
    std::puts("OK");
}
