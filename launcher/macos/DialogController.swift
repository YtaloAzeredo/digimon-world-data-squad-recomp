import AppKit

final class DialogController: NSObject, NSApplicationDelegate {
    private let host: WindowHost
    let form: LauncherForm

    init(options: Options, viewer: FolderViewer = FolderViewer()) {
        host = WindowHost(title: options.title)
        form = LauncherForm(choice: options.choice, notice: options.notice)
        super.init()
        form.onQuit = { NSApp.terminate(nil) }
        form.onSaves = { viewer.showSaves(URL(fileURLWithPath: options.saves, isDirectory: true)) }
        form.onControls = { [host, form] in host.showControls(from: form) }
        form.onPlay = {
            printLine($0.fields)
            exit(0)
        }
        host.show(form)
    }

    func applicationDidFinishLaunching(_ notification: Notification) {
        host.open()
    }
}

func dialogMenu() -> NSMenu {
    let bar = NSMenu()
    let entry = NSMenuItem()
    let menu = NSMenu()
    menu.addItem(withTitle: "Sair", action: #selector(NSApplication.terminate(_:)), keyEquivalent: "q")
    entry.submenu = menu
    bar.addItem(entry)
    return bar
}
