import AppKit

final class AppController: NSObject, NSApplicationDelegate {
    private let package: Package
    private let folders: Folders
    private let viewer: FolderViewer
    private let host: WindowHost
    private var choice: Choice
    private var converter: Converter?
    private var quitting = false
    private var busy = false

    init(package: Package, folders: Folders, viewer: FolderViewer = FolderViewer()) {
        self.package = package
        self.folders = folders
        self.viewer = viewer
        host = WindowHost(title: package.title)
        choice = loadChoice(folders)
        super.init()
        showLauncher()
    }

    func applicationDidFinishLaunching(_ notification: Notification) {
        host.open()
    }

    func applicationShouldTerminate(_ sender: NSApplication) -> NSApplication.TerminateReply {
        guard let converter = converter else { return .terminateNow }
        quitting = true
        converter.cancel()
        return .terminateLater
    }

    private func showLauncher(notice: String = "") {
        busy = false
        let form = LauncherForm(choice: choice, notice: notice)
        form.onQuit = { NSApp.terminate(nil) }
        form.onSaves = { [viewer, folders] in viewer.showSaves(folders.saves) }
        form.onControls = { [host, weak form] in
            if let form = form { host.showControls(from: form) }
        }
        form.onPlay = { [weak self, weak form] in
            form?.waitForAnswer()
            self?.play($0)
        }
        host.show(form)
    }

    private func play(_ chosen: Choice) {
        if busy { return }
        busy = true
        choice = chosen
        let expected = package.recipe.disc
        DispatchQueue.global(qos: .userInitiated).async {
            let verdict = inspect(chosen.iso, expected: expected)
            DispatchQueue.main.async {
                switch verdict {
                case .refused(let notice):
                    self.showLauncher(notice: notice)
                case .accepted(let program):
                    try? saveChoice(chosen, self.folders)
                    self.openGame(program)
                }
            }
        }
    }

    private func openGame(_ program: Data) {
        let converter = Converter(package: package, folders: folders)
        if converter.isReady {
            launch(converter, program)
            return
        }
        let form = ProgressForm(update: converter.replacesOlderVersion)
        form.onCancel = { [weak form] in
            form?.waitForCancel()
            converter.cancel()
        }
        host.show(form)
        self.converter = converter
        let activity = ProcessInfo.processInfo.beginActivity(
            options: .userInitiated, reason: "Processando dados do jogo")
        DispatchQueue.global(qos: .userInitiated).async {
            let result = Result {
                try converter.convert(program: program) { done, total in
                    DispatchQueue.main.async { form.show(done: done, total: total) }
                }
            }
            DispatchQueue.main.async {
                ProcessInfo.processInfo.endActivity(activity)
                self.converter = nil
                self.finish(converter, program, result)
            }
        }
    }

    private func finish(_ converter: Converter, _ program: Data, _ result: Result<Void, Error>) {
        if quitting {
            NSApp.reply(toApplicationShouldTerminate: true)
            return
        }
        switch result {
        case .success:
            launch(converter, program)
        case .failure(let failure as Problem):
            showFailure(Failure.conversion, detail: failure.message, log: folders.conversionLog)
        case .failure:
            showLauncher()
        }
    }

    private func launch(_ converter: Converter, _ program: Data) {
        let plan = gamePlan(choice.settings, package: package, folders: folders, library: converter.library)
        do {
            try converter.keep(program: program)
            try prepareGame(choice.iso, package: package, folders: folders)
        } catch {
            showFailure(Failure.opening, detail: error.localizedDescription, log: nil)
            return
        }
        host.hide()
        NSApp.setActivationPolicy(.accessory)
        DispatchQueue.global(qos: .userInitiated).async {
            let result = Result { try runGame(plan, folders: self.folders) }
            DispatchQueue.main.async { self.gameEnded(converter, result) }
        }
    }

    private func gameEnded(_ converter: Converter, _ result: Result<Ending, Error>) {
        switch result {
        case .success(.normal):
            NSApp.terminate(nil)
            return
        case .success(.damaged):
            converter.discard()
            showLauncher(notice: Notice.damaged)
        case .success(.unsaved):
            showFailure(Failure.save, detail: Failure.saveDetail, log: folders.runLog)
        case .success(.error(let reason)):
            showFailure(Failure.game, detail: reason, log: folders.runLog)
        case .failure(let error):
            showFailure(Failure.opening, detail: error.localizedDescription, log: nil)
        }
        NSApp.setActivationPolicy(.regular)
        host.present()
    }

    private func showFailure(_ title: String, detail: String, log: URL?) {
        busy = false
        let found = log.flatMap { FileManager.default.fileExists(atPath: $0.path) ? $0 : nil }
        let form = FailureForm(title: title, detail: detail, hasLog: found != nil)
        form.onBack = { [weak self] in self?.showLauncher() }
        form.onRetry = { [weak self, weak form] in
            guard let self = self else { return }
            form?.waitForAnswer()
            self.play(self.choice)
        }
        form.onLog = { if let log = found { NSWorkspace.shared.open(log) } }
        host.show(form)
    }

    @objc private func showAbout(_ sender: Any?) {
        NSApp.orderFrontStandardAboutPanel(options: [.credits: aboutCredits()])
    }

    @objc private func openData(_ sender: Any?) {
        try? createFolder(folders.saves)
        NSWorkspace.shared.open(folders.data)
    }

    @objc private func openLicenses(_ sender: Any?) {
        NSWorkspace.shared.open(package.contents.appendingPathComponent("Resources/licenses", isDirectory: true))
    }

    func menu() -> NSMenu {
        let bar = NSMenu()
        let entry = NSMenuItem()
        let menu = NSMenu()
        let items: [(String, Selector)] = [
            ("Sobre o \(package.title)", #selector(showAbout(_:))),
            ("Licenças", #selector(openLicenses(_:))),
            ("Abrir pasta de dados", #selector(openData(_:))),
        ]
        for (title, action) in items {
            menu.addItem(withTitle: title, action: action, keyEquivalent: "").target = self
        }
        menu.addItem(.separator())
        menu.addItem(withTitle: "Sair", action: #selector(NSApplication.terminate(_:)), keyEquivalent: "q")
        entry.submenu = menu
        bar.addItem(entry)
        return bar
    }
}

private func aboutCredits() -> NSAttributedString {
    let center = NSMutableParagraphStyle()
    center.alignment = .center
    return NSAttributedString(
        string: "Projeto de fãs, não oficial, sem vínculo com Bandai Namco, Toei Animation ou Sony. "
            + "Nada do jogo vem neste app: é preciso ter o próprio disco do jogo (SLUS-215.98, NTSC-U).",
        attributes: [
            .font: NSFont.systemFont(ofSize: NSFont.smallSystemFontSize),
            .foregroundColor: NSColor.labelColor,
            .paragraphStyle: center,
        ])
}
