#include "controls.hpp"

#include <algorithm>

namespace host {

const char *const kControlNames[kControls] = {
    "up", "down", "left", "right", "cross", "circle", "square", "triangle", "l1", "r1", "l2", "r2", "l3", "r3", "start", "select",
    "lstick_up", "lstick_down", "lstick_left", "lstick_right", "rstick_up", "rstick_down", "rstick_left", "rstick_right"};
const char *const kDefaultKeys[kControls] = {"up", "down", "left", "right", "z", "x", "a", "s", "q", "w", "1", "2", "", "", "enter", "backspace",
                                             "i", "k", "j", "l", "8", "5", "4", "6"};

std::vector<std::string> split(const std::string &s, char sep) {
    std::vector<std::string> out;
    std::size_t at = 0;
    while (at <= s.size()) {
        const std::size_t next = std::min(s.find(sep, at), s.size());
        if (next > at) out.push_back(s.substr(at, next - at));
        at = next + 1;
    }
    return out;
}

BoundKeys bound_keys(const char *keymap) {
    BoundKeys keys;
    for (int c = 0; c < kControls; ++c) keys[static_cast<std::size_t>(c)] = kDefaultKeys[c];
    if (!keymap) return keys;
    for (const std::string &pair : split(keymap, ';')) {
        const std::size_t eq = pair.find('=');
        const std::string control = pair.substr(0, eq), key = eq == std::string::npos ? "" : pair.substr(eq + 1);
        for (int c = 0; c < kControls; ++c)
            if (control == kControlNames[c]) keys[static_cast<std::size_t>(c)] = key;
    }
    return keys;
}

namespace {

struct Named {
    const char *name;
    const char *label;
};

constexpr Named kKeyLabels[] = {
    {"up", "↑"},         {"down", "↓"},       {"left", "←"},         {"right", "→"},           {"enter", "Enter ⏎"},
    {"backspace", "Backspace ⌫"}, {"ctrl", "Control"}, {"shift", "Shift"}, {"alt", "Option"},   {"esc", "Esc"},
    {"tab", "Tab"},      {"space", "Espaço"}, {"home", "Home"},      {"end", "End"},           {"pgup", "Page Up"},
    {"pgdn", "Page Down"}, {"ins", "Insert"}, {"del", "Delete"},     {"pause", "Pause"},
};
constexpr Named kSticks[] = {{"lstick_", "Analógico esquerdo (anda)"}, {"rstick_", "Analógico direito"}, {"", "Direcional"}};
constexpr const char *kDirections[] = {"up", "left", "down", "right"};
constexpr Named kButtons[] = {
    {"cross", "✕"}, {"circle", "○"}, {"square", "□"}, {"triangle", "△"}, {"l1", "L1"},       {"r1", "R1"},
    {"l2", "L2"},   {"r2", "R2"},    {"l3", "L3"},    {"r3", "R3"},      {"start", "START"}, {"select", "SELECT"},
};

std::string key_label(const std::string &name) {
    for (const Named &key : kKeyLabels)
        if (name == key.name) return key.label;
    std::string label = name;
    for (char &ch : label)
        if (ch >= 'a' && ch <= 'z') ch = static_cast<char>(ch - 'a' + 'A');
    return label;
}

std::string labels(const std::vector<std::string> &names, const char *between) {
    std::string out;
    for (const std::string &name : names) out += (out.empty() ? "" : between) + key_label(name);
    return out;
}

const std::string &bound(const BoundKeys &keys, const std::string &control) {
    static const std::string none;
    for (int c = 0; c < kControls; ++c)
        if (control == kControlNames[c]) return keys[static_cast<std::size_t>(c)];
    return none;
}

}   // namespace

Help help(const BoundKeys &keys, const std::string &quit_keys, const std::string &help_key) {
    Help out;
    for (const Named &stick : kSticks) {
        std::vector<std::string> names;
        for (const char *direction : kDirections)
            if (const std::string &key = bound(keys, std::string(stick.name) + direction); !key.empty()) names.push_back(key);
        if (!names.empty()) out.controls.push_back({labels(names, " "), stick.label});
    }
    for (const Named &button : kButtons)
        if (const std::string &key = bound(keys, button.name); !key.empty()) out.controls.push_back({key_label(key), button.label});
    if (!quit_keys.empty()) out.shortcuts.push_back({labels(split(quit_keys, '+'), " + "), "Fechar o jogo"});
    out.shortcuts.push_back({"F11 ou Command + F11", "Tela cheia"});
    if (!help_key.empty()) out.shortcuts.push_back({key_label(help_key), "Mostrar ou esconder esta lista"});
    return out;
}

}   // namespace host
