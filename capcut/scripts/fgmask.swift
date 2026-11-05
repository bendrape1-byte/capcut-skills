// swift fgmask.swift out_dir frame.png ... : Vision foreground-instance mask (all instances, like CapCut's background removal)
// per frame -> out_dir/<frame name>.pgm, 8 bit, frame size. Used by cutout.py.
import Vision
import AppKit
let a = CommandLine.arguments, out = a[1]
for p in a.dropFirst(2) {
    let cg = NSImage(contentsOf: URL(fileURLWithPath: p))!.cgImage(forProposedRect: nil, context: nil, hints: nil)!
    let h = VNImageRequestHandler(cgImage: cg, options: [:]); let fg = VNGenerateForegroundInstanceMaskRequest()
    try! h.perform([fg])
    let w = cg.width, ht = cg.height; var px = [UInt8](repeating: 0, count: w * ht)
    if let r = fg.results?.first {
        let pb = try! r.generateScaledMaskForImage(forInstances: r.allInstances, from: h)
        CVPixelBufferLockBaseAddress(pb, .readOnly); let base = CVPixelBufferGetBaseAddress(pb)!, bpr = CVPixelBufferGetBytesPerRow(pb)
        let f32 = CVPixelBufferGetPixelFormatType(pb) == kCVPixelFormatType_OneComponent32Float
        for y in 0..<ht { for x in 0..<w {
            let v: Double = f32 ? Double(base.load(fromByteOffset: y * bpr + x * 4, as: Float32.self)) : Double(base.load(fromByteOffset: y * bpr + x, as: UInt8.self)) / 255
            px[y * w + x] = UInt8(max(0, min(255, v * 255)))
        } }
        CVPixelBufferUnlockBaseAddress(pb, .readOnly)
    }
    let name = URL(fileURLWithPath: p).deletingPathExtension().lastPathComponent
    var data = "P5\n\(w) \(ht)\n255\n".data(using: .ascii)!; data.append(contentsOf: px)
    try! data.write(to: URL(fileURLWithPath: "\(out)/\(name).pgm"))
}
print("masks:", a.count - 2)
