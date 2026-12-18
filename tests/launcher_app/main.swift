import AppKit

let scenario = CommandLine.arguments[1]
let contents = URL(fileURLWithPath: CommandLine.arguments[2], isDirectory: true)
let folders = Folders(data: URL(fileURLWithPath: CommandLine.arguments[3], isDirectory: true))
let app = NSApplication.shared
app.setActivationPolicy(.prohibited)

let viewer = FolderViewer(
    open: { print("open \($0.path)") },
    select: { print("select \($0.path)") },
    report: { _ in print("report") })
let controller: NSApplicationDelegate
if scenario.hasPrefix("run-") {
    var options = Options()
    options.title = "Teste"
    options.saves = folders.saves.path
    controller = DialogController(options: options, viewer: viewer)
} else {
    let package = Package(contents: contents, title: "Teste")!
    controller = AppController(package: package, folders: folders, viewer: viewer)
}
app.delegate = controller

func stop(_ message: String) -> Never {
    FileHandle.standardError.write(Data("\(message)\n".utf8))
    exit(9)
}

func views<Kind: NSView>(_ kind: Kind.Type) -> [Kind] {
    return app.windows.flatMap { $0.contentView?.subviews ?? [] }.compactMap { $0 as? Kind }
}

func button(_ title: String) -> NSButton {
    let limit = Date(timeIntervalSinceNow: 15)
    while Date() < limit {
        if let found = views(NSButton.self).first(where: { $0.title == title }) { return found }
        RunLoop.main.run(until: Date(timeIntervalSinceNow: 0.02))
    }
    stop("o botão \(title) não apareceu")
}

func fit(_ screen: FormView) {
    for window in app.windows where window.contentView is FormView {
        let shown = window.contentView?.frame.size ?? .zero
        if shown != screen.frame.size {
            stop("a janela tem \(Int(shown.height)) de altura e a tela \(type(of: screen)) precisa de \(Int(screen.frame.height))")
        }
    }
}

func openImpatiently() throws -> Never {
    fit(LauncherForm(choice: Choice(), notice: ""))
    button("Jogar").performClick(nil)
    let retry = button("Tentar de novo")
    fit(FailureForm(title: "", detail: "", hasLog: true))
    let back = button("Voltar")
    try FileManager.default.removeItem(at: contents.appendingPathComponent("Helpers/fail-clang"))
    retry.performClick(nil)
    retry.performClick(nil)
    back.performClick(nil)
    let limit = Date(timeIntervalSinceNow: 15)
    while Date() < limit {
        RunLoop.main.run(until: Date(timeIntervalSinceNow: 0.02))
        if views(NSButton.self).contains(where: { $0 !== retry && ["Tentar de novo", "Jogar"].contains($0.title) }) {
            stop("outra tela apareceu enquanto o jogo abria")
        }
    }
    stop("o app não terminou com o jogo")
}

func readControls() {
    views(NSSlider.self)[0].doubleValue = 35
    button("Controles").performClick(nil)
    let back = button("Voltar")
    if views(NSButton.self).contains(where: { $0.title == "Jogar" }) { stop("as duas telas ficaram juntas") }
    fit(ControlsForm())
    for label in views(NSTextField.self) where label.intrinsicContentSize.width > label.frame.width {
        stop("texto cortado: \(label.stringValue)")
    }
    back.performClick(nil)
    _ = button("Jogar")
    fit(LauncherForm(choice: Choice(), notice: ""))
    print("volume \(views(NSSlider.self)[0].integerValue)")
}

if app.windows.contains(where: { $0.isVisible }) { stop("uma janela abriu") }
switch scenario {
case "impatient": try openImpatiently()
case "app-saves", "run-saves": button("Abrir pasta do save").performClick(nil)
case "app-controls", "run-controls": readControls()
default: stop("roteiro desconhecido: \(scenario)")
}
if app.windows.contains(where: { $0.isVisible }) { stop("uma janela abriu") }
