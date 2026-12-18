import CryptoKit
import Foundation

struct DiscIdentity: Decodable {
    let name: String
    let boot: String
    let sha1: String
}

enum Verdict {
    case accepted(program: Data)
    case refused(notice: String)
}

private struct WrongDisc: Error {}

private struct Extent {
    let start: UInt64
    let size: UInt64

    init(record: Data) {
        start = UInt64(Extent.number(record, at: 2)) * Disc.sector
        size = UInt64(Extent.number(record, at: 10))
    }

    private static func number(_ record: Data, at offset: Int) -> UInt32 {
        return (0..<4).reduce(0) { $0 | UInt32(record[record.startIndex + offset + $1]) << (8 * UInt32($1)) }
    }
}

private struct Disc {
    static let sector: UInt64 = 2048
    private let handle: FileHandle
    private let total: UInt64
    private let directory: Data

    init(_ url: URL) throws {
        handle = try FileHandle(forReadingFrom: url)
        total = try handle.seekToEnd()
        let primary = try Disc.read(handle, total, start: 16 * Disc.sector, size: Disc.sector)
        guard primary[0] == 1, primary[1..<6].elementsEqual("CD001".utf8) else { throw WrongDisc() }
        let root = Extent(record: Data(primary[156..<190]))
        directory = try Disc.read(handle, total, start: root.start, size: root.size)
    }

    private static func read(_ handle: FileHandle, _ total: UInt64, start: UInt64, size: UInt64) throws -> Data {
        guard start + size <= total else { throw WrongDisc() }
        guard size > 0 else { return Data() }
        try handle.seek(toOffset: start)
        guard let data = try handle.read(upToCount: Int(size)), data.count == Int(size) else { throw WrongDisc() }
        return data
    }

    func file(_ name: String) throws -> Data {
        var offset = 0
        while offset < directory.count {
            let length = Int(directory[offset])
            if length == 0 {
                offset = (offset / Int(Disc.sector) + 1) * Int(Disc.sector)
                continue
            }
            let record = Data(directory[offset..<min(offset + length, directory.count)])
            offset += length
            guard record.count >= 34, record[25] & 2 == 0 else { continue }
            let found = record[33..<min(33 + Int(record[32]), record.count)].prefix { $0 != UInt8(ascii: ";") }
            if String(decoding: found, as: UTF8.self).uppercased() == name.uppercased() {
                let extent = Extent(record: record)
                return try Disc.read(handle, total, start: extent.start, size: extent.size)
            }
        }
        throw WrongDisc()
    }
}

private func bootProgram(_ configuration: Data) -> String? {
    let text = String(decoding: configuration, as: UTF8.self)
    for line in text.components(separatedBy: .newlines) {
        let parts = line.split(separator: "=", maxSplits: 1)
        guard parts.count == 2, parts[0].trimmingCharacters(in: .whitespaces).uppercased() == "BOOT2" else { continue }
        return parts[1].split(whereSeparator: { $0.isWhitespace }).first.map(String.init)
    }
    return nil
}

func inspect(_ iso: String, expected: DiscIdentity) -> Verdict {
    if iso.isEmpty { return .refused(notice: Notice.pick) }
    var folder: ObjCBool = false
    guard FileManager.default.fileExists(atPath: iso, isDirectory: &folder), !folder.boolValue else {
        return .refused(notice: Notice.missing)
    }
    do {
        let disc = try Disc(URL(fileURLWithPath: iso))
        guard bootProgram(try disc.file("SYSTEM.CNF"))?.uppercased() == expected.boot.uppercased() else {
            return .refused(notice: Notice.wrong)
        }
        let program = try disc.file(expected.name)
        let digest = Insecure.SHA1.hash(data: program).map { String(format: "%02x", $0) }.joined()
        return digest == expected.sha1 ? .accepted(program: program) : .refused(notice: Notice.wrong)
    } catch is WrongDisc {
        return .refused(notice: Notice.wrong)
    } catch {
        return .refused(notice: Notice.unreadable)
    }
}
