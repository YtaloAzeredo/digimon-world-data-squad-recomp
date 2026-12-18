#include "window.hpp"

#include "controls.hpp"
#ifdef __APPLE__
#include "controls_panel.hpp"
#endif

#include "ps2/state_request.hpp"
#include "ps2/system.hpp"
#include "ps2/video.hpp"

#include <SDL.h>
#include <SDL_syswm.h>
#ifdef _WIN32
#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <windows.h>
#include <psapi.h>
#else
#include <sys/resource.h>
#include <unistd.h>
#endif
#ifdef __APPLE__
#include <SDL_metal.h>
#include <mach/mach.h>
#endif

#include <algorithm>
#include <atomic>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <ctime>
#include <string>
#include <thread>
#include <vector>

namespace {

enum Button : std::uint16_t {
    kSelect = 1u << 0, kL3 = 1u << 1, kR3 = 1u << 2, kStart = 1u << 3,
    kUp = 1u << 4, kRight = 1u << 5, kDown = 1u << 6, kLeft = 1u << 7,
    kL2 = 1u << 8, kR2 = 1u << 9, kL1 = 1u << 10, kR1 = 1u << 11,
    kTriangle = 1u << 12, kCircle = 1u << 13, kCross = 1u << 14, kSquare = 1u << 15,
};

struct PadBinding {
    SDL_GameControllerButton button;
    std::uint16_t mask;
};

constexpr PadBinding kPadButtons[] = {
    {SDL_CONTROLLER_BUTTON_A, kCross},          {SDL_CONTROLLER_BUTTON_B, kCircle},
    {SDL_CONTROLLER_BUTTON_X, kSquare},         {SDL_CONTROLLER_BUTTON_Y, kTriangle},
    {SDL_CONTROLLER_BUTTON_LEFTSHOULDER, kL1},  {SDL_CONTROLLER_BUTTON_RIGHTSHOULDER, kR1},
    {SDL_CONTROLLER_BUTTON_LEFTSTICK, kL3},     {SDL_CONTROLLER_BUTTON_RIGHTSTICK, kR3},
    {SDL_CONTROLLER_BUTTON_BACK, kSelect},      {SDL_CONTROLLER_BUTTON_START, kStart},
    {SDL_CONTROLLER_BUTTON_DPAD_UP, kUp},       {SDL_CONTROLLER_BUTTON_DPAD_DOWN, kDown},
    {SDL_CONTROLLER_BUTTON_DPAD_LEFT, kLeft},   {SDL_CONTROLLER_BUTTON_DPAD_RIGHT, kRight},
};

// the keyboard drives the first controller port along with the first game controller, a second one is player 2
SDL_GameController *g_pads[2] = {};

// ── Options a front end (a launcher) passes through the environment ─────────
//   PS2_KEYBOARD=0             the keyboard does not drive controller 1
//   PS2_KEYMAP=cross=z;l3=c    keyboard bindings that replace the defaults above ("" unbinds)
//   PS2_QUIT_KEYS=ctrl+q       keys pressed together close the game
//   PS2_QUIT_PAD=select+start  controller buttons held together for a second close the game
//   PS2_WINDOW_SIZE=1280x960   first window size, shrunk to fit the display keeping its shape
//   PS2_WINDOW_TITLE=...       window title; PS2_TITLE_STATS=0 keeps the speed figures out of it
//   PS2_DISPLAY_RANK=i/n       open on the i-th of n displays sorted left to right, top to bottom
//   PS2_DISPLAY=i              ... or on SDL display i
// Key names: a-z, 0-9, f1-f12, ctrl, shift, alt, esc, tab, space, enter, backspace, up, down,
// left, right, home, end, pgup, pgdn, ins, del, pause.
enum Control : int {
    cUp, cDown, cLeft, cRight, cCross, cCircle, cSquare, cTriangle, cL1, cR1, cL2, cR2, cL3, cR3, cStart, cSelect,
    cLUp, cLDown, cLLeft, cLRight, cRUp, cRDown, cRLeft, cRRight, kControls
};
static_assert(kControls == host::kControls);
constexpr std::uint16_t kControlMask[16] = {kUp, kDown, kLeft, kRight, kCross, kCircle, kSquare, kTriangle, kL1, kR1, kL2, kR2, kL3, kR3, kStart, kSelect};

struct Key {
    SDL_Scancode a = SDL_SCANCODE_UNKNOWN, b = SDL_SCANCODE_UNKNOWN;
    bool held(const Uint8 *keys) const { return (a != SDL_SCANCODE_UNKNOWN && keys[a]) || (b != SDL_SCANCODE_UNKNOWN && keys[b]); }
    bool valid() const { return a != SDL_SCANCODE_UNKNOWN; }
    bool is(SDL_Scancode key) const { return key != SDL_SCANCODE_UNKNOWN && (key == a || key == b); }
};

Key key_named(const std::string &n) {
    struct Named { const char *name; SDL_Scancode a, b; };
    static constexpr Named kNamed[] = {
        {"ctrl", SDL_SCANCODE_LCTRL, SDL_SCANCODE_RCTRL},   {"shift", SDL_SCANCODE_LSHIFT, SDL_SCANCODE_RSHIFT},
        {"alt", SDL_SCANCODE_LALT, SDL_SCANCODE_RALT},       {"esc", SDL_SCANCODE_ESCAPE, SDL_SCANCODE_UNKNOWN},
        {"tab", SDL_SCANCODE_TAB, SDL_SCANCODE_UNKNOWN},     {"space", SDL_SCANCODE_SPACE, SDL_SCANCODE_UNKNOWN},
        {"enter", SDL_SCANCODE_RETURN, SDL_SCANCODE_KP_ENTER}, {"backspace", SDL_SCANCODE_BACKSPACE, SDL_SCANCODE_UNKNOWN},
        {"up", SDL_SCANCODE_UP, SDL_SCANCODE_UNKNOWN},       {"down", SDL_SCANCODE_DOWN, SDL_SCANCODE_UNKNOWN},
        {"left", SDL_SCANCODE_LEFT, SDL_SCANCODE_UNKNOWN},   {"right", SDL_SCANCODE_RIGHT, SDL_SCANCODE_UNKNOWN},
        {"home", SDL_SCANCODE_HOME, SDL_SCANCODE_UNKNOWN},   {"end", SDL_SCANCODE_END, SDL_SCANCODE_UNKNOWN},
        {"pgup", SDL_SCANCODE_PAGEUP, SDL_SCANCODE_UNKNOWN}, {"pgdn", SDL_SCANCODE_PAGEDOWN, SDL_SCANCODE_UNKNOWN},
        {"ins", SDL_SCANCODE_INSERT, SDL_SCANCODE_UNKNOWN},  {"del", SDL_SCANCODE_DELETE, SDL_SCANCODE_UNKNOWN},
        {"pause", SDL_SCANCODE_PAUSE, SDL_SCANCODE_UNKNOWN},
    };
    for (const Named &k : kNamed)
        if (n == k.name) return {k.a, k.b};
    if (n.size() == 1 && n[0] >= 'a' && n[0] <= 'z') return {static_cast<SDL_Scancode>(SDL_SCANCODE_A + (n[0] - 'a'))};
    if (n.size() == 1 && n[0] >= '1' && n[0] <= '9') return {static_cast<SDL_Scancode>(SDL_SCANCODE_1 + (n[0] - '1'))};
    if (n == "0") return {SDL_SCANCODE_0};
    if (n.size() >= 2 && n.size() <= 3 && n[0] == 'f') {
        const int f = std::atoi(n.c_str() + 1);
        if (f >= 1 && f <= 12) return {static_cast<SDL_Scancode>(SDL_SCANCODE_F1 + f - 1)};
    }
    return {};
}

Key g_bind[kControls];
bool g_keyboard = true;
std::vector<Key> g_quit_keys;
std::vector<int> g_quit_pad;   // SDL_GameControllerButton, or -1 / -2 for the left / right trigger
std::string g_title = "ps2-web-recomp";
bool g_title_stats = true;
Key g_help_key;
host::Help g_help;

void load_options() {
    host::BoundKeys names = host::bound_keys(std::getenv("PS2_KEYMAP"));
    for (int c = 0; c < kControls; ++c) {
        std::string &name = names[static_cast<std::size_t>(c)];
        g_bind[c] = key_named(name);
        if (!name.empty() && !g_bind[c].valid()) {
            std::fprintf(stderr, "[window] PS2_KEYMAP: unknown key \"%s\"\n", name.c_str());
            name.clear();
        }
    }
    // the toolkit's own defaults: the right stick also answers to the keypad
    constexpr SDL_Scancode keypad[] = {SDL_SCANCODE_KP_8, SDL_SCANCODE_KP_5, SDL_SCANCODE_KP_4, SDL_SCANCODE_KP_6};
    for (int i = 0; i < 4; ++i)
        if (names[static_cast<std::size_t>(cRUp + i)] == host::kDefaultKeys[cRUp + i]) g_bind[cRUp + i].b = keypad[i];
    if (names[cStart] == host::kDefaultKeys[cStart]) g_bind[cStart].b = SDL_SCANCODE_UNKNOWN;   // enter on the keypad stays free, as before
    if (const char *v = std::getenv("PS2_KEYBOARD")) g_keyboard = std::atoi(v) != 0;
    std::string quit_keys, help_key;
    if (const char *v = std::getenv("PS2_QUIT_KEYS"))
        for (const std::string &n : host::split(v, '+'))
            if (const Key k = key_named(n); k.valid()) {
                g_quit_keys.push_back(k);
                quit_keys += (quit_keys.empty() ? "" : "+") + n;
            }
    if (const char *v = std::getenv("PS2_HELP_KEY"); v && key_named(v).valid()) {
        g_help_key = key_named(v);
        help_key = v;
    }
    g_help = host::help(names, quit_keys, help_key);
    if (const char *v = std::getenv("PS2_QUIT_PAD")) {
        struct Named { const char *name; int button; };
        static constexpr Named kButtons[] = {
            {"cross", SDL_CONTROLLER_BUTTON_A}, {"circle", SDL_CONTROLLER_BUTTON_B}, {"square", SDL_CONTROLLER_BUTTON_X},
            {"triangle", SDL_CONTROLLER_BUTTON_Y}, {"l1", SDL_CONTROLLER_BUTTON_LEFTSHOULDER}, {"r1", SDL_CONTROLLER_BUTTON_RIGHTSHOULDER},
            {"l3", SDL_CONTROLLER_BUTTON_LEFTSTICK}, {"r3", SDL_CONTROLLER_BUTTON_RIGHTSTICK}, {"select", SDL_CONTROLLER_BUTTON_BACK},
            {"start", SDL_CONTROLLER_BUTTON_START}, {"l2", -1}, {"r2", -2}};
        for (const std::string &n : host::split(v, '+'))
            for (const Named &b : kButtons)
                if (n == b.name) g_quit_pad.push_back(b.button);
        if (g_quit_pad.size() < 2) g_quit_pad.clear();   // one button alone would close the game during play
    }
    if (const char *v = std::getenv("PS2_WINDOW_TITLE"); v && *v) g_title = v;
    if (const char *v = std::getenv("PS2_TITLE_STATS")) g_title_stats = std::atoi(v) != 0;
}

// The display a front end asked for: the i-th of n in reading order, when there are still n.
int chosen_display() {
    const int count = SDL_GetNumVideoDisplays();
    if (const char *v = std::getenv("PS2_DISPLAY_RANK")) {
        int i = -1, n = -1;
        if (std::sscanf(v, "%d/%d", &i, &n) == 2 && n == count && i >= 0 && i < n) {
            std::vector<int> order(static_cast<std::size_t>(count));
            std::vector<SDL_Rect> r(static_cast<std::size_t>(count));
            for (int d = 0; d < count; ++d) {
                order[static_cast<std::size_t>(d)] = d;
                SDL_GetDisplayBounds(d, &r[static_cast<std::size_t>(d)]);
            }
            std::stable_sort(order.begin(), order.end(), [&](int a, int b) {
                const SDL_Rect &ra = r[static_cast<std::size_t>(a)], &rb = r[static_cast<std::size_t>(b)];
                return ra.x != rb.x ? ra.x < rb.x : ra.y < rb.y;
            });
            return order[static_cast<std::size_t>(i)];
        }
    }
    if (const char *v = std::getenv("PS2_DISPLAY")) {
        const int d = std::atoi(v);
        if (d >= 0 && d < count) return d;
    }
    return 0;
}

void check_quit() {
    static Uint32 held_since = 0;
    if (!g_quit_keys.empty()) {
        const Uint8 *keys = SDL_GetKeyboardState(nullptr);
        if (std::all_of(g_quit_keys.begin(), g_quit_keys.end(), [&](const Key &k) { return k.held(keys); })) {
            std::fprintf(stderr, "[window] quit shortcut (keyboard)\n");
            ps2::halt("quit shortcut");
        }
    }
    if (g_quit_pad.empty()) return;
    bool all = false;
    for (SDL_GameController *pad : g_pads) {
        if (!pad) continue;
        all = std::all_of(g_quit_pad.begin(), g_quit_pad.end(), [&](int b) {
            if (b < 0) return SDL_GameControllerGetAxis(pad, b == -1 ? SDL_CONTROLLER_AXIS_TRIGGERLEFT : SDL_CONTROLLER_AXIS_TRIGGERRIGHT) > 16000;
            return SDL_GameControllerGetButton(pad, static_cast<SDL_GameControllerButton>(b)) != 0;
        });
        if (all) break;
    }
    const Uint32 now = SDL_GetTicks();
    if (!all) {
        held_since = 0;
    } else if (!held_since) {
        held_since = now ? now : 1;
    } else if (now - held_since >= 1000) {
        std::fprintf(stderr, "[window] quit shortcut (controller)\n");
        ps2::halt("quit shortcut");
    }
}

SDL_Window *g_window = nullptr;
SDL_Renderer *g_renderer = nullptr;
SDL_Texture *g_texture = nullptr;
SDL_AudioDeviceID g_audio = 0;
std::uint32_t g_tex_w = 0, g_tex_h = 0;
std::uint64_t g_last = 0;
std::vector<std::uint32_t> g_pixels;
bool g_gpu_present = false;

bool create_renderer() {
    g_renderer = SDL_CreateRenderer(g_window, -1, SDL_RENDERER_ACCELERATED);
    if (!g_renderer) g_renderer = SDL_CreateRenderer(g_window, -1, SDL_RENDERER_SOFTWARE);
    if (!g_renderer) {
        std::fprintf(stderr, "SDL: %s\n", SDL_GetError());
        return false;
    }
    return true;
}

bool attach_gpu() {
    if (std::getenv("PS2_SDL_RENDERER")) return false;
    SDL_SysWMinfo info;
    SDL_VERSION(&info.version);
    if (!SDL_GetWindowWMInfo(g_window, &info)) return false;
    ps2::WindowTarget target;
    int w = 0, h = 0;
    SDL_GetWindowSizeInPixels(g_window, &w, &h);
    target.width = static_cast<std::uint32_t>(w);
    target.height = static_cast<std::uint32_t>(h);
#ifdef __APPLE__
    if (info.subsystem == SDL_SYSWM_COCOA) {
        SDL_MetalView view = SDL_Metal_CreateView(g_window);
        if (!view) return false;
        target.kind = ps2::WindowTarget::Metal;
        target.surface = SDL_Metal_GetLayer(view);
        SDL_Metal_GetDrawableSize(g_window, &w, &h);
        target.width = static_cast<std::uint32_t>(w);
        target.height = static_cast<std::uint32_t>(h);
        return target.surface && ps2::attach_window(target);
    }
#endif
    switch (info.subsystem) {
#if defined(SDL_VIDEO_DRIVER_X11)
    case SDL_SYSWM_X11:
        target.kind = ps2::WindowTarget::X11;
        target.display = info.info.x11.display;
        target.window = static_cast<std::uint64_t>(info.info.x11.window);
        break;
#endif
#if defined(SDL_VIDEO_DRIVER_WINDOWS)
    case SDL_SYSWM_WINDOWS:
        target.kind = ps2::WindowTarget::Windows;
        target.display = info.info.win.hinstance;
        target.surface = info.info.win.window;
        break;
#endif
#if defined(SDL_VIDEO_DRIVER_WAYLAND)
    case SDL_SYSWM_WAYLAND:
        target.kind = ps2::WindowTarget::Wayland;
        target.display = info.info.wl.display;
        target.surface = info.info.wl.surface;
        break;
#endif
    default: return false;
    }
    return ps2::attach_window(target);
}

std::uint8_t axis(SDL_GameController *pad, SDL_GameControllerAxis a) {
    const int v = SDL_GameControllerGetAxis(pad, a);
    return static_cast<std::uint8_t>(std::clamp((v + 32768) >> 8, 0, 255));
}

void rumble(int port) {
    static double last_strong[2] = {};
    static bool last_weak[2] = {};
    static Uint32 sent[2] = {};
    SDL_GameController *pad = g_pads[port];
    if (!pad) return;
    const std::uint16_t motors = ps2::pad_rumble(port);
    const double strong = (motors >> 8) < 16 ? 0.0 : std::sqrt((motors >> 8) / 255.0);
    const bool weak = motors & 1u;
    const Uint32 now = SDL_GetTicks();
    if (std::fabs(strong - last_strong[port]) <= 0.08 && weak == last_weak[port] && (!(strong > 0.0 || weak) || now - sent[port] < 100)) return;
    last_strong[port] = strong;
    last_weak[port] = weak;
    sent[port] = now;
    SDL_GameControllerRumble(pad, static_cast<Uint16>(strong * 65535.0), weak ? 0xFFFF : 0, strong > 0.0 || weak ? 200 : 0);
}

// a new controller takes the first free port, the second one plugs in player 2
void open_pad(int device) {
    const SDL_JoystickID id = SDL_JoystickGetDeviceInstanceID(device);
    for (SDL_GameController *pad : g_pads)
        if (pad && SDL_JoystickInstanceID(SDL_GameControllerGetJoystick(pad)) == id) return;
    for (int port = 0; port < 2; ++port)
        if (!g_pads[port]) {
            g_pads[port] = SDL_GameControllerOpen(device);
            return;
        }
}

void poll_port(int port) {
    static bool plugged[2] = {};
    SDL_GameController *pad = g_pads[port];
    if (port > 0 && plugged[port] != (pad != nullptr)) {
        plugged[port] = pad != nullptr;
        ps2::set_pad_connected(port, plugged[port]);
    }
    std::uint16_t pressed = 0;
    std::uint8_t l2 = 0xFF, r2 = 0xFF;
    std::uint8_t lx = 0x80, ly = 0x80, rx = 0x80, ry = 0x80;
    if (port == 0 && g_keyboard) {
        const Uint8 *keys = SDL_GetKeyboardState(nullptr);
        for (int c = 0; c < 16; ++c)
            if (g_bind[c].held(keys)) pressed |= kControlMask[c];
        if (g_bind[cLLeft].held(keys)) lx = 0x00;
        if (g_bind[cLRight].held(keys)) lx = 0xFF;
        if (g_bind[cLUp].held(keys)) ly = 0x00;
        if (g_bind[cLDown].held(keys)) ly = 0xFF;
        if (g_bind[cRLeft].held(keys)) rx = 0x00;
        if (g_bind[cRRight].held(keys)) rx = 0xFF;
        if (g_bind[cRUp].held(keys)) ry = 0x00;
        if (g_bind[cRDown].held(keys)) ry = 0xFF;
    }
    if (pad) {
        for (const PadBinding &b : kPadButtons)
            if (SDL_GameControllerGetButton(pad, b.button)) pressed |= b.mask;
        const auto trigger = [&](SDL_GameControllerAxis a, std::uint16_t bit, std::uint8_t &pressure) {
            const int v = SDL_GameControllerGetAxis(pad, a);
            if (v <= 2000 || (pressed & bit)) return;
            pressed |= bit;
            pressure = static_cast<std::uint8_t>(std::max(1, v * 255 / 32767));
        };
        trigger(SDL_CONTROLLER_AXIS_TRIGGERLEFT, kL2, l2);
        trigger(SDL_CONTROLLER_AXIS_TRIGGERRIGHT, kR2, r2);
        if (lx == 0x80) lx = axis(pad, SDL_CONTROLLER_AXIS_LEFTX);
        if (ly == 0x80) ly = axis(pad, SDL_CONTROLLER_AXIS_LEFTY);
        if (rx == 0x80) rx = axis(pad, SDL_CONTROLLER_AXIS_RIGHTX);
        if (ry == 0x80) ry = axis(pad, SDL_CONTROLLER_AXIS_RIGHTY);
    }
    rumble(port);
    static std::uint64_t last[2] = {~0ull, ~0ull};
    const std::uint64_t state = pressed | (static_cast<std::uint64_t>(rx) << 16) | (static_cast<std::uint64_t>(ry) << 24) | (static_cast<std::uint64_t>(lx) << 32) |
                                (static_cast<std::uint64_t>(ly) << 40) | (static_cast<std::uint64_t>(l2) << 48) | (static_cast<std::uint64_t>(r2) << 56);
    if (state == last[port]) return;
    last[port] = state;
    ps2::set_pad_pressure(8, l2, port);
    ps2::set_pad_pressure(9, r2, port);
    ps2::set_pad_buttons(pressed, port);
    ps2::set_pad_axis(0, rx, port);
    ps2::set_pad_axis(1, ry, port);
    ps2::set_pad_axis(2, lx, port);
    ps2::set_pad_axis(3, ly, port);
}

void show_controls() {
#ifdef __APPLE__
    SDL_SysWMinfo info;
    SDL_VERSION(&info.version);
    if (SDL_GetWindowWMInfo(g_window, &info) && info.subsystem == SDL_SYSWM_COCOA) host::show_controls_panel(info.info.cocoa.window, g_help);
#endif
}

bool hide_controls() {
#ifdef __APPLE__
    if (!host::controls_panel_shown()) return false;
    host::hide_controls_panel();
    return true;
#else
    return false;
#endif
}

void poll() {
    SDL_Event e;
    while (SDL_PollEvent(&e)) {
        if (e.type == SDL_QUIT) ps2::halt("window closed");
        if (e.type == SDL_KEYDOWN && e.key.keysym.scancode == SDL_SCANCODE_F5 && !e.key.repeat) {
            // Estado de depuração: PS2_STATE_DIR (padrão: pasta atual)/state-<data>-<hora>.state, para
            // reproduzir um ponto do jogo sem janela (--load-state). Não mexe no memory card.
            const char *dir = std::getenv("PS2_STATE_DIR");
            char name[64];
            const std::time_t t = std::time(nullptr);
            std::strftime(name, sizeof name, "state-%Y%m%d-%H%M%S.state", std::localtime(&t));
            static std::string path;
            path = std::string(dir && *dir ? dir : ".") + "/" + name;
            const bool queued = ps2::request_state_operation(false, path.c_str(), [](bool, bool ok) {
                std::fprintf(stderr, "[state] F5: %s %s\n", ok ? "gravado" : "FALHOU", path.c_str());
            });
            if (!queued) std::fprintf(stderr, "[state] F5: outro estado ainda está sendo gravado\n");
        }
        if (e.type == SDL_KEYDOWN && e.key.keysym.scancode == SDL_SCANCODE_F11 && !e.key.repeat) {
            const bool full = SDL_GetWindowFlags(g_window) & SDL_WINDOW_FULLSCREEN;
            const bool listed = hide_controls();
            SDL_SetWindowFullscreen(g_window, full ? 0 : SDL_WINDOW_FULLSCREEN_DESKTOP);
            SDL_ShowCursor(full ? SDL_ENABLE : SDL_DISABLE);
            if (listed) show_controls();
        }
        if (e.type == SDL_KEYDOWN && g_help_key.is(e.key.keysym.scancode) && !e.key.repeat && !(e.key.keysym.mod & KMOD_GUI) && !hide_controls())
            show_controls();
#ifdef __APPLE__
        if (e.type == SDL_WINDOWEVENT && e.window.event == SDL_WINDOWEVENT_SIZE_CHANGED) host::place_controls_panel();
#endif
        if (e.type == SDL_WINDOWEVENT && e.window.event == SDL_WINDOWEVENT_SIZE_CHANGED && g_gpu_present) {
            int w = 0, h = 0;
#ifdef __APPLE__
            SDL_Metal_GetDrawableSize(g_window, &w, &h);
#else
            SDL_GetWindowSizeInPixels(g_window, &w, &h);
#endif
            ps2::resize_window(static_cast<std::uint32_t>(w), static_cast<std::uint32_t>(h));
        }
        if (e.type == SDL_CONTROLLERDEVICEADDED) open_pad(e.cdevice.which);
        if (e.type == SDL_CONTROLLERDEVICEREMOVED)
            for (SDL_GameController *&pad : g_pads)
                if (pad && e.cdevice.which == SDL_JoystickInstanceID(SDL_GameControllerGetJoystick(pad))) {
                    SDL_GameControllerClose(pad);
                    pad = nullptr;
                }
    }
    poll_port(0);
    poll_port(1);
    check_quit();
}

void show_pixels(const std::uint32_t *rgba, std::uint32_t w, std::uint32_t h) {
    if (w != g_tex_w || h != g_tex_h) {
        if (g_texture) SDL_DestroyTexture(g_texture);
        g_texture = SDL_CreateTexture(g_renderer, SDL_PIXELFORMAT_ABGR8888, SDL_TEXTUREACCESS_STREAMING, static_cast<int>(w), static_cast<int>(h));
        SDL_RenderSetLogicalSize(g_renderer, static_cast<int>(w), static_cast<int>(static_cast<float>(w) / ps2::display_aspect()));
        g_tex_w = w;
        g_tex_h = h;
    }
    SDL_UpdateTexture(g_texture, nullptr, rgba, static_cast<int>(w * 4));
    SDL_RenderClear(g_renderer);
    SDL_RenderCopy(g_renderer, g_texture, nullptr, nullptr);
    SDL_RenderPresent(g_renderer);
}

void present() {
    if (g_gpu_present) {
        ps2::present_frame();
        return;
    }
    std::uint32_t w = 0, h = 0;
    if (ps2::display_frame(g_pixels, w, h)) show_pixels(g_pixels.data(), w, h);
}

constexpr Uint32 kAudioBytesPerMs = 48 * 4;

std::atomic<double> g_paced_ms{0.0};

struct PaceTimer {
    std::uint64_t start = SDL_GetPerformanceCounter();
    ~PaceTimer() {
        const double ms = static_cast<double>(SDL_GetPerformanceCounter() - start) * 1000.0 / static_cast<double>(SDL_GetPerformanceFrequency());
        g_paced_ms.store(g_paced_ms.load() + ms);
    }
};

void pace() {
    const PaceTimer timer;
    if (g_audio) {
        // The audio device clock paces emulation: wait while more than ~80 ms of sound is queued.
        while (SDL_GetQueuedAudioSize(g_audio) > 80 * kAudioBytesPerMs) SDL_Delay(1);
        return;
    }
    const std::uint64_t frequency = SDL_GetPerformanceFrequency();
    const std::uint64_t period = frequency / (ps2::g_options.pal ? 50 : 60);
    const std::uint64_t now = SDL_GetPerformanceCounter();
    if (g_last && now - g_last < period) {
        SDL_Delay(static_cast<Uint32>((period - (now - g_last)) * 1000 / frequency));
        g_last += period;
    } else {
        g_last = now;
    }
}

double process_cpu_seconds() {
#ifdef _WIN32
    FILETIME created, exited, kernel, user;
    if (!GetProcessTimes(GetCurrentProcess(), &created, &exited, &kernel, &user)) return 0.0;
    const auto seconds = [](const FILETIME &t) { return static_cast<double>((static_cast<std::uint64_t>(t.dwHighDateTime) << 32) | t.dwLowDateTime) / 1e7; };
    return seconds(kernel) + seconds(user);
#else
    rusage usage{};
    getrusage(RUSAGE_SELF, &usage);
    return static_cast<double>(usage.ru_utime.tv_sec + usage.ru_stime.tv_sec) + static_cast<double>(usage.ru_utime.tv_usec + usage.ru_stime.tv_usec) / 1e6;
#endif
}

double resident_mb() {
#ifdef __APPLE__
    mach_task_basic_info_data_t task{};
    mach_msg_type_number_t count = MACH_TASK_BASIC_INFO_COUNT;
    if (task_info(mach_task_self(), MACH_TASK_BASIC_INFO, reinterpret_cast<task_info_t>(&task), &count) != KERN_SUCCESS) return 0.0;
    return static_cast<double>(task.resident_size) / (1024.0 * 1024.0);
#endif
#ifdef _WIN32
    PROCESS_MEMORY_COUNTERS counters{};
    if (!GetProcessMemoryInfo(GetCurrentProcess(), &counters, sizeof counters)) return 0.0;
    return static_cast<double>(counters.WorkingSetSize) / (1024.0 * 1024.0);
#else
    long pages = 0, resident = 0;
    if (std::FILE *f = std::fopen("/proc/self/statm", "r")) {
        if (std::fscanf(f, "%ld %ld", &pages, &resident) != 2) resident = 0;
        std::fclose(f);
    }
    return static_cast<double>(resident) * static_cast<double>(sysconf(_SC_PAGESIZE)) / (1024.0 * 1024.0);
#endif
}

void show_speed() {
    static std::uint64_t start = 0, frames = 0;
    static double cpu_start = 0.0, gpu_start = 0.0, emu_start = 0.0, vu_start = 0.0, gs_start = 0.0;
    static std::uint64_t interpreted_start = 0;
    const auto emu_idle = [] { return ps2::thread_waited_ms(0) + g_paced_ms.load(); };
    const std::uint64_t now = SDL_GetPerformanceCounter();
    if (!start) {
        start = now;
        cpu_start = process_cpu_seconds();
        gpu_start = ps2::gpu_busy_ms();
        emu_start = emu_idle();
        vu_start = ps2::vu_thread_idle_ms();
        gs_start = ps2::thread_waited_ms(2);
        interpreted_start = ps2::vu1_interpreted_calls();
    }
    ++frames;
    const double seconds = static_cast<double>(now - start) / static_cast<double>(SDL_GetPerformanceFrequency());
    if (seconds < 1.0) return;
    const double cpu = process_cpu_seconds(), gpu = ps2::gpu_busy_ms(), emu = emu_idle(), vu = ps2::vu_thread_idle_ms(), gs = ps2::thread_waited_ms(2);
    const std::uint64_t interpreted = ps2::vu1_interpreted_calls();
    char title[256];
    const double queued = g_audio ? SDL_GetQueuedAudioSize(g_audio) / static_cast<double>(kAudioBytesPerMs) : 0.0;
    std::snprintf(title, sizeof title, "%s  %.1f fps  CPU %.0f%%  GPU %.0f%%  idle emu %.0f%% vu %.0f%% gs %.0f%%  RAM %.0f MB  audio %.0f ms",
                  g_title.c_str(), static_cast<double>(frames) / seconds, (cpu - cpu_start) / seconds * 100.0, (gpu - gpu_start) / (seconds * 10.0),
                  (emu - emu_start) / (seconds * 10.0), (vu - vu_start) / (seconds * 10.0), (gs - gs_start) / (seconds * 10.0), resident_mb(), queued);
    if (interpreted > interpreted_start) {
        const std::size_t used = std::strlen(title);
        std::snprintf(title + used, sizeof title - used, "  vu1 interpreted %.0f/s", static_cast<double>(interpreted - interpreted_start) / seconds);
    }
    SDL_SetWindowTitle(g_window, g_title_stats ? title : g_title.c_str());
    // every 5 s the same figures go to the log, so a slow spot can be found after the game closed
    static int seconds_logged = 0;
    if (++seconds_logged >= 5) {
        seconds_logged = 0;
        std::fprintf(stderr, "[speed] %s\n", title + g_title.size() + 2);
    }
    start = now;
    frames = 0;
    emu_start = emu;
    vu_start = vu;
    gs_start = gs;
    interpreted_start = interpreted;
    cpu_start = cpu;
    gpu_start = gpu;
}

void on_vblank() {
    show_speed();
    poll();
    present();
    pace();
}

void queue_audio(const std::int16_t *samples, std::size_t frames) {
    if (SDL_GetQueuedAudioSize(g_audio) > 500 * kAudioBytesPerMs) return;
    SDL_QueueAudio(g_audio, samples, static_cast<Uint32>(frames * 4));
}

}

bool open_window(bool fullscreen) {
    if (SDL_Init(SDL_INIT_VIDEO | SDL_INIT_AUDIO | SDL_INIT_GAMECONTROLLER) != 0) {
        std::fprintf(stderr, "SDL: %s\n", SDL_GetError());
        return false;
    }
#ifdef __APPLE__
    const Uint32 metal = std::getenv("PS2_SDL_RENDERER") ? 0u : SDL_WINDOW_METAL;
#else
    const Uint32 metal = 0u;
#endif
    const Uint32 flags = SDL_WINDOW_RESIZABLE | SDL_WINDOW_ALLOW_HIGHDPI | metal | (fullscreen ? SDL_WINDOW_FULLSCREEN_DESKTOP : 0u);
    load_options();
    const int display = chosen_display();
    int width = static_cast<int>(720 * ps2::display_aspect()), height = 720;
    if (const char *v = std::getenv("PS2_WINDOW_SIZE")) {
        int w = 0, h = 0;
        if (std::sscanf(v, "%dx%d", &w, &h) == 2 && w >= 320 && h >= 240) {
            width = w;
            height = h;
        }
    }
    SDL_Rect usable{};
    if (SDL_GetDisplayUsableBounds(display, &usable) == 0 && usable.w > 0 && usable.h > 0) {
        // leave room for the window borders; shrink keeping the shape
        const double fit = std::min({1.0, usable.w * 0.95 / width, usable.h * 0.92 / height});
        width = static_cast<int>(width * fit);
        height = static_cast<int>(height * fit);
    }
    g_window = SDL_CreateWindow(g_title.c_str(), SDL_WINDOWPOS_CENTERED_DISPLAY(display), SDL_WINDOWPOS_CENTERED_DISPLAY(display), width, height, flags);
    if (!g_window) {
        std::fprintf(stderr, "SDL: %s\n", SDL_GetError());
        return false;
    }
    SDL_SetHint(SDL_HINT_RENDER_SCALE_QUALITY, "linear");
    SDL_AudioSpec want{}, have{};
    want.freq = 48000;
    want.format = AUDIO_S16SYS;
    want.channels = 2;
    want.samples = 1024;
    g_audio = SDL_OpenAudioDevice(nullptr, 0, &want, &have, 0);
    if (g_audio) {
        SDL_PauseAudioDevice(g_audio, 0);
        ps2::set_audio_sink(queue_audio);
    }
    for (int i = 0; i < SDL_NumJoysticks(); ++i)
        if (SDL_IsGameController(i)) open_pad(i);
    if (fullscreen) SDL_ShowCursor(SDL_DISABLE);
    return true;
}

int run_window(const std::function<int()> &emulate) {
    ps2::init_graphics();
    g_gpu_present = attach_gpu();
    std::fprintf(stderr, "[window] %s\n", g_gpu_present ? "presenting through WebGPU" : "presenting through SDL");
    if (!g_gpu_present && !create_renderer()) return 1;
    const bool threads = !std::getenv("PS2_ONE_THREAD") && !std::getenv("PS2_TIME") && ps2::g_options.frames_dir.empty();
    if (!threads) {
        ps2::g_options.on_vblank = on_vblank;
        return emulate();
    }
    ps2::g_options.on_vblank = [] {
        ps2::post_present();
        pace();
    };
    ps2::start_render_thread();
    if (!std::getenv("PS2_NO_VU_THREAD")) {
        ps2::start_vu_thread();
        std::thread(ps2::run_vu_thread).detach();
    }
    std::atomic<bool> done{false};
    int result = 0;
    std::thread emulation([&] {
        result = emulate();
        done.store(true);
        ps2::wake_render_thread();
    });
    const std::function<void(const std::uint32_t *, std::uint32_t, std::uint32_t)> copy = show_pixels, none;
    while (!done.load()) {
        poll();
        if (ps2::render_pending(g_gpu_present, g_gpu_present ? none : copy, show_speed, 8.0) == ps2::Rendered::idle) ps2::wait_render_work(4);
    }
    emulation.join();
    SDL_Quit();
    std::fflush(nullptr);
    std::_Exit(result);
}
