// Sem dados de jogo. Uso (Linux): g++ -std=c++20 -pthread cutscene_hd.cpp teste_cutscene.cpp -o t && ./t <pasta vazia> <comando ffmpeg>
#include <cassert>
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <string>
#include <thread>
namespace ps2::cutscene { void disc_read(std::uint32_t, std::uint32_t); void csc(std::uint32_t); const std::uint8_t *frame(); }
using namespace ps2::cutscene;

int main(int, char **argv) {
    const std::string dir = argv[1], ff = argv[2];
    // quadro n tem brilho 8*n
    const std::string make = ff + " -v error -y -f lavfi -i \"nullsrc=s=1280x960:r=30:d=1,geq=lum='16+8*N':cb=128:cr=128\" -pix_fmt yuv420p '" + dir + "/V_100.mp4'";
    assert(std::system(make.c_str()) == 0);
    setenv("PS2_CUTSCENE_HD", dir.c_str(), 1);
    setenv("PS2_CUTSCENE_FFMPEG", ff.c_str(), 1);
    auto wait = [] { std::this_thread::sleep_for(std::chrono::milliseconds(300)); };
    csc(5000); assert(!frame());           // sem vídeo
    disc_read(0, 50); csc(1200); assert(!frame()); // leitura que não toca o vídeo
    disc_read(96, 16); assert(!frame());   // começou, mas o jogo ainda não converteu quadro
    csc(1200 * 2);                         // pré-carregado: não pisca, nem desiste depois de muito tempo
    for (int i = 0; i < 2000; ++i) assert(!frame());
    csc(1200 * 4); frame(); wait(); frame(); wait(); // passou a tocar
    const std::uint8_t *a = frame(); assert(a); const int first = a[0];
    csc(1200 * 4); for (int i = 0; i < 4; ++i) { frame(); wait(); } // alcança em poucos vsyncs
    const std::uint8_t *b = frame(); assert(b); const int tenth = b[0];
    std::printf("quadro 5=%d quadro 9=%d\n", first, tenth);
    assert(first > 35 && first < 65 && tenth > 70 && tenth < 100);
    for (int i = 0; i < 40; ++i) frame();  // pausa: volta ao jogo
    assert(!frame());
    csc(1200); assert(frame());            // retomou depois da pausa
    for (int i = 0; i < 905; ++i) frame(); // acabou
    csc(1200); assert(!frame());
    disc_read(100, 1); csc(1200 * 6); wait(); frame(); wait(); assert(frame()); // repetir o vídeo
    std::puts("OK");
}
