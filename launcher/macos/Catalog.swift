import Foundation

enum Catalog {
    static let resolutions: [(lines: Int, title: String)] = [
        (480, "480p (original)"), (720, "720p"), (1080, "1080p"), (1440, "1440p"), (2160, "4K"),
    ]
    static let aspects: [(value: String, title: String)] = [
        ("4:3", "4:3 (original)"), ("16:9", "16:9"), ("21:9", "21:9"),
    ]
    static let hint = "Resoluções altas pesam na placa de vídeo. Se o jogo engasgar, escolha uma menor."
    static let footer = "Projeto de fãs, não oficial. É preciso ter o próprio disco."
}

enum Notice {
    static let pick = "Escolha a imagem do jogo em “Procurar…”."
    static let missing = "Arquivo não encontrado. Escolha a imagem do jogo em “Procurar…”."
    static let wrong = "Este arquivo não é o disco suportado (SLUS-215.98, NTSC-U). Escolha outro em “Procurar…”."
    static let unreadable = "Não foi possível ler este arquivo. Escolha outro em “Procurar…”."
    static let damaged = "Os dados processados estavam danificados. Clique em “Jogar” para processar de novo."
}

struct Settings: Equatable {
    var res = 1080
    var aspect = "16:9"
    var fullscreen = false
    var volume = 100
}

struct Choice: Equatable {
    var settings = Settings()
    var iso = ""

    var fields: [String: Any] {
        return [
            "res": settings.res,
            "aspect": settings.aspect,
            "fullscreen": settings.fullscreen,
            "volume": settings.volume,
            "iso": iso,
        ]
    }
}

struct Problem: LocalizedError {
    let message: String

    var errorDescription: String? { return message }
}

func fail(_ message: String) -> Never {
    FileHandle.standardError.write(Data("dwds-launcher: \(message)\n".utf8))
    exit(2)
}

func printLine(_ fields: [String: Any]) {
    guard
        let line = try? JSONSerialization.data(withJSONObject: fields, options: [.sortedKeys, .withoutEscapingSlashes])
    else {
        fail("não foi possível montar a resposta")
    }
    FileHandle.standardOutput.write(line + Data("\n".utf8))
}
