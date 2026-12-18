import AppKit

let cardName = "dwds.ps2"

struct FolderViewer {
    var open: (URL) -> Void = { NSWorkspace.shared.open($0) }
    var select: (URL) -> Void = { NSWorkspace.shared.activateFileViewerSelecting([$0]) }
    var report: (Error) -> Void = { NSApp.presentError($0) }

    func showSaves(_ folder: URL) {
        do {
            try createFolder(folder)
        } catch {
            report(error)
            return
        }
        let card = folder.appendingPathComponent(cardName)
        if FileManager.default.fileExists(atPath: card.path) {
            select(card)
        } else {
            open(folder)
        }
    }
}
