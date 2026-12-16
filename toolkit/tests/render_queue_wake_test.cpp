#include "gs/queue.hpp"

#include <atomic>
#include <chrono>
#include <cstdio>
#include <thread>

int main() {
    using namespace ps2::gs::queue;
    using clock = std::chrono::steady_clock;
    Ring ring;
    ring.start(1u << 16);
    int failures = 0;
    const auto check = [&](bool ok, const char *message) {
        if (!ok) { std::fprintf(stderr, "FAIL: %s\n", message); ++failures; }
    };
    const auto waited_ms = [&](const auto &act) {
        std::atomic<bool> waiting{false};
        double ms = 0.0;
        std::thread consumer([&] {
            const auto start = clock::now();
            waiting.store(true);
            ring.wait_for_work(2000);
            ms = std::chrono::duration<double, std::milli>(clock::now() - start).count();
        });
        while (!waiting.load()) std::this_thread::yield();
        std::this_thread::sleep_for(std::chrono::milliseconds(100));
        act();
        consumer.join();
        return ms;
    };
    const double posted = waited_ms([&] { ring.post(kVblank, 0, 0, nullptr, 0); });
    check(posted < 1000.0, "a post wakes the thread waiting for work before its timeout");
    Header header{};
    const std::uint8_t *payload = nullptr;
    check(ring.peek(header, payload) && header.type == kVblank, "the posted item is there to read");
    ring.pop(header);
    const double woken = waited_ms([&] { ring.wake(); });
    check(woken < 1000.0, "wake() wakes the thread waiting for work before its timeout");
    if (failures) return 1;
    std::puts("render queue wake PASS");
    return 0;
}
