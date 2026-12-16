#include "iop/spu2.hpp"

#include <cstdint>
#include <cstdio>

int main() {
    using namespace ps2::iop::spu2;
    int failures = 0;
    const auto check = [&](bool ok, const char *message) {
        if (!ok) { std::fprintf(stderr, "FAIL: %s\n", message); ++failures; }
    };
    check(volume_percent(nullptr) == 100, "no PS2_VOLUME means full volume");
    check(volume_percent("") == 100, "an empty PS2_VOLUME means full volume");
    check(volume_percent("abc") == 100, "text that is not a number means full volume");
    check(volume_percent("7x") == 100, "a number followed by text means full volume");
    check(volume_percent("40") == 40, "a number in range is taken as it is");
    check(volume_percent("0") == 0, "zero is taken as it is");
    check(volume_percent("-5") == 0, "a negative volume is raised to 0");
    check(volume_percent("250") == 100, "a volume above 100 is lowered to 100");
    const std::int16_t original[6] = {1000, -1000, 32767, -32768, 1, 0};
    std::int16_t full[6], silent[6], half[6];
    for (int n = 0; n < 6; ++n) full[n] = silent[n] = half[n] = original[n];
    apply_volume(full, 6, 100);
    apply_volume(silent, 6, 0);
    apply_volume(half, 6, 50);
    bool same = true, zero = true;
    for (int n = 0; n < 6; ++n) {
        same = same && full[n] == original[n];
        zero = zero && silent[n] == 0;
    }
    check(same, "100 leaves every sample as it was");
    check(zero, "0 silences every sample");
    check(half[0] == 250 && half[1] == -250, "50 gives a quarter of the amplitude, the same for both signs");
    check(half[2] == 8191 && half[3] == -8192, "50 scales the largest samples without wrapping");
    check(half[4] == 0 && half[5] == 0, "50 rounds the smallest samples towards silence");
    if (failures) return 1;
    std::puts("spu2 volume PASS");
    return 0;
}
