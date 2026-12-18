import Foundation

struct Folders {
    let data: URL

    var preferences: URL { return data.appendingPathComponent("settings.json") }
    var saves: URL { return data.appendingPathComponent("save", isDirectory: true) }
    var states: URL { return data.appendingPathComponent("states", isDirectory: true) }
    var game: URL { return data.appendingPathComponent("game", isDirectory: true) }
    var code: URL { return data.appendingPathComponent("code", isDirectory: true) }
    var logs: URL { return data.appendingPathComponent("logs", isDirectory: true) }
    var conversionLog: URL { return logs.appendingPathComponent("conversion.log") }
    var runLog: URL { return logs.appendingPathComponent("last-run.log") }
    var runLogs: URL { return logs.appendingPathComponent("runs", isDirectory: true) }

    static var standard: Folders {
        let support = FileManager.default.urls(for: .applicationSupportDirectory, in: .userDomainMask)[0]
        return Folders(data: support.appendingPathComponent("dwds-recomp", isDirectory: true))
    }
}

func createFolder(_ folder: URL) throws {
    try FileManager.default.createDirectory(at: folder, withIntermediateDirectories: true)
}

private func boolean(_ value: Any?) -> Bool? {
    guard let number = value as? NSNumber, CFGetTypeID(number) == CFBooleanGetTypeID() else { return nil }
    return number.boolValue
}

private func whole(_ value: Any?) -> Int? {
    guard let number = value as? NSNumber, CFGetTypeID(number) != CFBooleanGetTypeID(), !CFNumberIsFloatType(number)
    else { return nil }
    return number.intValue
}

func loadChoice(_ folders: Folders) -> Choice {
    var choice = Choice()
    guard
        let data = try? Data(contentsOf: folders.preferences),
        let fields = (try? JSONSerialization.jsonObject(with: data)) as? [String: Any]
    else { return choice }
    if let lines = whole(fields["res"]), Catalog.resolutions.contains(where: { $0.lines == lines }) {
        choice.settings.res = lines
    }
    if let aspect = fields["aspect"] as? String, Catalog.aspects.contains(where: { $0.value == aspect }) {
        choice.settings.aspect = aspect
    }
    if let fullscreen = boolean(fields["fullscreen"]) { choice.settings.fullscreen = fullscreen }
    if let volume = whole(fields["volume"]), (0...100).contains(volume) { choice.settings.volume = volume }
    if let iso = fields["iso"] as? String { choice.iso = iso }
    return choice
}

func saveChoice(_ choice: Choice, _ folders: Folders) throws {
    try createFolder(folders.data)
    let options: JSONSerialization.WritingOptions = [.prettyPrinted, .sortedKeys, .withoutEscapingSlashes]
    try JSONSerialization.data(withJSONObject: choice.fields, options: options)
        .write(to: folders.preferences, options: .atomic)
}
