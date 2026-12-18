import AppKit

let arguments = Array(CommandLine.arguments.dropFirst()).filter { !$0.hasPrefix("-psn_") }

if arguments.first == "--app-command" {
    runAppCommand(Array(arguments.dropFirst()))
}

let app = NSApplication.shared
let contents = Bundle.main.bundleURL.appendingPathComponent("Contents", isDirectory: true)
if arguments.isEmpty,
    let name = Bundle.main.object(forInfoDictionaryKey: "CFBundleName") as? String,
    let package = Package(contents: contents, title: name)
{
    let controller = AppController(package: package, folders: .standard)
    app.delegate = controller
    app.setActivationPolicy(.regular)
    app.mainMenu = controller.menu()
    withExtendedLifetime(controller) { app.run() }
    exit(0)
}

let options = parseOptions(arguments)
let dialog = DialogController(options: options)
if options.selfTest {
    if !options.snapshot.isEmpty {
        dialog.form.writeSnapshot(to: options.snapshot)
    }
    printLine(dialog.form.choice.fields)
    exit(0)
}
app.delegate = dialog
app.setActivationPolicy(.regular)
app.mainMenu = dialogMenu()
app.run()
