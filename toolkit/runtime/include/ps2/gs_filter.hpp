#pragma once
#include <cstdint>

namespace ps2 {

// What a port's primitive filter sees of one GS primitive about to be drawn.
struct GsPrimInfo {
    int path;                 // GIF path that sent it: 1 VU1 (XGKICK), 2 VIF1 direct, 3 GIF DMA
    std::uint32_t prim;       // effective PRIM (type in bits 0-2, TME 4, ABE 6, FST 8, CTXT 9)
    int count;                // vertices: 1 to 3
    float q[3];               // RGBAQ.Q of each vertex (1/w for perspective; constant for 2D layers)
    std::uint32_t z[3];       // depth of each vertex
    float x[3], y[3];         // position in pixels inside the frame (offset removed)
    std::uint32_t frame;      // FRAME register of the context it draws with (FBP in bits 0-8)
    float offset_x;           // XYOFFSET.OFX in pixels: GS coordinate X = pixel + offset_x
    float group_x0, group_x1; // X extent in pixels of everything in the same path 1 chunk (one
                              // XGKICK: what the game draws together); group_x0 > group_x1 if unknown
    std::uint32_t group_textures; // TEX0 changes in that chunk (0: it uses the texture set before)
    std::uint64_t tex0;       // TEX0 of the context (texture address, size and format)
};

// A port can move primitives sideways before they are drawn (2D drawn for a 4:3 screen shown
// wider): the filter edits info.x and returns true when it changed something. Only the drawing
// sees the moved copy; the GS vertex queue keeps the game's values.
using GsPrimFilter = bool (*)(GsPrimInfo &info);
void set_gs_prim_filter(GsPrimFilter filter);

}
