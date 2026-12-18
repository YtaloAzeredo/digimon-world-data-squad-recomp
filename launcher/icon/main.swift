import AppKit

let canvas: CGFloat = 1024
let plate = CGRect(x: 100, y: 100, width: 824, height: 824)
let columns = 7

func color(_ red: CGFloat, _ green: CGFloat, _ blue: CGFloat, _ alpha: CGFloat = 1) -> CGColor {
    return CGColor(srgbRed: red, green: green, blue: blue, alpha: alpha)
}

func gradient(_ colors: [CGColor]) -> CGGradient {
    let space = CGColorSpace(name: CGColorSpace.sRGB)!
    return CGGradient(colorsSpace: space, colors: colors as CFArray, locations: nil)!
}

func drawPlate(_ context: CGContext) {
    let shape = CGPath(roundedRect: plate, cornerWidth: 186, cornerHeight: 186, transform: nil)
    context.saveGState()
    context.setShadow(offset: CGSize(width: 0, height: -10), blur: 24, color: color(0, 0, 0, 0.35))
    context.addPath(shape)
    context.setFillColor(color(0.08, 0.10, 0.22))
    context.fillPath()
    context.restoreGState()
    context.saveGState()
    context.addPath(shape)
    context.clip()
    context.drawLinearGradient(
        gradient([color(0.16, 0.20, 0.42), color(0.05, 0.07, 0.16)]),
        start: CGPoint(x: 0, y: plate.maxY), end: CGPoint(x: 0, y: plate.minY), options: [])
    context.restoreGState()
}

func blocks() -> CGPath {
    let left: CGFloat = 300
    let right: CGFloat = 776
    let side = (right - left) / CGFloat(columns)
    let path = CGMutablePath()
    for column in 0..<columns {
        let progress = CGFloat(column) / CGFloat(columns - 1)
        let gap = side * 0.42 * pow(1 - progress, 1.2)
        let rows = columns - column
        let bottom = canvas / 2 - side * CGFloat(rows) / 2
        for row in 0..<rows {
            let cell = CGRect(
                x: left + side * CGFloat(column), y: bottom + side * CGFloat(row), width: side, height: side)
            let block = cell.insetBy(dx: gap / 2, dy: gap / 2)
            let radius = min(block.width * 0.16, gap)
            path.addPath(CGPath(roundedRect: block, cornerWidth: radius, cornerHeight: radius, transform: nil))
        }
    }
    return path
}

func drawBlocks(_ context: CGContext) {
    context.saveGState()
    context.addPath(blocks())
    context.clip()
    context.drawLinearGradient(
        gradient([color(0.36, 0.55, 1.0), color(0.30, 0.90, 0.85), color(1.0, 0.86, 0.42)]),
        start: CGPoint(x: 300, y: 0), end: CGPoint(x: 776, y: 0), options: [])
    context.restoreGState()
}

func picture(_ pixels: Int) -> Data? {
    let space = CGColorSpace(name: CGColorSpace.sRGB)!
    guard
        let context = CGContext(
            data: nil, width: pixels, height: pixels, bitsPerComponent: 8, bytesPerRow: 0, space: space,
            bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue)
    else { return nil }
    context.interpolationQuality = .high
    context.scaleBy(x: CGFloat(pixels) / canvas, y: CGFloat(pixels) / canvas)
    drawPlate(context)
    drawBlocks(context)
    guard let image = context.makeImage() else { return nil }
    return NSBitmapImageRep(cgImage: image).representation(using: .png, properties: [:])
}

guard CommandLine.arguments.count == 2 else {
    FileHandle.standardError.write(Data("uso: draw-icon PASTA.iconset\n".utf8))
    exit(2)
}
let folder = URL(fileURLWithPath: CommandLine.arguments[1], isDirectory: true)
for side in [16, 32, 128, 256, 512] {
    for (scale, suffix) in [(1, ""), (2, "@2x")] {
        guard let png = picture(side * scale) else { exit(1) }
        do {
            try png.write(to: folder.appendingPathComponent("icon_\(side)x\(side)\(suffix).png"))
        } catch {
            FileHandle.standardError.write(Data("\(error.localizedDescription)\n".utf8))
            exit(1)
        }
    }
}
