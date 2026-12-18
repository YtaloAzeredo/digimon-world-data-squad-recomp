import CryptoKit
import Foundation

struct Recipe: Decodable {
    let fingerprint: String
    let compile: [String]
    let link: [String]
    let space: Int64
    let disc: DiscIdentity
}

struct Package {
    let contents: URL
    let title: String
    let recipe: Recipe

    var conversion: URL { return contents.appendingPathComponent("Resources/conversion", isDirectory: true) }
    var game: URL { return contents.appendingPathComponent("MacOS/dwds-game") }

    init?(contents: URL, title: String) {
        self.contents = contents
        self.title = title
        let file = contents.appendingPathComponent("Resources/conversion/recipe.json")
        guard
            let data = try? Data(contentsOf: file),
            let recipe = try? JSONDecoder().decode(Recipe.self, from: data)
        else { return nil }
        self.recipe = recipe
    }

    func helper(_ name: String) -> URL {
        return contents.appendingPathComponent("Helpers").appendingPathComponent(name)
    }
}

struct ConversionCancelled: Error {}

final class Converter {
    private let package: Package
    private let folders: Folders
    private let files = FileManager.default
    private let lock = NSLock()
    private var running: [Process] = []
    private var cancelled = false
    private var log: FileHandle?

    init(package: Package, folders: Folders) {
        self.package = package
        self.folders = folders
    }

    private var target: URL { return folders.code.appendingPathComponent(package.recipe.fingerprint, isDirectory: true) }
    private var seal: URL { return target.appendingPathComponent("libgame.sha256") }
    private var program: URL { return folders.game.appendingPathComponent(package.recipe.disc.name) }
    var library: URL { return target.appendingPathComponent("libgame.dylib") }

    var isReady: Bool {
        guard
            let content = try? Data(contentsOf: library, options: .mappedIfSafe),
            let expected = try? String(contentsOf: seal, encoding: .utf8)
        else { return false }
        return digest(content) == expected
    }

    var replacesOlderVersion: Bool {
        let found = (try? files.contentsOfDirectory(atPath: folders.code.path)) ?? []
        return found.contains { !$0.hasPrefix(".") && $0 != package.recipe.fingerprint }
    }

    func keep(program content: Data) throws {
        if (try? Data(contentsOf: program)) == content { return }
        try createFolder(folders.game)
        try content.write(to: program, options: .atomic)
    }

    func discard() {
        try? files.removeItem(at: target)
    }

    func cancel() {
        lock.lock()
        cancelled = true
        let processes = running
        lock.unlock()
        processes.forEach { $0.terminate() }
    }

    func convert(program content: Data, progress: @escaping (Int, Int) -> Void) throws {
        let work = folders.code.appendingPathComponent(".work-\(ProcessInfo.processInfo.processIdentifier)")
        do {
            try createFolder(folders.logs)
            files.createFile(atPath: folders.conversionLog.path, contents: nil)
            log = try FileHandle(forWritingTo: folders.conversionLog)
            defer {
                try? log?.close()
                log = nil
            }
            do {
                try checkSpace()
                try removeLeftovers()
                defer { try? files.removeItem(at: work) }
                try run(program: content, work: work, progress: progress)
            } catch {
                write(error is ConversionCancelled ? "cancelado" : error.localizedDescription)
                throw error
            }
        } catch let failure as Problem {
            throw failure
        } catch let stop as ConversionCancelled {
            throw stop
        } catch {
            throw Problem(message: error.localizedDescription)
        }
    }

    private func run(program content: Data, work: URL, progress: @escaping (Int, Int) -> Void) throws {
        let source = work.appendingPathComponent("code", isDirectory: true)
        let objects = work.appendingPathComponent("objects", isDirectory: true)
        let product = work.appendingPathComponent("product", isDirectory: true)
        for folder in [source, objects, product] { try createFolder(folder) }
        progress(0, 0)
        try keep(program: content)
        let lists = package.conversion
        try execute(
            "eerecomp",
            [
                program.path, "--entries", lists.appendingPathComponent("entries.txt").path, "--probes",
                lists.appendingPathComponent("probes.txt").path, "--out", source.path,
            ])
        try execute(
            "vurecomp",
            ["--programs", lists.appendingPathComponent("vu1-programs.txt").path, program.path, source.path])
        let units = try compilationOrder(source)
        let total = units.count + 2
        progress(1, total)
        let compiled = try compile(units, source: source, objects: objects) { progress($0 + 1, total) }
        let built = product.appendingPathComponent("libgame.dylib")
        try execute(
            "ld64.lld",
            package.recipe.link + ["-o", built.path] + compiled.map { $0.path }
                + [lists.appendingPathComponent("libSystem.tbd").path])
        try digest(Data(contentsOf: built))
            .write(to: product.appendingPathComponent("libgame.sha256"), atomically: false, encoding: .utf8)
        if files.fileExists(atPath: target.path) { try files.removeItem(at: target) }
        try files.moveItem(at: product, to: target)
        try removeOthers()
        progress(total, total)
    }

    private func compilationOrder(_ folder: URL) throws -> [URL] {
        let found = try files.contentsOfDirectory(at: folder, includingPropertiesForKeys: [.fileSizeKey])
        let units = try found.filter { $0.pathExtension == "cpp" }
            .map { (url: $0, size: try $0.resourceValues(forKeys: [.fileSizeKey]).fileSize ?? 0) }
        return units.sorted { ($1.size, $0.url.path) < ($0.size, $1.url.path) }.map { $0.url }
    }

    private func compile(_ units: [URL], source: URL, objects: URL, finished: @escaping (Int) -> Void) throws -> [URL] {
        let headers = ["include", "runtime"].flatMap { ["-I", package.conversion.appendingPathComponent($0).path] }
        let targets = units.map { objects.appendingPathComponent($0.lastPathComponent + ".o") }
        let state = NSLock()
        var next = 0
        var done = 0
        var problem: Error?
        let workers = max(1, min(units.count, ProcessInfo.processInfo.activeProcessorCount))
        DispatchQueue.concurrentPerform(iterations: workers) { _ in
            while true {
                state.lock()
                let index = next
                next += 1
                let stop = problem != nil || index >= units.count
                state.unlock()
                if stop { return }
                do {
                    try execute(
                        "clang",
                        package.recipe.compile + headers
                            + ["-I", source.path, "-c", units[index].path, "-o", targets[index].path],
                        about: units[index].lastPathComponent)
                    state.lock()
                    done += 1
                    finished(done)
                    state.unlock()
                } catch {
                    state.lock()
                    if problem == nil { problem = error }
                    state.unlock()
                }
            }
        }
        if let problem = problem { throw problem }
        return targets
    }

    private func execute(_ tool: String, _ arguments: [String], about: String = "") throws {
        let process = Process()
        let ended = DispatchSemaphore(value: 0)
        process.executableURL = package.helper(tool)
        process.arguments = arguments
        process.environment = [:]
        process.qualityOfService = .userInitiated
        process.standardInput = FileHandle.nullDevice
        process.standardOutput = log
        process.standardError = log
        process.terminationHandler = { _ in ended.signal() }
        do {
            try start(process)
        } catch let stop as ConversionCancelled {
            throw stop
        } catch {
            write("falhou: \(tool) não iniciou: \(error.localizedDescription)")
            throw Problem(message: "\(tool) não iniciou.")
        }
        ended.wait()
        lock.lock()
        running.removeAll { $0 === process }
        let stopped = cancelled
        lock.unlock()
        if stopped { throw ConversionCancelled() }
        guard process.terminationReason == .exit, process.terminationStatus == 0 else {
            let how = process.terminationReason == .exit ? "código" : "sinal"
            write("falhou: \(tool) \(about) (\(how) \(process.terminationStatus))")
            throw Problem(message: "\(tool) falhou (\(how) \(process.terminationStatus)).")
        }
    }

    private func start(_ process: Process) throws {
        lock.lock()
        defer { lock.unlock() }
        if cancelled { throw ConversionCancelled() }
        try process.run()
        running.append(process)
    }

    private func write(_ line: String) {
        try? log?.write(contentsOf: Data("\(line)\n".utf8))
    }

    private func digest(_ content: Data) -> String {
        return SHA256.hash(data: content).map { String(format: "%02x", $0) }.joined()
    }

    private func checkSpace() throws {
        var folder = folders.code
        while !files.fileExists(atPath: folder.path), folder.path != "/" { folder.deleteLastPathComponent() }
        let keys: Set<URLResourceKey> = [.volumeAvailableCapacityKey, .volumeAvailableCapacityForImportantUsageKey]
        guard let values = try? folder.resourceValues(forKeys: keys) else { return }
        let free = max(Int64(values.volumeAvailableCapacity ?? 0), values.volumeAvailableCapacityForImportantUsage ?? 0)
        if free > 0 && free < package.recipe.space {
            let needed = ByteCountFormatter.string(fromByteCount: package.recipe.space, countStyle: .file)
            throw Problem(message: "Falta espaço em disco: são necessários \(needed) livres.")
        }
    }

    private func removeLeftovers() throws {
        for name in (try? files.contentsOfDirectory(atPath: folders.code.path)) ?? [] where name.hasPrefix(".work-") {
            try files.removeItem(at: folders.code.appendingPathComponent(name))
        }
    }

    private func removeOthers() throws {
        for name in try files.contentsOfDirectory(atPath: folders.code.path)
        where name != package.recipe.fingerprint && !name.hasPrefix(".") {
            try? files.removeItem(at: folders.code.appendingPathComponent(name))
        }
    }
}
