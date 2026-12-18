import AppKit

private struct Command {
    var name = ""
    var contents = ""
    var data = ""
    var iso = ""
    var title = ""
    var screen = ""
    var out = ""
}

private let commands = ["check-disc", "preferences", "plan", "convert", "play", "controls", "snapshot"]

private func parseCommand(_ arguments: [String]) -> Command {
    var command = Command()
    guard let name = arguments.first, commands.contains(name) else {
        fail("comando desconhecido: \(arguments.first ?? "nenhum")")
    }
    command.name = name
    var index = 1
    while index < arguments.count {
        let option = arguments[index]
        guard index + 1 < arguments.count else { fail("falta o valor de \(option)") }
        let value = arguments[index + 1]
        index += 2
        switch option {
        case "--contents": command.contents = value
        case "--data": command.data = value
        case "--iso": command.iso = value
        case "--title": command.title = value
        case "--screen": command.screen = value
        case "--out": command.out = value
        default: fail("opção desconhecida: \(option)")
        }
    }
    if command.contents.isEmpty || command.data.isEmpty || command.title.isEmpty {
        fail("faltam --contents, --data e --title")
    }
    return command
}

private func answer(_ ending: Ending) -> [String: Any] {
    switch ending {
    case .normal(let reason): return ["ended": "normal", "reason": reason]
    case .error(let reason): return ["ended": "error", "reason": reason]
    case .unsaved: return ["ended": "unsaved", "reason": ""]
    case .damaged: return ["ended": "damaged", "reason": ""]
    }
}

private func convert(_ iso: String, _ converter: Converter, _ package: Package) -> [String: Any] {
    let content: Data
    switch inspect(iso, expected: package.recipe.disc) {
    case .refused(let notice): return ["error": notice]
    case .accepted(let program): content = program
    }
    signal(SIGTERM, SIG_IGN)
    let stop = DispatchSource.makeSignalSource(signal: SIGTERM, queue: .global())
    stop.setEventHandler { converter.cancel() }
    stop.resume()
    defer { stop.cancel() }
    do {
        if converter.isReady {
            try converter.keep(program: content)
        } else {
            try converter.convert(program: content) { printLine(["done": $0, "total": $1]) }
        }
        return ["library": converter.library.path]
    } catch is ConversionCancelled {
        return ["cancelled": true]
    } catch {
        return ["error": error.localizedDescription]
    }
}

func runAppCommand(_ arguments: [String]) -> Never {
    let command = parseCommand(arguments)
    let folders = Folders(data: URL(fileURLWithPath: command.data, isDirectory: true))
    guard
        let package = Package(contents: URL(fileURLWithPath: command.contents, isDirectory: true), title: command.title)
    else { fail("pacote incompleto: \(command.contents)") }
    let converter = Converter(package: package, folders: folders)
    let choice = loadChoice(folders)
    switch command.name {
    case "check-disc":
        switch inspect(command.iso, expected: package.recipe.disc) {
        case .accepted: printLine(["ok": true, "notice": ""])
        case .refused(let notice): printLine(["ok": false, "notice": notice])
        }
    case "preferences":
        printLine(choice.fields)
    case "plan":
        let plan = gamePlan(choice.settings, package: package, folders: folders, library: converter.library)
        printLine(["argv": [plan.program.path] + plan.arguments, "env": plan.environment])
    case "controls":
        printLine(Controls.fields)
    case "convert":
        printLine(convert(command.iso, converter, package))
    case "play":
        let converted = convert(choice.iso, converter, package)
        guard converted["library"] != nil else {
            printLine(converted)
            break
        }
        do {
            try prepareGame(choice.iso, package: package, folders: folders)
            let plan = gamePlan(choice.settings, package: package, folders: folders, library: converter.library)
            let ending = try runGame(plan, folders: folders)
            if case .damaged = ending { converter.discard() }
            printLine(answer(ending))
        } catch {
            printLine(["error": error.localizedDescription])
        }
    default:
        writeAppSnapshot(command.screen, choice: choice, title: command.title, to: command.out)
    }
    exit(0)
}
