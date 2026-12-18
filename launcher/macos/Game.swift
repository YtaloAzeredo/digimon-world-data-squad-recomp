import Foundation

struct GamePlan {
    let program: URL
    let arguments: [String]
    let environment: [String: String]
}

enum Ending {
    case normal(reason: String)
    case error(reason: String)
    case unsaved
    case damaged
}

private let scales = [480: 1, 720: 2, 1080: 3, 1440: 4, 2160: 5]
private let normalReasons = ["window closed", "quit shortcut", "Exit", "frame limit reached"]
private let cannotLoadLibrary: Int32 = 3
private let keptLogs = 20
private let cardBytes = 8_650_752

func gamePlan(_ settings: Settings, package: Package, folders: Folders, library: URL) -> GamePlan {
    let sides = settings.aspect.split(separator: ":").compactMap { Double($0) }
    let height = settings.res < 1080 ? settings.res * 2 : settings.res
    let width = Int((Double(height) * sides[0] / sides[1]).rounded(.toNearestOrEven))
    var arguments = [
        folders.game.appendingPathComponent(package.recipe.disc.name).path, "--disc",
        folders.game.appendingPathComponent("disc.iso").path, "--window", "--memcard",
        folders.saves.appendingPathComponent(cardName).path,
    ]
    if settings.fullscreen { arguments.append("--fullscreen") }
    return GamePlan(
        program: package.game, arguments: arguments,
        environment: [
            "PS2_VOLUME": "\(settings.volume)",
            "PS2_ASPECT": settings.aspect,
            "PS2_SCALE": "\(scales[settings.res] ?? 1)",
            "PS2_WINDOW_SIZE": "\(width)x\(height)",
            "PS2_WINDOW_TITLE": package.title,
            "PS2_STATE_DIR": folders.states.path,
            "PS2_TITLE_STATS": "1",
            "PS2_QUIT_KEYS": "ctrl+q",
            "PS2_QUIT_PAD": "select+start",
            "PS2_HELP_KEY": "tab",
            "PS2_GAME_LIB": library.path,
        ])
}

private func canonical(_ path: String) -> String {
    guard let resolved = realpath(path, nil) else { return path }
    defer { free(resolved) }
    return String(cString: resolved)
}

private func checkCard(_ card: URL) throws {
    let attributes = try? FileManager.default.attributesOfItem(atPath: canonical(card.path))
    guard let size = attributes?[.size] as? Int, size != 0, size != cardBytes else { return }
    throw Problem(
        message: "O arquivo \(card.lastPathComponent) da pasta save não é um memory card de 8 MB (\(cardBytes) bytes), "
            + "o único tamanho que o jogo aceita. Troque ou tire esse arquivo.")
}

private func linkImage(_ iso: String, at link: URL) throws {
    let files = FileManager.default
    let target = canonical(iso)
    let kind = (try? files.attributesOfItem(atPath: link.path))?[.type] as? FileAttributeType
    if kind == .typeSymbolicLink {
        if (try? files.destinationOfSymbolicLink(atPath: link.path)) == target { return }
        try files.removeItem(at: link)
    } else if kind != nil {
        if canonical(link.path) == target { return }
        throw Problem(message: "O arquivo disc.iso da pasta game não é um link do app. Tire esse arquivo de lá.")
    }
    try files.createSymbolicLink(atPath: link.path, withDestinationPath: target)
}

func prepareGame(_ iso: String, package: Package, folders: Folders) throws {
    let files = FileManager.default
    try checkCard(folders.saves.appendingPathComponent(cardName))
    let programs = folders.game.appendingPathComponent("vu1", isDirectory: true)
    for folder in [folders.saves, folders.states, programs, folders.logs] { try createFolder(folder) }
    let entries = folders.game.appendingPathComponent("entries.txt")
    if !files.fileExists(atPath: entries.path) {
        try files.copyItem(at: package.conversion.appendingPathComponent("entries.txt"), to: entries)
    }
    try linkImage(iso, at: folders.game.appendingPathComponent("disc.iso"))
}

private func keepPreviousLog(_ folders: Folders) throws {
    let files = FileManager.default
    guard let attributes = try? files.attributesOfItem(atPath: folders.runLog.path) else { return }
    try createFolder(folders.runLogs)
    let format = DateFormatter()
    format.locale = Locale(identifier: "en_US_POSIX")
    format.dateFormat = "yyyy-MM-dd-HHmmss"
    let stamp = format.string(from: attributes[.modificationDate] as? Date ?? Date())
    var target = folders.runLogs.appendingPathComponent("\(stamp).log")
    var copy = 2
    while files.fileExists(atPath: target.path) {
        target = folders.runLogs.appendingPathComponent("\(stamp)-\(copy).log")
        copy += 1
    }
    try files.moveItem(at: folders.runLog, to: target)
    let kept = try files.contentsOfDirectory(atPath: folders.runLogs.path).sorted()
    for name in kept.dropLast(keptLogs) {
        try files.removeItem(at: folders.runLogs.appendingPathComponent(name))
    }
}

private func logged(_ mark: String, in log: URL) -> String? {
    guard let content = try? Data(contentsOf: log) else { return nil }
    for line in String(decoding: content, as: UTF8.self).split(whereSeparator: { $0.isNewline })
    where line.hasPrefix(mark) {
        return line.dropFirst(mark.count).trimmingCharacters(in: .whitespaces)
    }
    return nil
}

func runGame(_ plan: GamePlan, folders: Folders) throws -> Ending {
    try createFolder(folders.logs)
    try keepPreviousLog(folders)
    FileManager.default.createFile(atPath: folders.runLog.path, contents: nil)
    let log = try FileHandle(forWritingTo: folders.runLog)
    defer { try? log.close() }
    let process = Process()
    let ended = DispatchSemaphore(value: 0)
    process.executableURL = plan.program
    process.arguments = plan.arguments
    process.environment = ProcessInfo.processInfo.environment.merging(plan.environment) { $1 }
    process.qualityOfService = .userInteractive
    process.standardInput = FileHandle.nullDevice
    process.standardOutput = log
    process.standardError = log
    process.terminationHandler = { _ in ended.signal() }
    try process.run()
    ended.wait()
    let reason = logged("[ee] halted: ", in: folders.runLog) ?? ""
    let status = process.terminationStatus
    if process.terminationReason == .uncaughtSignal { return .error(reason: reason.isEmpty ? "sinal \(status)" : reason) }
    if status == cannotLoadLibrary { return .damaged }
    if status != 0 { return .error(reason: reason.isEmpty ? "código \(status)" : reason) }
    if !reason.isEmpty && !normalReasons.contains(reason) { return .error(reason: reason) }
    return logged("[mc] not saved: ", in: folders.runLog) == nil ? .normal(reason: reason) : .unsaved
}
