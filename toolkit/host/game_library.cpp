#include <cstdio>
#include <cstdlib>
#include <dlfcn.h>
#include <string>

namespace {

using Register = void (*)();

constexpr int kCannotLoad = 3;

struct Library {
    Register code, vu;
};

[[noreturn]] void refuse(const std::string &what, const char *reason) {
    std::fprintf(stderr, "[game] cannot load %s: %s\n", what.c_str(), reason ? reason : "unknown reason");
    std::fflush(nullptr);
    std::_Exit(kCannotLoad);
}

Register find(void *handle, const char *symbol, const std::string &path) {
    void *address = dlsym(handle, symbol);
    if (!address) refuse(path, dlerror());
    return reinterpret_cast<Register>(address);
}

const Library &library() {
    static const Library loaded = [] {
        const char *given = std::getenv("PS2_GAME_LIB");
        const std::string path = given ? given : "";
        if (path.empty()) refuse("the game code", "PS2_GAME_LIB is not set");
        void *handle = dlopen(path.c_str(), RTLD_NOW | RTLD_LOCAL);
        if (!handle) refuse(path, dlerror());
        return Library{find(handle, "_Z23register_generated_codev", path), find(handle, "_Z21register_generated_vuv", path)};
    }();
    return loaded;
}

}

void register_generated_code() { library().code(); }
void register_generated_vu() { library().vu(); }
