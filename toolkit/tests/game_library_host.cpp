#include <cstdio>

void register_generated_code();
void register_generated_vu();

extern "C" void report(const char *text) { std::printf("%s\n", text); }

int main() {
    register_generated_code();
    register_generated_vu();
    std::printf("done\n");
    return 0;
}
