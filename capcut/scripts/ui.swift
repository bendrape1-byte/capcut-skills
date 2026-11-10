// CapCut's window for scripts, through macOS accessibility. CapCut names its controls (ExportOkBtn,
// HomePageDraftTitle:<project>, ...) but ignores accessibility presses, so a click has to be a real mouse click.
//   swift ui.swift            every element as name<TAB>x<TAB>y<TAB>w<TAB>h   (name: title, else description, else subrole)
//   swift ui.swift click X Y  click that screen point with the real mouse
// Needs Accessibility permission for the app that runs it (System Settings > Privacy & Security).
import AppKit
import ApplicationServices

let args = CommandLine.arguments
if args.count == 4, args[1] == "click", let x = Double(args[2]), let y = Double(args[3]) {
  for kind in [CGEventType.mouseMoved, .leftMouseDown, .leftMouseUp] {
    CGEvent(mouseEventSource: nil, mouseType: kind, mouseCursorPosition: CGPoint(x: x, y: y), mouseButton: .left)?.post(tap: .cghidEventTap)
    usleep(80_000)
  }
  exit(0)
}
guard AXIsProcessTrusted() else { FileHandle.standardError.write("no Accessibility permission\n".data(using: .utf8)!); exit(2) }
guard let app = NSWorkspace.shared.runningApplications.first(where: { $0.bundleIdentifier == "com.lemon.lvoverseas" }) else { exit(1) }

func attr(_ e: AXUIElement, _ a: String) -> AnyObject? {
  var v: AnyObject?
  return AXUIElementCopyAttributeValue(e, a as CFString, &v) == .success ? v : nil
}
func walk(_ e: AXUIElement) {
  let name = ["AXTitle", "AXDescription", "AXSubrole"].compactMap { attr(e, $0) as? String }.first { !$0.isEmpty } ?? ""
  var p = CGPoint.zero, s = CGSize.zero
  if let v = attr(e, "AXPosition") { AXValueGetValue(v as! AXValue, .cgPoint, &p) }
  if let v = attr(e, "AXSize") { AXValueGetValue(v as! AXValue, .cgSize, &s) }
  if !name.isEmpty { print("\(name.replacingOccurrences(of: "\n", with: " "))\t\(Int(p.x))\t\(Int(p.y))\t\(Int(s.width))\t\(Int(s.height))") }
  for k in attr(e, "AXChildren") as? [AXUIElement] ?? [] { walk(k) }
}
for w in attr(AXUIElementCreateApplication(app.processIdentifier), "AXWindows") as? [AXUIElement] ?? [] { walk(w) }
