import Foundation
import AppKit
import ApplicationServices

struct Options {
    var maxItems = 10
    var maxScreens = 1
    var delay = 0.4
}

func parseOptions() -> Options {
    var options = Options()
    var index = 1
    while index < CommandLine.arguments.count {
        let key = CommandLine.arguments[index]
        let value = index + 1 < CommandLine.arguments.count ? CommandLine.arguments[index + 1] : ""
        switch key {
        case "--max-items": options.maxItems = Int(value) ?? options.maxItems
        case "--max-screens": options.maxScreens = Int(value) ?? options.maxScreens
        case "--delay": options.delay = Double(value) ?? options.delay
        default: break
        }
        index += 2
    }
    return options
}

func copyAttribute(_ element: AXUIElement, _ attribute: String) -> AnyObject? {
    var value: AnyObject?
    return AXUIElementCopyAttributeValue(element, attribute as CFString, &value) == .success ? value : nil
}

func stringValue(_ value: AnyObject?) -> String {
    guard let value else { return "" }
    if let string = value as? String { return string }
    return String(describing: value)
}

func rect(_ element: AXUIElement) -> CGRect? {
    var positionValue: AnyObject?
    var sizeValue: AnyObject?
    AXUIElementCopyAttributeValue(element, kAXPositionAttribute as CFString, &positionValue)
    AXUIElementCopyAttributeValue(element, kAXSizeAttribute as CFString, &sizeValue)
    guard let p = positionValue, let z = sizeValue,
          CFGetTypeID(p) == AXValueGetTypeID(), CFGetTypeID(z) == AXValueGetTypeID() else {
        return nil
    }
    var point = CGPoint.zero
    var size = CGSize.zero
    AXValueGetValue((p as! AXValue), .cgPoint, &point)
    AXValueGetValue((z as! AXValue), .cgSize, &size)
    return CGRect(origin: point, size: size)
}

func postMouse(x: CGFloat, y: CGFloat, right: Bool) {
    let point = CGPoint(x: x, y: y)
    let down: CGEventType = right ? .rightMouseDown : .leftMouseDown
    let up: CGEventType = right ? .rightMouseUp : .leftMouseUp
    let button: CGMouseButton = right ? .right : .left
    CGEvent(mouseEventSource: nil, mouseType: down, mouseCursorPosition: point, mouseButton: button)?.post(tap: .cghidEventTap)
    Thread.sleep(forTimeInterval: 0.08)
    CGEvent(mouseEventSource: nil, mouseType: up, mouseCursorPosition: point, mouseButton: button)?.post(tap: .cghidEventTap)
}

func findButton(_ element: AXUIElement, title: String, depth: Int = 0) -> AXUIElement? {
    if depth > 8 { return nil }
    let role = stringValue(copyAttribute(element, kAXRoleAttribute))
    let currentTitle = stringValue(copyAttribute(element, kAXTitleAttribute))
    let description = stringValue(copyAttribute(element, kAXDescriptionAttribute))
    if role == "AXButton" && (currentTitle == title || description == title) {
        return element
    }
    guard let children = copyAttribute(element, kAXChildrenAttribute) as? [AXUIElement] else { return nil }
    for child in children {
        if let found = findButton(child, title: title, depth: depth + 1) {
            return found
        }
    }
    return nil
}

func findMenuItem(_ element: AXUIElement, title: String, depth: Int = 0) -> AXUIElement? {
    if depth > 10 { return nil }
    let role = stringValue(copyAttribute(element, kAXRoleAttribute))
    let currentTitle = stringValue(copyAttribute(element, kAXTitleAttribute))
    if role == "AXMenuItem" && currentTitle == title {
        return element
    }
    guard let children = copyAttribute(element, kAXChildrenAttribute) as? [AXUIElement] else { return nil }
    for child in children {
        if let found = findMenuItem(child, title: title, depth: depth + 1) {
            return found
        }
    }
    return nil
}

func findElement(_ element: AXUIElement, role targetRole: String, title targetTitle: String? = nil, depth: Int = 0) -> AXUIElement? {
    if depth > 10 { return nil }
    let role = stringValue(copyAttribute(element, kAXRoleAttribute))
    let title = stringValue(copyAttribute(element, kAXTitleAttribute))
    if role == targetRole && (targetTitle == nil || title == targetTitle) {
        return element
    }
    guard let children = copyAttribute(element, kAXChildrenAttribute) as? [AXUIElement] else { return nil }
    for child in children {
        if let found = findElement(child, role: targetRole, title: targetTitle, depth: depth + 1) {
            return found
        }
    }
    return nil
}

func usableContentFrame(_ app: AXUIElement) -> CGRect? {
    guard let window = findElement(app, role: "AXWindow", title: "微信"), var frame = rect(window) else { return nil }
    let leftInset: CGFloat = 420
    let topInset: CGFloat = 90
    let bottomInset: CGFloat = 130
    frame.origin.x += leftInset
    frame.origin.y += topInset
    frame.size.width = max(0, frame.width - leftInset)
    frame.size.height = max(0, frame.height - topInset - bottomInset)
    return frame
}

func isSafeLinkFrame(_ frame: CGRect, in usableFrame: CGRect?) -> Bool {
    guard let usableFrame else { return true }
    return usableFrame.contains(CGPoint(x: frame.midX, y: frame.midY))
}

func visibleLinkTexts(_ element: AXUIElement, results: inout [(String, CGRect)], usableFrame: CGRect?, depth: Int = 0) {
    if depth > 10 { return }
    let role = stringValue(copyAttribute(element, kAXRoleAttribute))
    let title = stringValue(copyAttribute(element, kAXTitleAttribute))
    if role == "AXStaticText" && title.hasPrefix("链接"), title != "链接", let frame = rect(element), frame.width > 100, frame.height > 20, isSafeLinkFrame(frame, in: usableFrame) {
        results.append((title, frame))
    }
    guard let children = copyAttribute(element, kAXChildrenAttribute) as? [AXUIElement] else { return }
    for child in children {
        visibleLinkTexts(child, results: &results, usableFrame: usableFrame, depth: depth + 1)
    }
}

func clipboardText() -> String {
    NSPasteboard.general.string(forType: .string) ?? ""
}

func setClipboardText(_ text: String) {
    NSPasteboard.general.clearContents()
    NSPasteboard.general.setString(text, forType: .string)
}

func emitCopied(title: String, url: String, screen: Int, index: Int) {
    let payload: [String: Any] = ["type": "copied", "title": title, "url": url, "screen": screen, "index": index]
    if let data = try? JSONSerialization.data(withJSONObject: payload), let line = String(data: data, encoding: .utf8) {
        print(line)
        fflush(stdout)
    }
}

func scrollDown(at point: CGPoint?) {
    if let point {
        CGEvent(mouseEventSource: nil, mouseType: .mouseMoved, mouseCursorPosition: point, mouseButton: .left)?.post(tap: .cghidEventTap)
        Thread.sleep(forTimeInterval: 0.05)
    }
    let source = CGEventSource(stateID: .hidSystemState)
    let event = CGEvent(scrollWheelEvent2Source: source, units: .pixel, wheelCount: 1, wheel1: -500, wheel2: 0, wheel3: 0)
    event?.post(tap: .cghidEventTap)
}

let options = parseOptions()
guard AXIsProcessTrusted() else {
    fputs("Accessibility permission is not trusted\n", stderr)
    exit(3)
}
guard let running = NSRunningApplication.runningApplications(withBundleIdentifier: "com.tencent.xinWeChat").first else {
    fputs("WeChat is not running\n", stderr)
    exit(4)
}
running.activate(options: [.activateAllWindows])
Thread.sleep(forTimeInterval: 0.8)
let app = AXUIElementCreateApplication(running.processIdentifier)
if let favoritesButton = findButton(app, title: "收藏"), let frame = rect(favoritesButton) {
    postMouse(x: frame.midX, y: frame.midY, right: false)
    Thread.sleep(forTimeInterval: 1.0)
} else {
    fputs("Favorites button not found\n", stderr)
    exit(5)
}

var seenUrls = Set<String>()
var copied = 0
var staleScreens = 0
for screen in 0..<options.maxScreens {
    var entries: [(String, CGRect)] = []
    let contentFrame = usableContentFrame(app)
    visibleLinkTexts(app, results: &entries, usableFrame: contentFrame)
    entries.sort { $0.1.minY < $1.1.minY }
    if let contentFrame {
        fputs("screen=\(screen) content_usable_frame x=\(Int(contentFrame.minX)) y=\(Int(contentFrame.minY)) w=\(Int(contentFrame.width)) h=\(Int(contentFrame.height))\n", stderr)
    }
    fputs("screen=\(screen) visible_entries=\(entries.count)\n", stderr)
    for (debugIndex, debugEntry) in entries.enumerated() {
        fputs("entry=\(debugIndex) x=\(Int(debugEntry.1.midX)) y=\(Int(debugEntry.1.midY)) title=\(debugEntry.0.prefix(80))\n", stderr)
    }
    var newOnScreen = 0
    for (index, entry) in entries.enumerated() {
        if copied >= options.maxItems { break }
        let sentinel = "__wechat_favorites_probe_\(screen)_\(index)__"
        setClipboardText(sentinel)
        postMouse(x: entry.1.midX, y: entry.1.midY, right: true)
        Thread.sleep(forTimeInterval: options.delay)
        if let copyItem = findMenuItem(app, title: "复制链接"), let copyFrame = rect(copyItem) {
            fputs("copy_menu_found index=\(index) x=\(Int(copyFrame.midX)) y=\(Int(copyFrame.midY))\n", stderr)
            postMouse(x: copyFrame.midX, y: copyFrame.midY, right: false)
            Thread.sleep(forTimeInterval: options.delay)
            let after = clipboardText()
            fputs("clipboard_after index=\(index) sentinel=\(after == sentinel) contains_mp=\(after.contains("mp.weixin.qq.com")) len=\(after.count)\n", stderr)
            if after != sentinel && after.contains("mp.weixin.qq.com") && !seenUrls.contains(after) {
                seenUrls.insert(after)
                emitCopied(title: entry.0, url: after, screen: screen, index: index)
                copied += 1
                newOnScreen += 1
            }
        } else {
            fputs("copy_menu_missing index=\(index)\n", stderr)
        }
    }
    if copied >= options.maxItems { break }
    fputs("screen=\(screen) new_on_screen=\(newOnScreen) copied=\(copied)\n", stderr)
    if newOnScreen == 0 {
        staleScreens += 1
        if staleScreens >= 2 { break }
    } else {
        staleScreens = 0
    }
    let scrollPoint = contentFrame.map { CGPoint(x: $0.midX, y: $0.midY) }
    scrollDown(at: scrollPoint)
    Thread.sleep(forTimeInterval: max(options.delay, 0.5))
}
