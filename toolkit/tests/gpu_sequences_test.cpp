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
constexpr int kRounds = 60;
constexpr int kSteps = 24;
constexpr std::uint32_t kPage = 32, kWidth = 2, kSide = 64;
constexpr std::uint32_t kFrame = 0, kDepth = kPage * 4, kTextures = kPage * 8, kPalette = kPage * 12;

using Random = std::mt19937;

std::uint32_t pick(Random &r, std::uint32_t count) { return static_cast<std::uint32_t>(r() % count); }

template <std::size_t N>
std::uint32_t one_of(Random &r, const std::uint32_t (&values)[N]) { return values[pick(r, N)]; }

std::uint32_t bits(std::uint32_t psm) {
    switch (psm) {
    case PSMCT24: return 24;
    case PSMCT16: return 16;
    case PSMT8: case PSMT8H: return 8;
    case PSMT4: case PSMT4HL: case PSMT4HH: return 4;
    default: return 32;
    }
}

void upload(Random &r, std::uint32_t bp, std::uint32_t bw, std::uint32_t psm, std::uint32_t x, std::uint32_t y, std::uint32_t w, std::uint32_t h) {
    State s{};
    s.bitbltbuf = (static_cast<std::uint64_t>(bp) << 32) | (static_cast<std::uint64_t>(bw) << 48) | (static_cast<std::uint64_t>(psm) << 56);
    s.trxpos = (static_cast<std::uint64_t>(x) << 32) | (static_cast<std::uint64_t>(y) << 48);
    s.trxreg = w | (static_cast<std::uint64_t>(h) << 32);
    std::vector<std::uint8_t> data(w * h * bits(psm) / 8);
    for (std::uint8_t &b : data) b = static_cast<std::uint8_t>(r());
    gpu::image_begin(s);
    gpu::image_data(data.data(), data.size());
}

struct Scene {
    std::uint32_t psm, zpsm, tpsm, tbp;
};

void upload_texture(Random &r, const Scene &scene) {
    const bool whole = pick(r, 3) == 0;
    const std::uint32_t w = whole ? 128 : 64, h = whole ? 64 : 32;
    upload(r, scene.tbp, kWidth, scene.tpsm, whole ? 0 : pick(r, 2) * 32, whole ? 0 : pick(r, 2) * 16, w, h);
}

void choose_texture(Random &r, Scene &scene) {
    scene.tpsm = one_of(r, {PSMT4HL, PSMT4HL, PSMT4HH, PSMT8H, PSMT8, PSMT4, PSMCT32, PSMCT16, PSMCT24});
    scene.tbp = one_of(r, {kDepth, kDepth, kTextures, kTextures + kPage, kTextures + kPage / 2, kFrame});
}

void load_palette(Random &r, const Scene &scene) {
    if (pick(r, 2)) upload(r, kPalette, 1, PSMCT32, 0, 0, 16, 16);
    gpu::load_clut((static_cast<std::uint64_t>(scene.tpsm) << 20) | (static_cast<std::uint64_t>(kPalette) << 37) | (1ull << 61), 0);
}

void draw(Random &r, const Scene &scene) {
    State s{};
    Context &c = s.ctx[0];
    s.prmodecont = 1;
    s.colclamp = 1;
    s.prim = 6 | (pick(r, 4) ? 0x10 : 0) | (pick(r, 2) ? 0x40 : 0) | 0x100;
    s.texa = 0x80ull << 32;
    c.frame = kFrame / kPage | (kWidth << 16) | (static_cast<std::uint64_t>(scene.psm) << 24);
    c.zbuf = kDepth / kPage | (static_cast<std::uint64_t>(scene.zpsm & 15) << 24) | (static_cast<std::uint64_t>(pick(r, 3) == 0) << 32);
    c.scissor = (static_cast<std::uint64_t>(kSide - 1) << 16) | (static_cast<std::uint64_t>(kSide - 1) << 48);
    c.alpha = 0x44;
    c.test = (pick(r, 3) ? 1ull << 16 : 0) | (static_cast<std::uint64_t>(one_of(r, {1, 2, 2})) << 17);
    c.tex0 = scene.tbp | (static_cast<std::uint64_t>(kWidth) << 14) | (static_cast<std::uint64_t>(scene.tpsm) << 20) | (6ull << 26) | (5ull << 30) | (1ull << 34) |
             (1ull << 35) | (static_cast<std::uint64_t>(kPalette) << 37) | (1ull << 61);
    c.clamp = pick(r, 2) ? 5 : 0;
    const std::uint32_t count = pick(r, 10) ? 1 + pick(r, 3) : 70;
    for (std::uint32_t i = 0; i < count; ++i) {
        Vertex v[2] = {};
        const std::uint32_t x = pick(r, 48), y = pick(r, 48), w = 4 + pick(r, 40), h = 4 + pick(r, 28), u = pick(r, 24);
        for (int n = 0; n < 2; ++n) {
            v[n].x = (x + (n ? w : 0)) * 16 + 5;
            v[n].y = (y + (n ? h : 0)) * 16 + 5;
            v[n].u = (u + (n ? w : 0)) * 16 + 8;
            v[n].v = (n ? h : 0) * 16 + 8;
            v[n].q = 1.0f;
            v[n].r = v[n].g = static_cast<std::uint8_t>(r());
            v[n].b = v[n].a = static_cast<std::uint8_t>(r());
            v[n].z = pick(r, 0xFFFF);
        }
        ++g_setup_generation;
        gpu::texflush();
        gpu::draw(s, v, 2);
    }
}

void copy(Random &r, std::uint32_t psm) {
    const std::uint32_t from = one_of(r, {kDepth, kTextures, kFrame}), to = one_of(r, {kTextures, kDepth, kTextures + kPage * 2});
    State s{};
    s.bitbltbuf = from | (kWidth << 16) | (static_cast<std::uint64_t>(psm) << 24) | (static_cast<std::uint64_t>(to) << 32) | (static_cast<std::uint64_t>(kWidth) << 48) |
                  (static_cast<std::uint64_t>(psm) << 56);
    s.trxpos = static_cast<std::uint64_t>(pick(r, 32)) << 32;
    s.trxreg = (16 + pick(r, 48)) | (static_cast<std::uint64_t>(8 + pick(r, 40)) << 32);
    gpu::local_copy(s);
}

struct Memory {
    std::vector<std::uint32_t> vram, clut;
    std::uint32_t scale = 0;

    void read() { gpu::read_state(vram, scale, clut); }
};

Memory play(std::uint32_t seed, bool alone) {
    Random r(seed);
    Memory m;
    m.vram.assign(kMemorySize / 4, 0);
    m.clut.assign(512, 0);
    gpu::write_state(m.vram, 1, m.clut);
    gpu::use_programs(!alone);
    const auto settle = [&] {
        if (!alone) return;
        m.read();
        gpu::write_state(m.vram, m.scale, m.clut);
    };
    upload(r, kTextures, kWidth, PSMCT32, 0, 0, 128, 64);
    upload(r, kPalette, 1, PSMCT32, 0, 0, 16, 16);
    Scene scene{one_of(r, {PSMCT32, PSMCT24, PSMCT16}), one_of(r, {PSMZ24, PSMZ24, PSMZ32}), PSMT4HL, kDepth};
    load_palette(r, scene);
    for (int i = 0; i < kSteps; ++i) {
        switch (pick(r, 8)) {
        case 0: choose_texture(r, scene); break;
        case 1: copy(r, one_of(r, {PSMCT32, PSMCT16, PSMT8H})); break;
        case 2: load_palette(r, scene); break;
        case 3: case 4:
            if (scene.tbp != kFrame) upload_texture(r, scene);
            break;
        default: draw(r, scene); break;
        }
        settle();
    }
    m.read();
    return m;
}

int spare_bits() {
    Random r(7);
    const Scene scene{PSMCT32, PSMZ24, PSMCT32, kTextures};
    gpu::use_programs(true);
    draw(r, scene);
    gpu::flush();
    const std::uint64_t before = gpu::raster_count();
    for (int i = 0; i < 10; ++i) {
        upload(r, kDepth, kWidth, PSMT4HL, 0, 0, 64, 32);
        draw(r, scene);
    }
    gpu::flush();
    return static_cast<int>(gpu::raster_count() - before);
}

int repeated_uploads() {
    Random r(8);
    const Scene scene{PSMCT32, PSMZ24, PSMCT32, kTextures};
    gpu::use_programs(true);
    draw(r, scene);
    gpu::flush();
    const std::uint64_t before = gpu::raster_count();
    for (int i = 0; i < 12; ++i) {
        Random same(100 + i % 3);
        upload(same, kPalette + kPage * (1 + i % 3), 1, PSMCT32, 0, 0, 64, 32);
        draw(r, scene);
    }
    gpu::flush();
    return static_cast<int>(gpu::raster_count() - before);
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
        std::puts("gpu sequences SKIPPED: no graphics adapter");
        return kSkipped;
    }
    int failures = 0;
    for (std::uint32_t seed = 1; seed <= kRounds && failures < 10; ++seed) {
        const Memory expected = play(seed, true), got = play(seed, false);
        std::size_t different = 0, first = 0;
        for (std::size_t i = expected.vram.size(); i-- > 0;)
            if (expected.vram[i] != got.vram[i]) ++different, first = i;
        if (!different) continue;
        std::fprintf(stderr, "FAIL: sequence %u: %zu samples differ from the same steps run one by one, first in page %zu: %08x, expected %08x\n", seed, different,
                     first / 4 / 2048, got.vram[first], expected.vram[first]);
        ++failures;
    }
    const int batches = spare_bits();
    if (batches != 1) {
        std::fprintf(stderr, "FAIL: ten textures sent to the spare bits of the depth buffer took %d batches, expected 1\n", batches);
        ++failures;
    }
    const int repeated = repeated_uploads();
    if (repeated != 1) {
        std::fprintf(stderr, "FAIL: uploading the same three textures again and again took %d batches, expected 1\n", repeated);
        ++failures;
    }
    if (failures) return 1;
    std::printf("gpu sequences PASS: %d sequences\n", kRounds);
    return 0;
}
