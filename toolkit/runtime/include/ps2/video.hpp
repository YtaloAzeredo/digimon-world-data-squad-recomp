#pragma once
#include <cstdint>

namespace ps2 {
// Display-only options, independent of emulated GS state and save states.
// bit 0: edge antialiasing.
void set_video_options(std::uint32_t options);
std::uint32_t video_options();
// Shape of the picture on the host display, width / height: PS2_ASPECT=W:H (e.g. 21:9) when set,
// else 16:9 with --widescreen, else 4:3. The PS2 frame is stretched to it (anamorphic widescreen).
float display_aspect();
}
