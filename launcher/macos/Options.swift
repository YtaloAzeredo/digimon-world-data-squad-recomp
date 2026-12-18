import Foundation

struct Options {
    var choice = Choice()
    var notice = ""
    var saves = ""
    var title = ""
    var snapshot = ""
    var selfTest = false
}

private let valued = ["--res", "--aspect", "--volume", "--fullscreen", "--iso", "--notice", "--saves", "--title", "--snapshot"]
private let required = ["--res", "--aspect", "--volume", "--fullscreen", "--title", "--saves"]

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
        guard valued.contains(name) else { fail("opção desconhecida: \(name)") }
        guard index < arguments.count else { fail("falta o valor de \(name)") }
        let value = arguments[index]
        index += 1
        seen.insert(name)
        switch name {
        case "--res":
            guard let lines = Int(value), Catalog.resolutions.contains(where: { $0.lines == lines }) else {
                fail("resolução inválida: \(value)")
            }
            options.choice.settings.res = lines
        case "--aspect":
            guard Catalog.aspects.contains(where: { $0.value == value }) else { fail("proporção inválida: \(value)") }
            options.choice.settings.aspect = value
        case "--volume":
            guard let volume = Int(value), (0...100).contains(volume) else { fail("volume inválido: \(value)") }
            options.choice.settings.volume = volume
        case "--fullscreen":
            guard value == "0" || value == "1" else { fail("tela cheia inválida: \(value) (use 0 ou 1)") }
            options.choice.settings.fullscreen = value == "1"
        case "--iso":
            options.choice.iso = value
        case "--notice":
            options.notice = value
        case "--saves":
            options.saves = value
        case "--title":
            options.title = value
        default:
            options.snapshot = value
        }
    }
    for name in required where !seen.contains(name) {
        fail("falta a opção \(name)")
    }
    if !options.snapshot.isEmpty && !options.selfTest {
        fail("--snapshot só vale junto com --self-test")
    }
    return options
}
