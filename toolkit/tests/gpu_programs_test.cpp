#include "gs/gpu/gpu.hpp"

#include <algorithm>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <random>
#include <vector>

using namespace ps2::gs;

namespace {

constexpr int kSkipped = 77;
constexpr int kRounds = 400;
constexpr std::uint32_t kScale = 2;
constexpr std::uint32_t kFrame = 0, kDepth = 32 * 8, kTexture = 32 * 16, kPalette = 32 * 40;
constexpr std::uint32_t kWidth = 2, kSide = 64;

using Random = std::mt19937;

std::uint32_t pick(Random &r, std::uint32_t count) { return static_cast<std::uint32_t>(r() % count); }

template <std::size_t N>
std::uint32_t one_of(Random &r, const std::uint32_t (&values)[N]) { return values[pick(r, N)]; }

void fill(Random &r, std::uint32_t bp, std::uint32_t bw, std::uint32_t psm, std::uint32_t w, std::uint32_t h, std::size_t bytes) {
    State s{};
    s.bitbltbuf = (static_cast<std::uint64_t>(bp) << 32) | (static_cast<std::uint64_t>(bw) << 48) | (static_cast<std::uint64_t>(psm) << 56);
    s.trxreg = w | (static_cast<std::uint64_t>(h) << 32);
    std::vector<std::uint8_t> data(bytes);
    for (std::uint8_t &b : data) b = static_cast<std::uint8_t>(r());
    gpu::image_begin(s);
    gpu::image_data(data.data(), data.size());
}

struct Frame {
    std::uint32_t psm, zpsm;
};

State random_state(Random &r, const Frame &f) {
    State s{};
    Context &c = s.ctx[0];
    s.prmodecont = 1;
    s.prim = 6 | (pick(r, 3) ? 0x10 : 0) | (pick(r, 4) ? 0 : 0x20) | (pick(r, 2) ? 0x40 : 0) | 0x100;
    s.colclamp = pick(r, 4) ? 1 : 0;
    s.pabe = pick(r, 5) ? 0 : 1;
    s.texa = pick(r, 256) | (static_cast<std::uint64_t>(pick(r, 2)) << 15) | (static_cast<std::uint64_t>(pick(r, 256)) << 32);
    s.fogcol = r() & 0xFFFFFFu;
    c.fba = pick(r, 6) ? 0 : 1;
    c.frame = kFrame / 32 | (kWidth << 16) | (static_cast<std::uint64_t>(f.psm) << 24) | (static_cast<std::uint64_t>(pick(r, 4) ? 0 : r()) << 32);
    c.zbuf = kDepth / 32 | (static_cast<std::uint64_t>(f.zpsm & 15) << 24) | (static_cast<std::uint64_t>(pick(r, 2)) << 32);
    c.scissor = (static_cast<std::uint64_t>(kSide - 1) << 16) | (static_cast<std::uint64_t>(kSide - 1) << 48);
    c.alpha = pick(r, 256) | (static_cast<std::uint64_t>(pick(r, 256)) << 32);
    c.test = pick(r, 2) | (pick(r, 8) << 1) | (pick(r, 256) << 4) | (pick(r, 4) << 12) | ((pick(r, 4) ? 0 : 1) << 14) | (pick(r, 2) << 15) |
             ((pick(r, 4) ? 1 : 0) << 16) | (one_of(r, {1, 2, 3}) << 17);
    const std::uint32_t tpsm = one_of(r, {PSMCT32, PSMCT24, PSMCT16, PSMT8, PSMT4, PSMT8H, PSMT4HL, PSMT4HH});
    const std::uint32_t cpsm = one_of(r, {PSMCT32, PSMCT16});
    c.tex0 = kTexture | (static_cast<std::uint64_t>(kWidth) << 14) | (static_cast<std::uint64_t>(tpsm) << 20) | (6ull << 26) | (6ull << 30) |
             (static_cast<std::uint64_t>(pick(r, 2)) << 34) | (static_cast<std::uint64_t>(pick(r, 4)) << 35) | (static_cast<std::uint64_t>(kPalette) << 37) |
             (static_cast<std::uint64_t>(cpsm) << 51) | (1ull << 61);
    c.tex1 = pick(r, 2) << 5;
    c.clamp = pick(r, 3) | (pick(r, 3) << 2) | (static_cast<std::uint64_t>(pick(r, 16)) << 4) | (static_cast<std::uint64_t>(32 + pick(r, 32)) << 14) |
              (static_cast<std::uint64_t>(pick(r, 16)) << 24) | (static_cast<std::uint64_t>(32 + pick(r, 32)) << 34);
    gpu::load_clut(c.tex0, 0);
    return s;
}

void sprite(Random &r, const State &s) {
    Vertex v[2] = {};
    const std::uint32_t x = pick(r, kSide - 16), y = pick(r, kSide - 16), w = 8 + pick(r, 40), h = 8 + pick(r, 40), u = pick(r, 32), t = pick(r, 32);
    for (int i = 0; i < 2; ++i) {
        v[i].x = (x + (i ? w : 0)) * 16;
        v[i].y = (y + (i ? h : 0)) * 16;
        v[i].u = (u + (i ? w : 0)) * 16 + 4;
        v[i].v = (t + (i ? h : 0)) * 16 + 4;
        v[i].q = 1.0f;
    }
    v[1].z = one_of(r, {0u, 100u, 5000u, 0xFFFFu, 0x10000u, 0xFFFFFFu, 0x1000000u, 0xFFFFFFFFu});
    v[1].r = static_cast<std::uint8_t>(r());
    v[1].g = static_cast<std::uint8_t>(r());
    v[1].b = static_cast<std::uint8_t>(r());
    v[1].a = static_cast<std::uint8_t>(r());
    v[0].f = v[1].f = static_cast<std::uint8_t>(r());
    ++g_setup_generation;
    gpu::draw(s, v, 2);
}

std::vector<std::uint32_t> round_of(std::uint32_t seed, bool programs) {
    Random r(seed);
    gpu::use_programs(programs);
    fill(r, kFrame, kWidth, PSMCT32, 128, 64, 128 * 64 * 4);
    fill(r, kDepth, kWidth, PSMCT32, 128, 64, 128 * 64 * 4);
    fill(r, kTexture, kWidth, PSMCT32, 128, 64, 128 * 64 * 4);
    fill(r, kPalette, 1, PSMCT32, 64, 32, 64 * 32 * 4);
    const Frame f{one_of(r, {PSMCT32, PSMCT32, PSMCT24, PSMCT16, PSMCT16S}), one_of(r, {PSMZ32, PSMZ24, PSMZ16, PSMZ16S})};
    const std::uint32_t states = 1 + pick(r, 4);
    for (std::uint32_t i = 0; i < states; ++i) {
        const State s = random_state(r, f);
        const std::uint32_t sprites = pick(r, 12) ? 1 + pick(r, 3) : 70;
        for (std::uint32_t k = 0; k < sprites; ++k) sprite(r, s);
    }
    std::vector<std::uint32_t> vram, clut;
    std::uint32_t scale = 0;
    gpu::read_state(vram, scale, clut);
    vram.resize(static_cast<std::size_t>(kTexture) * 64 * kScale * kScale);
    return vram;
}

void choose(const char *name, const char *value) {
#ifdef _WIN32
    _putenv_s(name, value);
#else
    setenv(name, value, 1);
#endif
}

}

int main() {
    choose("PS2_GS", "gpu");
    choose("PS2_SCALE", "2");
    init();
    if (gpu::mode() != gpu::Mode::primary) {
        std::puts("gpu programs SKIPPED: no graphics adapter");
        return kSkipped;
    }
    int failures = 0;
    for (std::uint32_t seed = 1; seed <= kRounds; ++seed) {
        const std::vector<std::uint32_t> generic = round_of(seed, false), special = round_of(seed, true);
        std::size_t different = 0;
        for (std::size_t i = 0; i < generic.size(); ++i) different += generic[i] != special[i];
        if (!different) continue;
        std::fprintf(stderr, "FAIL: round %u: %zu samples differ between the general program and its own\n", seed, different);
        if (++failures == 10) break;
    }
    if (!gpu::program_count()) {
        std::fprintf(stderr, "FAIL: no batch got a program of its own\n");
        ++failures;
    }
    if (failures) return 1;
    std::printf("gpu programs PASS: %d rounds, %zu programs\n", kRounds, gpu::program_count());
    return 0;
}
