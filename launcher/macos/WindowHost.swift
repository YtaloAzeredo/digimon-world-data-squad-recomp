import AppKit

final class WindowHost: NSObject, NSWindowDelegate {
    var onClose: () -> Void = { NSApp.terminate(nil) }
    private let window: NSWindow

    init(title: String) {
        window = NSWindow(
            contentRect: NSRect(x: 0, y: 0, width: FormView.width, height: 324),
            styleMask: [.titled, .closable, .miniaturizable],
            backing: .buffered,
            defer: false
        )
        super.init()
        window.title = title
        window.isReleasedWhenClosed = false
        window.delegate = self
    }

    func show(_ form: FormView) {
        let top = window.frame.maxY
        let size = form.frame.size
        window.contentView = form
        window.setContentSize(size)
        window.setFrameTopLeftPoint(NSPoint(x: window.frame.minX, y: top))
    }

    func showControls(from form: FormView) {
        let controls = ControlsForm()
        controls.onBack = { [weak self] in self?.show(form) }
        show(controls)
    }

    func open() {
        window.center()
        present()
    }

    func present() {
        window.makeKeyAndOrderFront(nil)
        window.orderFrontRegardless()
        NSApp.activate(ignoringOtherApps: true)
    }

    func hide() {
        window.orderOut(nil)
    }

    func windowShouldClose(_ sender: NSWindow) -> Bool {
        onClose()
        return false
    }
}
