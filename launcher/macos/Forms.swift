import AppKit
import UniformTypeIdentifiers

class FormView: NSView {
    static let width: CGFloat = 520
    let small = NSFont.systemFont(ofSize: NSFont.smallSystemFontSize)

    override var isFlipped: Bool { return true }

    init() {
        super.init(frame: NSRect(x: 0, y: 0, width: FormView.width, height: 0))
    }

    required init?(coder: NSCoder) {
        return nil
    }

    func place(_ view: NSView, x: CGFloat, y: CGFloat, width: CGFloat, height: CGFloat) {
        view.frame = NSRect(x: x, y: y, width: width, height: height)
        addSubview(view)
    }

    func button(_ title: String, key: String = "", action: Selector) -> NSButton {
        let button = NSButton(title: title, target: self, action: action)
        button.keyEquivalent = key
        return button
    }

    func writeSnapshot(to path: String) {
        layoutSubtreeIfNeeded()
        guard
            let bitmap = bitmapImageRepForCachingDisplay(in: bounds),
            let context = NSGraphicsContext(bitmapImageRep: bitmap)
        else {
            fail("não foi possível desenhar a janela")
        }
        NSGraphicsContext.saveGraphicsState()
        NSGraphicsContext.current = context
        effectiveAppearance.performAsCurrentDrawingAppearance {
            NSColor.windowBackgroundColor.setFill()
            bounds.fill()
        }
        NSGraphicsContext.restoreGraphicsState()
        cacheDisplay(in: bounds, to: bitmap)
        guard let png = bitmap.representation(using: .png, properties: [:]) else {
            fail("não foi possível converter o desenho da janela em PNG")
        }
        do {
            try png.write(to: URL(fileURLWithPath: path))
        } catch {
            fail("não foi possível gravar \(path): \(error.localizedDescription)")
        }
    }
}

final class LauncherForm: FormView {
    var onPlay: (Choice) -> Void = { _ in }
    var onQuit: () -> Void = {}
    var onSaves: () -> Void = {}
    var onControls: () -> Void = {}
    private var iso: String
    private var notice: String
    private let fileLabel = NSTextField(labelWithString: "")
    private let noticeLabel = NSTextField(wrappingLabelWithString: "")
    private let resolutionPopup = NSPopUpButton(frame: .zero, pullsDown: false)
    private let aspectPopup = NSPopUpButton(frame: .zero, pullsDown: false)
    private let fullscreenBox = NSButton(checkboxWithTitle: "Abrir em tela cheia", target: nil, action: nil)
    private let volumeSlider = NSSlider(value: 100, minValue: 0, maxValue: 100, target: nil, action: nil)
    private let volumeLabel = NSTextField(labelWithString: "")
    private lazy var browseButton = button("Procurar…", action: #selector(browse(_:)))
    private lazy var savesButton = button("Abrir pasta do save", action: #selector(saves(_:)))
    private lazy var controlsButton = button("Controles", action: #selector(controls(_:)))
    private lazy var quitButton = button("Sair", key: "\u{1b}", action: #selector(quit(_:)))
    private lazy var playButton = button("Jogar", key: "\r", action: #selector(play(_:)))

    init(choice: Choice, notice: String) {
        iso = choice.iso
        self.notice = notice
        super.init()
        build(choice.settings)
        refreshImage()
        refreshVolume()
    }

    required init?(coder: NSCoder) {
        return nil
    }

    private func caption(_ text: String, y: CGFloat) {
        place(NSTextField(labelWithString: text), x: 24, y: y, width: 100, height: 17)
    }

    private func build(_ settings: Settings) {
        var top: CGFloat = 24

        caption("Jogo", y: top)
        fileLabel.lineBreakMode = .byTruncatingMiddle
        place(fileLabel, x: 132, y: top, width: 250, height: 17)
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
        resolutionPopup.selectItem(at: Catalog.resolutions.firstIndex(where: { $0.lines == settings.res }) ?? 0)
        place(resolutionPopup, x: 130, y: top - 5, width: 220, height: 26)
        let hint = NSTextField(wrappingLabelWithString: Catalog.hint)
        hint.font = small
        hint.textColor = .secondaryLabelColor
        place(hint, x: 132, y: top + 24, width: 364, height: 28)
        top += 66

        caption("Proporção", y: top)
        aspectPopup.addItems(withTitles: Catalog.aspects.map { $0.title })
        aspectPopup.selectItem(at: Catalog.aspects.firstIndex(where: { $0.value == settings.aspect }) ?? 0)
        place(aspectPopup, x: 130, y: top - 5, width: 220, height: 26)
        top += 36

        caption("Tela cheia", y: top)
        fullscreenBox.state = settings.fullscreen ? .on : .off
        place(fullscreenBox, x: 132, y: top - 1, width: 300, height: 18)
        top += 34

        caption("Volume", y: top)
        volumeSlider.doubleValue = Double(settings.volume)
        volumeSlider.target = self
        volumeSlider.action = #selector(volumeChanged(_:))
        place(volumeSlider, x: 132, y: top - 2, width: 300, height: 22)
        volumeLabel.alignment = .right
        place(volumeLabel, x: 440, y: top, width: 56, height: 17)
        top += 46

        place(savesButton, x: 18, y: top, width: 160, height: 32)
        place(controlsButton, x: 180, y: top, width: 106, height: 32)
        place(quitButton, x: 300, y: top, width: 100, height: 32)
        place(playButton, x: 402, y: top, width: 100, height: 32)
        top += 44

        let footer = NSTextField(labelWithString: Catalog.footer)
        footer.font = small
        footer.textColor = .secondaryLabelColor
        footer.alignment = .center
        place(footer, x: 24, y: top, width: 472, height: 14)
        setFrameSize(NSSize(width: FormView.width, height: top + 28))
    }

    var choice: Choice {
        let settings = Settings(
            res: Catalog.resolutions[resolutionPopup.indexOfSelectedItem].lines,
            aspect: Catalog.aspects[aspectPopup.indexOfSelectedItem].value,
            fullscreen: fullscreenBox.state == .on,
            volume: Int(volumeSlider.doubleValue.rounded()))
        return Choice(settings: settings, iso: iso)
    }

    func waitForAnswer() {
        playButton.isEnabled = false
        browseButton.isEnabled = false
        controlsButton.isEnabled = false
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
        playButton.isEnabled = !iso.isEmpty && (notice.isEmpty || notice == Notice.damaged)
    }

    private func refreshVolume() {
        volumeLabel.stringValue = "\(choice.settings.volume)%"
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

    @objc private func saves(_ sender: Any?) {
        onSaves()
    }

    @objc private func controls(_ sender: Any?) {
        onControls()
    }

    @objc private func quit(_ sender: Any?) {
        onQuit()
    }

    @objc private func play(_ sender: Any?) {
        onPlay(choice)
    }
}

final class ProgressForm: FormView {
    var onCancel: () -> Void = {}
    private let bar = NSProgressIndicator()
    private let percent = NSTextField(labelWithString: "")
    private lazy var cancelButton = button("Cancelar", key: "\u{1b}", action: #selector(cancel(_:)))

    init(update: Bool) {
        super.init()
        let headline = NSTextField(labelWithString: "Processando dados do jogo…")
        headline.font = NSFont.boldSystemFont(ofSize: 15)
        place(headline, x: 24, y: 28, width: 472, height: 20)
        let detail = NSTextField(
            labelWithString: update
                ? "Esta versão do app precisa processar os dados de novo." : "Isso só acontece na primeira vez.")
        detail.textColor = .secondaryLabelColor
        place(detail, x: 24, y: 54, width: 472, height: 17)
        bar.style = .bar
        bar.isIndeterminate = false
        bar.minValue = 0
        bar.maxValue = 1
        place(bar, x: 24, y: 92, width: 412, height: 20)
        percent.alignment = .right
        place(percent, x: 440, y: 93, width: 56, height: 17)
        place(cancelButton, x: 396, y: 132, width: 106, height: 32)
        setFrameSize(NSSize(width: FormView.width, height: 184))
        show(done: 0, total: 0)
    }

    required init?(coder: NSCoder) {
        return nil
    }

    func show(done: Int, total: Int) {
        bar.doubleValue = total == 0 ? 0 : Double(done) / Double(total)
        percent.stringValue = total == 0 ? "0%" : "\(done * 100 / total)%"
    }

    func waitForCancel() {
        cancelButton.isEnabled = false
    }

    @objc private func cancel(_ sender: Any?) {
        onCancel()
    }
}

final class FailureForm: FormView {
    var onBack: () -> Void = {}
    var onRetry: () -> Void = {}
    var onLog: () -> Void = {}
    private lazy var logButton = button("Abrir registro", action: #selector(log(_:)))
    private lazy var backButton = button("Voltar", key: "\u{1b}", action: #selector(back(_:)))
    private lazy var retryButton = button("Tentar de novo", key: "\r", action: #selector(retry(_:)))

    init(title: String, detail: String, hasLog: Bool) {
        super.init()
        let headline = NSTextField(labelWithString: title)
        headline.font = NSFont.boldSystemFont(ofSize: 15)
        place(headline, x: 24, y: 28, width: 472, height: 20)
        let text = NSTextField(wrappingLabelWithString: detail)
        text.textColor = .secondaryLabelColor
        text.maximumNumberOfLines = 3
        text.cell?.truncatesLastVisibleLine = true
        text.toolTip = detail
        place(text, x: 24, y: 56, width: 472, height: 52)
        logButton.isHidden = !hasLog
        place(logButton, x: 18, y: 124, width: 130, height: 32)
        place(backButton, x: 246, y: 124, width: 110, height: 32)
        place(retryButton, x: 358, y: 124, width: 144, height: 32)
        setFrameSize(NSSize(width: FormView.width, height: 176))
    }

    func waitForAnswer() {
        for button in [logButton, backButton, retryButton] { button.isEnabled = false }
    }

    required init?(coder: NSCoder) {
        return nil
    }

    @objc private func back(_ sender: Any?) {
        onBack()
    }

    @objc private func retry(_ sender: Any?) {
        onRetry()
    }

    @objc private func log(_ sender: Any?) {
        onLog()
    }
}

enum Failure {
    static let conversion = "Não foi possível processar os dados do jogo."
    static let opening = "Não foi possível abrir o jogo."
    static let game = "O jogo parou por um erro."
    static let save = "O último save não foi gravado."
    static let saveDetail = "O jogo foi fechado no meio da gravação ou faltou espaço no disco. O save anterior foi mantido."
}

func writeAppSnapshot(_ screen: String, choice: Choice, title: String, to path: String) {
    _ = NSApplication.shared
    let form: FormView
    switch screen {
    case "launcher": form = LauncherForm(choice: choice, notice: "")
    case "controls": form = ControlsForm()
    case "damaged": form = LauncherForm(choice: choice, notice: Notice.damaged)
    case "progress", "update":
        let progress = ProgressForm(update: screen == "update")
        progress.show(done: 43, total: 100)
        form = progress
    case "failure": form = FailureForm(title: Failure.conversion, detail: "clang falhou (código 1).", hasLog: true)
    case "stopped":
        form = FailureForm(
            title: Failure.game, detail: "deadlock: every thread waits and no event is pending", hasLog: true)
    case "unsaved": form = FailureForm(title: Failure.save, detail: Failure.saveDetail, hasLog: false)
    default: fail("tela desconhecida: \(screen)")
    }
    form.writeSnapshot(to: path)
}
