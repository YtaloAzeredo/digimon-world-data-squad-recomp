#include "gs/gpu/gpu.hpp"

#include <algorithm>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <vector>

using namespace ps2::gs;

namespace {

constexpr std::uint32_t kScale = 3;
constexpr int kSkipped = 77;
constexpr std::uint32_t kPage = 32;
int failures = 0;

void check(bool ok, const char *message) {
    if (ok) return;
    std::fprintf(stderr, "FAIL: %s\n", message);
    ++failures;
}

std::uint32_t shade(std::uint32_t seed, std::uint32_t x, std::uint32_t y) {
    return 0x80000000u | ((x * 3 + seed) & 0xFFu) | (((y * 7 + seed) & 0xFFu) << 8) | ((seed & 0xFFu) << 16);
}

template <typename Between>
void upload_around(std::uint32_t bp, std::uint32_t bw, std::uint32_t x, std::uint32_t y, std::uint32_t w, std::uint32_t h, std::uint32_t seed, std::uint32_t rows, const Between &between) {
    State s{};
    s.bitbltbuf = (static_cast<std::uint64_t>(bp) << 32) | (static_cast<std::uint64_t>(bw) << 48) | (static_cast<std::uint64_t>(PSMCT32) << 56);
    s.trxpos = (static_cast<std::uint64_t>(x) << 32) | (static_cast<std::uint64_t>(y) << 48);
    s.trxreg = w | (static_cast<std::uint64_t>(h) << 32);
    std::vector<std::uint32_t> texels;
    for (std::uint32_t j = 0; j < h; ++j)
        for (std::uint32_t i = 0; i < w; ++i) texels.push_back(shade(seed, x + i, y + j));
    const auto *bytes = reinterpret_cast<const std::uint8_t *>(texels.data());
    const std::size_t head = static_cast<std::size_t>(rows) * w * 4;
    gpu::image_begin(s);
    if (head) gpu::image_data(bytes, head);
    between();
    gpu::image_data(bytes + head, texels.size() * 4 - head);
}

void upload(std::uint32_t bp, std::uint32_t bw, std::uint32_t x, std::uint32_t y, std::uint32_t w, std::uint32_t h, std::uint32_t seed) {
    upload_around(bp, bw, x, y, w, h, seed, 0, [] {});
}

void copy(std::uint32_t from, std::uint32_t to, std::uint32_t bw, std::uint32_t x, std::uint32_t y, std::uint32_t w, std::uint32_t h) {
    State s{};
    s.bitbltbuf = from | (static_cast<std::uint64_t>(bw) << 16) | (static_cast<std::uint64_t>(to) << 32) | (static_cast<std::uint64_t>(bw) << 48);
    s.trxpos = x | (static_cast<std::uint64_t>(y) << 16) | (static_cast<std::uint64_t>(x) << 32) | (static_cast<std::uint64_t>(y) << 48);
    s.trxreg = w | (static_cast<std::uint64_t>(h) << 32);
    gpu::local_copy(s);
}

State target(std::uint32_t bp, std::uint32_t bw) {
    State s{};
    s.prmodecont = 1;
    s.colclamp = 1;
    s.ctx[0].frame = bp / kPage | (static_cast<std::uint64_t>(bw) << 16);
    s.ctx[0].zbuf = 1ull << 32;
    s.ctx[0].scissor = (2047ull << 16) | (2047ull << 48);
    return s;
}

void triangle(std::uint32_t bp, std::uint32_t bw, const std::uint32_t (&xy)[6]) {
    State s = target(bp, bw);
    s.prim = 3;
    Vertex v[3] = {};
    for (int i = 0; i < 3; ++i) {
        v[i].x = xy[i * 2] * 16;
        v[i].y = xy[i * 2 + 1] * 16;
        v[i].r = 0xFF;
        v[i].a = 0x80;
        v[i].q = 1.0f;
    }
    ++g_setup_generation;
    gpu::draw(s, v, 3);
}

void textured(std::uint32_t bp, std::uint32_t tbp, std::uint32_t bw, std::uint32_t tw, std::uint32_t th, std::uint32_t strips) {
    State s = target(bp, bw);
    s.prim = 6 | 0x10 | 0x100;
    s.ctx[0].tex0 = tbp | (static_cast<std::uint64_t>(bw) << 14) | (static_cast<std::uint64_t>(tw) << 26) | (static_cast<std::uint64_t>(th) << 30) |
                    (1ull << 34) | (1ull << 35);
    s.ctx[0].clamp = 5;
    ++g_setup_generation;
    const std::uint32_t width = 1u << tw, height = 1u << th;
    for (std::uint32_t i = 0; i < strips; ++i) {
        Vertex v[2] = {};
        v[0].x = v[0].u = width * i / strips * 16;
        v[1].x = v[1].u = width * (i + 1) / strips * 16;
        v[1].y = v[1].v = height * 16;
        v[0].q = v[1].q = 1.0f;
        gpu::draw(s, v, 2);
    }
}

struct Picture {
    std::vector<std::uint32_t> samples;
    std::uint32_t width = 0, height = 0;

    std::uint32_t at(std::uint32_t x, std::uint32_t y, std::uint32_t k) const {
        return samples[(y * kScale + k / kScale) * width + x * kScale + k % kScale];
    }
    bool same(const Picture &o) const { return width == o.width && height == o.height && samples == o.samples; }
};

Picture show(std::uint32_t bp, std::uint32_t bw, std::uint32_t w, std::uint32_t h) {
    Picture p;
    gpu::display({bp, bw, PSMCT32, 0, 0, w, h, false}, p.samples, p.width, p.height);
    return p;
}

template <typename Expected>
bool matches(const Picture &p, std::uint32_t x0, std::uint32_t y0, std::uint32_t x1, std::uint32_t y1, const Expected &expected) {
    for (std::uint32_t y = y0; y < y1; ++y)
        for (std::uint32_t x = x0; x < x1; ++x)
            for (std::uint32_t k = 0; k < kScale * kScale; ++k)
                if (!expected(p.at(x, y, k), x, y)) return false;
    return true;
}

bool mixed_pixel(const Picture &p, std::uint32_t w, std::uint32_t h) {
    for (std::uint32_t y = 0; y < h; ++y)
        for (std::uint32_t x = 0; x < w; ++x)
            for (std::uint32_t k = 1; k < kScale * kScale; ++k)
                if (p.at(x, y, k) != p.at(x, y, 0)) return true;
    return false;
}

const auto uploaded = [](std::uint32_t seed) {
    return [seed](std::uint32_t c, std::uint32_t x, std::uint32_t y) { return c == (shade(seed, x, y) | 0xFF000000u); };
};
const auto uploaded_or_red = [](std::uint32_t seed) {
    return [seed](std::uint32_t c, std::uint32_t x, std::uint32_t y) { return c == (shade(seed, x, y) | 0xFF000000u) || ((c & 0x00FFFF00u) == 0 && (c & 0xFFu) >= 0xFEu); };
};
constexpr std::uint32_t kSlope[6] = {3, 2, 60, 9, 11, 30};

void drawn_page(std::uint32_t bp, std::uint32_t bw, std::uint32_t seed) {
    upload(bp, bw, 0, 0, bw * 64, 32, seed);
    triangle(bp, bw, kSlope);
}

void uploads_and_draws() {
    const std::uint32_t bp = 0;
    upload(bp, 1, 0, 0, 64, 32, 10);
    check(matches(show(bp, 1, 64, 32), 0, 0, 64, 32, uploaded(10)), "an uploaded page shows its texel in every sample");

    triangle(bp, 1, kSlope);
    const Picture drawn = show(bp, 1, 64, 32);
    check(matches(drawn, 0, 0, 64, 32, uploaded_or_red(10)), "drawing over an uploaded page keeps the texels around the triangle");
    check(mixed_pixel(drawn, 64, 32), "the triangle edge has samples of its own");

    upload(bp, 1, 16, 8, 16, 8, 77);
    const Picture patched = show(bp, 1, 64, 32);
    check(matches(patched, 16, 8, 32, 16, uploaded(77)), "an upload over part of a drawn page replaces every sample");
    check(matches(patched, 0, 16, 64, 32, [&](std::uint32_t, std::uint32_t x, std::uint32_t y) {
              for (std::uint32_t k = 0; k < kScale * kScale; ++k)
                  if (patched.at(x, y, k) != drawn.at(x, y, k)) return false;
              return true;
          }),
          "an upload over part of a drawn page keeps the samples around it");

    upload(bp, 1, 0, 0, 64, 32, 30);
    check(matches(show(bp, 1, 64, 32), 0, 0, 64, 32, uploaded(30)), "an upload over a whole drawn page replaces every sample");
    triangle(bp, 1, kSlope);
    check(matches(show(bp, 1, 64, 32), 0, 0, 64, 32, uploaded_or_red(30)), "a page uploaded again can be drawn over again");

    upload(bp, 1, 0, 0, 64, 32, 31);
    Picture between;
    upload_around(bp, 1, 0, 0, 64, 32, 32, 16, [&] {
        triangle(bp, 1, kSlope);
        between = show(bp, 1, 64, 32);
    });
    const Picture whole = show(bp, 1, 64, 32);
    check(mixed_pixel(between, 64, 16), "the triangle drawn between two parts of an upload has samples of its own");
    check(std::equal(whole.samples.begin(), whole.samples.begin() + whole.width * 16 * kScale, between.samples.begin()),
          "the second part of an upload keeps what was drawn over the first");
    check(matches(whole, 0, 16, 64, 32, uploaded(32)), "the second part of an upload replaces every sample it covers");
}

void textures() {
    const std::uint32_t plain = kPage * 4, half = kPage * 6, out = kPage * 8;
    upload(plain, 2, 0, 0, 128, 32, 40);
    textured(out, plain, 2, 7, 5, 1);
    check(matches(show(out, 2, 128, 32), 0, 0, 128, 32, uploaded(40)), "a texture from uploaded pages reads the texel in every sample");

    drawn_page(half, 1, 50);
    upload(half + kPage, 1, 0, 0, 64, 32, 60);
    const Picture source = show(half, 2, 128, 32);
    check(mixed_pixel(source, 64, 32), "the drawn half of the texture has samples of its own");
    textured(out, half, 2, 7, 5, 1);
    check(show(out, 2, 128, 32).same(source), "a texture across a drawn and an uploaded page reads both");
    textured(out + kPage * 2, half, 2, 7, 5, 128);
    check(show(out + kPage * 2, 2, 128, 32).same(source), "a batch of many primitives reads both pages too");
}

void unaligned() {
    const std::uint32_t first = kPage * 16, base = first + kPage / 2, out = kPage * 20;
    upload(first, 1, 0, 0, 64, 32, 70);
    drawn_page(first + kPage, 1, 80);
    const Picture source = show(base, 1, 64, 32);
    check(mixed_pixel(source, 64, 32), "the second page of the unaligned texture has samples of its own");
    textured(out, base, 1, 6, 5, 64);
    textured(out, base, 1, 6, 5, 64);
    check(show(out, 1, 64, 32).same(source), "an unaligned texture reads the samples of its last page");

    drawn_page(first, 1, 90);
    drawn_page(first + kPage, 1, 91);
    const Picture before = show(first, 1, 64, 64);
    upload(base, 1, 0, 0, 64, 32, 92);
    const Picture after = show(first, 1, 64, 64);
    std::uint32_t kept = 0, replaced = 0;
    for (std::uint32_t y = 0; y < 64; ++y)
        for (std::uint32_t x = 0; x < 64; ++x) {
            bool same = true, plain = true;
            for (std::uint32_t k = 0; k < kScale * kScale; ++k) {
                same = same && after.at(x, y, k) == before.at(x, y, k);
                plain = plain && after.at(x, y, k) == after.at(x, y, 0);
            }
            if (same) ++kept;
            else if (plain) ++replaced;
        }
    check(kept + replaced == 64 * 64 && kept >= 64 * 32, "an unaligned upload keeps the samples of the pages it only partly covers");
}

void copies() {
    const std::uint32_t from = kPage * 24, to = kPage * 25;
    upload(from, 1, 0, 0, 64, 32, 100);
    upload(to, 1, 0, 0, 64, 32, 110);
    copy(from, to, 1, 0, 0, 32, 32);
    Picture p = show(to, 1, 64, 32);
    check(matches(p, 0, 0, 32, 32, uploaded(100)), "a copy from an uploaded page writes every sample");
    check(matches(p, 32, 0, 64, 32, uploaded(110)), "a copy keeps the texels of the uploaded page around it");
    triangle(from, 1, kSlope);
    copy(from, to, 1, 0, 0, 64, 32);
    check(show(to, 1, 64, 32).same(show(from, 1, 64, 32)), "a copy from a drawn page takes its samples along");
}

void depth_bits() {
    const std::uint32_t bp = kPage * 40, out = kPage * 44;
    upload(bp, 1, 0, 0, 64, 32, 140);
    State s = target(out, 1);
    s.prim = 3;
    s.ctx[0].zbuf = bp / kPage | (1ull << 24);
    s.ctx[0].test = (1ull << 16) | (1ull << 17);
    Vertex v[3] = {};
    for (int i = 0; i < 3; ++i) {
        v[i].x = kSlope[i * 2] * 16;
        v[i].y = kSlope[i * 2 + 1] * 16;
        v[i].z = 0x123456;
        v[i].q = 1.0f;
    }
    ++g_setup_generation;
    gpu::draw(s, v, 3);
    gpu::flush();
    const Picture depth = show(bp, 1, 64, 32);
    check(mixed_pixel(depth, 64, 32), "a depth buffer drawn over an uploaded page has samples of its own");
    copy(bp, bp + kPage, 1, 0, 0, 64, 32);
    check(show(bp, 1, 64, 32).same(depth), "reading the whole word of a depth buffer keeps its samples");
    check(show(bp + kPage, 1, 64, 32).same(depth), "a copy of a depth buffer takes its samples along");
}

void states() {
    const std::uint32_t plain = kPage * 28, drawn = kPage * 29;
    drawn_page(plain, 1, 115);
    upload(plain, 1, 0, 0, 64, 32, 120);
    drawn_page(drawn, 1, 130);
    const Picture before = show(plain, 1, 64, 64);
    std::vector<std::uint32_t> vram, clut;
    std::uint32_t scale = 0;
    gpu::read_state(vram, scale, clut);
    check(scale == kScale && vram.size() == static_cast<std::size_t>(kMemorySize / 4) * kScale * kScale, "a state holds every sample");
    bool equal = true;
    for (std::size_t w = plain * 64; w < (plain + kPage) * 64; ++w)
        for (std::size_t k = 1; k < kScale * kScale; ++k) equal = equal && vram[w * kScale * kScale + k] == vram[w * kScale * kScale];
    check(equal, "a state holds an uploaded page with every sample filled in");

    upload(plain, 1, 0, 0, 64, 32, 1);
    upload(drawn, 1, 0, 0, 64, 32, 2);
    gpu::write_state(vram, scale, clut);
    check(show(plain, 1, 64, 64).same(before), "a state read back shows the same picture");

    std::vector<std::uint32_t> single(kMemorySize / 4);
    for (std::size_t w = 0; w < single.size(); ++w) single[w] = vram[w * kScale * kScale];
    gpu::write_state(single, 1, clut);
    const Picture loaded = show(plain, 1, 64, 64);
    check(matches(loaded, 0, 0, 64, 64, [&](std::uint32_t c, std::uint32_t x, std::uint32_t y) { return c == before.at(x, y, 0); }),
          "a state from another scale fills every sample");
    triangle(plain, 1, kSlope);
    check(matches(show(plain, 1, 64, 32), 0, 0, 64, 32, uploaded_or_red(120)), "a page loaded from another scale can be drawn over");
}


void repeated_textures() {
    const std::uint32_t bp = kPage * 64;
    bool right = true;
    for (int pass = 0; pass < 4; ++pass)
        for (std::uint32_t seed = 1; seed <= 200; ++seed) {
            upload(bp, 4, 0, 0, 256, 128, seed);
            if (seed % 9 == 0) right = right && matches(show(bp, 4, 256, 128), 0, 0, 256, 128, uploaded(seed));
        }
    check(right, "textures kept for reuse still hold their texels after more of them than fit");

    const std::uint32_t small = kPage * 100;
    gpu::flush();
    for (int pass = 0; pass < 2; ++pass)
        for (std::uint32_t i = 0; i < 20; ++i) upload(small + i * kPage, 1, 0, 0, 64, 32, 210 + i);
    for (std::uint32_t seed = 1; seed <= 200; ++seed) upload(bp, 4, 0, 0, 256, 128, seed);
    bool kept = true;
    for (std::uint32_t i = 0; i < 20; ++i) kept = kept && matches(show(small + i * kPage, 1, 64, 32), 0, 0, 64, 32, uploaded(210 + i));
    check(kept, "a texture waiting to be sent is not replaced by the ones that follow it");
}

}

void choose(const char *name, const char *value) {
#ifdef _WIN32
    _putenv_s(name, value);
#else
    setenv(name, value, 1);
#endif
}

int main() {
    choose("PS2_GS", "gpu");
    choose("PS2_SCALE", "3");
    init();
    if (gpu::mode() != gpu::Mode::primary) {
        std::puts("gpu pages SKIPPED: no graphics adapter");
        return kSkipped;
    }
    uploads_and_draws();
    textures();
    unaligned();
    copies();
    depth_bits();
    states();
    repeated_textures();
    if (failures) return 1;
    std::puts("gpu pages PASS");
    return 0;
}
