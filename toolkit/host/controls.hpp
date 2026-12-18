#pragma once

#include <array>
#include <string>
#include <vector>

namespace host {

inline constexpr int kControls = 24;
extern const char *const kControlNames[kControls];
extern const char *const kDefaultKeys[kControls];

using BoundKeys = std::array<std::string, kControls>;

struct HelpRow {
    std::string keys;
    std::string action;
};

struct Help {
    std::vector<HelpRow> controls;
    std::vector<HelpRow> shortcuts;
};

std::vector<std::string> split(const std::string &s, char sep);
BoundKeys bound_keys(const char *keymap);
Help help(const BoundKeys &keys, const std::string &quit_keys, const std::string &help_key);

}   // namespace host
