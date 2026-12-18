#include "iop/sio2.hpp"
#include "ps2/system.hpp"

#include <csignal>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <string>
#include <sys/resource.h>
#include <unistd.h>
#include <vector>

namespace fs = std::filesystem;
namespace sio2 = ps2::iop::sio2;

namespace {

constexpr std::size_t kCardBytes = 528u * 0x4000u;
int failures = 0;

void check(bool ok, const char *message) {
    if (!ok) {
        std::fprintf(stderr, "FAIL: %s\n", message);
        ++failures;
    }
}

void send(const std::vector<std::uint8_t> &bytes) {
    sio2::write(0x1F808268u, 0xCu);
    const auto size = static_cast<std::uint32_t>(bytes.size());
    sio2::write(0x1F808200u, 2u | (size << 8) | (size << 18));
    for (const std::uint8_t byte : bytes) sio2::write(0x1F808260u, byte);
}

void write_to_card(std::uint8_t value) {
    send({0x81, 0x22, 0, 0, 0, 0, 0});
    send({0x81, 0x42, 4, value, value, value, value, 0});
}

void frames(int count) {
    for (int n = 0; n < count; ++n) sio2::flush_cards();
}

int first_byte(const fs::path &card) {
    std::ifstream in(card, std::ios::binary);
    return in.get();
}

void limit_files(rlim_t bytes) {
    rlimit limit{};
    getrlimit(RLIMIT_FSIZE, &limit);
    limit.rlim_cur = bytes;
    setrlimit(RLIMIT_FSIZE, &limit);
}

std::size_t files_in(const fs::path &folder) {
    std::size_t count = 0;
    for ([[maybe_unused]] const auto &entry : fs::directory_iterator(folder)) ++count;
    return count;
}

void writing(const fs::path &folder) {
    const fs::path card = folder / "card.ps2";
    ps2::g_options.memcard_path = card.string();
    sio2::reset();
    write_to_card(0x11);
    frames(49);
    check(!fs::exists(card), "the card waits for the game to stop writing");
    frames(1);
    check(fs::exists(card) && fs::file_size(card) == kCardBytes && first_byte(card) == 0x11, "the card is written after 50 quiet frames");

    write_to_card(0x22);
    limit_files(1u << 20);
    frames(60);
    check(fs::file_size(card) == kCardBytes && first_byte(card) == 0x11, "a write that fails keeps the previous card whole");
    check(files_in(folder) == 1, "a write that fails leaves no partial file");
    limit_files(RLIM_INFINITY);
    frames(60);
    check(first_byte(card) == 0x22, "a write that failed is tried again");

    write_to_card(0x33);
    frames(2);
    sio2::close_cards();
    check(first_byte(card) == 0x22, "closing in the middle of a save keeps the previous card");
    frames(10);
    ps2::halt("test");
    ps2::run();
    check(first_byte(card) == 0x33, "closing the game right after a save writes it");

    const fs::path elsewhere = folder / "elsewhere.ps2";
    fs::rename(card, elsewhere);
    fs::create_symlink(elsewhere, card);
    write_to_card(0x44);
    frames(50);
    check(fs::is_symlink(card) && first_byte(elsewhere) == 0x44, "a card that is a link stays a link");
}

int refusing(const fs::path &folder) {
    const fs::path card = folder / "big.ps2";
    const std::string content(2 * kCardBytes, 'x');
    std::ofstream(card, std::ios::binary) << content;
    ps2::g_options.memcard_path = card.string();
    sio2::reset();
    write_to_card(0x55);
    frames(60);
    sio2::close_cards();
    check(fs::file_size(card) == content.size() && first_byte(card) == 'x', "a card of another size is never changed");
    return failures;
}

}

int main(int argc, char **argv) {
    std::signal(SIGXFSZ, SIG_IGN);
    const fs::path folder = fs::temp_directory_path() / ("memory_card_test_" + std::to_string(::getpid()));
    fs::create_directories(folder);
    if (argc > 1 && std::strcmp(argv[1], "refusing") == 0) refusing(folder);
    else writing(folder);
    fs::remove_all(folder);
    if (failures) return 1;
    std::puts("memory card PASS");
    return 0;
}
