#pragma once

#include "controls.hpp"

namespace host {

bool controls_panel_shown();
void show_controls_panel(void *window, const Help &help);
void hide_controls_panel();
void place_controls_panel();
bool write_controls_snapshot(const Help &help, const char *path);

}   // namespace host
