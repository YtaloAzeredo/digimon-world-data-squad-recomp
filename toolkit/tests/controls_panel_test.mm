#import <AppKit/AppKit.h>

#include "controls.hpp"
#include "controls_panel.hpp"

#include <cstdio>

int main(int argc, char **argv) {
    if (argc != 2) return 2;
    @autoreleasepool {
        const host::Help help = host::help(host::bound_keys(nullptr), "ctrl+q", "tab");
        if (!host::write_controls_snapshot(help, argv[1])) {
            std::fprintf(stderr, "FAIL o painel não foi desenhado em %s\n", argv[1]);
            return 1;
        }
        NSData *file = [NSData dataWithContentsOfFile:[NSString stringWithUTF8String:argv[1]]];
        NSBitmapImageRep *picture = [[NSBitmapImageRep alloc] initWithData:file];
        long light = 0, dark = 0;
        for (NSInteger y = 0; y < picture.pixelsHigh; ++y)
            for (NSInteger x = 0; x < picture.pixelsWide; ++x) {
                const CGFloat level = [[picture colorAtX:x y:y] colorUsingColorSpace:NSColorSpace.genericGrayColorSpace].whiteComponent;
                light += level > 0.8;
                dark += level < 0.2;
            }
        if (picture.pixelsWide < 200 || picture.pixelsHigh < 200 || light < 500 || dark < light) {
            std::fprintf(stderr, "FAIL o desenho não parece o painel: %ldx%ld, %ld pontos claros e %ld escuros\n",
                         static_cast<long>(picture.pixelsWide), static_cast<long>(picture.pixelsHigh), light, dark);
            return 1;
        }
        if (host::controls_panel_shown()) {
            std::fprintf(stderr, "FAIL uma janela abriu\n");
            return 1;
        }
        if (NSApp.windows.count != 0) {
            std::fprintf(stderr, "FAIL há %lu janelas\n", static_cast<unsigned long>(NSApp.windows.count));
            return 1;
        }
    }
    std::puts("ok");
    return 0;
}
