import AppKit

struct KeyCluster {
    let title: String
    let detail: String
    let prefix: String
    let keys: [String]
}

struct KeyButton {
    let control: String
    let key: String
    let title: String
}

struct KeyShortcut {
    let keys: [String]
    let title: String
}

enum Controls {
    static let directions = ["up", "left", "down", "right"]
    static let clusters = [
        KeyCluster(
            title: "Analógico esquerdo", detail: "anda com o personagem", prefix: "lstick_",
            keys: ["I", "J", "K", "L"]),
        KeyCluster(
            title: "Analógico direito", detail: "ou no teclado numérico", prefix: "rstick_",
            keys: ["8", "4", "5", "6"]),
        KeyCluster(title: "Direcional", detail: "setas do teclado", prefix: "", keys: ["↑", "←", "↓", "→"]),
    ]
    static let buttons = [
        KeyButton(control: "cross", key: "Z", title: "✕"),
        KeyButton(control: "circle", key: "X", title: "○"),
        KeyButton(control: "square", key: "A", title: "□"),
        KeyButton(control: "triangle", key: "S", title: "△"),
        KeyButton(control: "l1", key: "Q", title: "L1"),
        KeyButton(control: "r1", key: "W", title: "R1"),
        KeyButton(control: "l2", key: "1", title: "L2"),
        KeyButton(control: "r2", key: "2", title: "R2"),
    ]
    static let menuButtons = [
        KeyButton(control: "start", key: "Enter ⏎", title: "START"),
        KeyButton(control: "select", key: "Backspace ⌫", title: "SELECT"),
    ]
    static let shortcuts = [
        KeyShortcut(keys: ["Control", "Q"], title: "Fechar o jogo"),
        KeyShortcut(keys: ["F11"], title: "Tela cheia"),
        KeyShortcut(keys: ["Tab"], title: "Mostrar os controles durante o jogo"),
    ]

    static let note = "Se o F11 sozinho não mudar a tela cheia, use Command + F11."

    static var fields: [String: Any] {
        var keys: [String: String] = [:]
        for cluster in clusters {
            for (direction, key) in zip(directions, cluster.keys) { keys[cluster.prefix + direction] = key }
        }
        for button in buttons + menuButtons { keys[button.control] = button.key }
        var actions: [String: String] = [:]
        for shortcut in shortcuts { actions[shortcut.title] = shortcut.keys.joined(separator: " + ") }
        return ["keys": keys, "shortcuts": actions, "note": note]
    }
}

final class ControlsForm: FormView {
    var onBack: () -> Void = {}
    private let capHeight: CGFloat = 26
    private let capWidth: CGFloat = 32
    private let gap: CGFloat = 4
    private let columns: [CGFloat] = [24, 262]

    override init() {
        super.init()
        let headline = NSTextField(labelWithString: "Controles no teclado")
        headline.font = NSFont.boldSystemFont(ofSize: 15)
        place(headline, x: 24, y: 24, width: 472, height: 20)
        note("Cada tecla e o botão do controle do PS2 que ela aperta.", x: 24, y: 48, width: 472)

        var top: CGFloat = 80
        for (index, cluster) in Controls.clusters.enumerated() {
            draw(cluster, x: 24 + CGFloat(index) * 160, y: top, width: 152)
        }
        top += 112

        for (index, button) in Controls.buttons.enumerated() {
            let x = 24 + CGFloat(index % 4) * 119
            draw([button.key], button.title, x: x, y: top + CGFloat(index / 4) * 34, width: 115)
        }
        top += 68
        for (x, button) in zip(columns, Controls.menuButtons) {
            draw([button.key], button.title, x: x, y: top, width: 230)
        }
        top += 44

        let line = NSBox()
        line.boxType = .separator
        place(line, x: 24, y: top, width: 472, height: 1)
        top += 14
        for (index, shortcut) in Controls.shortcuts.enumerated() {
            let last = index == Controls.shortcuts.count - 1 && index % 2 == 0
            draw(
                shortcut.keys, shortcut.title, x: columns[index % 2], y: top + CGFloat(index / 2) * 34,
                width: last ? 472 : 230)
        }
        top += CGFloat((Controls.shortcuts.count + 1) / 2) * 34
        note(Controls.note, x: 24, y: top, width: 472)
        top += 26

        note("O que não foi salvo dentro do jogo se perde ao fechar.", x: 24, y: top + 9, width: 360)
        place(
            button("Voltar", key: "\u{1b}", action: #selector(back(_:))), x: 392, y: top, width: 110, height: 32)
        setFrameSize(NSSize(width: FormView.width, height: top + 52))
    }

    required init?(coder: NSCoder) {
        return nil
    }

    private func note(_ text: String, x: CGFloat, y: CGFloat, width: CGFloat, centered: Bool = false) {
        let label = NSTextField(labelWithString: text)
        label.font = small
        label.textColor = .secondaryLabelColor
        label.alignment = centered ? .center : .natural
        place(label, x: x, y: y, width: width, height: 14)
    }

    private func cap(_ key: String, x: CGFloat, y: CGFloat) -> CGFloat {
        let label = NSTextField(labelWithString: key)
        label.alignment = .center
        let width = key.count == 1 ? capWidth : label.intrinsicContentSize.width + 18
        let box = NSBox()
        box.boxType = .custom
        box.titlePosition = .noTitle
        box.cornerRadius = 6
        box.borderColor = .tertiaryLabelColor
        box.fillColor = .controlBackgroundColor
        place(box, x: x, y: y, width: width, height: capHeight)
        place(label, x: x, y: y + 5, width: width, height: 17)
        return width
    }

    private func draw(_ keys: [String], _ title: String, x: CGFloat, y: CGFloat, width: CGFloat) {
        var at = x
        for key in keys { at += cap(key, x: at, y: y) + gap }
        place(NSTextField(labelWithString: title), x: at + 4, y: y + 5, width: x + width - at - 4, height: 17)
    }

    private func draw(_ cluster: KeyCluster, x: CGFloat, y: CGFloat, width: CGFloat) {
        let step = capWidth + gap
        let left = x + (width - 3 * capWidth - 2 * gap) / 2
        let spots = [(step, 0), (0, capHeight + gap), (step, capHeight + gap), (2 * step, capHeight + gap)]
        for (key, spot) in zip(cluster.keys, spots) { _ = cap(key, x: left + spot.0, y: y + spot.1) }
        let title = NSTextField(labelWithString: cluster.title)
        title.alignment = .center
        place(title, x: x, y: y + 62, width: width, height: 17)
        note(cluster.detail, x: x, y: y + 80, width: width, centered: true)
    }

    @objc private func back(_ sender: Any?) {
        onBack()
    }
}
