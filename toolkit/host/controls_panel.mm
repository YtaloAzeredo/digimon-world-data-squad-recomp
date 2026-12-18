#import <AppKit/AppKit.h>

#include "controls_panel.hpp"

@interface ControlsBackground : NSView
@end

@implementation ControlsBackground

- (BOOL)isFlipped {
    return YES;
}

- (void)drawRect:(NSRect)dirty {
    [[NSColor colorWithWhite:0.07 alpha:0.86] setFill];
    [[NSBezierPath bezierPathWithRoundedRect:self.bounds xRadius:12 yRadius:12] fill];
}

@end

namespace {

constexpr CGFloat kMargin = 16, kPadding = 18, kRow = 21, kGap = 12, kColumnGap = 18;

NSWindow *g_panel = nil;

NSTextField *label(const std::string &text, NSFont *font, NSColor *color) {
    NSTextField *field = [NSTextField labelWithString:[NSString stringWithUTF8String:text.c_str()]];
    field.font = font;
    field.textColor = color;
    [field sizeToFit];
    return field;
}

NSView *controls_view(const host::Help &help) {
    NSFont *plain = [NSFont systemFontOfSize:13], *strong = [NSFont boldSystemFontOfSize:13];
    NSColor *bright = NSColor.whiteColor, *soft = [NSColor colorWithWhite:0.78 alpha:1];
    NSView *view = [[ControlsBackground alloc] initWithFrame:NSZeroRect];
    NSMutableArray<NSArray<NSTextField *> *> *rows = [NSMutableArray array];
    CGFloat keys = 0, actions = 0;
    for (const std::vector<host::HelpRow> *group : {&help.controls, &help.shortcuts})
        for (const host::HelpRow &row : *group) {
            NSTextField *key = label(row.keys, strong, bright), *action = label(row.action, plain, soft);
            keys = MAX(keys, NSWidth(key.frame));
            actions = MAX(actions, NSWidth(action.frame));
            [rows addObject:@[key, action]];
        }
    NSTextField *title = label("Controles", [NSFont boldSystemFontOfSize:15], bright);
    [title setFrameOrigin:NSMakePoint(kPadding, kPadding)];
    [view addSubview:title];
    CGFloat top = kPadding + NSHeight(title.frame) + kGap;
    for (NSUInteger index = 0; index < rows.count; ++index) {
        if (index == help.controls.size()) top += kGap;
        [rows[index][0] setFrameOrigin:NSMakePoint(kPadding, top)];
        [rows[index][1] setFrameOrigin:NSMakePoint(kPadding + keys + kColumnGap, top)];
        [view addSubview:rows[index][0]];
        [view addSubview:rows[index][1]];
        top += kRow;
    }
    const CGFloat last = rows.count ? NSHeight(rows.lastObject[0].frame) - kRow : 0;
    [view setFrameSize:NSMakeSize(kPadding + keys + kColumnGap + actions + kPadding, top + last + kPadding)];
    return view;
}

}   // namespace

namespace host {

bool controls_panel_shown() { return g_panel.parentWindow != nil; }

void place_controls_panel() {
    NSWindow *parent = g_panel.parentWindow;
    if (!parent) return;
    const NSRect content = [parent contentRectForFrameRect:parent.frame];
    const NSSize size = g_panel.frame.size;
    [g_panel setFrameOrigin:NSMakePoint(NSMaxX(content) - size.width - kMargin, NSMaxY(content) - size.height - kMargin)];
}

void show_controls_panel(void *window, const Help &help) {
    NSWindow *parent = (__bridge NSWindow *)window;
    if (!parent) return;
    if (!g_panel) {
        NSView *view = controls_view(help);
        g_panel = [[NSWindow alloc] initWithContentRect:view.frame styleMask:NSWindowStyleMaskBorderless backing:NSBackingStoreBuffered defer:NO];
        g_panel.releasedWhenClosed = NO;
        g_panel.opaque = NO;
        g_panel.backgroundColor = NSColor.clearColor;
        g_panel.hasShadow = NO;
        g_panel.ignoresMouseEvents = YES;
        g_panel.collectionBehavior = NSWindowCollectionBehaviorFullScreenAuxiliary;
        g_panel.contentView = view;
    }
    [parent addChildWindow:g_panel ordered:NSWindowAbove];
    place_controls_panel();
}

void hide_controls_panel() {
    [g_panel.parentWindow removeChildWindow:g_panel];
    [g_panel orderOut:nil];
}

bool write_controls_snapshot(const Help &help, const char *path) {
    [NSApplication sharedApplication];
    NSView *view = controls_view(help);
    NSBitmapImageRep *bitmap = [view bitmapImageRepForCachingDisplayInRect:view.bounds];
    if (!bitmap) return false;
    [view cacheDisplayInRect:view.bounds toBitmapImageRep:bitmap];
    NSData *png = [bitmap representationUsingType:NSBitmapImageFileTypePNG properties:@{}];
    return [png writeToFile:[NSString stringWithUTF8String:path] atomically:YES];
}

}   // namespace host
