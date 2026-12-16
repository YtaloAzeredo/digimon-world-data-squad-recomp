import AppKit
import UniformTypeIdentifiers

enum Catalog {
    static let title = "Digimon World Data Squad - Recomp"
    static let resolutions: [(lines: Int, title: String)] = [
        (480, "480p (original)"), (720, "720p"), (1080, "1080p"), (1440, "1440p"), (2160, "4K"),
    ]
    static let aspects: [(value: String, title: String)] = [
        ("4:3", "4:3 (original)"), ("16:9", "16:9"), ("21:9", "21:9"),
    ]
    static let valued = ["--res", "--aspect", "--volume", "--fullscreen", "--iso", "--notice", "--snapshot"]
    static let required = ["--res", "--aspect", "--volume", "--fullscreen"]
    static let hint = "Resoluções altas pesam na placa de vídeo. Se o jogo engasgar, escolha uma menor."
}

struct Options {
    var res = 0
    var aspect = ""
    var volume = 0
    var fullscreen = false
    var iso = ""
    var notice = ""
    var snapshot = ""
    var selfTest = false
}

func fail(_ message: String) -> Never {
    FileHandle.standardError.write(Data("dwds-launcher: \(message)\n".utf8))
    exit(2)
}

func parseOptions(_ arguments: [String]) -> Options {
    var options = Options()
    var seen = Set<String>()
    var index = 0
    while index < arguments.count {
        let name = arguments[index]
        index += 1
        if name == "--self-test" {
            options.selfTest = true
            continue
        }
        guard Catalog.valued.contains(name) else { fail("opção desconhecida: \(name)") }
        guard index < arguments.count else { fail("falta o valor de \(name)") }
        let value = arguments[index]
        index += 1
        seen.insert(name)
        switch name {
        case "--res":
            guard let lines = Int(value), Catalog.resolutions.contains(where: { $0.lines == lines }) else {
                fail("resolução inválida: \(value)")
            }
            options.res = lines
        case "--aspect":
            guard Catalog.aspects.contains(where: { $0.value == value }) else { fail("proporção inválida: \(value)") }
            options.aspect = value
        case "--volume":
            guard let volume = Int(value), (0...100).contains(volume) else { fail("volume inválido: \(value)") }
            options.volume = volume
        case "--fullscreen":
            guard value == "0" || value == "1" else { fail("tela cheia inválida: \(value) (use 0 ou 1)") }
            options.fullscreen = value == "1"
        case "--iso":
            options.iso = value
        case "--notice":
            options.notice = value
        default:
            options.snapshot = value
        }
    }
    for name in Catalog.required where !seen.contains(name) {
        fail("falta a opção \(name)")
    }
    if !options.snapshot.isEmpty && !options.selfTest {
        fail("--snapshot só vale junto com --self-test")
    }
    return options
}

final class FormView: NSView {
    override var isFlipped: Bool { return true }
}

final class Launcher: NSObject, NSApplicationDelegate {
    private var iso: String
    private var notice: String
    private let window: NSWindow
    private let form = FormView(frame: NSRect(x: 0, y: 0, width: 520, height: 324))
    private let fileLabel = NSTextField(labelWithString: "")
    private let noticeLabel = NSTextField(wrappingLabelWithString: "")
    private let resolutionPopup = NSPopUpButton(frame: .zero, pullsDown: false)
    private let aspectPopup = NSPopUpButton(frame: .zero, pullsDown: false)
    private let fullscreenBox = NSButton(checkboxWithTitle: "Abrir em tela cheia", target: nil, action: nil)
    private let volumeSlider = NSSlider(value: 100, minValue: 0, maxValue: 100, target: nil, action: nil)
    private let volumeLabel = NSTextField(labelWithString: "")
    private let browseButton = NSButton(title: "Procurar…", target: nil, action: nil)
    private let quitButton = NSButton(title: "Sair", target: nil, action: nil)
    private let playButton = NSButton(title: "Jogar", target: nil, action: nil)

    init(options: Options) {
        iso = options.iso
        notice = options.notice
        window = NSWindow(
            contentRect: form.frame,
            styleMask: [.titled, .closable, .miniaturizable],
            backing: .buffered,
            defer: false
        )
        super.init()
        window.title = Catalog.title
        window.isReleasedWhenClosed = false
        window.contentView = form
        build(options)
        refreshImage()
        refreshVolume()
    }

    private func place(_ view: NSView, x: CGFloat, y: CGFloat, width: CGFloat, height: CGFloat) {
        view.frame = NSRect(x: x, y: y, width: width, height: height)
        form.addSubview(view)
    }

    private func caption(_ text: String, y: CGFloat) {
        place(NSTextField(labelWithString: text), x: 24, y: y, width: 100, height: 17)
    }

    private func build(_ options: Options) {
        let small = NSFont.systemFont(ofSize: NSFont.smallSystemFontSize)
        var top: CGFloat = 24

        caption("Jogo", y: top)
        fileLabel.lineBreakMode = .byTruncatingMiddle
        place(fileLabel, x: 132, y: top, width: 250, height: 17)
        browseButton.target = self
        browseButton.action = #selector(browse(_:))
        place(browseButton, x: 388, y: top - 7, width: 114, height: 32)
        top += 24
        if !notice.isEmpty {
            noticeLabel.font = small
            noticeLabel.textColor = .systemRed
            noticeLabel.maximumNumberOfLines = 2
            noticeLabel.cell?.truncatesLastVisibleLine = true
            place(noticeLabel, x: 132, y: top, width: 364, height: 30)
            top += 34
        }

        top += 12
        caption("Resolução", y: top)
        resolutionPopup.addItems(withTitles: Catalog.resolutions.map { $0.title })
        resolutionPopup.selectItem(at: Catalog.resolutions.firstIndex(where: { $0.lines == options.res }) ?? 0)
        place(resolutionPopup, x: 130, y: top - 5, width: 220, height: 26)
        let hint = NSTextField(wrappingLabelWithString: Catalog.hint)
        hint.font = small
        hint.textColor = .secondaryLabelColor
        place(hint, x: 132, y: top + 24, width: 364, height: 28)
        top += 66

        caption("Proporção", y: top)
        aspectPopup.addItems(withTitles: Catalog.aspects.map { $0.title })
        aspectPopup.selectItem(at: Catalog.aspects.firstIndex(where: { $0.value == options.aspect }) ?? 0)
        place(aspectPopup, x: 130, y: top - 5, width: 220, height: 26)
        top += 36

        caption("Tela cheia", y: top)
        fullscreenBox.state = options.fullscreen ? .on : .off
        place(fullscreenBox, x: 132, y: top - 1, width: 300, height: 18)
        top += 34

        caption("Volume", y: top)
        volumeSlider.doubleValue = Double(options.volume)
        volumeSlider.target = self
        volumeSlider.action = #selector(volumeChanged(_:))
        place(volumeSlider, x: 132, y: top - 2, width: 300, height: 22)
        volumeLabel.alignment = .right
        place(volumeLabel, x: 440, y: top, width: 56, height: 17)
        top += 46

        quitButton.target = self
        quitButton.action = #selector(cancel(_:))
        quitButton.keyEquivalent = "\u{1b}"
        place(quitButton, x: 300, y: top, width: 100, height: 32)
        playButton.target = self
        playButton.action = #selector(play(_:))
        playButton.keyEquivalent = "\r"
        place(playButton, x: 402, y: top, width: 100, height: 32)
        window.setContentSize(NSSize(width: form.frame.width, height: top + 52))
    }

    private var volume: Int {
        return Int(volumeSlider.doubleValue.rounded())
    }

    private func refreshImage() {
        if iso.isEmpty {
            fileLabel.stringValue = "Nenhuma imagem escolhida"
            fileLabel.textColor = .secondaryLabelColor
            fileLabel.toolTip = nil
        } else {
            fileLabel.stringValue = (iso as NSString).lastPathComponent
            fileLabel.textColor = .labelColor
            fileLabel.toolTip = iso
        }
        noticeLabel.stringValue = notice
        noticeLabel.isHidden = notice.isEmpty
        noticeLabel.toolTip = notice.isEmpty ? nil : notice
        playButton.isEnabled = !iso.isEmpty && notice.isEmpty
    }

    private func refreshVolume() {
        volumeLabel.stringValue = "\(volume)%"
    }

    @objc private func volumeChanged(_ sender: Any?) {
        refreshVolume()
    }

    @objc private func browse(_ sender: Any?) {
        let panel = NSOpenPanel()
        panel.title = "Escolha a imagem do jogo"
        panel.prompt = "Escolher"
        panel.canChooseFiles = true
        panel.canChooseDirectories = false
        panel.allowsMultipleSelection = false
        if let image = UTType(filenameExtension: "iso") {
            panel.allowedContentTypes = [image]
        }
        if !iso.isEmpty {
            panel.directoryURL = URL(fileURLWithPath: iso).deletingLastPathComponent()
        }
        guard panel.runModal() == .OK, let url = panel.url else { return }
        iso = url.path
        notice = ""
        refreshImage()
    }

    @objc private func cancel(_ sender: Any?) {
        NSApp.terminate(nil)
    }

    @objc private func play(_ sender: Any?) {
        printChoice()
        exit(0)
    }

    func printChoice() {
        let choice: [String: Any] = [
            "res": Catalog.resolutions[resolutionPopup.indexOfSelectedItem].lines,
            "aspect": Catalog.aspects[aspectPopup.indexOfSelectedItem].value,
            "fullscreen": fullscreenBox.state == .on,
            "volume": volume,
            "iso": iso,
        ]
        guard
            let line = try? JSONSerialization.data(
                withJSONObject: choice, options: [.sortedKeys, .withoutEscapingSlashes])
        else {
            fail("não foi possível montar a resposta")
        }
        FileHandle.standardOutput.write(line)
        FileHandle.standardOutput.write(Data("\n".utf8))
    }

    func writeSnapshot(to path: String) {
        form.layoutSubtreeIfNeeded()
        guard
            let bitmap = form.bitmapImageRepForCachingDisplay(in: form.bounds),
            let context = NSGraphicsContext(bitmapImageRep: bitmap)
        else {
            fail("não foi possível desenhar a janela")
        }
        NSGraphicsContext.saveGraphicsState()
        NSGraphicsContext.current = context
        form.effectiveAppearance.performAsCurrentDrawingAppearance {
            NSColor.windowBackgroundColor.setFill()
            form.bounds.fill()
        }
        NSGraphicsContext.restoreGraphicsState()
        form.cacheDisplay(in: form.bounds, to: bitmap)
        guard let png = bitmap.representation(using: .png, properties: [:]) else {
            fail("não foi possível converter o desenho da janela em PNG")
        }
        do {
            try png.write(to: URL(fileURLWithPath: path))
        } catch {
            fail("não foi possível gravar \(path): \(error.localizedDescription)")
        }
    }

    func mainMenu() -> NSMenu {
        let bar = NSMenu()
        let entry = NSMenuItem()
        let menu = NSMenu()
        menu.addItem(withTitle: "Sair", action: #selector(NSApplication.terminate(_:)), keyEquivalent: "q")
        entry.submenu = menu
        bar.addItem(entry)
        return bar
    }

    func applicationDidFinishLaunching(_ notification: Notification) {
        window.center()
        window.makeKeyAndOrderFront(nil)
        window.orderFrontRegardless()
        NSApp.activate(ignoringOtherApps: true)
    }

    func applicationShouldTerminateAfterLastWindowClosed(_ sender: NSApplication) -> Bool {
        return true
    }
}

let options = parseOptions(Array(CommandLine.arguments.dropFirst()))
let app = NSApplication.shared
let launcher = Launcher(options: options)
if options.selfTest {
    if !options.snapshot.isEmpty {
        launcher.writeSnapshot(to: options.snapshot)
    }
    launcher.printChoice()
    exit(0)
}
app.delegate = launcher
app.setActivationPolicy(.regular)
app.mainMenu = launcher.mainMenu()
app.run()
